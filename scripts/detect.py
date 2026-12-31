#!/usr/bin/env python3
"""Erkennt, welche Gates ein Repo braucht.

    detect.py [verzeichnis]     zeigt nur an, welche Prüfungen laufen würden. Ausgeführt werden sie von gate.py

- Ein Gate entsteht nur, wenn das Projekt es nahelegt: Script, Config, Abhängigkeit oder passende Dateien.
- Scripts des Projekts gehen vor, denn sie kennen Pfade und Configs schon.
- Stufe `task` läuft nach jedem Task, `final` vor jeder acceptance. Toter Code ist `final`, weil ein Export,
  den erst der nächste Task benutzt, sonst schon rot wäre.
- `optional` heißt: Das Projekt hat das Werkzeug nicht selbst gewählt, es ist installiert und passt zu den Dateien.
  Ist so ein Gate schon vor dem Lauf rot, zählt es nicht.
- Audits und semgrep holen Daten aus dem Netz und können ohne Codeänderung rot werden. Das behebt der developer.

Bewusst nicht dabei:
- mutmut run: endet mit 0, auch wenn Mutanten überleben
- npm ci, uv sync, docker build: richten ein oder brauchen das Netz, gehören vor den Lauf oder in die CI
- commitlint: die Commits schreibt der Hook, nicht der Agent
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path

from governance import CHECKS

LOCKS = {"pnpm-lock.yaml": "pnpm", "yarn.lock": "yarn", "bun.lock": "bun", "bun.lockb": "bun"}
UNUSABLE = re.compile(r"--fix|--write|\bwatch\b|no test specified")  # ändert Code, endet nie oder ist Platzhalter
PY_MARKERS = {"pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "manage.py"}
JS_TEST = r"[._-](test|spec)\.[cm]?[jt]sx?$|(^|/)(__tests__|tests?)/.*\.[cm]?[jt]sx?$"
PLUGIN = Path(__file__).parent.parent
CODE = {"js": r"(?<!\.min)(?<!\.d)\.([cm]?[jt]s|[jt]sx)$", "py": r"\.pyi?$"}
WINDOWS = os.name == "nt"
PYTHON = "python" if WINDOWS else "python3"  # so heißt es in den Gates des Projekts
BIN = "Scripts" if WINDOWS else "bin"  # Ordner für Programme in jeder Python-Umgebung
TOOLS = PLUGIN / ".tools" / BIN
LINTERS = {"js": PLUGIN / "node_modules/eslint/bin/eslint.js", "py": TOOLS / ("ruff.exe" if WINDOWS else "ruff")}
SEMGREP = TOOLS / "semgrep"
OWN = shlex.join([sys.executable, "-X", "utf8"])  # damit beginnen die Gates, die Skripte des Plugins sind
TIMEOUT = {"task": 600, "final": 1800}


LABELS = {
    "format": "Formatierung", "lint": "Linting", "style": "Code-Stil auf geänderten Zeilen", "types": "Typen", "types-pyright": "Typen (pyright)", "test": "Tests",
    "architecture": "Architekturgrenzen", "rules": "Regeln der Governance",
    "cycles": "Zirkuläre Importe", "spelling": "Rechtschreibung",
    "complexity": "Komplexität", "django": "Django-Check", "migrations": "Fehlende Migrationen", "build": "Build",
    "e2e": "End-to-End-Tests", "coverage": "Testabdeckung", "dead-code": "Toter Code", "mutation": "Mutationstests",
    "audit": "Lücken in Abhängigkeiten", "security": "Unsicherer Python-Code", "shell": "Shell-Skripte",
    "docker": "Dockerfiles", "workflows": "GitHub Actions", "terraform": "Terraform-Format", "yaml": "YAML", "sql": "SQL",
    "openapi": "OpenAPI-Vertrag", "semgrep": "Sicherheitslücken und Zugangsdaten im Code", "iac": "Unsichere Infrastruktur",
    "secrets": "Zugangsdaten im Code",
}


def label(g):
    """Verständlicher Name, bei Unterprojekten mit Ordner."""
    key = g["name"].split(":")[-1]
    return LABELS.get(key, key) + (f" in {g['cwd']}" if g["cwd"] != "." else "")


def describe(gates, ignored=()):
    """Übersicht für Menschen: was wann läuft und was warum entfällt."""
    groups = {
        "Nach jedem Task": [g for g in gates if g["stage"] == "task" and not g["missing"] and g["name"] not in ignored],
        "Einmal vor Review und Abnahme": [g for g in gates if g["stage"] == "final" and not g["missing"]
                                          and g["name"] not in ignored],
        "Ignoriert, weil schon vor dem Lauf rot": [g for g in gates if g["name"] in ignored],
        "Entfällt, weil nicht installiert": [g for g in gates if g["missing"]],
    }
    return "\n\n".join(f"{title}:\n" + "\n".join(f"  {label(g):44}{textwrap.shorten(g['run'].replace(OWN, 'python3').replace(f'{PLUGIN}{os.sep}', ''), 150)}" for g in found)
                       for title, found in groups.items() if found)


def gate(name, run, stage="task", optional=False, missing=False):
    return {"name": name, "run": run, "stage": stage, "optional": optional, "missing": missing, "cwd": ".",
            "timeout": TIMEOUT[stage]}


def search_path(root, cwd="."):
    """PATH mit den Werkzeugen des Projekts zuerst. Die des Plugins kommen zuletzt, damit dessen python3 nichts verdeckt."""
    bins = [str(d / b) for d in (root / cwd, root) for b in ("node_modules/.bin", f".venv/{BIN}", f"venv/{BIN}")]
    if WINDOWS:  # dort kann `python` fehlen oder den Microsoft Store öffnen
        bins.append(str(Path(sys.executable).parent))
    return os.pathsep.join([*bins, os.environ.get("PATH", ""), str(TOOLS)])


def own(script, *args):
    return f"{OWN} {shlex.join([str(PLUGIN / 'scripts' / script), *args])}"


def is_missing(run, path):
    return not shutil.which(run.split()[0], path=path)


def list_files(root):
    out = subprocess.run(["git", "ls-files", "-coz", "--exclude-standard"], cwd=root, capture_output=True).stdout
    files = sorted(set(out.decode(errors="replace").split("\0")) - {""})
    hidden = re.compile(r"(^|/)\.(?!github/)[^/]+/")  # .yaah/, .venv/ und Ordner anderer Werkzeuge
    return [f for f in files if not hidden.search(f) and (root / f).is_file()]


def read(base, files, pattern):
    return "\n".join((base / f).read_text(errors="replace") for f in files if re.search(pattern, f))


def javascript(base, files):
    try:
        pkg = json.loads((base / "package.json").read_text())
        scripts = pkg.get("scripts") or {}
        deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})}
    except (OSError, ValueError, AttributeError, TypeError):
        return []
    pm = next((pm for lock, pm in LOCKS.items() if (base / lock).exists()), "npm")
    gates = []

    def config(pattern):
        return next((f for f in files if re.match(pattern, f)), "")

    def pick(name, names, *tools, stage="task"):
        """Erstes brauchbares Script des Projekts, sonst der erste Befehl, dessen Bedingung zutrifft."""
        script = next((s for s in names if s in scripts and not UNUSABLE.search(scripts[s])), None)
        run = f"{pm} run {script}" if script else next((cmd for cond, cmd in tools if cond), None)
        if run:
            gates.append(gate(f"js:{name}", run, stage))

    biome = "@biomejs/biome" in deps and config(r"\.?biome\.jsonc?$")
    src = "src" if (base / "src").is_dir() else "."
    pick("format", ["format:check", "check:format", "prettier:check"],
         ("prettier" in deps and ("prettier" in pkg or config(r"(\.prettierrc|prettier\.config\.)")), "prettier --check ."))
    pick("lint", ["lint"], (biome, "biome ci ."),
         ("eslint" in deps and ("eslintConfig" in pkg or config(r"(\.eslintrc|eslint\.config\.)")),
          "eslint . --max-warnings 0"))
    # Mit Project References prüft ein einfaches `tsc --noEmit` nichts.
    tsc = "tsc -b --noEmit" if '"references"' in read(base, files, r"^tsconfig\.json$") else "tsc --noEmit"
    pick("types", ["typecheck", "type-check", "check-types", "types:check"],
         ("typescript" in deps and config(r"tsconfig\.json$"), tsc))
    cruiser = config(r"\.dependency-cruiser\.")
    pick("architecture", [], ("dependency-cruiser" in deps and cruiser, f"depcruise {src} --config {cruiser}"))
    pick("cycles", [], ("madge" in deps, f"madge --circular --extensions ts,tsx,js,jsx {src}"))
    pick("spelling", [], ("cspell" in deps and config(r"\.?cspell\."), "cspell --no-progress ."))
    if any(re.search(JS_TEST, f) for f in files):
        pick("test", ["test:unit", "test"], ("vitest" in deps, "vitest run"), ("jest" in deps, "jest --ci --runInBand"))

    pick("build", ["build"], stage="final")
    pick("e2e", ["test:e2e", "e2e"],
         ("@playwright/test" in deps and config(r"playwright\.config\."), "playwright test --retries=0"), stage="final")
    pick("coverage", [],
         ("vitest" in deps and "thresholds" in read(base, files, r"^vite(st)?\.config\."), "vitest run --coverage"),
         ("jest" in deps and "coverageThreshold" in read(base, files, r"^(jest\.config\.|package\.json$)"),
          "jest --ci --runInBand --coverage"), stage="final")
    pick("dead-code", ["knip"], ("knip" in deps, "knip"), stage="final")
    # Yarn 1 fehlt: Sein Exit-Code unterscheidet nicht nach Schwere.
    pick("audit", [], (pm == "yarn" and (base / ".yarnrc.yml").exists(), "yarn npm audit --severity high"),
         (pm != "yarn" and (pm != "npm" or any((base / f).exists() for f in ("package-lock.json", "npm-shrinkwrap.json"))),
          f"{pm} audit --audit-level=high"),
         stage="final")
    # Ohne `thresholds.break` endet Stryker immer mit 0.
    pick("mutation", [], ("@stryker-mutator/core" in deps and re.search(
        r"\bbreak[\"']?\s*:\s*\d", read(base, files, r"^\.?stryker\.(conf|config)\.")), "stryker run"), stage="final")
    return gates


def python(base, files):
    conf = read(base, files, r"^(pyproject\.toml|setup\.(cfg|py)|tox\.ini|Pipfile|requirements[^/]*\.txt|requirements/.*\.txt)$")
    conf = re.sub(r"(?m)(^|[ \t])#.*", "", conf)  # ein Werkzeug im Kommentar ist noch keines des Projekts
    gates = []

    def uses(tool, *configs):
        return re.search(rf"(?<![\w-]){tool}(?![\w-])", conf) or any((base / c).exists() for c in configs)

    def add(cond, name, run, stage="task", optional=False):
        if cond:
            gates.append(gate(f"py:{name}", run, stage, optional))

    src = "src" if (base / "src").is_dir() else "."
    skip = ".venv,venv,node_modules"
    ruff, black = uses("ruff", "ruff.toml", ".ruff.toml"), uses("black")
    add(ruff, "lint", "ruff check .")
    add(not ruff and uses("flake8", ".flake8"), "lint", f"flake8 --extend-exclude {skip}")
    add(black, "format", "black --check .")
    add(ruff and not black, "format", "ruff format --check .", optional="[tool.ruff.format" not in conf)
    add(uses("mypy", "mypy.ini", ".mypy.ini"), "types", "mypy .")
    add(uses("pyright", "pyrightconfig.json"), "types-pyright", "pyright")
    add(uses("importlinter", ".importlinter") or uses("import-linter"), "architecture", "lint-imports")
    add(uses("xenon"), "complexity", f"xenon --max-absolute B --max-modules A --max-average A {src}")
    if (base / "manage.py").exists():
        add(True, "django", f"{PYTHON} manage.py check --fail-level WARNING", optional=True)
        add(True, "migrations", f"{PYTHON} manage.py makemigrations --check --dry-run", optional=True)

    tests = [f for f in files if re.search(r"(^|/)(test_[^/]*|[^/]*_test)\.py$", f)]
    if tests and (uses("pytest", "pytest.ini", "conftest.py") or re.search(r"^\s*(import|from) pytest\b", read(base, tests, ""), re.M)):
        add(True, "test", "pytest -q --strict-markers --tb=short")
        add(uses("pytest-cov") and re.search(r"fail_under|cov-fail-under", conf), "coverage", "pytest -q --cov", "final")
    elif tests:
        dirs = sorted({Path(f).parent.as_posix() for f in tests if Path(f).name.startswith("test")})
        add(dirs, "test", " && ".join(
            f"{PYTHON} -m unittest discover" + (f" -s {shlex.quote(d)}" if d != "." else "")
            + (" -t ." if d != "." and (base / d / "__init__.py").exists() else "") for d in dirs))

    pinned = (base / "requirements.txt").exists()
    if pinned or "[project]" in conf:
        # Die vorhandene Umgebung prüfen: Sonst installiert pip-audit alles neu und scheitert an alten Paketen.
        env = next((p for v in (".venv", "venv") for p in base.glob(f"{v}/{'Lib' if WINDOWS else 'lib/python3*'}/site-packages")), None)
        target = f"--path {shlex.quote(env.relative_to(base).as_posix())}" if env else "-r requirements.txt" if pinned else "."
        gates.append(gate("py:audit", f"pip-audit {target}", "final", missing=is_missing("pip-audit", search_path(base))))
    add(uses("vulture"), "dead-code",
        "vulture" if "[tool.vulture" in conf else f"vulture {src} --min-confidence 80 --exclude {skip}", "final")
    add(uses("bandit"), "security",
        f"bandit -q -r {src} -x {','.join(f'./{s}' for s in skip.split(','))}"
        + (" -c pyproject.toml" if "[tool.bandit" in conf else ""), "final")
    return gates


def other(root, files):
    """Shell, CI, Container, Infrastruktur und semgrep."""
    path, gates = search_path(root), []

    def match(pattern):
        return shlex.join([f for f in files if re.search(pattern, f)])

    def add(cond, name, run, stage="task", optional=True):
        if cond:
            gates.append(gate(name, run, stage, optional, optional and is_missing(run, path)))

    shell, docker = match(r"\.(sh|bash)$"), match(r"(^|/)Dockerfile[^/]*$")
    add(shell, "shell", f"shellcheck {shell}")
    add(docker, "docker", f"hadolint {docker}")
    add(match(r"^\.github/workflows/[^/]+\.ya?ml$"), "workflows", "actionlint")
    add(match(r"\.tf$"), "terraform", "terraform fmt -check -recursive")
    add(match(r"^\.yamllint"), "yaml", "yamllint -s .", optional=False)
    add(match(r"^\.sqlfluff$"), "sql", "sqlfluff lint .", optional=False)
    spec, rules = match(r"^(.*/)?openapi\.(ya?ml|json)$"), match(r"^\.spectral\.")
    add(spec and rules, "openapi", f"spectral lint {spec} --fail-severity=error", optional=False)
    if (root / CHECKS).exists():
        add(True, "rules", own("rules.py", "check"), optional=False)
        try:
            checks = json.loads((root / CHECKS).read_text(encoding="utf-8")).items()
        except (ValueError, AttributeError):
            checks = ()  # meldet `rules.py check`
        for rule, c in checks:
            if "command" in c:
                add(True, f"Regel {rule}", c["command"], "final", optional=False)
    rules = ".semgrep" if (root / ".semgrep").is_dir() else match(r"^\.semgrep\.ya?ml$")
    if files:  # läuft immer. `--config auto` ginge nur mit Metriken, p/gitleaks findet Zugangsdaten
        run = "semgrep scan --quiet --error --metrics off --exclude .yaah --config p/default --config p/gitleaks" + (f" --config {rules}" if rules else "")
        gates.append(gate("semgrep", run, "final", missing=is_missing(run, path)))
        # Vor jedem Commit, sonst bleiben Zugangsdaten in der Historie. Kommentare und Testordner verstecken sie nicht,
        # und --vim nennt nur die Stelle, denn die Ausgabe landet in tasks.json. `--x-…` kennt nur das eigene semgrep sicher.
        run = shlex.quote(str(SEMGREP)) + (" scan --quiet --error --metrics off --vim --disable-nosem --x-ignore-semgrepignore-files"
                                           " --exclude .yaah --config p/gitleaks")
        gates.append(gate("secrets", run, missing=not shutil.which("semgrep", path=str(SEMGREP.parent))))
    add(docker or match(r"\.tf$"), "iac", "trivy config . --exit-code 1 --severity HIGH,CRITICAL", "final")
    return gates


def makefile(root, files):
    targets = set(re.findall(r"^([\w-]+)\s*:(?!=)", read(root, files, r"^(GNUm|M|m)akefile$"), re.M))
    return [gate(f"make:{t}", f"make {t}", stage) for t, stage in
            (("lint", "task"), ("check", "task"), ("test", "task"), ("build", "final"), ("e2e", "final")) if t in targets]


def style(files, gates):
    """Hat das Projekt keinen eigenen Linter, gelten die Regeln aus conventions/."""
    for language, tool in LINTERS.items():
        covered = [g["cwd"] for g in gates if g["name"].endswith((f"{language}:lint", "make:lint"))]
        if "." not in covered and any(re.search(CODE[language], f) and not any(f.startswith(c + "/") for c in covered) for f in files):
            yield gate(f"{language}:style", own("style.py", language, *covered), missing=not tool.exists())


def per_project(root, files, markers, find):
    """Wendet find auf jedes Projekt an. Unterprojekte zählen nur, wenn darüber keine Gates liegen:
    In einem Monorepo decken die Scripts im Wurzelverzeichnis sie ab."""
    dirs = {Path(f).parent.as_posix() for f in files if Path(f).name in markers}
    gates, covered = [], []
    for d in sorted(dirs, key=lambda d: (0 if d == "." else d.count("/") + 1, d)):
        if any(c == "." or d.startswith(c + "/") for c in covered):
            continue
        prefix = "" if d == "." else d + "/"
        found = find(root / d, [f[len(prefix):] for f in files if f.startswith(prefix)])
        if any(not g["name"].endswith(":audit") for g in found):  # ein Audit sagt nichts über Tests und Linter darunter
            covered.append(d)
        for g in found:
            gates.append({**g, "cwd": d, "name": g["name"] if d == "." else f"{d}:{g['name']}"})
    return gates


def detect(root, missing=False):
    """Liefert die ausführbaren Gates, mit missing=True die sinnvollen, deren Werkzeug nicht installiert ist."""
    files = list_files(root)
    gates = per_project(root, files, {"package.json"}, javascript)
    gates += per_project(root, files, PY_MARKERS, python) or python(root, files)
    if not has_tests(gates):  # ponytail: andere Sprachen laufen über make, eigene Erkennung bei Bedarf
        gates += makefile(root, files)
    gates += style(files, gates)
    return [g for g in gates + other(root, files) if g["missing"] == missing]


def has_tests(gates):
    return any(g["name"].endswith(":test") for g in gates)


if __name__ == "__main__":
    repo = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    print(describe(detect(repo) + detect(repo, missing=True)) or "Keine Prüfungen erkannt.")
