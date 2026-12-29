#!/usr/bin/env python3
"""Setzt die Regeln der Governance durch. Ein Verstoß ist rot wie ein fehlgeschlagener Test.

    rules.py prove     prüft den Entwurf in .yaah/draft/: Form, Vollständigkeit und ob jede Prüfung ihr Gegenbeispiel
                       erkennt. Zeigt danach, was der vorhandene Code schon verletzt
    rules.py install   übernimmt die bewiesenen Prüfungen, sobald der Nutzer governance.md ratifiziert hat
    rules.py check     Gate nach jedem Task

rules.json ordnet jeder Regel mit „Prüfung: automatisch“ mindestens eine Prüfung zu:
    semgrep   Liste von Semgrep-Regeln ohne id, message und severity. Dazu `bad` und `good`: {"Datei": "Code"},
              jede Datei in `bad` muss rot sein, jede in `good` grün
    packages  die einzigen erlaubten direkten Abhängigkeiten mit Version: {"npm": {"astro": "7"}, "python": {}}
    absent    Muster für Dateien, die es nicht geben darf
    frozen    Muster für vorhandene Dateien, die kein Lauf ändert oder löscht
    command   Befehl, dessen Exit-Code entscheidet. detect.py macht daraus ein eigenes Gate vor Review und Abnahme
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatch
from pathlib import Path

from detect import search_path
from governance import CHECKS, PATH, flaws, parse_rules

DRAFT = ".yaah/draft"
KINDS = {"semgrep", "packages", "absent", "frozen", "command"}
CHUNK = 1500  # Dateien pro Aufruf, sonst wird die Befehlszeile zu lang


class Broken(Exception):
    """Eine Prüfung konnte nicht laufen. Das ist rot, nie grün."""


def load(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    except ValueError as e:
        raise Broken(f"{path.name} ist kein gültiges JSON: {e}")
    if not isinstance(data, dict) or not all(isinstance(c, dict) for c in data.values()):
        raise Broken(f"{path.name} muss jeder Regelnummer ein Objekt zuordnen")
    return data


def problems(text, checks):
    """Form der Governance und ob Regeln und Prüfungen zusammenpassen."""
    found, auto = flaws(text), {r["id"] for r in parse_rules(text) if r["auto"]}
    found += [f"{i} soll automatisch geprüft werden, in rules.json fehlt die Prüfung" for i in sorted(auto - checks.keys())]
    found += [f"{i} steht in rules.json, ist in governance.md aber keine automatische Regel" for i in sorted(checks.keys() - auto)]
    for i, c in checks.items():
        if unknown := c.keys() - KINDS - {"bad", "good"}:
            found.append(f"{i}: unbekannte Prüfung {', '.join(sorted(unknown))}")
        if not any(c.get(k) or k == "packages" and k in c for k in KINDS):
            found.append(f"{i}: Die Prüfung ist leer")
        if "semgrep" in c and not (c.get("bad") and c.get("good")):
            found.append(f"{i} braucht `bad` und `good`, sonst beweist nichts, dass die Prüfung greift")
        found += [f"{i}: unzulässiger Dateiname {n}" for k in ("bad", "good") for n in c.get(k, {}) if n.startswith("/") or ".." in n]
    return found


# --- Prüfungen -------------------------------------------------------------

def git(root, *args):
    return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, errors="replace").stdout


def project_files(root):
    return [f for f in git(root, "ls-files", "-coz", "--exclude-standard").split("\0")
            if f and not f.startswith(".yaah/") and (root / f).is_file()]


def base(root):
    """Commit, gegen den Änderungen zählen: der Beginn des Laufs, sonst der letzte Commit."""
    run = Path(git(root, "rev-parse", "--absolute-git-dir").strip()) / "yaah-run.json"
    return json.loads(run.read_text())["base"] if run.exists() else "HEAD"


def semgrep(checks, root, files):
    """Liefert (Regel, Datei, Zeile). Eigene Dateiliste und --disable-nosem, denn sonst versteckt `# nosemgrep` oder ein
    Eintrag in .semgrepignore jeden Verstoß."""
    config = [{**r, "id": f"{i}-{n}", "message": i, "severity": "ERROR"} for i, c in checks.items()
              for n, r in enumerate(c.get("semgrep") or [])]
    found = []
    if not config:
        return found
    with tempfile.TemporaryDirectory() as tmp:
        rules = Path(tmp) / "rules.json"
        rules.write_text(json.dumps({"rules": config}))
        for start in range(0, len(files), CHUNK):
            cmd = ["semgrep", "scan", "--quiet", "--json", "--metrics", "off", "--disable-version-check", "--disable-nosem",
                   "--max-target-bytes", "0", "--timeout", "60", "--config", str(rules)]
            try:
                r = subprocess.run([*cmd, *(f"./{f}" for f in files[start:start + CHUNK])], cwd=root, capture_output=True, text=True,
                                   env={**os.environ, "PATH": search_path(root)})
                out = json.loads(r.stdout)
            except FileNotFoundError:
                raise Broken("semgrep fehlt. /yaah:init installiert es")
            except ValueError:
                raise Broken(f"semgrep lieferte kein Ergebnis:\n{r.stderr[-1500:]}")
            # Teilweise unlesbarer Code ist nur eine Warnung: Kaputte Syntax fangen Tests und Linter.
            if errors := [e.get("message", "") for e in out["errors"] if e.get("level") == "error" or "Timeout" in str(e.get("type"))]:
                raise Broken("semgrep: " + "\n".join(errors)[:1500])
            found += [(x["extra"]["message"], x["path"].removeprefix("./"), x["start"]["line"]) for x in out["results"]]
    return found


def dependencies(path):
    """Direkte Abhängigkeiten eines Manifests als (Ökosystem, Name, Versionsangabe)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.name == "package.json":
        try:
            data = json.loads(text)
            return [("npm", n, str(v)) for k in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies")
                    for n, v in (data.get(k) or {}).items() if not str(v).startswith("workspace:")]
        except (ValueError, AttributeError) as e:
            raise Broken(f"{path.name} ist nicht lesbar: {e}")
    if path.name == "pyproject.toml":
        try:
            import tomllib
            data = tomllib.loads(text)
        except ImportError:
            raise Broken("Für pyproject.toml braucht es Python 3.11 oder neuer")
        except ValueError as e:
            raise Broken(f"{path.name} ist nicht lesbar: {e}")
        project, poetry = data.get("project", {}), data.get("tool", {}).get("poetry", {})
        lines = [*project.get("dependencies", []), *(d for g in project.get("optional-dependencies", {}).values() for d in g),
                 *(d for g in data.get("dependency-groups", {}).values() for d in g if isinstance(d, str))]
        groups = [poetry.get("dependencies", {}), *(g.get("dependencies", {}) for g in poetry.get("group", {}).values())]
        lines += [f"{n} {v.get('version', '') if isinstance(v, dict) else v}" for g in groups for n, v in g.items() if n != "python"]
    elif re.fullmatch(r"requirements[^/]*\.(txt|in)", path.name) and "--hash" not in text and "# via" not in text:  # kein Lockfile
        lines = [line for line in text.splitlines() if re.match(r"\s*[A-Za-z0-9]", line)]
    else:
        return []
    found = [re.match(r"\s*([A-Za-z0-9][\w.-]*)\s*(?:\[[^\]]*\])?\s*([^;#]*)", line) for line in lines]
    return [("python", re.sub(r"[-_.]+", "-", m[1]).lower(), m[2].strip()) for m in found if m]


