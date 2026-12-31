# AGENTS.md

Anleitung für Claude Code und andere Coding-Agents in diesem Repository.

## Projekt

**yaah** (Yet Another Agent Harness) ist ein Plugin für Spec-Driven Development mit Claude Code und OpenCode ab Version 2.

**Harness > Modell:** Klare Specs, harte Gates und sauberes Kontext-Management bringen mehr Qualität als ein Modell-Upgrade.

**Stand:** `/yaah:init`, `/yaah:plan` und `/yaah:implement` sind umgesetzt und an einem kleinen Python-Projekt echt durchgelaufen, samt Branch, Code-Review, Abnahme und Merge. Nur im Test liefen bisher: rote Gates, Eskalation, Befunde aus Review oder Abnahme, User Stories vom `product-owner`, die festen Regeln der Governance samt dem neuen Interview sowie `simplify`, `audit`, Checklisten und Stil-Gate. In OpenCode lief `implement` samt `simplify`, `audit` und Stil-Gate echt durch, `init` und `plan` nur mit nachgestellten Modellantworten.

```bash
python3 -B scripts/test_gate.py          # Tests, unter Windows python -X utf8 -B
node --test scripts/test_opencode.mjs    # Tests für opencode.mjs, beide laufen auch in .github/workflows/tests.yml
python3 -B scripts/detect.py <repo>       # zeigt an, welche Prüfungen laufen würden
python3 -B scripts/gate.py check          # führt sie aus, im Zielprojekt aufrufen
python3 -B scripts/rules.py check         # prüft die Regeln der Governance, im Zielprojekt aufrufen
python3 -B scripts/style.py js            # prüft den Stil geänderter Zeilen (js oder py), im Zielprojekt aufrufen
claude plugin validate --strict .        # Plugin prüfen
claude --plugin-dir <pfad-zu-diesem-repo>   # im Zielprojekt ausprobieren
```

## Architektur

Das Plugin bietet genau drei Commands: `/yaah:init`, `/yaah:plan` und `/yaah:implement`. Jeder steht für eine Phase mit eigener interner Abfolge:

| Phase | Ablauf |
| --- | --- |
| `init` | Prüfwerkzeuge installieren, Governance mit geprüften Regeln im Interview erstellen und ratifizieren, Freigaben eintragen |
| `plan` | `user stories` → `product review` → `architecture` → `tech review` → `planning` → `plan review` |
| `implement` | `develop` → deterministische Tests (Lint, Typecheck, Unit/Integration) → `simplify` → `code review` → `acceptance`, wiederholt bis zum Abbruchkriterium, dann `audit` und Merge |

Die Teilschritte sind interne Begriffe, keine Commands. Die Spec-Kit-Namen dienen nur dazu, die Vorlagen zu finden:

