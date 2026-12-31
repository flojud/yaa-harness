#!/usr/bin/env python3
"""Steuert /yaah:implement: Branch, Gates, Task-Status, Eskalation und Commits.

    gate.py start <session-id> [slug]   Lauf beginnen oder fortsetzen
    gate.py next                        nächste Aktion als JSON ausgeben
    gate.py check                       erkannte Gates ausführen, ohne den Status zu ändern
    gate.py abort                       Lauf abbrechen und zum Ausgangsbranch zurückkehren

Hook-Ereignisse nimmt plan.py entgegen und reicht sie an hook() weiter.
Nur dieses Skript setzt den Status. Während des Laufs gilt .git/yaah-run.json,
tasks.json ist die versionierte Kopie davon. Ändert ein Agent dort den Status, zählt das nicht.
"""
import functools
import graphlib
import json
import os
import re
import shlex
import signal
import struct
import subprocess
import sys
import tempfile
import time
from contextlib import suppress
from pathlib import Path

from detect import OWN, PYTHON, WINDOWS, describe, detect, has_tests, label, list_files, search_path
from governance import CHECKS, PATH as GOVERNANCE, flaws, parse_rules
from install import ensure
from rules import Broken, load as load_checks, problems

MODELS = ["sonnet", "opus"]
TRIES = 2  # Gate-Versuche pro Modell
MAX_STARTS = 4  # Subagents pro Task oder Schritt, falls einer ohne Ergebnis endet
MAX_ROUNDS = 3  # Runden acceptance und Durchgänge code review
PLUGIN = Path(__file__).parent.parent
OUTSIDE = ["--", ".", ":(exclude).yaah"]
BUSY = 3600  # ponytail: So viele Sekunden nach dem letzten Schritt gilt ein Lauf als aktiv. Reicht das nicht, braucht es ein Lebenszeichen
JUNK = re.compile(r"(^|/)(node_modules|__pycache__|\.?venv)/")  # gehört nie ins Repo, egal wer es angelegt hat
SECRETS = re.compile(r"\.env(\.(?!example$)[^/]*)?$", re.I)
AUDIT = ".yaah/memory/audit.md"
SURFACE = r"\.(jsx|tsx|vue|svelte|astro|html?|s?css|less)\b"
CODE = r"\.([cm]?[jt]sx?|vue|svelte|astro|py|go|rs|rb|php|java|kt|cs|swift|sql|sh)\b"
OCR = PLUGIN / "node_modules/.bin/ocr"  # Open Code Review
REGULATIONS = PLUGIN / "conventions/regulations.md"
CHECKLISTS = {"tests": CODE, "security": CODE, "performance": CODE, "a11y": SURFACE}  # conventions/<name>.md
SETUP = [".claude/settings.json", ".claude/CLAUDE.md", "CLAUDE.md", "AGENTS.md"]

ROOT = Path()
RUN = Path()
SIGNALS = [getattr(signal, s) for s in ("SIGINT", "SIGTERM", "SIGHUP") if hasattr(signal, s)]


def interrupted(*_):
    """Ein Abbruch kommt oft doppelt an, vom Terminal und über python.mjs. Der zweite darf das Aufräumen nicht stören."""
    for sig in SIGNALS:
        signal.signal(sig, signal.SIG_IGN)
    raise KeyboardInterrupt


# Jeder Abbruch räumt auf, auch ein geschlossenes Terminal. SIGINT steht hier, weil ein Hintergrundprozess sonst
# „ignorieren“ vererbt.
for sig in SIGNALS:
    signal.signal(sig, interrupted)


def command(script):
    """So ruft ein Agent das Skript auf. Es muss wörtlich zu allowed-tools in skills/ passen, sonst fragt Claude Code nach."""
    return f'node "{PLUGIN}/scripts/python.mjs" {script}'


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, errors="replace")


def die(msg):
    sys.exit(f"yaah: {msg}")


def block(msg):
    """Exit-Code 2: Claude Code verhindert die Aktion und gibt msg an den Agent."""
    print(msg, file=sys.stderr)
    sys.exit(2)


# --- Zustand ---------------------------------------------------------------

def memory_dir(run):
    return ROOT / ".yaah/memory" / run["slug"]


def write_state(path, state):
    """Tauscht die Datei auf einen Schlag. Halb geschrieben ließe sie jeden Hook abstürzen, und dann blockiert keiner mehr."""
    new = path.with_suffix(".tmp")
    new.write_text(json.dumps(state, ensure_ascii=False, indent=2))
    new.replace(path)


def refuse_takeover(path, session, script):
    """Woran eine andere Sitzung gerade arbeitet, das übernimmt diese nicht."""
    if path.exists() and time.time() - path.stat().st_mtime < BUSY:
        state = json.loads(path.read_text())
        if state["session"] not in (None, session):
            die(f"An `{state['slug']}` arbeitet gerade eine andere Sitzung oder hat es in der letzten Stunde getan. Mach in der"
                f" anderen Sitzung weiter. Nur wenn der Nutzer bestätigt, dass dort nichts mehr läuft: `{command(script)} abort`,"
                " danach neu starten.")


def save(run, result=None):
    write_state(RUN, run)
    data = {**({"result": result} if result else {}), "tasks": run["tasks"]}
    (memory_dir(run) / "tasks.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", newline="\n")