def package_errors(allowed, root, files):
    for f in files:
        for system, name, version in dependencies(root / f):
            want = next((v for n, v in allowed.get(system, {}).items() if fnmatch(name, n)), None)
            number = re.search(r"\d+(?:\.\d+)*", version)
            if want is None:
                yield f, f"{name} ist nicht erlaubt"
            elif want != "*" and (not number or ">" in version and "<" not in version):
                yield f, f"{name} {version or 'ohne Version'} legt die Version nicht fest, erlaubt ist {want}"
            elif want != "*" and number[0].split(".")[:want.count(".") + 1] != want.split("."):
                yield f, f"{name} {version} ist nicht erlaubt, nur {want}"


def violations(checks, root):
    """Alle Verstöße als (Regel, Fundstelle)."""
    files = project_files(root)
    found = [(i, f"{f}:{line}") for i, f, line in semgrep(checks, root, files)]
    changed = [line.split("\t", 1) for line in git(root, "-c", "core.quotepath=off", "diff", "--name-status", "--no-renames", base(root)).splitlines()]

    def match(f, patterns):
        return any(fnmatch(f, p) or fnmatch(Path(f).name, p) for p in patterns)

    for i, c in checks.items():
        if "packages" in c:
            found += [(i, f"{f}: {error}") for f, error in package_errors(c["packages"], root, files)]
        found += [(i, f"{f}: Diese Datei darf es nicht geben") for f in files if match(f, c.get("absent", []))]
        found += [(i, f"{f}: Diese Datei darf niemand ändern oder löschen") for status, f in changed
                  if status != "A" and match(f, c.get("frozen", []))]
    return found


