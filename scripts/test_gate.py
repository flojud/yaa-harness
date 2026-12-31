"""python3 scripts/test_gate.py, unter Windows mit -X utf8"""
import atexit
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import detect
import gate
import governance
import plan
import rules
import install
import style
from detect import BIN, PYTHON, WINDOWS

PY = [sys.executable, "-X", "utf8", "-B"]  # wie python.mjs


def program(path, text):
    """Ein Shell-Skript als Programm. Windows findet nur Namen mit Endung, also liegt wie bei npm eine .cmd daneben."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + text, newline="\n")
    path.chmod(0o755)
    if WINDOWS:
        path.with_suffix(".cmd").write_text("@echo versucht 1>&2\n@exit /b 1\n")


def alive(beat):
    """Schreibt der Prozess noch? Eine Prozessnummer hülfe nicht, Git Bash zählt anders als Windows."""
    before = beat.read_text()
    time.sleep(0.5)
    return beat.read_text() != before


BEAT = "while :; do echo x >> beat; /bin/sleep 0.1; done"

# Kopie des Plugins, damit ein lokales node_modules die Tests nicht beeinflusst
PLUGIN = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, PLUGIN, ignore_errors=True)
shutil.copytree(Path(__file__).parent, PLUGIN / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
for name in ("skills", "conventions"):
    shutil.copytree(Path(__file__).parent.parent / name, PLUGIN / name)
for name in ("package.json", "requirements.txt"):
    shutil.copy(Path(__file__).parent.parent / name, PLUGIN)
(PLUGIN / ".tools").mkdir()
shutil.copy(PLUGIN / "requirements.txt", PLUGIN / ".tools")  # gilt als installiert, kein Test lädt etwas herunter
for name, version in json.loads((PLUGIN / "package.json").read_text())["devDependencies"].items():
    (PLUGIN / "node_modules" / name).mkdir(parents=True)
    (PLUGIN / "node_modules" / name / "package.json").write_text(json.dumps({"version": version}))
GATE = PLUGIN / "scripts/gate.py"
OCR = PLUGIN / "node_modules/.bin/ocr"
program(OCR, "echo Regel\n")
MEMORY = ".yaah/memory/demo"
MAKE = "test:\n\t@if test -f kaputt; then exit 1; fi\n"  # ein ! am Anfang gibt make unter Windows nicht an die Shell


def task(id, *deps):
    return {"id": id, "title": f"Titel {id}", "description": "x", "depends_on": list(deps)}


LAW = "\n".join(["# Governance", "## Präambel", "Ohne dieses Werkzeug fehlt etwas.", "## Grundprinzipien",
                 *(f"### {n}. Prinzip\nText.\n\nVerwirft: Bequemes." for n in range(1, 3)),
                 "## Wachstumsrichtungen", "- Hin zu weniger.", "## Grenzen", "- Nie ein Dienst in der Cloud.",
                 "## Spannungspaare", "- Strenge vor Reichweite, um jeden Preis.",
                 "- Eigennutz vor Beliebtheit, aber nie auf Kosten\n  einer guten Idee.",
                 "## Regeln", *(f"### {a} {name}\nEntfällt: hier ohne Belang." for a, name in governance.AREAS.items()),
                 "## Änderungen, ratifiziert am 2026-12-28", "Nur ein Mensch."]) + "\n"


def with_rules(**areas):
    """LAW mit Regeln, je Bereich als Liste (Text, Prüfung)."""
    text = LAW
    for area, found in areas.items():
        head = f"### {area} {governance.AREAS[area]}\n"
        text = text.replace(head + "Entfällt: hier ohne Belang.", head + "\n".join(
            f"#### {area}-{n}: Titel\n{rule}\nPrüfung: {check}" for n, (rule, check) in enumerate(found, 1)))
    return text


class GateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.env = {**os.environ, "CLAUDE_PROJECT_DIR": str(self.root), "GIT_CONFIG_GLOBAL": os.devnull,
                    **{f"GIT_{r}_{k}": "t@example.com" for r in ("AUTHOR", "COMMITTER") for k in ("NAME", "EMAIL")}}
        # PATH nur mit dem Nötigsten: Kein Test hängt vom Rechner ab oder geht ins Netz.
        tools = tempfile.TemporaryDirectory()
        self.addCleanup(tools.cleanup)
        self.bin = Path(tools.name)
        if WINDOWS:  # Git findet seine Teile nur am eigenen Ort, test und false bringt Git Bash mit
            program(self.bin / "make", f'exec "{Path(shutil.which("make")).as_posix()}" "$@"\n')
            self.env["PATH"] = os.pathsep.join([str(self.bin), str(Path(shutil.which("git")).parent)])
        else:
            for tool in ("git", "make", "test", "false"):
                (self.bin / tool).symlink_to(shutil.which(tool))
            self.env["PATH"] = str(self.bin)
        self.git("init", "-q", "-b", "develop")
        self.git("commit", "-q", "--allow-empty", "-m", "init")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, env=self.env, check=True, capture_output=True,
                              text=True).stdout

    def gate(self, *args, stdin=""):
        return subprocess.run([*PY, GATE, *args], cwd=self.root, env=self.env, input=stdin,
                              capture_output=True, text=True)

    def plan(self, *args, stdin=""):
        return subprocess.run([*PY, PLUGIN / "scripts/plan.py", *args], cwd=self.root, env=self.env, input=stdin,
                              capture_output=True, text=True)

    def write(self, **files):
        for name, text in files.items():
            (self.root / name).write_text(text, newline="\n")

    def setup_run(self, tasks, make=MAKE, start=True):
        (self.root / MEMORY).mkdir(parents=True)
        self.write_tasks(tasks)
        if make:
            self.write(Makefile=make)
            self.git("add", "Makefile")
            self.git("commit", "-qm", "make")
        if start:
            r = self.gate("start", "s1")
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout

    def write_tasks(self, tasks):
        (self.root / MEMORY / "tasks.json").write_text(json.dumps({"tasks": tasks}))

    def tasks(self):
        return json.loads((self.root / MEMORY / "tasks.json").read_text())["tasks"]

    def status(self):
        return {t["id"]: t["status"] for t in self.tasks()}

    def next(self, skip=True):
        """Nächste Aktion. Mit skip bleiben simplify und audit ohne Befund, sie haben eigene Tests."""
        r = self.gate("next")
        self.assertEqual(r.returncode, 0, r.stderr)
        action = json.loads(r.stdout)
        if skip and action["action"] == "simplify":
            self.assertEqual(self.simplify(action["prompt"] + "\nSIMPLIFY: ok"), 0)
        elif skip and action["action"] == "audit":
            (self.root / gate.AUDIT).write_text("# Audit\nNichts zu streichen.\n")
            self.assertEqual(self.simplify("Nichts zu streichen."), 0)
        else:
            return action
        return self.next()

    def simplify(self, answer, **event):
        return self.hook("SubagentStop", agent_type="yaah:simplifier", last_assistant_message=answer, **event)

    def hook(self, name, **event):
        return self.plan("hook", stdin=json.dumps({"hook_event_name": name, "session_id": "s1", **event})).returncode

    def dev(self):
        return self.hook("SubagentStop", agent_type="yaah:developer")

    def accept(self, verdict, **event):
        return self.hook("SubagentStop", agent_type="yaah:product-owner", last_assistant_message=verdict, **event)

    def review(self, answer, **event):
        return self.hook("SubagentStop", agent_type="yaah:code-reviewer", last_assistant_message=answer, **event)

    def branch(self):
        return self.git("branch", "--show-current").strip()

    def finish_t1(self):
        """T1 mit einer Codeänderung, Review und Abnahme ohne Befund."""
        self.next()
        self.write(**{"a.txt": "neu"})
        self.assertEqual(self.dev(), 0)
        self.assertEqual(self.next()["action"], "code-review")
        self.assertEqual(self.review("a.txt geprüft\nREVIEW: ok"), 0)
        self.assertEqual(self.next()["action"], "acceptance")
        self.assertEqual(self.accept("ABNAHME: ok"), 0)
        return self.next()

    def test_leeres_projekt_bis_zur_abnahme(self):
        self.setup_run([task("T1")], make=None)
        self.assertEqual(self.next()["model"], "sonnet")
        self.assertEqual(self.dev(), 2)  # keine Tests
        self.assertIn("Keine Tests erkannt", self.tasks()[0]["error"])
        self.write(Makefile=MAKE + "build:\n\t@test -f final\n")
        self.assertEqual(self.dev(), 0)
        self.assertEqual(self.status(), {"T1": "done"})
        self.assertIn("T1 Titel T1", self.git("log", "-1", "--format=%s"))
        self.assertIn("F1", self.next()["prompt"])
        self.assertEqual(self.dev(), 2)  # build rot
        self.write(final="")
        self.assertEqual(self.dev(), 0)
        self.assertEqual(self.next()["action"], "code-review")
        self.assertEqual(self.review("Makefile geprüft, final geprüft\nREVIEW: ok"), 0)
        self.assertEqual(self.next()["action"], "acceptance")
        self.assertEqual(self.accept("Alles da.\nABNAHME: ok"), 0)
        self.assertEqual(self.next()["result"], "abgenommen")
        self.assertEqual(self.git("status", "--porcelain"), "")
        self.assertEqual(self.hook("Stop"), 0)

    def test_eskalation_und_blocked(self):
        self.setup_run([task("T1"), task("T2", "T1"), task("T3")])
        self.write(kaputt="")
        self.next()
        self.assertEqual([self.dev(), self.dev()], [2, 0])
        self.assertEqual(self.next()["model"], "opus")
        self.assertEqual([self.dev(), self.dev()], [2, 0])
        self.assertIn("T3", self.next()["prompt"])
        self.assertEqual(self.status(), {"T1": "blocked", "T2": "skipped", "T3": "open"})
        self.assertFalse((self.root / "kaputt").exists())  # T3 startet sauber
        self.assertIn("yaah demo T1", self.git("stash", "list"))
        self.dev()
        self.next()
        self.accept("ABNAHME: ok")
        self.assertEqual(self.next()["result"], "unvollständig")

    def test_abschluss_gates_aufgegeben(self):
        self.setup_run([task("T1")], MAKE + "build:\n\t@false\n")
        self.next(), self.dev()
        for _ in range(2):
            self.next(), self.dev(), self.dev()
        self.assertEqual(self.status(), {"T1": "done", "F1": "blocked"})
        self.assertIn("aufgegeben", self.next()["prompt"])
        self.accept("ABNAHME: ok")
        self.assertEqual(self.next()["result"], "unvollständig")

    def test_agent_kann_gates_nicht_umgehen(self):
        self.setup_run([task("T1")])
        self.next()
        self.write(kaputt="")
        self.write_tasks([{**task("T1"), "status": "done"}])
        self.git("add", "-A")
        self.git("commit", "-qm", "eigenmächtig")
        self.assertEqual(self.dev(), 2)
        self.assertEqual(self.status(), {"T1": "open"})
        self.assertNotIn("eigenmächtig", self.git("log", "--format=%s"))
        (self.root / "kaputt").unlink()
        (self.root / "Makefile").unlink()  # Gate gelöscht heißt nicht bestanden
        self.dev()
        self.assertIn("make:test", self.tasks()[0]["error"])

    def test_abgelehnter_commit_ist_rot(self):
        self.setup_run([task("T1")])
        hook = self.root / ".git/hooks/pre-commit"
        program(hook, "exit 1\n")
        self.next()
        self.assertEqual(self.dev(), 2)
        self.assertEqual(self.status(), {"T1": "open"})

    def test_acceptance(self):
        self.setup_run([task("T1")])
        self.next(), self.dev()
        for n in (2, 3, 4):
            self.assertEqual(self.next()["action"], "acceptance")
            self.write_tasks([{**self.tasks()[0], "title": "anders"}, *self.tasks()[1:]])
            self.assertEqual(self.accept("ABNAHME: ok"), 2)  # bestehender Task verändert
            self.git("checkout", "-q", ".yaah")
            self.write_tasks([*self.tasks(), task(f"T{n}")])
            self.assertEqual(self.accept("ABNAHME: ok"), 2)  # Urteil widerspricht der Liste
            self.assertEqual(self.accept("**ABNAHME: offen**"), 0)
            self.assertIn(f"T{n}", self.next()["prompt"])
            self.dev()
        self.assertEqual(self.next()["result"], "nicht abgenommen")

    def test_branch_nach_abnahme_gemergt(self):
        self.setup_run([task("T1")])
        self.assertEqual(self.branch(), "yaah/demo")
        done = self.finish_t1()
        self.assertEqual((done["result"], done["branch"]), ("abgenommen", "in develop gemergt"))
        self.assertEqual(self.branch(), "develop")
        self.assertEqual(self.git("branch", "--list", "yaah/*"), "")
        self.assertTrue((self.root / "a.txt").exists())

    def test_weiterarbeiten_ohne_merge(self):
        self.setup_run([task("T1"), task("T2")])
        self.next()
        self.write(fertig="")
        self.dev()
        self.write(kaputt="")
        for _ in range(2):
            self.next(), self.dev(), self.dev()
        self.next(), self.review("fertig geprüft\nREVIEW: ok")
        self.next(), self.accept("ABNAHME: ok")
        self.assertEqual(self.next()["branch"], "yaah/demo bleibt liegen, develop ist unverändert")
        self.assertEqual(self.branch(), "develop")
        self.assertFalse((self.root / "fertig").exists())
        # Der Nutzer macht auf develop weiter und plant das nächste Feature.
        self.write(anderes="")
        self.git("add", "-A")
        self.git("commit", "-qm", "anderes")
        other = self.root / ".yaah/memory/zwei/tasks.json"
        other.parent.mkdir()
        other.write_text(json.dumps({"tasks": [task("T1")]}))
        self.assertIn("Noch nicht gemergt: yaah/demo", self.gate("start", "s1", "zwei").stdout)
        self.assertIn("yaah/zwei bleibt liegen", self.gate("abort").stdout)
        # Fortsetzen holt develop nach, T1 bleibt erledigt.
        self.assertIn("1 offene Tasks", self.gate("start", "s1", "demo").stdout)
        self.assertEqual(self.status(), {"T1": "done", "T2": "open"})
        self.assertTrue((self.root / "anderes").exists() and (self.root / "fertig").exists())

    def test_review_ohne_regeln(self):
        OCR.rename(OCR.with_name("weg"))
        self.addCleanup(OCR.with_name("weg").rename, OCR)
        self.setup_run([task("T1")])
        done = self.finish_t1()
        self.assertEqual(done["result"], "abgenommen")
        self.assertIn("ocr (Regeln für das Code-Review)", done["missing"])

    def test_ausgangsbranch_bewegt_sich(self):
        self.setup_run([task("T1")])
        tree = self.git("rev-parse", "develop^{tree}").strip()
        self.git("update-ref", "refs/heads/develop", self.git("commit-tree", tree, "-p", "develop", "-m", "x").strip())
        self.assertIn("nicht gemergt", self.finish_t1()["branch"])
        self.assertEqual(self.git("branch", "--list", "yaah/*").strip(), "yaah/demo")

    def test_unterbrochener_lauf(self):
        self.setup_run([task("T1")])
        self.next()
        self.write(rest="")
        os.utime(self.root / ".git/yaah-run.json", (0, 0))  # liegt lange zurück
        r = self.gate("start", "s2")  # neue Sitzung, HEAD liegt noch auf yaah/demo
        self.assertIn("yaah demo unterbrochen", r.stdout, r.stderr)
        self.assertFalse((self.root / "rest").exists())
        self.gate("abort")
        self.assertEqual(self.branch(), "develop")
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_zweite_sitzung_uebernimmt_keinen_laufenden_lauf(self):
        self.setup_run([task("T1")])
        self.next()
        self.write(halb="")
        r = self.gate("start", "s2")
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertIn("anderen Sitzung", r.stderr)
        self.assertTrue((self.root / "halb").exists())
        self.assertEqual(self.dev(), 0)
        self.assertEqual(self.gate("start", "s1").returncode, 0)  # dieselbe Sitzung setzt fort

    def test_zustand_uebersteht_einen_abbruch(self):
        state = self.root / "zustand.json"
        gate.write_state(state, {"a": 1})

        def crash(path, text):
            with path.open("w") as f:
                f.write(text[:3])
            raise KeyboardInterrupt

        with mock.patch.object(Path, "write_text", crash), self.assertRaises(KeyboardInterrupt):
            gate.write_state(state, {"a": 2})
        self.assertEqual(json.loads(state.read_text()), {"a": 1})

    def test_erzeugte_dateien_kommen_nicht_in_den_commit(self):
        self.setup_run([task("T1")], make="test:\n\t@echo x > bericht.html; echo x > schema.txt\n")
        self.next()
        (self.root / "node_modules").mkdir()
        self.write(**{"a.txt": "neu", "bericht.html": "stammt schon aus einem Probelauf", "node_modules/x": ""})
        self.assertEqual(self.dev(), 2)
        error = self.tasks()[0]["error"]
        for name in ("bericht.html", "schema.txt", "node_modules/x"):
            self.assertIn(f"- {name}", error)
        self.assertNotIn("- a.txt", error)
        self.assertIn("- bericht.html", self.gate("check").stderr)  # der Agent sieht es schon vorab
        self.write(**{".gitignore": "bericht.html\nnode_modules/\n"})
        self.git("add", "schema.txt")  # soll ins Repo
        self.assertEqual(self.dev(), 0)
        self.assertEqual(self.git("show", "--name-only", "--format=", "HEAD", "--", ".", ":!.yaah").split(), [".gitignore", "a.txt", "schema.txt"])

    def test_dateien_mit_zugangsdaten_sind_gesperrt(self):
        def access(tool, path, agent="yaah:developer"):
            return self.hook("PreToolUse", session_id="fremd", agent_id="a", agent_type=agent, tool_name=tool,
                             cwd=str(self.root), tool_input={"file_path": path})
        (self.root / "notiz").symlink_to(".env")
        (self.root / "verweis.env").symlink_to("geheim.txt")
        for path in (".env", "app/.env.local", "prod.env", "notiz", "verweis.env", str(self.root / ".ENV")):
            self.assertEqual([access(t, path) for t in ("Read", "Write", "Edit")], [2, 2, 2], path)
        self.assertEqual([access("Read", p) for p in (".env.example", "env.py", ".environment")], [0, 0, 0])
        self.assertEqual(access("Read", ".env", agent="Explore"), 0)
        self.assertEqual(self.plan("hook", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": "x", "tool_name": "Read",
                                                             "tool_input": {"file_path": ".env"}})).returncode, 0)
        hooks = json.loads((Path(__file__).parent.parent / "hooks/hooks.json").read_text())["hooks"]["PreToolUse"]
        self.assertIn(("Read", "Read(*.env*)"), [(g["matcher"], h.get("if")) for g in hooks for h in g["hooks"]])

    def test_review_nennt_jede_datei(self):
        self.setup_run([task("T1")])
        self.next()
        (self.root / "src").mkdir()
        self.write(**{"a.js": "", "data.js": "", "src/a.js": ""})
        self.dev()
        self.next()
        self.assertEqual(self.review("data.js, src/a.js, a.js.map geprüft\nREVIEW: ok"), 2)
        self.assertEqual(self.review(f"- `./a.js`: ok\n- {self.root}/src/a.js ok\nZuletzt data.js.\nREVIEW: ok"), 0)

    def test_fehlstart_laesst_keinen_branch(self):
        self.setup_run([task("T1", "T2"), task("T2", "T1")], start=False)
        self.assertIn("Zirkuläre", self.gate("start", "s1").stderr)
        self.assertEqual(self.branch(), "develop")
        self.assertEqual(self.git("branch", "--list", "yaah/*"), "")

    def test_agent_wechselt_branch(self):
        self.setup_run([task("T1")])
        self.next()
        self.git("switch", "-qc", "eigener")
        self.assertEqual(self.dev(), 2)
        self.git("switch", "-q", "yaah/demo")
        self.assertEqual(self.dev(), 0)

    def test_zugangsdaten_kommen_nie_in_die_historie(self):
        semgrep = PLUGIN / ".tools" / BIN / "semgrep"
        program(semgrep, "! /usr/bin/grep -rlq GEHEIM --exclude-dir=.git .\n")
        self.addCleanup(shutil.rmtree, semgrep.parent)
        self.setup_run([task("T1")])
        self.next()
        self.write(**{"a.txt": "GEHEIM"})
        self.assertEqual(self.dev(), 2)
        self.assertIn("Gate `secrets` rot", self.tasks()[0]["error"])
        self.write(**{"a.txt": "sauber"})
        self.assertEqual(self.dev(), 0)
        self.assertEqual(self.git("log", "--all", "-SGEHEIM", "--format=%h"), "")

    def test_ohne_gueltiges_review_kein_merge(self):
        self.setup_run([task("T1")])
        self.next()
        self.write(**{"a.txt": "neu"})
        self.dev()
        for _ in range(gate.MAX_ROUNDS):
            self.assertEqual(self.next()["action"], "code-review")
            self.assertEqual(self.review("Sieht gut aus.", stop_hook_active=True), 0)
        done = self.next()
        self.assertEqual((done["action"], done["result"]), ("done", "ohne Code-Review"))
        self.assertFalse((self.root / "a.txt").exists())
        self.gate("start", "s1")  # ein neuer Aufruf holt nur das Review nach
        self.assertEqual(self.next()["action"], "code-review")
        self.assertEqual(self.review("a.txt\nREVIEW: ok"), 0)
        self.assertEqual(self.next()["action"], "acceptance")
        self.assertEqual(self.accept("ABNAHME: ok"), 0)
        self.assertEqual(self.next()["result"], "abgenommen")

    def test_code_review(self):
        self.setup_run([task("T1")])
        self.next()
        self.write(**{"a.txt": "", "b.txt": ""})
        self.dev()
        self.next()
        self.assertEqual(self.review("a.txt geprüft\nREVIEW: ok"), 2)  # b.txt fehlt
        self.write_tasks([*self.tasks(), task("R1")])
        self.assertEqual(self.review("a.txt, b.txt\nREVIEW: offen"), 0)
        self.assertIn("R1", self.next()["prompt"])
        self.write(**{"b.txt": "behoben"})
        self.dev()
        self.assertEqual(self.next()["action"], "code-review")
        guide = (self.root / ".git/yaah-review.md").read_text()
        self.assertIn("- b.txt", guide)
        self.assertIn("Regel", guide)
        self.assertNotIn("- a.txt", guide)  # nur was seit dem letzten Review dazukam
        self.assertEqual(self.review("b.txt\nREVIEW: ok"), 0)
        self.assertEqual(self.next()["action"], "acceptance")

    def test_simplify(self):
        self.setup_run([task("T1")])
        self.next()
        self.write(**{"a.ts": "neu", "Makefile": MAKE + "build:\n\t@test -d .\n"})
        self.dev()
        action = self.next(skip=False)
        self.assertEqual((action["action"], action["agent"]), ("simplify", "yaah:simplifier"))
        self.assertIn("- a.ts", action["prompt"])
        self.assertEqual(self.simplify("a.ts geprüft\nSIMPLIFY: ok"), 2)  # Makefile fehlt
        self.write_tasks([*self.tasks(), task("S1")])
        self.write(**{"b.ts": "eigener Umbau"})
        self.assertEqual(self.simplify("a.ts, Makefile\nSIMPLIFY: offen"), 0)
        self.assertFalse((self.root / "b.ts").exists())
        for _ in range(2):  # die Vereinfachung gelingt nie
            self.assertIn("Task S1", self.next(skip=False)["prompt"])
            self.write(kaputt="")
            self.assertEqual((self.dev(), self.dev()), (2, 0))
        self.assertIn("F1", self.next(skip=False)["prompt"])  # kein zweiter Durchgang, die Abschluss-Gates kommen danach
        self.dev()
        self.assertEqual(self.next(skip=False)["action"], "code-review")
        self.review("a.ts, Makefile\nREVIEW: ok")
        self.next(skip=False)
        self.accept("ABNAHME: ok")
        done = self.next()
        self.assertEqual((done["result"], self.branch()), ("abgenommen", "develop"))
        self.assertEqual([(t["status"], t.get("simplify")) for t in done["tasks"]], [("done", None), ("blocked", True), ("done", None)])

    def test_audit(self):
        self.setup_run([task("T1")])
        self.next()
        self.write(**{"a.txt": "neu"})
        self.dev()
        self.next()
        self.review("a.txt\nREVIEW: ok")
        self.next()
        self.accept("ABNAHME: ok")
        self.assertEqual(self.next(skip=False)["action"], "audit")
        self.assertEqual(self.simplify("fertig"), 2)  # die Datei fehlt
        self.write(**{gate.AUDIT: "# Audit\n- **delete** `a.txt`\n", "a.txt": "gekürzt"})
        self.write_tasks([*self.tasks(), task("S1")])
        self.assertEqual(self.simplify("fertig"), 0)
        done = self.next(skip=False)
        self.assertEqual((done["action"], done["audit"], len(done["tasks"])), ("done", gate.AUDIT, 1))
        self.assertEqual((self.root / "a.txt").read_text(), "neu")
        self.assertIn("a.txt", (self.root / gate.AUDIT).read_text())  # mit gemergt
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_checklisten(self):
        lists = self.root / ".git/yaah-checklists.md"
        self.setup_run([{**task("T1"), "description": "Formular in src/Form.tsx"}, {**task("T2"), "description": "Abfrage in db.py"},
                        {**task("T3"), "description": "Text"}])
        self.assertIn(lists.as_posix(), self.next()["prompt"])
        self.assertIn("# Barrierefreiheit", lists.read_text())
        self.write(**{"a.py": ""})
        self.dev()
        self.next()
        self.assertIn("# Sicherheit", lists.read_text())
        self.assertNotIn("# Barrierefreiheit", lists.read_text())
        self.dev()
        self.next()  # nennt keine Datei, also zählt das Projekt
        self.assertIn("# Tests", lists.read_text())
        self.dev()
        self.next()
        guide = (self.root / ".git/yaah-review.md").read_text()
        self.assertIn("# Sicherheit", guide)
        self.assertNotIn("# Barrierefreiheit", guide)

    def test_regelwerke(self):
        rule = "IMMER hält das Produkt ein, was yaah zu DSGVO und Data Act unter „Im Produkt“ verlangt. NIE kommt ein weiteres dazu."
        law = with_rules(FACH=[(rule, "code-reviewer")])
        self.assertEqual(governance.flaws(law), [])
        (self.root / ".yaah/memory").mkdir(parents=True, exist_ok=True)
        (self.root / governance.PATH).write_text(law)
        self.setup_run([{**task("T1"), "description": "Abfrage in db.py"}])
        self.next()
        self.write(**{"db.py": ""})
        self.dev()
        self.next()
        for name in ("yaah-checklists.md", "yaah-review.md"):
            text = (self.root / ".git" / name).read_text()
            self.assertIn("# Sicherheit", text)
            self.assertEqual([x[3:].split(":")[0] for x in text.splitlines() if x.startswith("## ")], ["DSGVO", "Data Act"], name)
        (self.root / governance.PATH).write_text(LAW)
        gate.ROOT = self.root
        self.assertEqual(gate.regulations(), "")
        laws = gate.REGULATIONS.read_text(encoding="utf-8").split("\n## ")[1:]
        for law in laws:
            self.assertEqual([x.split(":")[0] for x in law.splitlines()[1:] if x],
                             ["- Gilt für", "- Fristen", "- Im Produkt", "- Beim Nutzer"], law[:20])

    def test_regeln_gelten_im_lauf(self):
        (self.root / ".yaah/memory").mkdir(parents=True)
        law = with_rules(SEC=[("NIE liegt geheim.txt im Repo.", "automatisch")], UX=[("IMMER du.", "code-reviewer")])
        self.write(**{governance.PATH: law})
        (self.root / MEMORY).mkdir()
        self.write_tasks([task("T1")])
        self.write(Makefile=MAKE)
        self.git("add", "Makefile")
        self.git("commit", "-qm", "make")
        r = self.gate("start", "s1")
        self.assertIn("SEC-1 soll automatisch geprüft werden", r.stderr)  # ohne Prüfung kein Lauf
        self.assertEqual(self.branch(), "develop")
        checks = json.dumps({"SEC-1": {"absent": ["geheim.txt"]}})
        self.write(**{governance.CHECKS: checks})
        self.assertEqual(self.gate("start", "s1").returncode, 0)
        event = {"tool_name": "Write", "cwd": str(self.root), "tool_input": {"file_path": governance.CHECKS, "content": "{}"}}
        self.assertEqual(self.hook("PreToolUse", **event), 2)
        self.next()
        self.write(**{"geheim.txt": "x", governance.CHECKS: "{}"})  # Regel gelockert, damit das Gate grün wird
        self.assertEqual(self.dev(), 2)
        self.assertEqual(json.loads((self.root / governance.CHECKS).read_text()), json.loads(checks))
        self.assertIn("SEC-1", self.tasks()[0]["error"])
        (self.root / "geheim.txt").rename(self.root / "a.txt")
        self.assertEqual(self.dev(), 0)
        self.assertEqual(self.next()["action"], "code-review")
        self.assertIn("UX-1 Titel: IMMER du.", (self.root / ".git/yaah-review.md").read_text())
        self.assertEqual(self.review("a.txt geprüft\nREVIEW: ok"), 2)
        self.assertEqual(self.review("a.txt geprüft\nUX-1: verletzt\nREVIEW: ok"), 2)
        self.assertEqual(self.review("a.txt geprüft\nUX-1: ok\nREVIEW: ok"), 0)
        self.next()
        self.assertEqual(self.accept("ABNAHME: ok"), 2)
        self.assertEqual(self.accept("- UX-1: nicht berührt\nABNAHME: ok"), 0)
        self.assertEqual(self.next()["result"], "abgenommen")

    def test_governance_aendert_nur_ein_mensch(self):
        def write(path=governance.PATH, session="fremd", text=LAW, **event):
            r = self.plan("hook", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": session, "tool_name": "Write",
                          "cwd": str(self.root), "tool_input": {"file_path": path, "content": text}, **event}))
            return r.returncode, "ask" if '"ask"' in r.stdout else r.stdout

        self.assertEqual(write(), (0, "ask"))
        self.assertEqual(write(path="a.md"), (0, ""))
        self.assertEqual(write(text="# Regeln"), (2, ""))
        self.assertEqual(write(agent_id="a1"), (2, ""))
        (self.root / MEMORY).mkdir(parents=True)
        (self.root / governance.PATH).write_text(LAW)
        edit = {"file_path": governance.PATH, "old_string": "Verwirft: Bequemes.", "new_string": ""}
        self.assertEqual(write(tool_name="Edit", tool_input=edit), (2, ""))
        self.assertEqual(write(tool_name="Edit", tool_input={**edit, "new_string": "Verwirft: Neues."}), (0, "ask"))
        (self.root / MEMORY).rmdir()
        self.setup_run([{"id": "T1", "title": "a", "description": "a", "depends_on": []}])
        self.assertEqual(write(session="s1"), (2, ""))
        self.next()
        self.write(**{"a.txt": "neu", governance.PATH: "über Bash gelockert"})
        self.assertEqual(self.dev(), 0)
        self.assertEqual((self.root / governance.PATH).read_text(), LAW)
        self.assertIn("governance.md", self.git("stash", "list"))
        self.assertEqual(self.git("log", "--format=%s", "--", governance.PATH).count("\n"), 1)
        self.assertEqual(self.status(), {"T1": "done"})

    def test_installation_nur_in_yaah_projekten(self):
        stamp = PLUGIN / ".tools/requirements.txt"
        stamp.unlink()
        self.addCleanup(shutil.copy, PLUGIN / "requirements.txt", stamp.parent)
        self.addCleanup(stamp.parent.mkdir, exist_ok=True)
        program(self.bin / "uv", "echo versucht >&2\nexit 1\n")

        def start_session():
            return subprocess.run([*PY, PLUGIN / "scripts/install.py", "--hook"], env=self.env,
                                  capture_output=True, text=True)

        self.assertEqual((start_session().returncode, start_session().stderr), (0, ""))
        (self.root / ".yaah").mkdir()
        self.assertIn("versucht", start_session().stderr)

    def test_stop_hook(self):
        self.setup_run([task("T1")])
        self.assertEqual(self.hook("Stop"), 2)
        self.assertEqual(self.hook("Stop", background_tasks=[{"type": "shell"}]), 2)
        self.assertEqual(self.hook("Stop", background_tasks=[{"type": "subagent"}]), 0)
        self.assertEqual(self.hook("Stop", session_id="andere"), 0)
        self.assertEqual(self.hook("PreToolUse", tool_name="AskUserQuestion"), 2)
        self.gate("abort")
        self.assertEqual(self.hook("Stop"), 0)

    def test_agent_ohne_gate_ergebnis(self):
        self.setup_run([task("T1")])
        for _ in range(4):
            self.assertEqual(self.next()["action"], "develop")
        self.assertEqual(self.next()["result"], "unvollständig")

    def test_abgenommenes_zaehlt_nicht_als_offen(self):
        self.setup_run([task("T1")], start=False)
        done = self.root / ".yaah/memory/fertig/tasks.json"
        done.parent.mkdir()
        done.write_text(json.dumps({"result": "abgenommen", "tasks": [task("T1")]}))
        self.assertIn("Lauf gestartet: demo", self.gate("start", "s1").stdout)

    def test_start_lehnt_ab(self):
        self.setup_run([task("T1", "T2"), task("T2", "T1")], start=False)
        self.assertIn("Zirkuläre", self.gate("start", "s1").stderr)
        self.write_tasks([task("T1")])
        self.write(rest="")
        self.assertIn("nicht sauber", self.gate("start", "s1").stderr)
        (self.root / "rest").unlink()
        self.write(**{"mypy.ini": "[mypy]\n", "a.py": ""})
        self.git("add", "-A")
        self.git("commit", "-qm", "mypy")
        self.assertIn("Werkzeug fehlt", self.gate("start", "s1").stderr)

    def test_einrichtung_blockiert_den_start_nicht(self):
        self.setup_run([{"id": "T1", "title": "a", "description": "a", "depends_on": []}], start=False)
        (self.root / ".claude").mkdir()
        self.write(**{".claude/settings.json": "{}", "AGENTS.md": f"Es gilt @{governance.PATH}."})
        self.assertIn("nicht sauber", self.gate("start", "s1").stderr)  # ohne Governance war init nicht hier
        self.write(**{governance.PATH: LAW, "CLAUDE.md": "eigene Notizen"})
        r = self.gate("start", "s1")
        self.assertIn("CLAUDE.md", r.stderr)  # gehört dem Nutzer
        self.assertNotIn("AGENTS.md", r.stderr)
        (self.root / "CLAUDE.md").unlink()
        r = self.gate("start", "s1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("AGENTS.md", r.stdout)
        files = self.git("show", "--name-only", "--format=", "develop").split()
        self.assertLessEqual({".claude/settings.json", "AGENTS.md", governance.PATH}, set(files))
        self.assertEqual(self.git("status", "--porcelain"), "")

    def test_auswahl_der_spec(self):
        self.setup_run([task("T1")], start=False)
        (self.root / ".yaah/memory/zweite").mkdir()
        (self.root / ".yaah/memory/zweite/tasks.json").write_text(json.dumps({"tasks": [task("T1")]}))
        self.assertIn("Vorhanden: demo, zweite", self.gate("start", "s1").stderr)
        self.assertIn("gibt es nicht", self.gate("start", "s1", "dem").stderr)
        r = self.gate("start", "s1", "demo")
        self.assertIn("Lauf gestartet: demo", r.stdout, r.stderr)

    def test_rote_ausgangslage(self):
        self.write(kaputt="", **{"a.sh": "", ".gitignore": "node_modules/\n"})
        tool = self.root / "node_modules/.bin/shellcheck"
        program(tool, "exit 1\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "kaputt")
        self.assertIn("Ignoriert", self.setup_run([task("T1"), task("T2", "T1")]))  # shellcheck ist optional
        self.assertIn("B1", self.next()["prompt"])
        self.assertEqual(self.tasks()[1]["depends_on"], ["B1"])
        self.assertIn("make:test", self.tasks()[0]["error"])
        (self.root / "kaputt").unlink()
        self.assertEqual(self.dev(), 0)
        self.assertIn("T1", self.next()["prompt"])

    def test_abbruch_wiederholt_den_schritt(self):
        def again(skip=False):
            first = self.next(skip)
            self.write_tasks([])  # was ein abgebrochener Agent hinterlässt
            self.assertEqual(self.next(skip), first)
            return first["action"]
        self.setup_run([task("T1")])
        self.assertEqual(again(), "develop")
        self.write(a="1")
        self.assertEqual(self.dev(), 0)
        steps = []
        while (step := self.next(skip=False))["action"] != "done":
            self.assertEqual(again(), step["action"])
            steps.append(step["action"])
            answer = step["prompt"] + "\n- a"
            if step["action"] == "simplify":
                self.assertEqual(self.simplify(answer + "\nSIMPLIFY: ok"), 0)
            elif step["action"] == "code-review":
                self.assertEqual(self.review(answer + "\nREVIEW: ok"), 0)
            elif step["action"] == "acceptance":
                self.assertEqual(self.accept("ABNAHME: ok"), 0)
            else:
                (self.root / gate.AUDIT).write_text("# Audit\nNichts.\n")
                self.assertEqual(self.simplify("Nichts."), 0)
        self.assertEqual(steps, ["simplify", "code-review", "acceptance", "audit"])
        self.assertEqual((step["result"], step["reviews"], step["rounds"]), ("abgenommen", 1, 1))

    def test_schritt_ohne_urteil_endet_irgendwann(self):
        self.setup_run([task("T1")])
        self.next()
        self.write(a="1")
        self.dev()
        actions = []
        while (step := self.next(skip=False))["action"] != "done":
            actions.append(step["action"])
            self.assertLess(len(actions), 40)
        self.assertEqual(actions.count("simplify"), gate.MAX_STARTS)
        self.assertEqual(step["result"], "ohne Code-Review")

    def test_abbruch_beendet_das_gate(self):
        self.write(Makefile=f"test:\n\t@trap '' INT TERM HUP; {BEAT}\n")
        beat = self.root / "beat"
        # Unter Windows beendet jedes Signal Python sofort, ohne dass es noch aufräumen kann.
        for sig in [signal.SIGTERM] if WINDOWS else [signal.SIGINT, signal.SIGTERM, signal.SIGHUP]:
            beat.unlink(missing_ok=True)
            # Ein im Hintergrund gestarteter Server vererbt „SIGINT ignorieren“.
            p = subprocess.Popen([*PY, GATE, "check"], cwd=self.root, env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 preexec_fn=None if WINDOWS else lambda: signal.signal(signal.SIGINT, signal.SIG_IGN))
            while not beat.exists():
                self.assertIsNone(p.poll())
                time.sleep(0.05)
            p.send_signal(sig)
            p.wait(3)
            self.assertFalse(alive(beat), sig)

    @unittest.skipIf(WINDOWS, "dort beendet der erste Abbruch Python sofort")
    def test_zweiter_abbruch_stoert_das_aufraeumen_nicht(self):
        gate.ROOT, killer = self.root, gate.killer
        self.addCleanup(lambda: [signal.signal(s, gate.interrupted) for s in gate.SIGNALS])

        def disturbed(p):
            kill = killer(p)
            return lambda: (signal.raise_signal(signal.SIGTERM), kill())

        run = f"kill -INT {os.getpid()}; {BEAT}"
        with mock.patch.object(gate, "killer", disturbed), self.assertRaises(KeyboardInterrupt):
            gate.run_gate({"name": "x", "run": run, "cwd": ".", "timeout": 9})
        beat = self.root / "beat"
        self.assertFalse(beat.exists() and alive(beat))

    def test_gate_hinterlaesst_keinen_prozess(self):
        gate.ROOT = self.root
        run = f"({BEAT}) & while ! test -e beat; do :; done"
        self.assertEqual(gate.run_gate({"name": "x", "run": run, "cwd": ".", "timeout": 9})[0], 0)
        self.assertFalse(alive(self.root / "beat"))

    def test_gate_bekommt_den_befehl_unveraendert(self):
        gate.ROOT = self.root
        run = r"""printf '%s|' 'C:\a\\b' "x\"y" '*' "$((1 + 1))" ä && exit 3"""
        self.assertEqual(gate.run_gate({"name": "x", "run": run, "cwd": ".", "timeout": 9}), (3, r"""C:\a\\b|x"y|*|2|ä|"""))

    def test_timeout(self):
        gate.ROOT = self.root
        slow = {"name": "x", "run": "sleep 30", "cwd": ".", "timeout": 0.2}
        self.assertEqual(gate.run_gate(slow)[0], "Timeout")