def validate(tasks):
    """Ergänzt Standardwerte und liefert eine Liste von Fehlern."""
    if not isinstance(tasks, list) or not all(isinstance(t, dict) for t in tasks):
        return ["`tasks` muss eine Liste von Objekten sein"]
    errors = []
    for t in tasks:
        t.setdefault("status", "open")
        t.setdefault("depends_on", [])
        for key in ("id", "title", "description"):
            if not isinstance(t.get(key), str) or not t[key].strip():
                errors.append(f"Task {t.get('id')!r}: `{key}` fehlt")
        if t["status"] not in ("open", "done", "blocked", "skipped"):
            errors.append(f"Task {t.get('id')!r}: unbekannter Status {t['status']!r}")
    if errors:
        return errors
    ids = [t["id"] for t in tasks]
    if len(ids) != len(set(ids)):
        errors.append("Task-IDs sind nicht eindeutig")
    for t in tasks:
        if not isinstance(t["depends_on"], list) or not all(d in ids for d in t["depends_on"]):
            errors.append(f"Task {t['id']}: `depends_on` nennt unbekannte Tasks")
    if not errors:
        try:
            graphlib.TopologicalSorter({t["id"]: t["depends_on"] for t in tasks}).prepare()
        except graphlib.CycleError as e:
            errors.append(f"Zirkuläre Abhängigkeit: {' -> '.join(e.args[1])}")
    return errors


def commit(run, msg):
    """Committet den ganzen Stand. Liefert die Fehlerausgabe, etwa eines Pre-Commit-Hooks."""
    git("add", "-A")
    return _commit(run, msg)


def commit_state(run, msg):
    git("add", "-A", "--", ".yaah")
    return _commit(run, msg, "--no-verify")  # nur .yaah/, kein Code


def _commit(run, msg, *flags):
    # Während eines Laufs ändert niemand die Governance, auch nicht über Bash. Was doch ankommt, liegt im Stash.
    if "base" in run:
        protect_law(run)
    if git("diff", "--cached", "--quiet").returncode == 0:
        return ""
    r = git("commit", *flags, "-m", f"yaah({run['slug']}): {msg}")
    if r.returncode:
        return f"git commit wurde abgelehnt:\n{(r.stdout + r.stderr)[-3000:]}"
    run["head"] = git("rev-parse", "HEAD").stdout.strip()
    return ""


def checkpoint(run, msg):
    """Speichert davor und danach: Der Commit nimmt tasks.json mit und setzt `head`."""
    save(run)
    error = commit_state(run, msg)
    save(run)
    return error


def protect_law(run):
    """Legt Änderungen an Governance und Prüfungen in den Stash. Liefert den Namen des Stashs, wenn es welche gab."""
    label = f"yaah {run['slug']} governance.md"
    if any([park(label, ["--", path]) for path in (GOVERNANCE, CHECKS)]):
        run["governance"] = label
    return run.get("governance")


def park(label, paths=OUTSIDE):
    """Räumt Änderungen in den Stash, sonst die außerhalb von .yaah/. Liefert True, wenn es welche gab."""
    if not git("status", "--porcelain", *paths).stdout:
        return False
    r = git("stash", "push", "-u", "-m", label, *paths)
    if r.returncode:
        die(f"git stash schlug fehl: {r.stderr}")
    return True


# --- Gates -----------------------------------------------------------------

@functools.cache
def shell():
    """Gates sind für sh geschrieben. Unter Windows bringt Git eine mit. `bash` allein träfe dort oft die von WSL."""
    if not WINDOWS:
        return "/bin/sh"
    bash = Path(git("--exec-path").stdout.strip()).parents[2] / "bin/bash.exe"
    return str(bash) if bash.exists() else die("Die Gates brauchen Git für Windows mit Git Bash: https://git-scm.com/downloads/win")


def killer(p):
    """Liefert die Funktion, die alles beendet, was das Gate gestartet hat."""
    if not WINDOWS:
        return lambda: os.killpg(p.pid, signal.SIGKILL)
    # Ein Job endet, sobald sein Handle zugeht, also auch, wenn Python selbst abgeschossen wird. taskkill findet
    # Prozesse aus Git Bash nicht zuverlässig, weil deren Eltern schon weg sein können.
    import ctypes
    kernel, handle = ctypes.WinDLL("kernel32"), ctypes.c_void_p
    kernel.CreateJobObjectW.restype = handle
    job = handle(kernel.CreateJobObjectW(None, None))
    limits = struct.pack("<16xI124x", 0x2000)  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION mit KILL_ON_JOB_CLOSE
    if kernel.SetInformationJobObject(job, 9, limits, len(limits)) and kernel.AssignProcessToJobObject(job, handle(int(p._handle))):
        return lambda: kernel.CloseHandle(job)
    return p.kill