def describe(found, text):
    """Pro verletzter Regel ihr Wortlaut und die Fundstellen."""
    rules = {r["id"]: f"{r['id']} {r['title']}: {r['text']}" for r in parse_rules(text)}
    return "\n\n".join(rules.get(i, i) + "".join(f"\n  {place}" for rule, place in found if rule == i)
                       for i in dict.fromkeys(i for i, _ in found))


# --- Befehle ---------------------------------------------------------------

def unproven(item):
    """Schlägt die Prüfung bei jedem Gegenbeispiel an und lässt sie erlaubten Code durch?"""
    i, c = item
    found = []
    for kind, message in (("bad", "erkennt diesen Verstoß nicht"), ("good", "hält erlaubten Code für einen Verstoß")):
        with tempfile.TemporaryDirectory() as tmp:
            for name, code in c[kind].items():
                path = Path(tmp) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(code, encoding="utf-8")
            hit = {f for _, f, _ in semgrep({i: c}, Path(tmp), list(c[kind]))}
        found += [f"{i} {message}: {name}" for name in c[kind] if (name in hit) != (kind == "bad")]
    return found


def prove(root, law, checks):
    text = law.read_text(encoding="utf-8") if law.exists() else ""
    if found := problems(text, checks):
        return text, found
    with ThreadPoolExecutor(6) as pool:
        found = [e for errors in pool.map(unproven, [(i, c) for i, c in checks.items() if "semgrep" in c]) for e in errors]
    files = project_files(root)
    found += [f"{i}: frozen trifft keine vorhandene Datei: {p}" for i, c in checks.items() for p in c.get("frozen", [])
              if not any(fnmatch(f, p) or fnmatch(Path(f).name, p) for f in files)]
    return text, found


def main(argv):
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=os.environ.get("CLAUDE_PROJECT_DIR") or None,
                          capture_output=True, text=True).stdout.strip()
    if not root or argv not in (["prove"], ["install"], ["check"]):
        sys.exit(__doc__ if root else "yaah: Kein Git-Repo")
    root, cmd = Path(root), argv[0]
    draft, law, checks = root / DRAFT, root / PATH, root / CHECKS
    if cmd == "prove" and (draft / "governance.md").exists():
        law = draft / "governance.md"
    if cmd in ("prove", "install") and (draft / "rules.json").exists():
        checks = draft / "rules.json"
    data = load(checks)
    if cmd in ("prove", "install"):
        text, found = prove(root, law, data)
        if found:
            sys.exit("Noch nicht wasserdicht:\n" + "\n".join(f"- {e}" for e in found))
        rules = parse_rules(text)
        print(f"{len(rules)} Regeln, davon {len(data)} automatisch geprüft und bewiesen. Der code-reviewer prüft: "
              + (", ".join(r["id"] for r in rules if not r["auto"]) or "keine"))
        if commands := [f"{i} `{c['command']}`" for i, c in data.items() if "command" in c]:
            print("Nicht bewiesen, weil ein eigener Befehl misst: " + ", ".join(commands))
        if cmd == "install":
            if data:
                (root / CHECKS).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            else:
                (root / CHECKS).unlink(missing_ok=True)
            shutil.rmtree(draft, ignore_errors=True)
            print(f"Übernommen nach {CHECKS}")
        elif found := violations(data, root):
            print("\nIm vorhandenen Code schon verletzt. Entweder ist die Regel falsch oder der Code:\n\n" + describe(found, text))
        return
    text = law.read_text(encoding="utf-8") if law.exists() else ""
    if found := violations(data, root):
        sys.exit("Regeln der Governance verletzt. Sie gelten ausnahmslos, finde einen anderen Weg.\n\n" + describe(found, text))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Broken as e:
        sys.exit(f"Die Regeln lassen sich nicht prüfen: {e}")
