---
name: init
description: Richtet ein Projekt für yaah ein - Prüfwerkzeuge, die Governance mit festen, geprüften Regeln in einem gründlichen Interview und Freigaben für autonome Läufe.
argument-hint: "[Bereiche, die neu geklärt werden sollen]"
disable-model-invocation: true
allowed-tools: Bash(node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" init.py check), Bash(node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" init.py area *), Bash(node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" rules.py prove), Edit(.yaah/draft/**)
---

Du richtest dieses Projekt für yaah ein. Das ist der einzige Schritt mit Rückfragen: `/yaah:plan` und `/yaah:implement` arbeiten danach autonom und haben nur, was hier festgehalten wird.

Das Ergebnis ist die **Governance**. Ihre Richtung hält fest, warum es das Projekt gibt und was es nie wird. Ihre **Regeln** sind die Grenze, in der Agents arbeiten: nummeriert, ohne Ausnahme, durchgesetzt von einem Gate. Der Maßstab ist Lückenlosigkeit. Ein Agent, der jede Regel wörtlich einhält, darf nichts bauen können, was der Nutzer ablehnen würde. Kürze das Interview nie ab, um Zeit zu sparen, und nenne keine Dauer.

**Jede Frage und jede Freigabe läuft über `AskUserQuestion`, nie über eine Frage im Chat.** Eine Chat-Frage beendet deinen Zug und damit das Interview. Der Nutzer sieht womöglich nur den Dialog, deshalb steht alles Nötige darin. Eine Frage fasst höchstens 1800 Zeichen, sonst erscheint der Dialog nicht. Beende deinen Zug erst nach Schritt 6.

## 1. Bestandsaufnahme

Mit `timeout: 600000`, denn beim ersten Mal werden die Prüfwerkzeuge installiert (rund 600 MB):

```bash
node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" init.py check
```

Lies README, `CLAUDE.md`, `AGENTS.md`, alle Manifeste und Configs, die Ordnerstruktur und zu jedem Teil des Projekts typische Quelldateien. Achte auf Entscheidungen, die schon im Code stecken: Muster, Schichten, Netzaufrufe, gespeicherte Daten, Abhängigkeiten. Eine Beobachtung ist eine Frage, nie ein Schluss: Was im Code steht, kann ein Versehen sein.

Das Ergebnis von `check` bestimmt, wo du anfängst:

- **Entwurf vorhanden:** Setze ein unterbrochenes Interview dort fort. Was im Entwurf steht, ist freigegeben.
- **Unvollständig:** Kopiere den Text in den Entwurf und kläre, was fehlt. Der Rest bleibt wörtlich. Einen Abschnitt „Vorgaben“ aus einer älteren Fassung behandelst du als Antworten, die schon vorliegen: Mach Regeln daraus und frage, was dafür noch offen ist.
- **Ratifiziert:** Überspringe das Interview, schlage keine Änderung vor und biete nur an, was in Schritt 6 noch fehlt. Nennt der Aufruf Bereiche, etwa `/yaah:init SEC UX`, kläre genau diese neu.
- **Frühere Fassung:** Lies sie. Der Nutzer hat sie einmal ratifiziert. Seine neuen Antworten gelten, aber kehren sie etwas um, frage nach, was gilt.

## 2. Richtung

Ein bis zwei Dialoge zu diesen Themen, danach Freigabe im Wortlaut:

- Für wen genau ist es, in welcher Lage, mit welchem Vorwissen? „Alle“ ist keine Zielgruppe.
- Womit gewinnt es gegen das Naheliegende, und worauf verzichtet es dafür?
- Was soll es nie werden, auch wenn viele es wünschen?
- Zwei seiner Antworten, die kollidieren: Was gewinnt, und wo ist Schluss?

Jeder Satz der Richtung lehnt etwas ab, wozu jemand Vernünftiges Ja sagen würde. Stünde er genauso in einem fremden Projekt, streiche ihn. Details, Zahlen und Technik gehören in die Regeln.

## 3. Regeln, Bereich für Bereich

Die Reihenfolge ist FACH, ARCH, TECH, DATA, SEC, UX, PERF, QA, OPS, AGENT. Hol dir zu Beginn jedes Bereichs die Liste, auch wenn du sie zu kennen glaubst:

```bash
node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" init.py area FACH
```

1. **Fragen.** Kläre jeden Punkt unter „Klären“, der auf das Projekt zutreffen kann, in so vielen Dialogen wie nötig. Belegt das Repo eine Antwort, frage, ob sie so bleiben soll, statt offen zu fragen. Dann hake nach: Wo hört das auf? Was gilt im Grenzfall? Welche naheliegende Umgehung wäre auch verboten?
2. **Formulieren.** Schreibe die Regeln nach „Form einer Regel“, dazu die zutreffenden Standards.
3. **Freigeben.** Zeige die Regeln des Bereichs im Wortlaut als erste Frage des nächsten Dialogs, zusammen mit den ersten Fragen zum nächsten Bereich. Zuerst steht „Von mir ergänzt:“ mit den Nummern, die nicht vom Nutzer kommen, am Ende „Nicht geregelt:“ mit jedem Punkt der Liste, der entfällt, und dem Grund. Antworten: „Gilt so“, „Zu streng“, „Zu locker“, „Ändern, ich schreibe was“. Bei „Zu streng“ und „Zu locker“ frage, an welcher Stelle. Passt ein Bereich nicht in 1800 Zeichen, teile ihn auf zwei Fragen auf.
4. **Festhalten.** Schreibe Freigegebenes sofort nach `.yaah/draft/governance.md` und die Prüfungen nach `.yaah/draft/rules.json`. So übersteht das Interview eine Unterbrechung.

**Gute Fragen**

- Fälle statt Begriffe: „Ein Agent braucht für den PDF-Export ein Paket. Was darf er?“ Nimm Situationen, vor denen Agents in diesem Repo wirklich stehen werden.
- Zwei bis vier Antworten, die sich ausschließen und alle vertretbar sind. Die Beschreibung nennt den Preis. Was beides gelten kann, fragst du mit `multiSelect`. „Gute Qualität“ würde jeder nehmen und ist wertlos.
- Empfiehl keine Antwort. Deine Empfehlung wäre der Durchschnitt, vor dem die Governance schützt. Eigene Worte des Nutzers wiegen mehr als jede Auswahl.
- Lehnt der Nutzer alle Antworten ab, heißt das nicht „keine Regel“: Deine Antworten trafen den Punkt nicht. Frage anders.
- Was geklärt ist, auch nebenbei, fragst du nicht noch einmal.

**Form einer Regel**

```markdown
#### SEC-1: Server nur lokal
NIE lauscht der Server auf etwas anderem als 127.0.0.1. Auch nicht über Argument, Umgebungsvariable oder Container.
Prüfung: automatisch
```

- Sie enthält IMMER, NIE oder NUR und regelt genau eine Sache.
- Sie nennt Dateien, Namen, Versionen und Zahlen. Zwei Leser kommen bei jedem Diff zum selben Ja oder Nein. Wörter wie „möglichst“ oder „angemessen“ lehnt das Script ab.
- Sie schließt die naheliegenden Umgehungen aus: „Auch nicht …“.
- Braucht sie eine Ausnahme, steht sie abschließend in der Regel: „NUR `src/tokens.css` enthält Farbwerte“. Eine Ausnahme, die ein Agent selbst beurteilen müsste, ist keine.
- `Prüfung: automatisch`, sobald ein Teil davon maschinell erkennbar ist. `code-reviewer` nur, wenn es keinen Weg gibt.

**Prüfungen** stehen in `rules.json`, eine pro automatischer Regel. Arten lassen sich verbinden:

```json
{
  "TECH-2": { "packages": { "npm": { "astro": "7", "@astrojs/*": "*" }, "python": { "flask": "3" } } },
  "ARCH-1": {
    "semgrep": [{ "languages": ["typescript"], "pattern": "import $X from \"$M\"", "paths": { "include": ["/src/ui/**"] } }],
    "bad": { "src/ui/a.ts": "import db from \"../db\";" },
    "good": { "src/api/a.ts": "import db from \"../db\";" }
  },
  "SEC-3": { "absent": [".env", "*.pem"] },
  "QA-2": { "frozen": ["tests/referenz/*"] },
  "PERF-1": { "command": "npx lhci autorun" }
}
```

- `semgrep`: Regeln ohne `id`, `message` und `severity`. Für reinen Text `"languages": ["regex"]` mit `pattern-regex`, Einrückung darin als `[ \t]*`, denn `\s*` läuft über Zeilen. `bad` enthält jede Umgehung aus der Regel als eigenes Beispiel, `good` den erlaubten Weg und die Ausnahme. Die Pfade zählen dabei mit.
- `packages`: die vollständige Liste direkter Abhängigkeiten. `"7"` erlaubt 7.x, `"7.2"` nur 7.2.x, `"*"` jede Version. Alles andere ist ein Verstoß, auch `^7.2.0` bei `"7.2"` und jede Abhängigkeit aus Git, von einer URL oder über einen Alias.
- `absent`: Dateien, die es nicht geben darf. `frozen`: vorhandene Dateien, die kein Lauf ändert.
- `command`: ein Befehl des Projekts, dessen Exit-Code entscheidet. Er läuft vor Review und Abnahme.

## 4. Lückensuche

Du hast die Regeln geschrieben und siehst ihre Lücken nicht. Starte einen Agent (`subagent_type: Explore`, `model: opus`) mit diesem Auftrag:

> Lies `.yaah/draft/governance.md`, `.yaah/draft/rules.json` und den Code dieses Projekts. Du bist ein Agent, der jede Regel wörtlich einhält und trotzdem Schaden anrichtet. Finde: 1. Änderungen, die keine Regel verbietet und die der Text in Präambel, Grundprinzipien und Grenzen erkennbar nicht will. 2. Entscheidungen, vor denen typische Aufträge in diesem Projekt stehen und die keine Regel trifft. 3. Regeln, die zwei Leser bei demselben Diff verschieden auslegen. 4. Regeln, die sich widersprechen oder zusammen eine nötige Arbeit unmöglich machen. 5. Automatische Prüfungen, die weniger erkennen, als die Regel sagt. Nenne zu jedem Fund einen konkreten Diff aus diesem Projekt, höchstens zwölf, die schädlichsten zuerst. Was du nicht an einem Diff zeigen kannst, lässt du weg.

Prüfe jeden Fund selbst. Was die Antworten des Nutzers schon entscheiden, arbeitest du ein. Den Rest fragst du ihn, mit dem Diff als Fall. Starte danach einen neuen Agent mit demselben Auftrag. Schluss ist, wenn ein Durchgang keine Regel mehr ändert, spätestens nach dem dritten. Was dann noch offen ist, nennst du dem Nutzer.

## 5. Beweis

```bash
node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" rules.py prove
```

Das Script verlangt alle zehn Bereiche, prüft die Form und lässt jede semgrep-Prüfung gegen ihre Beispiele laufen. Behebe alles, was es meldet. Streiche dafür nie ein Beispiel aus `bad`. Erkennt keine Prüfung eine Umgehung, die sich auch nicht abdecken lässt, stelle die Regel auf `code-reviewer` um und sage es dem Nutzer.

Danach zeigt es, was der **vorhandene Code** schon verletzt. Sieh dir jede Fundstelle an. Ist der Code nach dem Wortlaut erlaubt, ist deine Prüfung zu grob: Nimm die Stelle als Beispiel in `good` auf und verbessere sie. Zu allen übrigen Regeln frage, was falsch ist: der Code, dann behebt ihn der erste Lauf vor allem anderen, oder die Regel, dann ändere sie.

## 6. Ratifizierung und Einrichtung

Der Entwurf hat diese Form:

```markdown
# Governance

## Präambel
Fließtext.

## Grundprinzipien

### 1. Name des Prinzips
Was es bedeutet.

Verwirft: was damit konkret ausgeschlossen ist.

## Wachstumsrichtungen
- Hin zu …

## Grenzen
- Nie …

## Spannungspaare
- X vor Y, aber nie auf Kosten von Z.
- X vor Y, um jeden Preis.

## Regeln
Jede gilt ausnahmslos. Was nur mit einem Verstoß ginge, wird nicht gebaut.

### FACH Fachliche Richtigkeit
#### FACH-1: Titel
IMMER …
Prüfung: automatisch

### UX UX, Design und Barrierefreiheit
Entfällt: Grund.

## Änderungen, ratifiziert am JJJJ-MM-TT
Nur ein Mensch, dem dieses Projekt gehört, ändert diesen Text. Agents ändern ihn nicht und schlagen keine Änderung vor. Hier steht immer die geltende Fassung, frühere stehen in der Git-Historie.
```

**Ratifizieren.** Schreibe den fertigen Entwurf wortgleich mit dem Werkzeug `Write` nach `.yaah/memory/governance.md`, nie über Bash. Ein Hook prüft die Form, danach zeigt Claude Code dem Nutzer den Text und fragt ihn. **Diese Zustimmung ist die Ratifizierung**, kündige sie in einem Satz so an. Lehnt er ab, ändere, was er nennt. Danach übernimmst du die Prüfungen:

```bash
node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" rules.py install
```

**Einrichten.** Frage mit `multiSelect` nach dem, was noch fehlt:

- Verankern: Der Verweis in `CLAUDE.md` oder `AGENTS.md` lässt die Governance auch ohne yaah gelten.
- Freigaben: Agents arbeiten ohne Rückfragen und führen eigenen Code aus. Gilt für alle, die das Projekt klonen. `git push`, Veröffentlichen und `rm` sind nicht dabei.
- Commit: nur die Dateien aus diesem Gespräch. Ist es kein Git-Repo, frage schon in Schritt 1 nach `git init`.

Der Verweis kommt in `CLAUDE.md`, sonst in `AGENTS.md`. Gibt es keine von beiden, lege `AGENTS.md` an. Steht er schon dort, lass ihn, wie er ist:

```markdown
## Governance

Es gilt @.yaah/memory/governance.md. Ihre nummerierten Regeln gelten ausnahmslos: Lies sie, bevor du Code schreibst. Ginge etwas nur mit einem Verstoß, lass diesen Teil weg und nenne die Nummer. Alles andere darin gibt die Richtung vor: Wähle unter den möglichen Wegen den, der ihr am besten dient. Ändere den Text nie und schlage keine Änderung vor.
```

Für die Freigaben hängst du im leeren Projekt den Stack an, `js`, `python` oder beide:

```bash
node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" init.py allow
```

Wird ein Befehl abgelehnt oder blockiert, umgehe das nicht. Nenne ihn dem Nutzer, damit er ihn mit `!` selbst ausführen kann.

Berichte zum Schluss: wie viele Regeln gelten, welche davon ein Script prüft und welche nur der `code-reviewer`, was offen blieb, welche Werkzeuge im Projekt fehlen. Andere offene Änderungen muss der Nutzer vor dem ersten Lauf selbst committen oder stashen. Nächster Schritt: `/yaah:plan <was gebaut werden soll>`.