def run_gate(gate, limit=3000):
    """Führt den Befehl eines Gates aus. Liefert Exit-Code und Ausgabe."""
    # Datei statt Pipe: ein übrig gebliebener Kindprozess hält sonst das Lesen auf.
    with tempfile.TemporaryFile() as out:
        # Der Befehl reist als Variable: Git Bash liest Anführungszeichen und \\ in Argumenten anders, als Windows sie schreibt.
        env = {**os.environ, "CI": "1", "PATH": search_path(ROOT, gate["cwd"]), "YAAH_GATE": gate["run"]}
        p = subprocess.Popen([shell(), "-c", 'eval "$YAAH_GATE"'], cwd=ROOT / gate["cwd"], stdin=subprocess.DEVNULL, stdout=out,
                             stderr=subprocess.STDOUT, start_new_session=True, env=env)
        kill = killer(p)
        try:
            code = p.wait(gate["timeout"])
        except subprocess.TimeoutExpired:
            code = "Timeout"
        finally:  # In eigener Gruppe überlebt sonst das Gate einen Abbruch und ein Testserver das Gate
            with suppress(ProcessLookupError, PermissionError):  # macOS meldet eine leere Gruppe manchmal als verboten
                kill()
            p.wait()
        out.seek(0)
        return code, out.read().decode(errors="replace")[-limit:]


def report(gate, code, out):
    return f"Gate `{gate['name']}` rot (Exit-Code {code}): {gate['run']}\n{out}"


def active_gates(run, final):
    """Erkennt die Gates neu. Ein Pflicht-Gate bleibt bestehen, auch wenn ein Agent Config oder Tests löscht."""
    kept = {n: g for n, g in run["gates"].items() if not g["optional"]}
    run["gates"] = {**kept, **{g["name"]: g for g in detect(ROOT)}}
    return [g for n, g in run["gates"].items() if n not in run["ignored"] and (final or g["stage"] == "task")]


def litter(since):
    """Neue Dateien, die beim Prüfen entstanden sind. Sie kämen sonst mit in den Commit. Was ins Repo soll, ist in Git aufgenommen."""
    files = git("ls-files", "-oz", "--exclude-standard", *OUTSIDE).stdout.split("\0")[:-1]
    if not (found := [f for f in files if JUNK.search(f) or (ROOT / f).lstat().st_mtime >= since]):
        return ""
    return ("Diese Dateien sind beim Prüfen entstanden oder gehören nie ins Repo. Trage sie in .gitignore ein. Soll eine davon"
            " doch hinein, nimm sie mit `git add` auf:\n" + "\n".join(f"- {f}" for f in found[:20]))


def check(gates, show=lambda gate, code, seconds: None):
    """Führt alle Gates aus, nicht nur bis zum ersten Fehler: Versuche sind knapp."""
    failed, since = [], time.time() - 0.02  # Linux stempelt Dateien bis zu 10 ms zu früh
    if not has_tests(gates):
        failed.append("Keine Tests erkannt. Lege Tests an, die pytest, unittest, vitest, jest, das Script `test`"
                      " in package.json oder `make test` ausführt.")
    for gate in gates:
        begin = time.monotonic()
        code, out = run_gate(gate)
        show(gate, code, time.monotonic() - begin)
        if code != 0:
            failed.append(report(gate, code, out))
    if new := litter(since):
        failed.append(new)
    return "\n\n".join(failed)


# --- Befehle ---------------------------------------------------------------

def load(slug):
    try:
        data = json.loads((ROOT / ".yaah/memory" / slug / "tasks.json").read_text())
        return data["tasks"], data.get("result")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        die(f".yaah/memory/{slug}/tasks.json ist nicht lesbar: {e!r}")


def branch():
    return git("symbolic-ref", "--short", "-q", "HEAD").stdout.strip()


def pick_slug(slug):
    known = sorted(p.parent.name for p in (ROOT / ".yaah/memory").glob("*/tasks.json"))
    found = [s for s in known if s == slug] if slug else [s for s in known if load(s)[1] != "abgenommen"]
    if len(found) != 1:
        what = f"{slug!r} gibt es nicht" if slug else "Mehrere offen, nenne den Slug" if found else "Nichts offen"
        die(f"{what}. Vorhanden: {', '.join(known) or 'nichts'}")
    return found[0]


def setup_files():
    """Was /yaah:init außerhalb von .yaah/ geschrieben hat und noch nicht committet ist: Freigaben und Verweis."""
    if not (ROOT / GOVERNANCE).exists():
        return []
    changed = [e[3:] for e in git("status", "--porcelain", "-uall", "-z", "--", *SETUP).stdout.split("\0") if e]
    return [f for f in changed if (ROOT / f).exists()
            and (f.endswith(".json") or "@" + GOVERNANCE in (ROOT / f).read_text(encoding="utf-8", errors="replace"))]


def law():
    path = ROOT / GOVERNANCE
    return path.read_text(encoding="utf-8") if path.exists() else ""


def check_law():
    """Ein Lauf beginnt nur mit Regeln, deren Prüfungen vollständig sind."""
    text = law()
    if not re.search(r"^## +Regeln", text, re.M):
        return print("Hinweis: Für dieses Projekt gelten noch keine festen Regeln. /yaah:init legt sie fest.")
    try:
        found = problems(text, load_checks(ROOT / CHECKS))
    except Broken as e:
        found = [str(e)]
    if found:
        die("Die Regeln der Governance sind unvollständig. Führe /yaah:init aus.\n" + "\n".join(f"- {e}" for e in found))


def reviewed_rules():
    """Regeln, die kein Script prüfen kann. Review und Abnahme beantworten jede einzeln."""
    return [r for r in parse_rules(law()) if not r["auto"]]