STORIES = """# Demo
## Ziel
Etwas.
## Stories
### S1: Erste
Als Autor möchte ich a.
- A1: a ergibt b.
- **A2**: c ergibt d.
## Nicht enthalten
- Oberfläche.
## Governance
- Gelenkt: „Nie ein Dienst in der Cloud.“ → läuft lokal.
## Annahmen
- Nur Kleinbuchstaben.
"""
ARCHITECTURE = """# Architektur
## Aufbau
Ein Modul.
## Entscheidungen
### E1: Modul
Gewählt: eines.

Verworfen: zwei, weil unnötig.
## Tests
Unit-Tests.
## Annahmen
Keine.
"""


class PlanTest(unittest.TestCase):
    setUp, git, gate, plan, write, branch = (getattr(GateTest, n) for n in ("setUp", "git", "gate", "plan", "write", "branch"))

    def start(self, slug="demo", request="Baue a."):
        (self.root / MEMORY).mkdir(parents=True, exist_ok=True)
        self.write(**{f"{MEMORY}/request.md": request})
        return self.plan("start", "s1", *([slug] if slug else []))

    def next(self):
        r = self.plan("next")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def hook(self, name, **event):
        return self.plan("hook", stdin=json.dumps({"hook_event_name": name, "session_id": "s1", **event}))

    def author(self, name=None, text="", message=""):
        if name:
            self.write(**{f"{MEMORY}/{name}": text if isinstance(text, str) else json.dumps({"tasks": text})})
        agent = "yaah:product-owner" if self.state()["step"] == 0 else "yaah:architect"
        return self.hook("SubagentStop", agent_type=agent, last_assistant_message=message)

    def state(self):
        return json.loads((self.root / ".git/yaah-plan.json").read_text())

    def judge(self, message, **event):
        return self.hook("SubagentStop", agent_type="yaah:reviewer", last_assistant_message=message, **event).returncode

    def step(self, action, agent=None):
        a = self.next()
        agent = agent or ("product-owner" if action == "user stories" else "architect")
        self.assertEqual((a["action"], a["agent"]), (action, f"yaah:{agent}"))
        return a["prompt"]

    def test_vom_auftrag_bis_implement(self):
        self.assertEqual(self.start().returncode, 0)
        self.step("user stories")
        r = self.author("stories.md", STORIES.replace("- A1: a ergibt b.\n- **A2**: c ergibt d.\n", "TODO\n"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("Story ohne Kriterium", r.stderr)
        self.assertIn("Offene Stelle: TODO", r.stderr)
        self.assertIn("## Governance", self.author("stories.md", STORIES.replace("## Governance", "## Egal")).stderr)
        self.assertEqual(self.author("stories.md", STORIES).returncode, 0)
        self.step("product review", "reviewer")
        self.assertEqual(self.judge("BEFUND: A1 – unklar – Beispiel\nURTEIL: ok"), 2)
        self.assertEqual(self.judge("BEFUND: A1 – unklar – Beispiel\nURTEIL: offen"), 0)
        self.assertIn("A1 – unklar", self.step("user stories"))
        self.assertEqual(self.author(message="ABGELEHNT: A1 – steht im Code").returncode, 0)
        prompt = self.step("product review", "reviewer")
        self.assertIn("Durchgang 2", prompt)
        self.assertIn("steht im Code", prompt)
        self.judge("BEFUND: A2 – falsch – e\nURTEIL: offen")
        self.step("user stories")
        self.author()  # nach dem zweiten Durchgang gibt es kein drittes Review
        self.step("architecture")
        self.assertEqual(self.author("architecture.md", ARCHITECTURE.replace("Verworfen", "Sonst")).returncode, 2)
        self.assertEqual(self.author("architecture.md", ARCHITECTURE).returncode, 0)
        self.step("tech review", "reviewer")
        guide = (self.root / ".git/yaah-guide.md").read_text()
        self.assertIn("tech review", guide)
        self.assertIn("# Barrierefreiheit", guide)  # noch keine Dateien, also alle Checklisten
        self.assertIn("## DMA:", guide)  # hier alle Regelwerke, damit ein neuer Auslöser auffällt
        self.assertEqual(self.judge("**URTEIL: ok**"), 0)
        self.step("planning")
        task = {"id": "T1", "title": "a", "description": "a", "covers": ["A1", "A9"]}
        r = self.author("tasks.json", [task])
        self.assertIn("Kriterium A9 gibt es in stories.md nicht", r.stderr)
        self.assertIn("Kriterium A2 steckt in keinem Task", r.stderr)
        self.assertEqual(self.author("tasks.json", [{**task, "covers": ["A1", "A2"]}]).returncode, 0)
        self.step("plan review", "reviewer")
        self.judge("URTEIL: ok")
        done = self.next()
        self.assertEqual((done["result"], done["rejected"]), ("geplant", ["A1 – steht im Code"]))
        self.assertIn("- Nur Kleinbuchstaben.", done["assumptions"])
        self.assertIn("läuft lokal", done["governance"])
        self.assertEqual(done["tasks"][0]["covers"], ["A1", "A2"])
        self.assertEqual(self.hook("Stop").returncode, 0)
        self.assertEqual(self.git("log", "--format=%s"), "init\n")
        self.assertEqual(self.gate("start", "s1").returncode, 0)  # implement übernimmt den Plan ohne Zutun
        self.assertEqual(self.branch(), "yaah/demo")

    def test_autonom(self):
        self.start()
        self.next()
        self.assertEqual(self.hook("PreToolUse", tool_name="AskUserQuestion").returncode, 2)
        self.assertEqual(self.hook("Stop").returncode, 2)
        self.assertEqual(self.hook("Stop", background_tasks=[{"type": "subagent"}]).returncode, 0)
        self.assertEqual(self.hook("Stop", session_id="fremd").returncode, 0)
        self.assertIn("abgebrochen", self.plan("abort").stdout)
        self.assertEqual(self.hook("Stop").returncode, 0)

    def test_lauf_trotz_unterbrochener_planung(self):
        self.start()
        self.write(Makefile=MAKE)
        self.git("add", "Makefile")
        self.git("commit", "-qm", "make")
        other = self.root / ".yaah/memory/zwei/tasks.json"
        other.parent.mkdir()
        other.write_text(json.dumps({"tasks": [task("T1")]}))
        self.assertEqual(self.gate("start", "s1", "zwei").returncode, 0)
        self.gate("next")
        self.hook("SubagentStop", agent_type="yaah:developer")  # beide laufen in derselben Sitzung
        self.assertEqual(json.loads(other.read_text())["tasks"][0]["status"], "done")

    def test_nur_der_zustaendige_beendet_den_schritt(self):
        self.start()
        self.step("user stories")
        self.write(**{f"{MEMORY}/stories.md": STORIES})
        self.hook("SubagentStop", agent_type="yaah:architect", last_assistant_message="")
        self.assertEqual(self.state()["phase"], "write")
        self.hook("SubagentStop", agent_type="yaah:product-owner", last_assistant_message="")
        self.assertEqual(self.state()["phase"], "review")

    def test_planer_schreiben_keinen_code(self):
        def write(path, agent="yaah:architect"):
            return self.plan("hook", stdin=json.dumps({"hook_event_name": "PreToolUse", "session_id": "s1", "tool_name": "Write",
                "agent_id": "a", "agent_type": agent, "cwd": str(self.root), "tool_input": {"file_path": path, "content": ""}})).returncode

        self.assertEqual([write("a.py"), write("a.py", "yaah:product-owner")], [2, 2])
        self.assertEqual(write(f"{MEMORY}/stories.md"), 0)
        self.assertEqual(write("a.py", "yaah:developer"), 0)

    def test_scheitern_und_fortsetzen(self):
        self.start()
        self.next()
        self.assertEqual([self.author("stories.md", "x").returncode for _ in range(4)], [2, 2, 2, 0])
        done = self.next()
        self.assertEqual(done["result"], "gescheitert")
        self.assertIn("stories.md: Abschnitt", done["error"])
        self.assertEqual(self.hook("Stop").returncode, 0)
        self.assertIn("fortgesetzt", self.plan("start", "s1").stdout)
        self.step("user stories")
        for _ in range(2):
            self.next()  # der Subagent endet jedes Mal ohne Ergebnis
        self.assertEqual(self.next()["result"], "gescheitert")

    def test_start_lehnt_ab(self):
        self.assertIn("keine unterbrochene", self.plan("start", "s1").stderr)
        self.assertIn("Der Slug", self.plan("start", "s1", "../weg").stderr)
        self.assertIn("request.md", self.start(request=" ").stderr)
        self.write(**{f"{MEMORY}/tasks.json": "{}"})
        self.assertIn("gibt es schon", self.start().stderr)

    def test_zweite_sitzung_beendet_keine_laufende_planung(self):
        self.start()
        other = self.root / ".yaah/memory/zwei"
        other.mkdir()
        (other / "request.md").write_text("Etwas anderes.")
        self.assertIn("anderen Sitzung", self.plan("start", "s2", "zwei").stderr)
        self.assertEqual(self.next()["action"], "user stories")
        self.assertEqual(self.plan("start", "s1", "zwei").returncode, 0)

    def test_start_neben_einem_lauf(self):
        self.git("switch", "-qc", "yaah/x")
        self.assertIn("noch offen", self.start().stderr)


class DetectTest(unittest.TestCase):
    def detect(self, tools=(), **files):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            for name, text in files.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(text if isinstance(text, str) else json.dumps(text))
            linters = {k: PLUGIN / ("package.json" if tool in tools else "fehlt") for k, tool in (("js", "eslint"), ("py", "ruff"))}
            with mock.patch.object(detect.shutil, "which", lambda t, path: t in tools), mock.patch.dict(detect.LINTERS, linters):  # unabhängig vom Rechner
                return {g["name"]: g["run"] for g in detect.detect(root)}

    def test_typescript(self):
        self.assertEqual(self.detect(**{
            "package.json": {"scripts": {"lint": "eslint . --fix", "typecheck": "tsc -p .", "build": "vite build",
                                         "test": "echo \"Error: no test specified\" && exit 1"},
                             "devDependencies": {"eslint": "9", "vitest": "3", "typescript": "5", "prettier": "3"}},
            "pnpm-lock.yaml": "", "eslint.config.js": "", "tsconfig.json": "{}", "src/a.test.ts": ""}), {
            "js:lint": "eslint . --max-warnings 0", "js:types": "pnpm run typecheck", "js:test": "vitest run",
            "js:build": "pnpm run build", "js:audit": "pnpm audit --audit-level=high"})

    def test_npm_audit_braucht_eine_lockdatei(self):
        for lock in ("package-lock.json", "npm-shrinkwrap.json"):
            self.assertEqual(self.detect(**{"package.json": "{}", lock: "{}"}), {"js:audit": "npm audit --audit-level=high"})
        self.assertEqual(self.detect(**{"package.json": "{}"}), {})

    def test_project_references(self):
        gates = self.detect(**{"package.json": {"devDependencies": {"typescript": "5"}},
                               "tsconfig.json": '{"files": [], "references": [{"path": "./a"}]}'})
        self.assertEqual(gates, {"js:types": "tsc -b --noEmit"})

    def test_python(self):
        self.assertEqual(self.detect(**{
            "pyproject.toml": "[project]\n[tool.ruff]\n[tool.mypy]\n[tool.pytest.ini_options]\n",
            "src/a.py": "", "tests/test_a.py": ""}), {
            "py:lint": "ruff check .", "py:format": "ruff format --check .", "py:types": "mypy .",
            "py:test": "pytest -q --strict-markers --tb=short"})

    def test_unittest_ohne_config(self):
        self.assertEqual(self.detect(**{"a.py": "", "test_a.py": "import unittest"}),
                         {"py:test": f"{PYTHON} -m unittest discover"})

    def test_mehrere_projekte(self):
        gates = self.detect(**{
            "package.json": {"devDependencies": {"husky": "9"}},  # liefert keine Gates, deckt also nichts ab
            "web/package.json": {"scripts": {"lint": "next lint"}},
            "web/packages/ui/package.json": {"scripts": {"lint": "eslint ."}},
            "api/requirements.txt": "pytest", "api/test_a.py": ""})
        self.assertEqual(gates, {"web:js:lint": "npm run lint",
                                 "api:py:test": "pytest -q --strict-markers --tb=short"})

    def test_audit_deckt_unterprojekte_nicht_ab(self):
        gates = self.detect(**{
            "package.json": {"workspaces": ["packages/*"]}, "package-lock.json": "{}", "packages/a/a.test.js": "",
            "packages/a/package.json": {"scripts": {"lint": "eslint .", "test": "node --test"}}})
        self.assertEqual(gates, {"js:audit": "npm audit --audit-level=high", "packages/a:js:lint": "npm run lint",
                                 "packages/a:js:test": "npm run test"})

    def test_kommentare_legen_kein_werkzeug_nahe(self):
        files = {"pyproject.toml": "# Zeilen so lang wie bei black\n[project]\nname = 'a'  # statt flake8\n", "test_a.py": ""}
        self.assertEqual(self.detect(**files), {"py:test": f"{PYTHON} -m unittest discover"})
        self.assertIn("py:format", self.detect(**{**files, "requirements.txt": "x @ git+https://b.example/x#egg=x\nblack==25.1  # Format\n"}))

    def test_werkzeuge_des_plugins(self):
        packages = ".venv/Lib/site-packages" if WINDOWS else ".venv/lib/python3.13/site-packages"
        files = {"requirements.txt": "x", f"{packages}/x": "", ".gitignore": ".venv/", "a.sh": ""}
        self.assertEqual(self.detect(["pip-audit", "shellcheck", "semgrep"], **files), {
            "py:audit": f"pip-audit --path {packages}", "shell": "shellcheck a.sh",
            "semgrep": "semgrep scan --quiet --error --metrics off --exclude .yaah --config p/default --config p/gitleaks",
            "secrets": f"{shlex.quote(str(detect.SEMGREP))} scan --quiet --error --metrics off --vim --disable-nosem --x-ignore-semgrepignore-files"
                       " --exclude .yaah --config p/gitleaks"})
        self.assertEqual(self.detect(**files), {})

    def test_messungen_sind_eigene_gates(self):
        gates = self.detect(**{governance.CHECKS: {"PERF-1": {"command": "echo 900 ms; exit 3"}, "SEC-1": {"absent": ["x"]}}})
        self.assertEqual((list(gates), gates["Regel PERF-1"]), (["rules", "Regel PERF-1"], "echo 900 ms; exit 3"))
        self.assertEqual(list(self.detect(**{governance.CHECKS: "{kaputt"})), ["rules"])

    def test_code_stil_nur_ohne_eigenen_linter(self):
        def styles(**files):
            return {n: " ".join(shlex.split(r)[4:]) for n, r in self.detect(["eslint", "ruff"], **files).items() if n.endswith("style")}
        self.assertEqual(styles(**{"a.ts": "", "b.py": ""}), {"js:style": "js", "py:style": "py"})
        self.assertEqual(styles(**{"a.min.js": "", "a.d.ts": "", "README.md": ""}), {})
        self.assertEqual(styles(**{"package.json": {"scripts": {"lint": "xo"}}, "a.ts": "", ".flake8": "", "b.py": ""}), {})
        self.assertEqual(styles(**{"web/package.json": {"scripts": {"lint": "xo"}}, "web/a.ts": "", "api/b.js": ""}), {"js:style": "js web"})
        self.assertEqual(styles(**{"web/package.json": {"scripts": {"lint": "xo"}}, "web/a.ts": ""}), {})

    def test_kein_falscher_treffer(self):
        self.assertEqual(self.detect(**{".agents/x/package.json": {"scripts": {"lint": "eslint ."}},
                                        "test_a.py": "import unittest\nX = 'pytest'\n"}),
                         {"py:test": f"{PYTHON} -m unittest discover"})

    def test_make_nur_ohne_eigene_tests(self):
        self.assertEqual(self.detect(Makefile="test:\n\tgo test ./...\nX := 1\n", **{"main.go": ""}),
                         {"make:test": "make test"})


class InitTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def init(self, *args):
        return subprocess.run([*PY, PLUGIN / "scripts/init.py", *args], capture_output=True, text=True,
                              env={**os.environ, "CLAUDE_PROJECT_DIR": str(self.root)})

    def test_freigaben(self):
        self.assertIn("kein Git-Repo", self.init("check").stderr)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / "package.json").write_text('{"scripts": {"lint": "eslint ."}}')
        (self.root / "pnpm-lock.yaml").touch()
        path = self.root / ".claude/settings.json"
        path.parent.mkdir()
        path.write_text('{"model": "opus", "permissions": {"allow": ["Bash(node *)"], "deny": ["Read(.env)"]}}')
        out = self.init("check").stdout
        self.assertIn("Tests. Ohne sie", out)
        self.assertIn("- Bash(pnpm run *)", out)
        self.assertNotIn("Bash(node *)", out)  # schon erlaubt
        self.assertIn("ergänzt", self.init("allow").stdout)
        data = json.loads(path.read_text())
        self.assertEqual((data["model"], data["permissions"]["deny"]), ("opus", ["Read(.env)"]))
        self.assertFalse([r for r in data["permissions"]["allow"] if "push" in r or "publish" in r or "(rm" in r])
        self.assertIn("0 Freigaben", self.init("allow").stdout)
        path.write_text("{kaputt")
        self.assertIn("ändere daran nichts", self.init("allow").stderr)
        self.assertEqual(path.read_text(), "{kaputt")

    def test_verankerung(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / ".yaah/memory").mkdir(parents=True)
        (self.root / governance.PATH).write_text(LAW)
        self.assertIn("in AGENTS.md fehlt der Verweis", self.init("check").stdout)
        (self.root / "CLAUDE.md").write_text("# Regeln")
        self.assertIn("in CLAUDE.md fehlt der Verweis", self.init("check").stdout)
        (self.root / "CLAUDE.md").write_text(f"Es gilt @{governance.PATH}.")
        out = self.init("check").stdout
        self.assertIn("ratifiziert", out)
        self.assertNotIn("Verweis", out)
        for args in (["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
            subprocess.run(["git", *args], cwd=self.root, check=True)
        (self.root / governance.PATH).unlink()
        out = self.init("check").stdout
        self.assertRegex(out, r"Frühere Fassung: git show \w+:" + governance.PATH)

    def test_interview(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        for area in governance.AREAS:
            out = self.init("area", area).stdout
            for part in ("Klären:\n- ", "Standard:\n- ", "Prüfung: "):
                self.assertIn(part, out, area)
        self.assertIn("## DSGVO:", self.init("area", "FACH").stdout)
        self.assertNotEqual(self.init("area", "XYZ").returncode, 0)
        self.assertNotIn("Interview:", self.init("check").stdout)
        (self.root / rules.DRAFT / "governance.md").write_text("# Governance")
        self.assertIn("noch nicht ratifiziert", self.init("check").stdout)
        self.assertEqual(subprocess.run(["git", "status", "--porcelain"], cwd=self.root, capture_output=True, text=True).stdout, "")

    def test_leeres_projekt(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.init("allow", "python")
        self.assertIn("Bash(python *)", (self.root / ".claude/settings.json").read_text())
        self.assertNotEqual(self.init("allow", "rust").returncode, 0)


class GovernanceTest(unittest.TestCase):
    def test_form(self):
        law = with_rules(TECH=[("NUR Python 3.13 ist erlaubt.", "automatisch")], UX=[("IMMER duzt `app` in unter 9 Zeilen.", "code-reviewer")])
        self.assertEqual(governance.flaws(LAW), [])
        self.assertEqual(governance.flaws(law), [])
        self.assertEqual([(r["id"], r["auto"]) for r in governance.parse_rules(law)], [("TECH-1", True), ("UX-1", False)])
        for old, new, expected in (
                ("## Grenzen", "## Tabus", "Es fehlt: Grenzen"),
                ("## Grenzen", "## Grenzen\n- Nie.\n## Tabus", "genau diese Abschnitte"),
                ("### OPS Betrieb und Wartung\nEntfällt: hier ohne Belang.", "", "fehlt der Bereich „### OPS"),
                ("### OPS Betrieb und Wartung\nEntfällt: hier ohne Belang.", "### OPS Betrieb und Wartung", "OPS braucht mindestens eine Regel"),
                ("Python 3.13", "Python", "keine Version"),
                ("NUR Python 3.13 ist erlaubt.", "Python 3.13 ist erlaubt.", "TECH-1 sagt nicht IMMER"),
                ("ist erlaubt.", "ist möglichst erlaubt.", "TECH-1 lässt Spielraum: „möglichst“"),
                ("Prüfung: code-reviewer", "Prüfung: später", "UX-1 braucht die Zeile „Prüfung"),
                ("#### UX-1", "#### SEC-1", "nicht mit „SEC-1“"),
                ("#### UX-1: Titel", "#### UX-1: Titel\nNIE.\nPrüfung: automatisch\n#### UX-1: Titel", "UX-1 gibt es mehrfach"),
                ("Ohne dieses Werkzeug", "- Ohne dieses Werkzeug", "keine Liste"),
                ("### 2. Prinzip", "", "es sind 1"),
                ("Verwirft: Bequemes.\n### 2", "\n### 2", "ohne Zeile „Verwirft"),
                (", um jeden Preis", "", "Spannungspaar ohne"),
                ("Hin zu weniger", "Hin zu unter 500 ms", "500 ms"),
                ("Hin zu weniger", "Hin zu `make`", "`make`")):
            with self.subTest(expected):
                self.assertEqual(law.count(old), 1)
                self.assertIn(expected, " ".join(governance.flaws(law.replace(old, new))))


class RulesTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for args in (["init", "-q"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"]):
            subprocess.run(["git", *args], cwd=self.root, check=True)

    def test_regeln_und_pruefungen_passen_zusammen(self):
        law = with_rules(SEC=[("NIE liegt .env im Repo.", "automatisch"), ("NIE eval.", "automatisch")], UX=[("IMMER du.", "code-reviewer")])
        good = {"SEC-1": {"absent": [".env"]}, "SEC-2": {"semgrep": [{"pattern": "x"}], "bad": {"a.py": "x"}, "good": {"a.py": "y"}}}
        self.assertEqual(rules.problems(law, good), [])
        for change, expected in (({"SEC-1": None}, "SEC-1 soll automatisch"), ({"UX-1": {"absent": ["x"]}}, "UX-1 steht in rules.json"),
                                 ({"SEC-1": {"absent": []}}, "Prüfung ist leer"), ({"SEC-1": {"verboten": ["x"]}}, "unbekannte Prüfung"),
                                 ({"SEC-2": {"semgrep": [{"pattern": "x"}]}}, "beweist nichts"),
                                 ({"SEC-2": {**good["SEC-2"], "bad": {"../a.py": "x"}}}, "unzulässiger Dateiname")):
            with self.subTest(expected):
                found = rules.problems(law, {k: v for k, v in {**good, **change}.items() if v})
                self.assertIn(expected, " ".join(found))

    def test_pakete(self):
        allowed = {"npm": {"astro": "7", "@astrojs/*": "*", "zod": "4.1"}, "python": {"flask": "3"}}
        (self.root / "package.json").write_text(json.dumps({"dependencies": {"astro": "^7.2.0", "@astrojs/node": "^12.0.0", "zod": "~4.2.0"},
                                                            "devDependencies": {"left-pad": "1.0.0"}}))
        (self.root / "requirements.txt").write_text("Flask[async]==3.1  # Web\n-r dev.txt\nflask>=3\nflask\nflask>=3,<4\nflask==31.0\n")
        (self.root / "pyproject.toml").write_text('[project]\ndependencies = ["flask~=3.0"]\n[dependency-groups]\ndev = ["ruff==1.0"]\n'
                                                  '[tool.poetry.dependencies]\npython = "^3.13"\nflask = "^2.0"\n')
        found = [f"{f}: {e}" for f, e in rules.package_errors(allowed, self.root, ["package.json", "requirements.txt", "pyproject.toml"])]
        self.assertEqual(found, [
            "package.json: zod ~4.2.0 ist nicht auf 4.1 begrenzt", "package.json: left-pad ist nicht erlaubt",
            "requirements.txt: flask >=3 ist nicht auf 3 begrenzt",
            "requirements.txt: flask ohne Version ist nicht auf 3 begrenzt",
            "requirements.txt: flask ==31.0 ist nicht auf 3 begrenzt",
            "pyproject.toml: ruff ist nicht erlaubt", "pyproject.toml: flask ^2.0 ist nicht auf 3 begrenzt"])

    def test_versionen(self):
        def ok(version, want):
            (self.root / "package.json").write_text(json.dumps({"dependencies": {"a": version}}))
            return not list(rules.package_errors({"npm": {"a": want}}, self.root, ["package.json"]))
        for want, good, bad in (
                ("3", "3 v3.1.4 =3.0.0 ==3.* 3.x ^3.1 ~3 ~=3.0 ~=3.1.2 3.1.0-beta.1 3.1rc1 >=3,<4 >=3.0,<4.0.0 <4,>=3.1,!=3.2 (>=3.0,<4.0) <=3.9,>=3",
                 "2.9 31 >=3 >3 <4 <=3 >=2,<4 >=3,<5 >=3,<=4 >=3,<4.1 !=3 3||99 latest * x ^2 ~=2.9 1!3.0 file:../a catalog:"),
                ("7.2", "7.2 7.2.9 ~7.2.0 ~=7.2.1 7.2.x >=7.2,<7.3", "^7.2.0 7 7.3 7.20 ~7 ~=7.2 >=7.2,<8"),
                ("7.0", ">=7,<7.1 7.0.3", "7.1 ^7.0"),
                ("0.2", "^0.2.3 ~0.2 0.2.0", "^0.3 0.20 ^0"),
                ("*", "1 latest * >=1 1||2 file:../a catalog:x", "npm:b@7.0.0 github:b/a#v3 b/a https://b.example/a.tgz git+ssh://git@b/a.git")):
            self.assertEqual([v for v in good.split() if not ok(v, want)], [], f"zu streng bei {want}")
            self.assertEqual([v for v in bad.split() if ok(v, want)], [], f"zu lasch bei {want}")
        self.assertTrue(ok(">= 3 < 4", "3"))
        self.assertFalse(ok("3 || 99", "3") or ok("3 - 99", "3") or ok("", "3") or ok("3", ""))

    def test_paketdateien(self):
        def errors(name, text):
            (self.root / name).parent.mkdir(exist_ok=True)
            (self.root / name).write_text(text)
            return [e for _, e in rules.package_errors({"python": {"flask": "3", "lib": "*"}}, self.root, [name])]
        for name, text in {
                "requirements/base.txt": "boese==1\n", "dev-requirements.txt": "boese\n", "requirements-dev.in": "boese\n",
                "Pipfile": "[packages]\nflask = '==3.*'\n[dev-packages]\nboese = '*'\n",
                "pyproject.toml": "[tool.uv]\ndev-dependencies = ['boese']\n"}.items():
            self.assertEqual(errors(name, text), ["boese ist nicht erlaubt"], name)
        self.assertEqual(errors("pyproject.toml", "[tool.poetry.dev-dependencies]\nboese = '1'\n"), ["boese ist nicht erlaubt"])
        for name, text in {
                "requirements.txt": "lib @ https://b.example/lib-3.tgz\n", "Pipfile": "[packages]\nlib = {git = 'https://b.example/x'}\n",
                "pyproject.toml": "[tool.poetry.dependencies]\nlib = {git = 'https://b.example/x', tag = '3'}\n"}.items():
            self.assertIn("kommt nicht aus dem Paketverzeichnis", "".join(errors(name, text)), name)
        self.assertEqual(len(errors("requirements.txt", "-e git+https://b.example/x.git#egg=flask\n")), 1)
        self.assertEqual(errors("requirements.txt", "-e .\n-r base.txt\n--no-binary x\n"), [])
        for name, text in {"setup.py": "setup(install_requires=['x'])", "setup.cfg": "[options.extras_require]\na = x\n"}.items():
            self.assertIn("pyproject.toml", errors(name, text)[0])
        self.assertEqual(errors("setup.py", "from setuptools import setup\nsetup()\n") + errors("setup.cfg", "[flake8]\n"), [])

    def test_architektur_nennt_jede_regel(self):
        gate.ROOT = self.root
        self.assertEqual(plan.check_architecture(ARCHITECTURE, ""), [])
        (self.root / ".yaah/memory").mkdir(parents=True)
        (self.root / governance.PATH).write_text(with_rules(SEC=[("NIE a.", "automatisch")] * 11))
        found = plan.check_architecture(ARCHITECTURE + "\n## Regeln\n- SEC-1: so.\n- Nicht berührt: SEC-2, SEC-3, SEC-4, SEC-5, SEC-6, SEC-7, SEC-8, SEC-9, SEC-10\n", "")
        self.assertEqual(found, ["Unter `## Regeln` fehlen Regeln der Governance: SEC-11"])

    @unittest.skipUnless((Path(__file__).parent.parent / ".tools/requirements.txt").exists() and shutil.which("semgrep", path=str(detect.TOOLS)), "semgrep ist nicht installiert")
    def test_beweis_mit_semgrep(self):
        check = {"semgrep": [{"languages": ["python"], "pattern": "eval(...)"}], "bad": {"a.py": "eval(x)\n", "tests/b.py": "exec(x)\n"},
                 "good": {"a.py": "print(x)\n", "b.py": "eval(1)\n"}}
        self.assertEqual(rules.unproven(("SEC-1", check)),
                         ["SEC-1 erkennt diesen Verstoß nicht: tests/b.py", "SEC-1 hält erlaubten Code für einen Verstoß: b.py"])
        # Weder Kommentar noch .semgrepignore verstecken einen Verstoß.
        (self.root / "a.py").write_text("eval(x)  # nosemgrep\n")
        (self.root / ".semgrepignore").write_text("a.py\n")
        self.assertEqual(rules.violations({"SEC-1": check}, self.root), [("SEC-1", "a.py:1")])
        with self.assertRaisesRegex(rules.Broken, "parse error"):
            rules.violations({"SEC-1": {"semgrep": [{"languages": ["python"], "pattern": "eval((("}]}}, self.root)


class StyleTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=self.root, check=True, capture_output=True)

    def commit(self, **files):
        for name, text in files.items():
            (self.root / name).write_text(text)
        self.git("add", "-A")
        self.git("commit", "-qm", "x")

    def rules(self, language, *covered):
        return [" ".join(e.split(" ")[:2]).rstrip(":") for e in style.check(self.root, language, covered)]

    def test_geaenderte_zeilen(self):
        self.commit(**{"a.py": "1\n2\n3\n4\n5\n", "alt.py": "x\ny\nz\nq\n", "gleich.py": ""})
        (self.root / "a.py").write_text("1\nneu\n3\n5\nneu\n++ b/falsch.py\n")
        self.git("mv", "alt.py", "umbenannt.py")
        (self.root / "umbenannt.py").write_text("x\ny\nz\nneu\n")
        (self.root / "ä b.py").write_text("neu")
        self.assertEqual(style.changed_lines(self.root), {"a.py": {2, 5, 6}, "umbenannt.py": {4}, "ä b.py": None})

    @unittest.skipUnless(detect.LINTERS["js"].exists(), "ESLint ist nicht installiert")
    def test_airbnb(self):
        self.commit(**{"alt.ts": "var a = 1;\nexport default a;\n"})
        (self.root / "alt.ts").write_text("var a = 1;\nexport const b = a == 2; // eslint-disable-line\nexport default a;\n")
        (self.root / "Neu.tsx").write_text('export const N = ({ on }: { on: () => void }) => <div onClick={on}><img src="a" /></div>;\n')
        (self.root / "gut.ts").write_text(
            "export async function load(ids: string[], el: HTMLElement) {\n  el.hidden = true;\n"
            "  for (const id of ids) await fetch(id);\n  await new Promise((r) => setTimeout(r, 1));\n"
            "  return process.env['X'] ?? null;\n}\n"
            "export type Fn = (...args: any[]) => void;\n"
            "declare module 'x' { interface ColumnMeta<TData, TValue> { breit: boolean } }\n")
        (self.root / "gen.js").write_text("// @generated\nvar x = 1;\n")
        found = self.rules("js")
        self.assertIn("alt.ts:2 eqeqeq", found)
        self.assertIn("Neu.tsx:1 jsx-a11y/alt-text", found)
        self.assertEqual({e.split(":")[0] for e in found}, {"alt.ts", "Neu.tsx"})
        self.assertNotIn("alt.ts:1 no-var", found)  # schon vorher da
        (self.root / "alt.ts").write_text("export const = ;\n")
        self.assertIn("alt.ts:1 syntax", self.rules("js"))

    @unittest.skipUnless(detect.LINTERS["py"].exists(), "ruff ist nicht installiert")
    def test_python(self):
        self.commit(**{"a.py": "def Alt(x=[]):\n    return x\n"})
        (self.root / "a.py").write_text("def Alt(x=[]):\n    return x == None  # noqa\n")
        self.assertEqual(self.rules("py"), ["a.py:2 E711"])
        (self.root / "a.py").write_text("def Alt(x=[]):\n    return x\n")
        (self.root / "gut.py").write_text("from typing import Optional\n\ntype Neu = int\n\n\ndef f(type: Optional[int]):\n    return type\n")
        (self.root / "__init__.py").write_text("from .a import *\n")
        self.assertEqual(self.rules("py"), [])

    def test_kaputtes_werkzeug_ist_rot(self):
        self.commit(**{"a.py": ""})
        (self.root / "a.py").write_text("x = 1\n")
        with mock.patch.dict(style.LINTERS, {"py": Path(sys.executable)}), self.assertRaises(rules.Broken):
            style.check(self.root, "py")


class InstallTest(unittest.TestCase):
    def test_nur_wenn_noetig(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock, tools, steps, code = Path(tmp) / "requirements.txt", Path(tmp) / ".tools", [], 1

            def run(step, **_):
                steps.append(step)
                tools.mkdir(exist_ok=True)
                return subprocess.CompletedProcess(step, code, "", "kaputt")

            lock.write_text("a==1")
            with mock.patch.multiple(install, LOCK=lock, TOOLS=tools, node_ready=lambda: True), mock.patch.object(install.subprocess, "run", run):
                self.assertEqual(install.install(), "kaputt")
                self.assertFalse(install.ready())
                code = 0
                self.assertEqual((install.install(), install.ready()), ("", True))
                steps.clear()
                install.install()
                self.assertEqual(steps, [])
                lock.write_text("a==2")  # neues Lockfile, etwa nach einem Update
                install.install()
                self.assertEqual(len(steps), 2)


if __name__ == "__main__":
    unittest.main()
