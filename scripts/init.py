#!/usr/bin/env python3
"""Das Handwerk hinter /yaah:init. Den Dialog führt der Skill.

    init.py check                    installiert die Prüfwerkzeuge, zeigt Prüfungen, Lücken und geplante Freigaben
    init.py area <KÜRZEL>            zeigt, was in diesem Bereich der Regeln zu klären ist
    init.py allow [js] [python]      trägt die Freigaben in .claude/settings.json ein. Für ein leeres Projekt nennt
                                     man den geplanten Stack dazu
"""
import json
import os
import subprocess
import sys
from pathlib import Path

from detect import BIN, LOCKS, OWN, PY_MARKERS, PYTHON, describe, detect, list_files
from governance import AREAS, CHECKS, PATH, split
from install import ensure, ready
from rules import DRAFT, Broken, load, problems

GAPS = {
    "test": "Tests. Ohne sie ist jeder Task rot, der erste Task muss sie also anlegen.",
    "types": "Eine Typprüfung, etwa TypeScript oder mypy.",
}


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, errors="replace")


def rules(root, planned=()):
    """Freigaben für autonome Läufe. git push, Veröffentlichen und Löschen mit rm fehlen bewusst: Dafür fragt Claude."""
    names = {Path(f).name for f in list_files(root)}
    found = ["Edit(*)", "Write(*)", f"Bash({PYTHON} *)", "Bash(mkdir *)", "Bash(git mv *)", "Bash(git rm *)"]
    pm = next((pm for lock, pm in LOCKS.items() if lock in names), "npm")
    if "package.json" in names or "js" in planned:
        found += [f"Bash({pm} {c} *)" for c in ("run", "test", "install", "add", "update", "exec", "audit")]
        found += ["Bash(npx *)", "Bash(node *)"]
    if names & PY_MARKERS or any(n.endswith(".py") for n in names) or "python" in planned:
        found += ["Bash(python *)", f"Bash(.venv/{BIN}/*)"]
        if "uv.lock" in names:
            found += [f"Bash(uv {c} *)" for c in ("run", "add", "sync", "lock")]
    tools = {g["run"].split()[0] for g in detect(root) if not g["run"].startswith(OWN) and g["name"] != "secrets" and not g["name"].startswith("Regel ")} - {PYTHON, pm}
    return list(dict.fromkeys(found + [f"Bash({tool} *)" for tool in sorted(tools)]))


def settings(root):
    path = root / ".claude/settings.json"
    if not path.exists():
        return path, {}
    try:
        data = json.loads(path.read_text())
        data.get("permissions", {}).get("allow", []).count
        return path, data
    except (ValueError, AttributeError) as e:
        sys.exit(f"yaah: {path} ist nicht lesbar, ich ändere daran nichts: {e}")


def missing_rules(root, planned=()):
    allowed = settings(root)[1].get("permissions", {}).get("allow", [])
    return [r for r in rules(root, planned) if r not in allowed]


def allow(root, planned):
    path, data = settings(root)
    new = missing_rules(root, planned)
    if new:
        data.setdefault("permissions", {}).setdefault("allow", []).extend(new)
        path.parent.mkdir(exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", newline="\n")
    print(f"{len(new)} Freigaben ergänzt in .claude/settings.json")


def law_errors(root):
    try:
        return problems((root / PATH).read_text(encoding="utf-8"), load(root / CHECKS))
    except Broken as e:
        return [str(e)]


def check(root):
    ensure()
    print("Prüfwerkzeuge:", "installiert" if ready() else "fehlen")
    if git("rev-parse", "HEAD", cwd=root).returncode:
        print("Git: Es gibt noch keinen Commit. /yaah:implement braucht mindestens einen.")
    if git("check-ignore", "-q", PATH, cwd=root).returncode == 0:
        print("Git: .yaah/ wird ignoriert, muss aber versioniert sein. Die Regel gehört aus der .gitignore entfernt.")
    law, draft = root / PATH, root / DRAFT
    if (draft / "governance.md").exists():
        print(f"Interview: Der Entwurf in {DRAFT}/ ist noch nicht ratifiziert. Setze dort fort, was er enthält, ist schon freigegeben.")
    draft.mkdir(parents=True, exist_ok=True)
    (draft / ".gitignore").write_text("*\n")  # der Entwurf gehört in keinen Commit
    if not law.exists():
        old = git("log", "-1", "--format=%h", "--diff-filter=AM", "--", PATH, cwd=root).stdout.strip()
        print("Governance: fehlt noch" + (f". Frühere Fassung: git show {old}:{PATH}" if old else ""))
    elif errors := law_errors(root):
        print(f"Governance: {PATH} ist unvollständig. Kläre nur das, der Rest bleibt wörtlich:")
        print("\n".join(f"- {e}" for e in errors))
    else:
        print(f"Governance: ratifiziert, {PATH}")
        files = [f for f in ("CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md") if (root / f).exists()]
        if not any("@" + PATH in (root / f).read_text(encoding="utf-8", errors="replace") for f in files):
            print(f"Governance: in {(files or ['AGENTS.md'])[0]} fehlt der Verweis, ohne yaah kennt sie also niemand.")

    gates = detect(root)
    print("\n# Prüfungen\n\n" + (describe(gates + detect(root, missing=True)) or "Noch keine erkannt."))
    kinds = {g["name"].split(":")[-1] for g in gates}
    if gaps := [text for kind, text in GAPS.items() if kind not in kinds]:
        print("\n# Fehlt im Projekt\n\n" + "\n".join(f"- {g}" for g in gaps))
    new = missing_rules(root)
    print("\n# Freigaben, die noch fehlen\n\n" + ("\n".join(f"- {r}" for r in new) or "Keine."))


def area(name):
    titles, bodies = split((Path(__file__).parent.parent / "skills/init/areas.md").read_text(encoding="utf-8"))
    print(f"# {name}: {AREAS[name]}\n\n{dict(zip(titles, bodies))[name]}")
    if name == "FACH":
        print("\n" + (Path(__file__).parent.parent / "conventions/regulations.md").read_text(encoding="utf-8"))


def main(argv):
    cwd = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    top = git("rev-parse", "--show-toplevel", cwd=cwd).stdout.strip()
    if not top:
        sys.exit("yaah: Das ist kein Git-Repo. Ohne Git geht es nicht, denn dort liegt der ganze Zustand.")
    if argv == ["check"]:
        check(Path(top))
    elif argv[:1] == ["area"] and len(argv) == 2 and argv[1] in AREAS:
        area(argv[1])
    elif argv[:1] == ["allow"] and set(argv[1:]) <= {"js", "python"}:
        allow(Path(top), argv[1:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