def checklists(text):
    """Wortlaut der Checklisten aus conventions/, die zu den Dateien im Text passen."""
    return "\n".join((PLUGIN / f"conventions/{name}.md").read_text(encoding="utf-8")
                     for name, pattern in CHECKLISTS.items() if re.search(pattern, text, re.I))


def regulations():
    """Die Regelwerke, die die Governance beim Namen nennt. Ob eines gilt, hängt am Betreiber, nicht am Code."""
    head, *laws = re.split(r"(?m)^(?=## )", REGULATIONS.read_text(encoding="utf-8"))
    text = law()
    named = [part for part in laws if re.search(rf"\b{re.escape(part[3:].split(':')[0])}\b", text)]
    return "\n" + head + "".join(named) if named else ""


def write_checklists(text):
    """Legt beides für den developer ab. Nennt der Task keine Dateien, entscheiden die des Projekts."""
    path = RUN.with_name("yaah-checklists.md")
    path.write_text((checklists(text) or checklists("\n".join(list_files(ROOT)))) + regulations(), encoding="utf-8")
    return path if path.stat().st_size else None


def start(session, slug=""):
    if git("rev-parse", "HEAD").returncode:
        die("Das Repo braucht mindestens einen Commit")
    refuse_takeover(RUN, session, "gate.py")
    here = home = branch()
    if not here:
        die("HEAD liegt auf keinem Branch")
    if here.startswith("yaah/"):  # unterbrochener Lauf oder von Hand gewechselt
        home, slug = git("config", f"branch.{here}.yaah-home").stdout.strip(), slug or here[5:]
        if not home:
            die(f"{here} gehört zu keinem Lauf, wechsle zuerst auf deinen eigenen Branch")
        if RUN.exists() and park(f"yaah {here[5:]} unterbrochen"):
            print(f"Reste des unterbrochenen Laufs liegen im Stash `yaah {here[5:]} unterbrochen`.")
    setup = setup_files()
    if dirty := git("status", "--porcelain", "-uall", *OUTSIDE, *(f":(exclude){f}" for f in setup)).stdout:
        die(f"Arbeitsverzeichnis ist nicht sauber, erst committen oder stashen:\n{dirty}")
    RUN.unlink(missing_ok=True)
    if here != home:
        if label := protect_law({"slug": here[5:]}):
            print(f"Eine Änderung an der Governance aus dem unterbrochenen Lauf liegt im Stash `{label}`.")
        commit_state({"slug": here[5:]}, "Lauf unterbrochen")
        if git("switch", "-q", home).returncode:
            die(f"Wechsel zu {home} schlug fehl")
    slug = pick_slug(slug)
    check_law()
    # Der Plan gehört auf den Ausgangsbranch, sonst wäre er nach dem Zurückwechseln weg.
    if setup:
        git("add", "--", *setup)
        print(f"Mit dem Plan committet, weil /yaah:init sie angelegt hat: {', '.join(setup)}")
    if error := commit_state({"slug": slug}, "Plan"):
        die(error)
    base = git("rev-parse", "HEAD").stdout.strip()
    enter(f"yaah/{slug}", home)
    try:
        prepare(session, slug, home, base)
    except SystemExit:
        RUN.unlink(missing_ok=True)
        git("switch", "-q", home)
        git("branch", "-q", "-d", f"yaah/{slug}")  # löscht nur, wenn nichts darauf verloren geht
        raise


def enter(work, home):
    """Legt den Arbeitsbranch an. Einen liegen gebliebenen bringt es auf den Stand des Ausgangsbranchs."""
    new = git("rev-parse", "-q", "--verify", f"refs/heads/{work}").returncode != 0
    r = git("switch", "-q", *(["-c"] if new else []), work)
    if r.returncode:
        die(f"Branch {work} lässt sich nicht öffnen: {r.stderr}")
    git("config", f"branch.{work}.yaah-home", home)
    if not new:
        r = git("merge", "-q", "--no-edit", home)
        if r.returncode:
            git("merge", "--abort")
            git("switch", "-q", home)
            die(f"{home} lässt sich nicht in {work} mergen, löse das von Hand:\n{r.stdout}{r.stderr}")


