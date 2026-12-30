#!/usr/bin/env python3
"""Steuert /yaah:plan: Reihenfolge der Schritte, Form der Dokumente und Review-Runden.

    plan.py start <session-id> [slug]   Planung beginnen, ohne Slug die unterbrochene fortsetzen
    plan.py next                        nächste Aktion als JSON ausgeben
    plan.py abort                       Planung abbrechen, die Dateien bleiben liegen
    plan.py hook                        Hook-Ereignis von Claude Code (JSON auf stdin), auch für /yaah:implement

Product Owner und Architekt schreiben, der Reviewer liest nur. Dieses Skript entscheidet, wann ein Schritt fertig ist.
Der Zustand liegt bis zum Ende in .git/yaah-plan.json, das Ergebnis in .yaah/memory/<slug>/.
"""
import json
import re
import shutil
import sys
from pathlib import Path

import gate
from detect import describe, detect, list_files
from gate import block, die
from governance import parse_rules

STEPS = [("user stories", "product review", "stories.md"),
         ("architecture", "tech review", "architecture.md"),
         ("planning", "plan review", "tasks.json")]
AUTHORS = ["yaah:product-owner", "yaah:architect", "yaah:architect"]
REVIEWS = 2  # Durchgänge pro Schritt. Nach dem letzten überarbeitet der Autor noch einmal
TRIES = 4  # Versuche pro Dokument, bis die Form stimmt
MAX_STARTS = 3  # Subagents pro Dokument oder Review, falls einer ohne Ergebnis endet
GUIDES = gate.PLUGIN / "skills/plan"
AUTHOR = """

1. Lies die beiden Dateien und die vorhandenen Dokumente im selben Ordner.
2. Lies den Code, den der Auftrag berührt. Behaupte nichts über ihn, was du nicht nachgesehen hast.
3. Schreibe das Dokument. Seine Leser prüfen es nach dem Abschnitt „Prüfung“ derselben Datei, also prüfe es vorher selbst danach.

- Niemand beantwortet Rückfragen. Entscheide und halte es unter „Annahmen“ fest.
- Bekommst du Befunde, prüfe jeden. Stimmt er, behebe die Ursache. Stimmt er nicht, lass das Dokument so und schreibe in deine Antwort eine Zeile `ABGELEHNT: <Befund in Kurzform> – <Grund>`.
- Die Governance lenkt den Auftrag, sie stoppt ihn nie. Du lieferst immer ein Dokument, auch wenn der Auftrag quer zu ihr steht. Wie du dann vorgehst, sagt die Datei mit den Regeln.
- Ändere nur Dateien in diesem Ordner. Committe nicht.

Antworte in höchstens fünf Sätzen, dazu die Zeilen mit `ABGELEHNT:`, falls es welche gibt."""


def state_file():
    return gate.RUN.with_name("yaah-plan.json")


def guide_file():
    """Kopie der Regeln im Projekt. Für Dateien im Plugin-Ordner könnte Claude Code eine Freigabe verlangen."""
    return gate.RUN.with_name("yaah-guide.md")


def load():
    return json.loads(state_file().read_text()) if state_file().exists() else None


def save(s):
    gate.write_state(state_file(), s)


def folder(s):
    return gate.ROOT / ".yaah/memory" / s["slug"]


# --- Form der Dokumente ----------------------------------------------------

