"""Form der Governance. Ob ihre Sätze etwas taugen, klären Interview und Lückensuche in /yaah:init, das kann kein Script."""
import re

PATH = ".yaah/memory/governance.md"
CHECKS = ".yaah/memory/rules.json"
SECTIONS = ["Präambel", "Grundprinzipien", "Wachstumsrichtungen", "Grenzen", "Spannungspaare", "Regeln", "Änderungen"]
AREAS = {
    "FACH": "Fachliche Richtigkeit", "ARCH": "Architektur und Schnittstellen", "TECH": "Technologien und Versionen",
    "DATA": "Daten und Datenschutz", "SEC": "Sicherheit", "UX": "UX, Design und Barrierefreiheit", "PERF": "Performance",
    "QA": "Codequalität und Tests", "OPS": "Betrieb und Wartung", "AGENT": "Arbeitsweise der Agents",
}
DETAIL = r"`[^`\n]+`|\d+(?:[.,]\d+)?\s?(?:%|(?:ms|s|Sek\w*|Min\w*|Stunden?|Tage?|KB|MB|GB|px|Zeilen)\b)"
VAGUE = (r"\b(?:möglichst|soll(?:en|te|ten)?|in der Regel|normalerweise|nach Möglichkeit|(?:wenn|falls) möglich|angemessen\w*"
         r"|sinnvoll\w*|idealerweise|grundsätzlich|gegebenenfalls|ggf|eventuell|ausreichend\w*|zeitnah|regelmäßig\w*|usw|etc)\b")


def split(text):
    parts = re.split(r"^## +(.+)$", text, flags=re.M)
    return parts[1::2], [b.strip() for b in parts[2::2]]


def parse_rules(text):
    """Die nummerierten Regeln: id, title, text, auto (True automatisch, False code-reviewer, None fehlt)."""
    titles, bodies = split(text)
    body, found = next((b for t, b in zip(titles, bodies) if t.startswith("Regeln")), ""), []
    for area in re.split(r"^### +", body, flags=re.M)[1:]:
        for part in re.split(r"^#### +", area, flags=re.M)[1:]:
            head, _, rest = part.partition("\n")
            name, _, title = head.partition(":")
            check = re.search(r"^Prüfung: *(automatisch|code-reviewer) *$", rest, re.M)
            found.append({"id": name.strip(), "title": title.strip(), "area": area.split()[0],
                          "text": " ".join((rest[:check.start()] if check else rest).split()),
                          "auto": check[1] == "automatisch" if check else None})
    return found


def rule_flaws(text, body):
    areas = {a.split()[0]: a.partition("\n")[2].strip() for a in re.split(r"^### +", body, flags=re.M)[1:]}
    rules, found = parse_rules(text), []
    found += [f"Unter „Regeln“ fehlt der Bereich „### {a} {name}“" for a, name in AREAS.items() if a not in areas]
    found += [f"Unbekannter Bereich: {a}" for a in areas if a not in AREAS]
    found += [f"{a} braucht mindestens eine Regel oder die Zeile „Entfällt: Grund“" for a, b in areas.items()
              if a in AREAS and not any(r["area"] == a for r in rules) and not re.match(r"Entfällt:\s*\w", b)]
    ids = [r["id"] for r in rules]
    found += [f"{i} gibt es mehrfach" for i in sorted(set(ids)) if ids.count(i) > 1]
    for r in rules:
        if not re.fullmatch(rf"{r['area']}-\d+", r["id"]) or not r["title"]:
            found.append(f"Eine Regel in {r['area']} beginnt mit „#### {r['area']}-1: Titel“, nicht mit „{r['id']}“")
        if not re.search(r"\b(IMMER|NIE|NUR)\b", r["text"]):
            found.append(f"{r['id']} sagt nicht IMMER, NIE oder NUR, ist also keine feste Regel")
        if r["auto"] is None:
            found.append(f"{r['id']} braucht die Zeile „Prüfung: automatisch“ oder „Prüfung: code-reviewer“")
        found += [f"{r['id']} lässt Spielraum: „{v}“" for v in re.findall(VAGUE, r["text"], re.I)]
    if any(r["area"] == "TECH" for r in rules) and not any(re.search(r"\d", r["text"]) for r in rules if r["area"] == "TECH"):
        found.append("TECH nennt keine Version")
    return found


def flaws(text):
    """Was an der Form fehlt. Leere Liste: Der Text kann ratifiziert werden."""
    titles, bodies = split(text)
    if missing := [s for s in SECTIONS if not any(t.startswith(s) for t in titles)]:
        return ["Es fehlt: " + ", ".join(missing)]
    if len(titles) != len(SECTIONS) or not all(t.startswith(s) for t, s in zip(titles, SECTIONS)):
        return ["Es braucht genau diese Abschnitte in dieser Reihenfolge: " + ", ".join(SECTIONS)]
    found = [f"{title} ist leer" for title, body in zip(SECTIONS, bodies) if not body]
    if re.search(r"^\s*[-*] ", bodies[0], re.M):
        found.append("Die Präambel sagt, warum es das Projekt gibt. Sie ist keine Liste")
    principles = re.split(r"^### +", bodies[1], flags=re.M)[1:]
    if not 2 <= len(principles) <= 9:
        found.append(f"Es braucht zwei bis neun Grundprinzipien (### Name), es sind {len(principles)}")
    found += [f"Grundprinzip ohne Zeile „Verwirft: …“: {p.splitlines()[0]}" for p in principles
              if not re.search(r"^\W*Verwirft:\W*\w", p, re.M)]
    for title, body in zip(SECTIONS[2:5], bodies[2:5]):
        items = re.split(r"^- ", body, flags=re.M)[1:]
        if body and not items:
            found.append(f"{title} braucht eine Liste mit „- “")
        if title == "Spannungspaare":
            found += [f"Spannungspaar ohne „X vor Y, aber nie auf Kosten von Z“ oder „um jeden Preis“: {i.splitlines()[0]}"
                      for i in items if not re.search(r"\bvor\b.*(aber nie auf Kosten|um jeden Preis)", i, re.S)]
    # Nur die Regeln gehen ins Detail, der Rest gibt die Richtung vor.
    return found + rule_flaws(text, bodies[5]) + [
        f"Ein Detail, das in eine Regel gehört: {d}" for d in re.findall(DETAIL, "\n".join(bodies[:5]))]