def prepare(session, slug, home, base):
    ensure()
    tasks, _ = load(slug)
    if errors := validate(tasks) or ([] if tasks else ["keine Tasks"]):
        die("tasks.json ist ungültig:\n" + "\n".join(errors))
    gates, ignored, red = detect(ROOT), [], []
    for gate in gates:
        if gate["stage"] == "final" and not gate["optional"]:
            continue  # Build und E2E dauern zu lange für den Start
        code, out = run_gate(gate)
        if code != 0 and gate["optional"]:
            ignored.append(gate["name"])
        elif code in (126, 127):
            die(f"Werkzeug fehlt, sind die Abhängigkeiten installiert?\n\n{report(gate, code, out)}")
        elif code != 0:
            red.append(report(gate, code, out))
    park(f"yaah {slug} Startprüfung")  # Dateien, die die Gates selbst erzeugt haben
    for t in tasks:  # ein neuer Aufruf gibt gescheiterten Tasks eine neue Chance
        if t["status"] != "done":
            for key in ("attempts", "starts", "error", "stash"):
                t.pop(key, None)
            t["status"] = "open"
    if red:  # sonst scheitert jeder Task an Fehlern, die er nicht verursacht hat
        first = next((t for t in tasks if t.get("baseline") and t["status"] == "open"), None)
        if not first:
            first = {"id": new_id("B", tasks), "title": "Ausgangslage grün machen", "baseline": True, "status": "open",
                     "depends_on": [], "description": "Behebe die Fehler, die schon vor dem Lauf da waren, sonst nichts."}
            for t in tasks:
                if t["status"] == "open" and not t["depends_on"]:
                    t["depends_on"] = [first["id"]]
            tasks.insert(0, first)
        first["error"] = "\n\n".join(red)
    run = {"slug": slug, "session": session, "home": home, "base": base, "head": base, "review_from": base,
           "current": None, "reviews": 0, "rounds": 0, "accepted": False, "final_ok": False,
           "gates": {g["name"]: g for g in gates}, "ignored": ignored, "tasks": tasks}
    run["head"] = git("rev-parse", "HEAD").stdout.strip()
    if error := checkpoint(run, "Lauf gestartet"):
        die(error)
    print(f"Lauf gestartet: {slug} auf Branch yaah/{slug}, {sum(t['status'] == 'open' for t in tasks)} offene Tasks.")
    if not gates:
        print("Noch keine Prüfungen erkannt, der erste Task muss Tests mitbringen.")
    missing = detect(ROOT, missing=True)
    if overview := describe(gates + missing, ignored):
        print(f"\n{overview}\n")
    if not OCR.exists():
        print("Open Code Review fehlt, das Code-Review läuft ohne dessen Regeln.")
    others = git("for-each-ref", "--format=%(refname:short)", "refs/heads/yaah/").stdout.split()
    if others := [b for b in others if b != f"yaah/{slug}"]:
        print(f"Noch nicht gemergt: {', '.join(others)}")


def missing_tools(rules):
    tools = [label(g) if g["run"].startswith(OWN) else Path(shlex.split(g["run"])[0]).name for g in detect(ROOT, missing=True)]
    if not rules:
        tools.append("ocr (Regeln für das Code-Review)")
    return list(dict.fromkeys(tools))


def new_id(prefix, tasks):
    ids, n = {t["id"] for t in tasks}, 1
    while f"{prefix}{n}" in ids:
        n += 1
    return f"{prefix}{n}"


def issue(run, name, action):
    """Merkt sich den Schritt. Endet er ohne Urteil, etwa nach einem Abbruch, gibt `next` ihn noch einmal aus."""
    run["current"], run["step"] = name, {"name": name, "starts": 1, "action": action}
    save(run)
    return action