| yaah | Spec Kit | Modell |
| --- | --- | --- |
| `user stories` | `specify` | Opus |
| `product review` | `clarify` | Haiku |
| `architecture` | `plan` | Opus |
| `tech review` | `checklist` | Haiku |
| `planning` | `tasks` | Opus |
| `plan review` | `analyze` | Haiku |
| `develop` | `implement` | Sonnet, bei Eskalation Opus |
| `simplify`, `audit` | keine, nach [Ponytail](https://github.com/DietrichGebert/ponytail) | Opus |
| `code review` | keine, Regeln von [Open Code Review](https://github.com/alibaba/open-code-review) | Opus |
| `acceptance` | `converge` | Opus |

`plan` und `implement` sind bei uns immer Phasen, `planning` und `develop` Teilschritte.

**Nur `init` ist interaktiv.** `plan` und `implement` arbeiten nach dem Aufruf autonom und stellen keine Rückfragen.

**Subagents erledigen die Arbeit.** Die Hauptsession orchestriert und startet pro Task einen Subagent. Ein Skript, das `claude -p` aufruft, ist verworfen. Jede Rolle hat einen eigenen Agent: `product-owner` (Opus) schreibt die User Stories und nimmt am Ende ab, `architect` (Opus) schreibt Architektur und Tasks, `reviewer` (Haiku) prüft beides und liest nur, `developer` (Sonnet) setzt um, `simplifier` (Opus) sucht Überflüssiges, `code-reviewer` (Opus) prüft den Code. So nimmt niemand die eigene Architektur ab.

**Tech review prüft die Architektur** gegen Stories und Governance. Die Spec-Kit-Vorlage `checklist` prüft dagegen die Anforderungen, das übernimmt hier der `product review`.

**Zustand liegt nur im Git-Repo.** Governance, Specs, Decisions, Session-Memory und Task-Status sind versionierte Markdown- oder JSON-Dateien unter `.yaah/memory/`, jede Spec in einem eigenen Ordner `.yaah/memory/<slug>/` ohne Nummer. Sie sind die einzige Übergabe zwischen den Phasen: Jede Phase muss allein aus diesen Dateien starten können, ohne Chatverlauf. Datenbanken, Server und andere externe Abhängigkeiten sind ausgeschlossen.

**Gates sind deterministisch.** Ob ein Gate bestanden ist, entscheidet der Exit-Code eines Befehls, nicht die Einschätzung eines Modells. Welche Gates ein Repo braucht, erkennt `scripts/detect.py` aus Scripts, Configs, Abhängigkeiten und Dateien. Eine eigene Gate-Konfiguration gibt es nicht: Wer etwas anpassen will, ändert die Scripts oder Configs seines Projekts.

### Konventionen

`conventions/` gilt in jedem Projekt, ohne dass die Governance es regeln muss:

- **Stil als Gate:** Ohne eigenen Linter prüft `scripts/style.py` JavaScript und TypeScript mit `eslint.config.mjs` (Airbnb) und Python mit `ruff.toml` (PEP 8). Als eigener Linter zählen ESLint, Biome, ruff, flake8, ein Script `lint` oder das Ziel `lint`, wenn `make` die Gates stellt.
- **Nur geänderte Zeilen**, damit alter Code nichts rot macht. Umbenannte Dateien gelten nicht als neu, als generiert markierte zählen nicht.
- **Keine Ausnahmen per Kommentar.** `eslint-disable` und `# noqa` wirken nicht. Eine Regel gehört deshalb nur hinein, wenn sie nie richtigen Code trifft.
- **Checklisten** zu Tests, Sicherheit, Performance und Barrierefreiheit für das, was kein Gate erkennt. `gate.py` wählt sie nach Dateityp und legt sie `developer` und `code-reviewer` hin, `plan.py` hängt sie an die Anleitung für die `architecture`. Kurz halten, jeder Agent liest sie ganz.
- **Regelwerke:** `regulations.md` sagt zu DSGVO, BFSG, KI-Verordnung und zwölf weiteren, für wen sie gelten, seit wann und was sie im Produkt verlangen. Ob eines gilt, hängt am Betreiber und steht nie im Code. Deshalb klärt es `init` im Bereich FACH, und eine Regel nennt die geltenden beim Namen. `developer` und `code-reviewer` bekommen nur diese, die `architecture` alle, damit ein neuer Auslöser auffällt. Der Kopf nennt den Stand: Fristen ändern sich, prüfe sie vor jeder Änderung an der Quelle.
- **Einfachheit:** `architect` und `developer` gehen dieselben Stufen durch, von „nichts bauen“ bis „neue Abhängigkeit“. Jede neue Abhängigkeit oder Schicht ist in `architecture.md` begründet.

### `init`

`skills/init/SKILL.md` führt den Dialog, `init.py` und `rules.py` erledigen das Handwerk. Bis zur Ratifizierung liegt der Entwurf unter `.yaah/draft/`.

- **Der Maßstab ist Lückenlosigkeit, nicht Dauer.** Frühere Fassungen waren auf fünf Minuten gekürzt und lieferten nicht mehr als eine zweite `AGENTS.md`.
- **Freigabe je Bereich im Wortlaut**, denn lange Texte am Ende überfliegt der Nutzer. Was nicht von ihm kommt, steht ganz oben.
- **Fragen sind konkrete Fälle ohne Empfehlung** und laufen über `AskUserQuestion`: Eine Frage im Chat beendet den Zug.
- **Lücken sucht ein Agent mit leerem Gedächtnis.** Wer die Regeln schrieb, sieht sie nicht.
- **`install` und `allow` fehlen bewusst in `allowed-tools`**, damit Claude Code zusätzlich selbst fragt.
- **`defaultMode` setzt `init` nicht:** `auto` ist in Projekteinstellungen wirkungslos, jeder andere Wert würde die persönliche Einstellung des Nutzers überschreiben.

### Governance

Drift besteht aus lauter vertretbaren Entscheidungen. Eine Regeldatei, die ein Agent nur liest, verhindert sie nicht. Die Governance hat deshalb zwei Teile:

- **Richtung:** Präambel, Grundprinzipien mit „Verwirft: …“, Wachstumsrichtungen, Grenzen, Spannungspaare. Jeder Satz lehnt etwas ab und kommt ohne Details aus. Sie lenkt und bricht nie ab: Steht ein Auftrag quer zu ihr, bleibt sein Ziel, und der Agent nennt die kleinste Abweichung.
- **Regeln:** nummeriert (`SEC-1`), mit IMMER, NIE oder NUR, in zehn Bereichen. Sie gelten **ausnahmslos**. Was nur mit einem Verstoß ginge, kommt im Plan unter „Nicht enthalten“. Findet der `developer` in allen Versuchen keinen anderen Weg, bleibt nur dieser Task offen.

So werden die Regeln durchgesetzt:

- **Automatisch:** Die Prüfungen stehen in `.yaah/memory/rules.json`, das Format erklärt der Kopf von `scripts/rules.py`. Eine semgrep-Prüfung, die ihren Verstoß nicht erkennt, wird nicht übernommen. `# nosemgrep`, `.semgrepignore` und Testordner verstecken nichts. Kann eine Prüfung nicht laufen, ist das rot.
- **`code-reviewer`:** Review und Abnahme beantworten jede dieser Regeln einzeln, sonst lässt der Hook sie nicht enden. Auch die `architecture` führt jede Regel mit ihrer Nummer auf.
- **Nur ein Mensch ändert sie:** `Edit` und `Write` gehen nur in der Hauptsession und fragen dort immer den Nutzer. `rules.json` schreibt nur `rules.py install`. Was während eines Laufs über Bash geändert wird, landet vor den Gates im Stash. Außerhalb eines Laufs fängt der Hook Bash nicht ab.
- **Verankerung:** `CLAUDE.md` oder `AGENTS.md` des Zielprojekts importiert sie. So gilt sie auch in Sitzungen ohne yaah, dort aber ohne Gate.

### `plan`

`scripts/plan.py` ist die Zustandsmaschine. Es nimmt auch alle Hook-Ereignisse entgegen und reicht sie zuerst an `gate.py`.

- **`request.md` enthält den Auftrag wörtlich.** So läuft der Text nicht durch die Shell, und der `product review` kann die Stories daran messen.
- **Autor und `reviewer` arbeiten nach derselben Datei** in `skills/plan/`. Der Autor darf Befunde mit Grund ablehnen, der Bericht nennt sie.
- **Offenes entscheidet der Autor** im Sinn der Governance und schreibt es unter „Annahmen“.
- **Kein Code:** `product-owner` und `architect` schreiben mit `Edit` und `Write` nur unter `.yaah/memory/`.
- **Der Plan bleibt uncommittet**, damit der Nutzer ihn ändern kann. `implement` committet ihn beim Start.

### `implement`

`scripts/gate.py` ist die Zustandsmaschine, die Modelle liefern nur Arbeit zu. Der Hook `SubagentStop` führt die Gates aus und setzt den Status, der Hook `Stop` hält die Hauptsession am Laufen.

- **Zustand:** Während eines Laufs gilt `.git/yaah-run.json` und nicht `tasks.json`, damit kein Agent seinen Status selbst setzt. Für einen neuen Start reicht `tasks.json`.
- **Pflicht:** Ohne Tests ist jeder Task rot. Was vor dem Lauf rot ist, wird zum ersten Task. Ein einmal erkanntes Gate gilt bis zum Ende, auch wenn seine Config verschwindet. Nur `optional` markierte entfallen, wenn sie schon vorher rot sind.
- **Eskalation:** zwei Versuche mit Sonnet, zwei mit Opus, dann `blocked` mit dem letzten Stand im Stash. Unabhängige Tasks laufen weiter.
- **Simplify** läuft vor den Abschluss-Gates, damit sie und das Review den vereinfachten Code sehen. Scheitert eine Vereinfachung, hält das nichts auf.
- **Code review** prüft nur, was seit dem letzten Review dazukam. Die Regeln liefert `ocr delegate rule` ohne API-Key. Endet der letzte Durchgang ohne gültiges Urteil, wird nicht gemergt.
- **Zugangsdaten** sucht ein eigenes Gate nach jedem Task: Was einmal committet ist, bleibt in der Historie. Es nennt nur die Stelle, denn Fehlerausgaben landen in `tasks.json`. `.env`-Dateien sind für `yaah:`-Agents gesperrt, über Bash fängt das nichts ab.
- **Erzeugte Dateien:** Was die Gates selbst schreiben, ist rot, bis es in `.gitignore` steht oder mit `git add` aufgenommen ist. Ein Vergleich davor und danach reicht nicht, denn der `developer` lässt die Gates schon vorab laufen.
- **Eine Sitzung pro Lauf:** Wer in der letzten Stunde aktiv war, behält ihn. Danach übernimmt ihn jede neue Sitzung.
- **Audit** ändert keinen Code, es führt `.yaah/memory/audit.md` als Vorschlagsliste fort. Was der Nutzer dort mit `bleibt:` markiert, kommt nicht wieder.
- **Branch:** Gearbeitet wird auf `yaah/<slug>`, jeder Lauf endet auf dem Ausgangsbranch. Gemergt wird nur nach `abgenommen` und nur per Fast-Forward, gepusht nie.
- **Shell:** Gates sind für `sh` geschrieben. Unter Windows laufen sie in der Bash von Git, und ein Job-Objekt beendet sie samt allen Kindern, auch wenn Python abgeschossen wird.
- **Werkzeuge** des Projekts gehen vor. Eigene stehen in `package.json` und `requirements.in`, installiert werden sie von `scripts/install.py`: bei `init`, beim Sitzungsstart in Projekten mit `.yaah/` und vor jedem Lauf. Sie sind `devDependencies` und die Lockdatei heißt `tools-lock.json`. Warum und wie man sie erneuert, sagt der Kopf von `install.py`.

### OpenCode

`opencode.mjs` ist ein Adapter ohne eigene Logik für Gates oder Zustand: Er liest `skills/` und `agents/` und ruft dieselben Skripte auf. Was sich dort ändert, gilt in beiden Programmen.

- **`yaah_run` fährt die Schleife** aus `next`, Kind-Session und `plan.py hook`, denn Subagents laufen in OpenCode immer im Hintergrund und kein Hook hält sie auf. Der Adapter ersetzt dafür den Abschnitt „2. Schleife“ der Anleitung. Die Überschrift muss so bleiben, ein Test prüft das.
- **Modelle:** `agents/` und `gate.py` nennen `opus`, `sonnet` und `haiku`, denn Claude Code braucht diese Namen. Der Adapter übersetzt sie in die Stufen `complex`, `mid` und `low` der Option `models`. Ohne Eintrag gilt das Modell der Sitzung.
- **Aufsicht:** Ein `yaah:`-Agent arbeitet nur, solange `yaah_run` auf ihn wartet. Sonst liefe er nach einem Neustart am Gate vorbei, denn OpenCode setzt unterbrochene Sessions selbst fort.
- **Verbote** hängen an der Session des Kindes, denn Rechte am Agent überstimmt die Konfiguration des Nutzers. Pfade prüft der Hook `evaluate`.
- **Meldungen der Kinder** filtert der Hook `context` aus der Hauptsession. Ohne das weckte sie OpenCode auch direkt nach Esc.
- **`yaah_ratify`** ist der einzige Weg, die Governance zu schreiben. Geprüft, gezeigt und geschrieben wird derselbe Text aus dem Speicher.
- **Abbruch:** Nach Esc bleiben 5 Sekunden. Python bekommt SIGINT und beendet sein Gate selbst, denn das läuft in eigener Prozessgruppe und überlebt ein SIGKILL auf Python. Unter Windows gibt es kein SIGINT, dort endet Python sofort und das Gate mit ihm.

## Arbeitsweise

- Erst Struktur und Klarheit, dann Implementierung. Zeige bei neuen Strukturen zuerst den Verzeichnisbaum und warte auf das „Go“ des Nutzers.
- Dokumente sind knapp, technisch präzise und auf Deutsch.
- Vor jedem Release `version` in `.claude-plugin/plugin.json` und `package.json` erhöhen, sonst bekommen Nutzer das Update nicht. Claude Code holt es von `main`, OpenCode von npm: `npm publish` gehört also dazu. Dort heißt das Paket `@flojud/yaah`, denn `yaah` lehnt npm als zu ähnlich zu `yarn` ab. Ändert sich, was sie sehen oder brauchen, gehört es in die `README.md`.

## Windows-Fallstricke

- **Skripte startet `scripts/python.mjs`**, denn `python3` gibt es dort oft nicht. Hooks und Anleitungen rufen deshalb immer `node` auf. Ein Hook, der nicht startet, blockiert nichts.
- **UTF-8** gilt nur mit `-X utf8`. Wer ein Skript an `python.mjs` vorbei startet, gibt es mit.
- **Programme mit `shutil.which` suchen.** `subprocess` findet weder `npm.cmd` noch etwas aus einem eigenen `PATH`.
- **Pfade für Agents und Muster** mit `as_posix()`, sonst stehen `\` darin.
- **Versionierte Dateien** mit `newline="\n"` schreiben.

## Claude-Code-Fallstricke

Geprüft im Dezember 2026 mit Claude Code 2.1.358:

- **Plugin-Subagents ignorieren `hooks`, `permissionMode` und `mcpServers`** im Frontmatter. Hooks für Gates gehören in die `hooks/hooks.json` des Plugins.
- **Workflow-Skripte haben keinen Datei- oder Shell-Zugriff.** Befehle laufen dort nur über einen Agent.
- **Neue Commands als `skills/<name>/SKILL.md` anlegen.** Die Doku empfiehlt das gegenüber `commands/`.
- **`claude plugin validate --strict <plugin-ordner>`** prüft das Plugin. Eine `CLAUDE.md` im Plugin-Root lässt die Prüfung scheitern, eine `AGENTS.md` nicht.
- **Eine `CLAUDE.md` oder `CLAUDE.local.md` im Repo verdrängt diese Datei**, solange sie sie nicht mit `@AGENTS.md` importiert.

## OpenCode-Fallstricke

Geprüft im Dezember 2026 mit OpenCode 2.5.1 und 2.7.0:

- **Formulare und Freigaben aus Plugins** bleiben vor 2.7.0 unsichtbar, ihrem Ereignis fehlt der Ort.
- **GPT-5 und neuer** haben kein `edit` und `write`, nur `patch`. Alle drei fragen das Recht `edit` ab.
- **Konfiguration des Nutzers** steht hinter den Rechten eines Agents, und die letzte passende Regel gewinnt.
- **`@`-Verweise in `AGENTS.md`** löst OpenCode nicht auf.
- **Plugins aus npm und Git** kommen ohne `devDependencies` und ohne `package-lock.json` an. Aus Git braucht der Nutzer Zugriff auf GitHub über `git`, unter Windows scheitert das oft hinter einem Proxy.

## Referenzen

- [Agentic SDLC Handbook](https://danielmeppiel.github.io/agentic-sdlc-handbook/): Kapitel 7 zu Kosten und Modellwahl, Kapitel 16 zur Grenze zwischen deterministisch und probabilistisch.
- [Spec-Kit-Command-Templates](https://github.com/github/spec-kit/tree/main/templates/commands): Vorlage für die Teilschritte von `plan` und `implement`, Zuordnung in der Tabelle oben.
- [Agent Constitution](https://github.com/stefan-vatov/agentconstitution/tree/main/skills) (MIT, siehe `THIRD-PARTY.md`): `write-constitution` ist Vorlage für das Governance-Interview, `constitution-verify` für ihre Prüfung in der `acceptance`. `constitution-decide` passt als Vorlage für `architecture` in `plan`: erst Optionen an den Grenzen aussortieren, dann nach Richtung ordnen, dann frei wählen.
- [Plugin-Manifest-Referenz](https://code.claude.com/docs/en/plugins/manifest-reference)
- [OpenCode-Plugins](https://opencode.ai/docs/build/plugins/)