def section(text, title):
    found = re.search(rf"^## {title}[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return found[1].strip() if found else ""


def criteria(text):
    return re.findall(r"^\s*-\s+\W*(A\d+)\b", text, re.M)


def missing_sections(text, *titles):
    errors = [f"Abschnitt `## {t}` fehlt oder ist leer" for t in titles if not section(text, t)]
    return errors + [f"Offene Stelle: {m}" for m in re.findall(r"\b(?:TODO|TBD|FIXME)\b|\?\?\?", text)]


def check_stories(text, _):
    errors = missing_sections(text, "Ziel", "Stories", "Nicht enthalten", "Governance", "Annahmen")
    stories = re.split(r"^### +", section(text, "Stories"), flags=re.M)[1:]
    if not stories:
        errors.append("Unter `## Stories` braucht es mindestens eine Story `### S1: …`")
    errors += [f"Story ohne Kriterium `- A1: …`: {s.splitlines()[0]}" for s in stories if not criteria(s)]
    ids = criteria(text)
    return errors + [f"Kriterium {i} gibt es mehrfach" for i in sorted(set(ids)) if ids.count(i) > 1]


def check_architecture(text, _):
    choices = re.split(r"^### +", section(text, "Entscheidungen"), flags=re.M)[1:]
    rules = [r["id"] for r in parse_rules(gate.law())]
    unnamed = [i for i in rules if not re.search(rf"\b{i}\b", section(text, "Regeln"))]
    return missing_sections(text, "Aufbau", "Entscheidungen", *(["Regeln"] if rules else []), "Tests", "Annahmen") + (
        ["Unter `## Regeln` fehlen Regeln der Governance: " + ", ".join(unnamed)] if unnamed else []) + [
        f"Entscheidung ohne Zeile `Verworfen: …`: {c.splitlines()[0]}" for c in choices
        if not re.search(r"^\W*Verworfen:\W*\w", c, re.M)]


def check_tasks(text, stories):
    try:
        tasks = json.loads(text)["tasks"]
    except (ValueError, KeyError, TypeError) as e:
        return [f"Kein gültiges JSON mit einer Liste `tasks`: {e!r}"]
    if errors := gate.validate(tasks) or ([] if tasks else ["Es gibt keinen Task"]):
        return errors
    known, covered = set(criteria(stories)), set()
    for t in tasks:
        covers = t.get("covers")
        if not isinstance(covers, list) or not all(isinstance(c, str) for c in covers):
            errors.append(f"Task {t['id']}: `covers` muss eine Liste von Kriterien sein, notfalls eine leere")
            continue
        errors += [f"Task {t['id']}: Kriterium {c} gibt es in stories.md nicht" for c in covers if c not in known]
        covered.update(covers)
        if t["status"] != "open" or t.get("final"):
            errors.append(f"Task {t['id']}: Ein neuer Task hat weder einen anderen Status als `open` noch das Feld `final`")
    return errors + [f"Kriterium {c} steckt in keinem Task" for c in sorted(known - covered, key=lambda c: int(c[1:]))]


def check(s):
    """Prüft alle Dokumente bis zum aktuellen Schritt, denn ein späterer darf frühere anpassen."""
    errors, stories = [], ""
    for (_, _, name), rule in list(zip(STEPS, (check_stories, check_architecture, check_tasks)))[:s["step"] + 1]:
        path = folder(s) / name
        text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
        stories = text if name == "stories.md" else stories
        errors += [f"{name}: {e}" for e in (rule(text, stories) if text.strip() else ["fehlt oder ist leer"])]
    return errors


# --- Ablauf ----------------------------------------------------------------

def start(session, slug):
    if gate.RUN.exists() or gate.branch().startswith("yaah/"):
        die("Ein Lauf von /yaah:implement ist noch offen. Setze ihn fort oder brich ihn mit `gate.py abort` ab")
    old = load()
    if old and slug in ("", old["slug"]):
        old.update(session=session, starts=0, tries=0)
        save(old)
        return print(f"Planung `{old['slug']}` wird fortgesetzt.")
    if not slug:
        die("Es gibt keine unterbrochene Planung")
    gate.refuse_takeover(state_file(), session, Path(__file__))
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug) or len(slug) > 40:
        die("Der Slug besteht aus Kleinbuchstaben, Ziffern und Bindestrichen, höchstens 40 Zeichen")
    s = {"session": session, "slug": slug, "step": 0, "phase": "write", "round": 0, "starts": 0, "tries": 0,
         "findings": [], "answers": [], "rejected": [], "result": None, "error": None}
    if (folder(s) / "tasks.json").exists():
        die(f"Den Plan `{slug}` gibt es schon. Nimm einen anderen Slug")
    request = folder(s) / "request.md"
    if not request.exists() or not request.read_text(encoding="utf-8", errors="replace").strip():
        die(f"Schreibe zuerst den Auftrag des Nutzers wörtlich nach .yaah/memory/{slug}/request.md")
    save(s)
    print(f"Planung gestartet: {slug}")
    if old:
        print(f"Die unterbrochene Planung `{old['slug']}` ist damit beendet, ihre Dateien bleiben liegen.")


def next_action(s):
    if not s["result"] and s["starts"] >= MAX_STARTS:
        s["result"], s["error"] = "gescheitert", s["error"] or "Der Subagent endet immer wieder ohne Ergebnis"
    if s["result"] or s["step"] == len(STEPS):
        return finish(s)
    s["starts"] += 1
    save(s)
    write, review, name = STEPS[s["step"]]
    path, guide = f".yaah/memory/{s['slug']}", guide_file()
    shutil.copy(GUIDES / f"{Path(name).stem}.md", guide)
    if name == "architecture.md":  # ein leeres Projekt verrät noch nicht, was es wird, dann gelten alle
        lists = gate.checklists("\n".join(list_files(gate.ROOT))) or gate.checklists("neu.py neu.html")
        with guide.open("a", encoding="utf-8") as f:
            f.write(f"\nEs folgen die Checklisten.\n\n{lists}\n{gate.REGULATIONS.read_text(encoding='utf-8')}")
    findings = "\n".join(f"- {f}" for f in s["findings"])
    if s["phase"] == "review":
        prompt = f"Schritt {review}, Durchgang {s['round']} von {REVIEWS}: Prüfe {path}/{name}. Maßstab ist {guide}."
        if findings:
            prompt += f"\n\nDeine Befunde aus dem ersten Durchgang:\n{findings}"
        if s["answers"]:
            prompt += "\n\nDavon hat der Autor abgelehnt:\n" + "\n".join(f"- {a}" for a in s["answers"])
        return {"action": review, "agent": "yaah:reviewer", "prompt": prompt}
    prompt = f"Schritt {write}: Schreibe {path}/{name}. Der Auftrag steht in {path}/request.md, Regeln und Form in {guide}.{AUTHOR}"
    if s["step"]:
        prompt += "\n\nPrüfungen, die nach jedem Task oder am Ende laufen:\n" + (describe(detect(gate.ROOT)) or "Noch keine.")
    if findings:
        prompt += f"\n\nDas Dokument gibt es schon. Überarbeite es nach diesen Befunden aus dem {review}:\n{findings}"
    return {"action": write, "agent": AUTHORS[s["step"]], "prompt": prompt}