def next_action(run):
    step = run.get("step")
    if step and run["current"] == step["name"]:
        step["starts"] += 1
        if step["starts"] <= MAX_STARTS:
            save(run)
            return step["action"]
        run["current"] = None
    tasks, state = run["tasks"], {t["id"]: t for t in run["tasks"]}
    lost = True
    while lost:
        lost = [t for t in tasks if t["status"] == "open"
                and any(state[d]["status"] in ("blocked", "skipped") for d in t["depends_on"])]
        for t in lost:
            t["status"] = "skipped"

    path = memory_dir(run).relative_to(ROOT).as_posix()
    task = next((t for t in tasks if t["status"] == "open"
                 and all(state[d]["status"] == "done" for d in t["depends_on"])), None)
    if task:
        task["starts"] = task.get("starts", 0) + 1
        if task["starts"] > MAX_STARTS:
            task.setdefault("error", "Subagents endeten wiederholt ohne Gate-Ergebnis")
            give_up(run, task)
            return next_action(run)
        run["current"] = task["id"]
        save(run)
        prompt = f"Setze Task {task['id']} aus {path}/tasks.json um. Stories und Architektur liegen im selben Ordner."
        # Nicht über python.mjs: Freigegeben hat /yaah:init in jedem Projekt nur Python.
        prompt += f" Die Gates prüfst du vorab mit `{PYTHON} -X utf8 \"{Path(__file__)}\" check`."
        if not task.get("final") and (lists := write_checklists(f"{task['title']} {task['description']}")):
            prompt += f" Worauf das Review bei diesen Dateien achtet, steht in {lists.as_posix()}."
        if task.get("error"):
            prompt += " Die Fehlerausgabe steht im Feld `error` des Tasks."
            if task.get("attempts"):
                prompt += " Der Stand der gescheiterten Versuche liegt im Arbeitsverzeichnis."
        elif task.get("final"):
            prompt += " Ändere zuerst nichts und beende dich sofort: Der Hook führt die Gates aus und meldet dir Fehler."
        model = MODELS[min(task.get("attempts", 0) // TRIES, len(MODELS) - 1)]
        return {"action": "develop", "agent": "yaah:developer", "model": model, "prompt": prompt}

    if not any(t["status"] == "done" for t in tasks):
        return finish(run)
    # Vor den teuren Abschluss-Gates und dem Code-Review, damit beide den vereinfachten Code sehen.
    files = changed_files(run["base"])
    if files and not run.get("simplified"):
        run["simplified"], run["files"] = True, files
        return issue(run, "simplify", {
            "action": "simplify", "agent": "yaah:simplifier",
            "prompt": f"Schritt simplify. Prüfe `git diff {run['base']} HEAD`, Befunde kommen in {path}/tasks.json. "
                      f"Stories und Architektur liegen im selben Ordner. Dateien:\n" + "\n".join(f"- {f}" for f in files)})
    # Sind die Abschluss-Gates einmal aufgegeben, folgt nur noch die Abnahme.
    given_up = any(t.get("final") and t["status"] == "blocked" for t in tasks)
    if not run["final_ok"] and not given_up and any(g["stage"] == "final" for g in active_gates(run, True)):
        tasks.append({"id": new_id("F", tasks), "title": "Abschluss-Gates", "final": True, "status": "open", "depends_on": [],
                      "description": "Alle Gates sind grün, auch Build, E2E und die übrigen der Stufe final."})
        return next_action(run)
    if run["accepted"]:
        if run.get("audited"):
            return finish(run)
        run["audited"] = True
        return issue(run, "audit", {
            "action": "audit", "agent": "yaah:simplifier",
            "prompt": f"Schritt audit. Prüfe das ganze Repo und schreibe das Ergebnis nach {AUDIT}."})
    # Nur was seit dem letzten Review dazukam. Danach folgt die Abnahme, sie sieht also auch die Korrekturen.
    files = changed_files(run["review_from"])
    if files and run["reviews"] < MAX_ROUNDS:
        run["reviews"] += 1
        run["unreviewed"] = True  # bis zu einem gültigen Urteil
        run["files"] = files
        guide = write_guide(run)
        return issue(run, "review", {
            "action": "code-review", "agent": "yaah:code-reviewer",
            "prompt": f"Durchgang {run['reviews']} von {MAX_ROUNDS}. Prüfe `git diff {run['review_from']} HEAD`. "
                      f"Dateien und Regeln stehen in {guide.as_posix()}, Befunde kommen in {path}/tasks.json."})
    if run["rounds"] >= MAX_ROUNDS or run.get("unreviewed"):
        return finish(run)
    run["rounds"] += 1
    return issue(run, "acceptance", {
        "action": "acceptance", "agent": "yaah:product-owner",
        "prompt": f"Schritt acceptance, Runde {run['rounds']} von {MAX_ROUNDS}, für {path}. "
                  f"Der Lauf begann bei Commit {run['base']}."
                  + (" Die Abschluss-Gates sind rot und aufgegeben, siehe tasks.json." if given_up else "")})


def changed_files(since):
    return git("diff", "--name-only", "-z", since, "HEAD", *OUTSIDE).stdout.split("\0")[:-1]


def write_guide(run):
    """Dateiliste und Prüfregeln für das Review. Die Regeln liefert Open Code Review."""
    cmd = shlex.join([str(OCR), "delegate", "rule", "--from", run["review_from"], "--", *run["files"]])
    code, rules = run_gate({"run": f"{cmd} 2>/dev/null", "cwd": ".", "timeout": 90}, limit=200_000)
    run["rules"] = code == 0  # ohne Netz oder Node läuft das Review mit allgemeinen Kriterien weiter
    if not run["rules"]:
        rules = ""
    guide, lists = RUN.with_name("yaah-review.md"), checklists("\n".join(run["files"])) + regulations()
    own = "\n".join(f"- {r['id']} {r['title']}: {r['text']}" for r in reviewed_rules())
    guide.write_text("# Dateien\n\n" + "\n".join(f"- {f}" for f in run["files"])
                     + f"\n\n# Regeln der Governance\n\n{own or 'keine'}\n\n# Prüfregeln\n\n{rules or 'keine'}\n\n{lists}")
    return guide


def finish(run):
    # Eine gescheiterte Vereinfachung hält nichts auf: Der Code davor war grün und geprüft.
    lost = [t for t in run["tasks"] if t["status"] in ("blocked", "skipped") and not t.get("simplify")]
    result = ("unvollständig" if lost else "ohne Code-Review" if run.get("unreviewed")
              else "abgenommen" if run["accepted"] else "nicht abgenommen")
    save(run, result)
    commit_state(run, f"Lauf beendet, {result}")
    RUN.unlink()
    missing = missing_tools(run.get("rules", True))  # vor dem Branchwechsel, denn es hängt von den Dateien ab
    return {"action": "done", "result": result, "missing": missing, "branch": leave(run, result == "abgenommen"),
            "audit": AUDIT if run["accepted"] and (ROOT / AUDIT).exists() else None,
            "governance": run.get("governance"), "commits": f"{run['base'][:9]}..{run['head'][:9]}", "reviews": run["reviews"], "rounds": run["rounds"],
            "tasks": [{k: t[k][:500] if isinstance(t[k], str) else t[k]
                       for k in ("id", "title", "status", "stash", "error", "simplify") if k in t}
                      for t in run["tasks"]]}


def leave(run, merge):
    """Zurück zum Ausgangsbranch. Gemergt wird nur per Fast-Forward: Dort landet genau der geprüfte Stand."""
    work, home = f"yaah/{run['slug']}", run["home"]
    r = git("switch", "-q", home)
    if r.returncode:
        return f"noch auf {work}, der Wechsel zu {home} schlug fehl: {r.stderr.strip()}"
    if not merge:
        return f"{work} bleibt liegen, {home} ist unverändert"
    if git("merge", "-q", "--ff-only", work).returncode:
        return f"{work} ist nicht gemergt, weil sich {home} während des Laufs verändert hat"
    git("branch", "-q", "-d", work)
    return f"in {home} gemergt"


def abort(run):
    if branch() == f"yaah/{run['slug']}":
        label = f"yaah {run['slug']} abgebrochen"
        if park(label):
            print(f"Nicht committete Änderungen liegen im Stash `{label}`.")
        commit_state(run, "Lauf abgebrochen")
        print(leave(run, False))
    RUN.unlink()
    print(f"Lauf abgebrochen. `/yaah:implement {run['slug']}` setzt ihn fort.")


def give_up(run, task):
    task["status"] = "blocked"
    run["current"] = None
    label = f"yaah {run['slug']} {task['id']}"
    if park(label):
        task["stash"] = label
    checkpoint(run, f"{task['id']} blocked")


# --- Hooks -----------------------------------------------------------------

def guard_files(event, running):
    """Zugangsdaten sind für yaah-Agents gesperrt. Die Governance ändert nur ein Mensch: Agents dürfen es nie, die
    Hauptsession nur mit seiner Zustimmung."""
    new = event["tool_input"]
    named = Path(event.get("cwd") or ROOT, new.get("file_path") or "")
    path, root = named.resolve(), ROOT.resolve()
    if (event.get("agent_type") or "").startswith("yaah:") and (SECRETS.search(named.as_posix()) or SECRETS.search(path.as_posix())):
        block("Dateien mit Zugangsdaten sind für yaah-Agents gesperrt. Welche Namen es gibt, steht in .env.example.")
    if event["tool_name"] == "Read":
        return
    if event.get("agent_type") in ("yaah:product-owner", "yaah:architect") and path.is_relative_to(root) and not path.is_relative_to(root / ".yaah/memory"):
        block("Du schreibst nur unter .yaah/memory/, keinen Code.")
    if path.as_posix().lower().endswith("/" + CHECKS):
        block("rules.json schreibt nur `rules.py install`, nachdem jede Prüfung bewiesen ist.")
    if not path.as_posix().lower().endswith("/" + GOVERNANCE):
        return
    if running or event.get("agent_id"):
        block("Die Governance ändert nur ein Mensch. Ihre Regeln gelten ausnahmslos, finde einen Weg innerhalb.")
    text = new.get("content")
    if text is None:
        old = path.read_text(encoding="utf-8") if path.exists() else ""
        text = old.replace(new["old_string"], new["new_string"], -1 if new.get("replace_all") else 1)
    if errors := flaws(text):
        block("So kann die Governance nicht ratifiziert werden:\n" + "\n".join(f"- {e}" for e in errors))
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "ask",
        "permissionDecisionReason": "Ratifizierung: Mit deiner Zustimmung gilt dieser Text für alle Agents in diesem Projekt."}}))


