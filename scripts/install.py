#!/usr/bin/env python3
"""Installiert die Prüfwerkzeuge des Plugins.

package.json und tools-lock.json: ESLint und Open Code Review. Als `devDependencies`, denn sonst installieren Claude Code
und OpenCode sie mit dem Plugin, jedes auf seine Art. Die Lockdatei hat einen eigenen Namen: package-lock.json ließe npm im
Paket weg, und mit npm-shrinkwrap.json installierte es doch alles mit. Nach einem Versionswechsel in package.json:

    npm install --package-lock-only --ignore-scripts && cp package-lock.json tools-lock.json

`overrides`: eslint-plugin-jsx-a11y lässt ESLint 10 noch nicht zu. Für Python dasselbe:

    requirements.in    entspricht package.json: die Werkzeuge, die wir wollen. Gibt es eines für ein System nicht fertig,
                       braucht es dort eine Bedingung, sonst scheitert die ganze Installation
    requirements.txt   entspricht tools-lock.json: alle Pakete mit Version und Prüfsumme
    .tools/            entspricht node_modules: der Ort der Installation

Gehört zu /yaah:init. Danach hält ein Hook beim Sitzungsstart die Werkzeuge aktuell (--hook), aber nur in Projekten
mit .yaah/. /yaah:implement prüft es vor jedem Lauf noch einmal. Ist alles aktuell, passiert nichts.
Nach einer Änderung an requirements.in das Lockfile neu schreiben:

    uv pip compile --universal --generate-hashes --python-version 3.11 --only-binary :all: \\
        requirements.in -o requirements.txt
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).parent.parent
LOCK, TOOLS = PLUGIN / "requirements.txt", PLUGIN / ".tools"

if os.name == "nt":
    import msvcrt

    def wait_for(lock):
        os.lseek(lock.fileno(), 1 << 30, os.SEEK_SET)  # hinter dem Ende, denn was gesperrt ist, kann pip dort nicht lesen
        while True:
            try:
                return msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            except OSError:
                continue  # gibt nach 10 Sekunden auf
else:
    import fcntl

    def wait_for(lock):
        fcntl.flock(lock, fcntl.LOCK_EX)


def python_ready():
    installed = TOOLS / "requirements.txt"
    return installed.exists() and installed.read_bytes() == LOCK.read_bytes()


def node_ready():
    def version(name):
        try:
            return json.loads((PLUGIN / "node_modules" / name / "package.json").read_text())["version"]
        except (OSError, ValueError):
            return None
    wanted = json.loads((PLUGIN / "package.json").read_text())["devDependencies"]
    return not shutil.which("npm") or all(version(name) == v for name, v in wanted.items())  # ohne npm nichts zu tun


def ready():
    return python_ready() and node_ready()


def run(*steps):
    """Liefert die Fehlermeldung des ersten Schritts, der scheitert."""
    for step in steps:
        r = subprocess.run(step, cwd=PLUGIN, capture_output=True, text=True, errors="replace")
        if r.returncode:
            return (r.stderr or r.stdout).strip()[-1500:]
    return ""


def install_python():
    shutil.rmtree(TOOLS, ignore_errors=True)
    python = TOOLS / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    # Nur fertige Pakete mit passender Prüfsumme, beim Installieren läuft also kein fremder Code.
    what = ["--only-binary", ":all:", "--require-hashes", "-r", LOCK]
    if uv := shutil.which("uv"):
        error = run([uv, "venv", "-q", "--python", ">=3.11", TOOLS], [uv, "pip", "install", "-q", "--python", python, *what])
    else:
        error = run([sys.executable, "-m", "venv", TOOLS], [python, "-m", "pip", "install", "-q", "--disable-pip-version-check", *what])
    if not error:
        (TOOLS / ".gitignore").write_text("*\n")
        shutil.copy(LOCK, TOOLS / "requirements.txt")  # zuletzt, denn das gilt als „fertig“
    return error


def install_node():
    shutil.copy(PLUGIN / "tools-lock.json", PLUGIN / "package-lock.json")
    return run([shutil.which("npm"), "ci", "--include=dev", "--ignore-scripts", "--no-audit", "--no-fund"])


def install():
    """Liefert die Fehlermeldungen, bei Erfolg einen leeren Text."""
    if ready():
        return ""
    with open(LOCK) as lock:
        wait_for(lock)  # zwei Sitzungen gleichzeitig: die zweite wartet
        errors = [python_ready() or install_python(),
                  node_ready() or install_node()]
    return "\n".join(e for e in errors if e and e is not True)


def ensure():
    """Installiert, was fehlt, und sagt es dem Nutzer."""
    if ready():
        return
    print("Installiere Prüfwerkzeuge (einmalig pro Rechner) ...", flush=True)
    if error := install():
        print(f"Das schlug fehl, die Prüfungen laufen ohne sie weiter:\n{error}")


if __name__ == "__main__":
    if "--hook" in sys.argv and not Path(os.environ.get("CLAUDE_PROJECT_DIR", "."), ".yaah").is_dir():
        sys.exit()  # kein yaah-Projekt
    if error := install():
        sys.exit(f"yaah: Prüfwerkzeuge nicht installiert:\n{error}")