def finish(s):
    guide_file().unlink(missing_ok=True)
    out = {"action": "done", "result": s["result"] or "geplant", "slug": s["slug"]}
    if s["result"]:
        out["error"] = s["error"]
    else:
        texts = [(folder(s) / name).read_text(encoding="utf-8") for _, _, name in STEPS]
        out.update(governance=section(texts[0], "Governance"), assumptions=[section(t, "Annahmen") for t in texts[:2]], excluded=section(texts[0], "Nicht enthalten"),
                   rejected=s["rejected"],
                   tasks=[{k: t[k] for k in ("id", "title", "covers")} for t in json.loads(texts[2])["tasks"]])
    if s["result"] == "gescheitert":
        s.update(session=None, result=None, starts=0, tries=0)  # ein neuer Aufruf setzt hier fort
        save(s)
    else:
        state_file().unlink()
    return out


# --- Hooks -----------------------------------------------------------------

def go(s, phase, step=0):
    s.update(phase=phase, starts=0, tries=0, error=None)
    if step:
        s.update(step=s["step"] + 1, round=0, findings=[], answers=[])
    save(s)


def written(s, event):
    if errors := check(s):
        s["tries"] += 1
        s["error"] = "\n".join(errors)
        s["result"] = "gescheitert" if s["tries"] >= TRIES else None
        save(s)
        return None if s["result"] else block(f"Das Dokument ist noch nicht fertig:\n\n{s['error']}")
    s["answers"] = re.findall(r"^\W*ABGELEHNT:\s*(.+)$", event.get("last_assistant_message") or "", re.M)
    s["rejected"] += s["answers"]
    if s["round"] >= REVIEWS:
        return go(s, "write", step=1)
    s["round"] += 1
    go(s, "review")


def reviewed(s, event):
    message = event.get("last_assistant_message") or ""
    findings = re.findall(r"^\W*BEFUND:\s*(.+)$", message, re.M)
    verdict = re.findall(r"^\W*URTEIL:\W*(ok|offen)\b", message, re.M)[-1:]
    expected = "offen" if findings else "ok"
    if verdict != [expected] and not event.get("stop_hook_active"):
        block(f"Letzte Zeile muss zu deinen Befunden passen. Bei {len(findings)} Zeilen mit `BEFUND:` lautet sie `URTEIL: {expected}`.")
    if findings:
        s["findings"] = findings
        go(s, "write")
    elif verdict == ["ok"]:
        go(s, "write", step=1)


def hook():
    event, s = json.load(sys.stdin), load()
    gate.hook(event)  # zuerst /yaah:implement. Blockiert es, endet das Skript hier
    if not s or s["session"] != event.get("session_id"):
        return
    name, agent = event["hook_event_name"], event.get("agent_type")
    if name == "SubagentStop" and s["phase"] == "write" and s["step"] < len(STEPS) and agent == AUTHORS[s["step"]]:
        written(s, event)
    elif name == "SubagentStop" and agent == "yaah:reviewer" and s["phase"] == "review":
        reviewed(s, event)
    elif event.get("tool_name") == "AskUserQuestion":
        block("Die Planung ist autonom, Rückfragen sind gesperrt. Entscheide im Sinn der Governance und halte die Annahme fest.")
    elif name == "Stop" and not gate.subagent_running(event):
        me = Path(__file__)  # unverändert, damit die Freigabe in allowed-tools passt
        block(f"Die Planung ist nicht fertig. Führe `python3 \"{me}\" next` aus und folge der Ausgabe. "
              f"Nur wenn der Nutzer sie abbrechen will: `python3 \"{me}\" abort`.")


def main(argv):
    cmd, args = (argv[0] if argv else ""), argv[1:]
    if not gate.locate():
        return None if cmd == "hook" else die("Kein Git-Repo")
    if cmd == "hook":
        hook()
    elif cmd == "start" and args:
        start(args[0], " ".join(args[1:]).strip())
    elif cmd in ("next", "abort"):
        s = load()
        if not s:
            die("Keine Planung aktiv")
        if cmd == "next":
            return print(json.dumps(next_action(s), ensure_ascii=False, indent=2))
        state_file().unlink()
        guide_file().unlink(missing_ok=True)
        print(f"Planung abgebrochen. Die Dateien liegen in .yaah/memory/{s['slug']}/.")
    else:
        die(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