def developer_stopped(run, event):
    task = next((t for t in run["tasks"] if t["id"] == run["current"]), None)
    if not task:
        return
    task["attempts"] = task.get("attempts", 0) + 1
    if branch() == (work := f"yaah/{run['slug']}"):
        git("reset", "-q", "--soft", run["head"])  # eigene Commits des Agents auflösen, Inhalt bleibt
        protect_law(run)  # vor den Gates, sonst prüfen sie gegen gelockerte Regeln
        error = check(active_gates(run, task.get("final")))
    else:
        error = f"HEAD muss auf {work} liegen. Wechsle zurück und nimm deine Änderungen mit."
    if not error:
        task.pop("error", None)
        task["status"] = "done"
        save(run)
        error = commit(run, f"{task['id']} {task['title']}")
        if not error:
            run["current"] = None
            run["final_ok"] = bool(task.get("final"))
            save(run)
            return
        task["status"] = "open"
    task["error"] = error
    if task["attempts"] >= TRIES * len(MODELS):
        give_up(run, task)
    elif task["attempts"] % TRIES:
        save(run)
        block(f"Die Gates sind rot. Behebe die Ursache, nicht den Test.\n\n{error}")
    else:  # Subagent darf enden, `next` startet das größere Modell
        run["current"] = None
        save(run)


def names(message, file):
    """Nennt die Antwort genau diese Datei? `data.js` und `src/a.js` nennen `a.js` nicht."""
    message = message.replace("\\", "/") if WINDOWS else message
    return re.search(rf"(?<![\w./-])(\./)?{re.escape(file)}(?![\w/-]|\.\w)", message.replace(f"{ROOT.as_posix()}/", ""))


def judge_stopped(run, event, step, word):
    """Vereinfachung, Code-Review und Abnahme: Alle hängen Tasks an und enden mit einem Urteil, das dazu passen muss."""
    if run["current"] != step:
        return
    message = event.get("last_assistant_message") or ""
    old, errors, added = run["tasks"], [], []
    try:
        new = json.loads((memory_dir(run) / "tasks.json").read_text())["tasks"]
        if new[:len(old)] != old:
            errors.append("Du hast bestehende Tasks verändert. Nur neue Tasks am Ende anhängen.")
        errors += validate(new)
        added = new[len(old):]
        if any(t["status"] != "open" or t.get("final") for t in added):
            errors.append("Neue Tasks brauchen den Status `open` und kein Feld `final`.")
    except (OSError, ValueError, KeyError, TypeError) as e:
        errors.append(f"tasks.json ist nicht lesbar: {e!r}")
    expected = "offen" if added else "ok"
    verdict = re.findall(rf"^\W*{word}:\W*(ok|offen)\b", message, re.M)
    if verdict[-1:] != [expected]:
        errors.append(f"Letzte Zeile muss zu tasks.json passen. Bei {len(added)} neuen Tasks: `{word}: {expected}`")
    if step != "acceptance" and (unseen := [f for f in run["files"] if not names(message, f)]):
        errors.append("Jede Datei braucht eine Zeile in deiner Antwort. Es fehlen: " + ", ".join(unseen))
    protect_law(run)
    known = json.dumps([t for t in run["tasks"] if t["status"] != "done"] + added)
    answers = {r["id"]: re.findall(rf"^\W*{r['id']}:\W*(ok|verletzt|nicht berührt)\b", message, re.M)
               for r in reviewed_rules() if step != "simplify"}
    if open_rules := [i for i, a in answers.items() if len(a) != 1]:
        errors.append("Jede dieser Regeln braucht genau eine Zeile `ID: ok`, `ID: verletzt` oder `ID: nicht berührt`: " + ", ".join(open_rules))
    if untold := [i for i, a in answers.items() if "verletzt" in a and not re.search(rf"\b{i}\b", known)]:
        errors.append("Eine verletzte Regel braucht einen Task, der ihre Nummer nennt: " + ", ".join(untold))
    if errors and not event.get("stop_hook_active"):
        block("\n".join(errors))
    park(f"yaah {run['slug']} {step}")  # wer urteilt, ändert keinen Code
    if not errors:
        run["tasks"] = new
        run["final_ok"] = run["final_ok"] and not added
        if step == "simplify":
            for t in added:
                t["simplify"] = True
        elif step == "review":
            run["review_from"], run["unreviewed"] = run["head"], False
        else:
            run["accepted"] = not added
    run["current"] = None
    checkpoint(run, step)


def audit_stopped(run, event):
    """Das Audit ändert nichts, es hinterlässt nur seine Liste."""
    if not (ROOT / AUDIT).exists() and not event.get("stop_hook_active"):
        block(f"Schreibe das Ergebnis nach {AUDIT}, auch wenn es nichts zu streichen gibt.")
    protect_law(run)
    park(f"yaah {run['slug']} audit")
    run["current"] = None
    checkpoint(run, "audit")  # überschreibt auch, was in tasks.json geändert wurde


def subagent_running(event):
    return any(t.get("type") == "subagent" for t in event.get("background_tasks") or [])


def hook(event):
    run = json.loads(RUN.read_text()) if RUN.exists() else {}
    running = bool(run) and run["session"] == event.get("session_id")
    if event.get("tool_name") in ("Read", "Edit", "Write"):
        return guard_files(event, running)
    if not running:
        return
    name, agent = event["hook_event_name"], event.get("agent_type")
    if name == "SubagentStop" and agent == "yaah:developer":
        developer_stopped(run, event)
    elif name == "SubagentStop" and agent == "yaah:product-owner":
        judge_stopped(run, event, "acceptance", "ABNAHME")
    elif name == "SubagentStop" and agent == "yaah:code-reviewer":
        judge_stopped(run, event, "review", "REVIEW")
    elif name == "SubagentStop" and agent == "yaah:simplifier":
        audit_stopped(run, event) if run["current"] == "audit" else judge_stopped(run, event, "simplify", "SIMPLIFY")
    elif name == "PreToolUse":
        block("Der yaah-Lauf ist autonom, Rückfragen sind gesperrt. Entscheide selbst und halte die Annahme fest.")
    elif name == "Stop" and not subagent_running(event):
        me = command("gate.py")
        block(f"Der yaah-Lauf ist nicht fertig. Führe `{me} next` aus und folge der Ausgabe. "
              f"Nur wenn der Nutzer den Lauf abbrechen will: `{me} abort`.")


def locate():
    """Setzt ROOT und RUN. Liefert False, wenn es kein Git-Repo ist."""
    global ROOT, RUN
    ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd())
    top = git("rev-parse", "--show-toplevel", "--absolute-git-dir").stdout.splitlines()
    if len(top) != 2:
        return False
    ROOT, RUN = Path(top[0]), Path(top[1]) / "yaah-run.json"
    return True


def main(argv):
    cmd, args = (argv[0] if argv else ""), argv[1:]
    if not locate():
        die("Kein Git-Repo")
    if cmd == "start" and args:
        start(args[0], " ".join(args[1:]).strip())
    elif cmd == "check":
        ensure()
        run = json.loads(RUN.read_text()) if RUN.exists() else {"gates": {}, "ignored": [], "tasks": [], "current": None}
        task = next((t for t in run["tasks"] if t["id"] == run["current"]), {"final": True})
        gates = active_gates(run, task.get("final"))
        print(f"Führe {len(gates)} Prüfungen in {ROOT.name} aus:\n", flush=True)
        error = check(gates, lambda g, code, s: print(
            f"{'✓' if code == 0 else '✗'} {label(g)} ({s:.0f} s)\n    {g['run']}", flush=True))
        if error:
            sys.exit(f"\nNicht bestanden:\n\n{error}")
        print("\nAlles bestanden.")
    elif cmd in ("next", "abort"):
        if not RUN.exists():
            die("Kein Lauf aktiv")
        if cmd == "abort":
            abort(json.loads(RUN.read_text()))
        else:
            print(json.dumps(next_action(json.loads(RUN.read_text())), ensure_ascii=False, indent=2))
    else:
        die(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
