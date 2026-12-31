# yaah – Yet Another Agent Harness

yaah ist ein Plugin für [Claude Code](https://claude.com/claude-code) und [OpenCode](https://opencode.ai) ab Version 2. Du legst einmal fest, was in deinem Projekt gilt. Danach beschreibst du ein Feature, und Agents planen es, bauen es, prüfen es und mergen es in deinen Branch, ohne Rückfragen.

**Harness > Modell:** Klare Specs, harte Gates und sauberer Kontext bringen mehr als das nächste größere Modell. Ob etwas fertig ist, entscheidet deshalb kein Agent, sondern der Exit-Code deiner Tests, Linter und Regeln.

> **Früher Stand.** Alle drei Phasen liefen in Claude Code an einem kleinen Python-Projekt echt durch. In OpenCode lief `implement` mit einem kleinen lokalen Modell (GPT-OSS 20B) an einem Mini-Task echt durch, `init` und `plan` bisher nur mit nachgestellten Modellantworten. Neuere Teile wie die geprüften Regeln in `plan` und `implement`, das Vereinfachen und die Checklisten sind bisher nur durch automatische Tests abgesichert, ebenso alles unter Windows.

## Die drei Befehle

| Befehl | Was passiert | Deine Rolle |
| --- | --- | --- |
| `/yaah:init` | Installiert Prüfwerkzeuge und hält im Interview fest, wohin dein Projekt will und welche Regeln ausnahmslos gelten | Du antwortest und gibst jede Regel frei |
| `/yaah:plan` | User Stories, Architektur und Tasks, jeder Schritt mit Review | Du liest den Plan und änderst ihn, wenn nötig |
| `/yaah:implement` | Setzt Task für Task um, mit Gates nach jedem Task, dann Code-Review, Abnahme und Merge | Keine |

## Installation

Du brauchst:

- macOS, Linux oder Windows. Auf Macs mit Intel-Chip fehlt semgrep und damit die Suche nach Sicherheitslücken und Zugangsdaten, denn es gibt dafür kein fertiges Paket
- Claude Code (getestet mit 2.1.358) oder OpenCode ab 2.5.1 (getestet mit 2.5.1 und 2.7.0)
- Git, Python 3.11 oder neuer und Node.js 22 (ab 22.18) oder ab 24, mit npm. Unter Windows [Git für Windows](https://git-scm.com/downloads/win) mit Git Bash, darin laufen die Prüfungen. Ubuntu und Debian brauchen zusätzlich das Paket `python3-venv`
- rund 600 MB Platz für die Prüfwerkzeuge

### Claude Code

```
/plugin marketplace add flojud/yaa-harness
/plugin install yaah@yaah
/reload-plugins
```

Aktualisieren und entfernen geht im Terminal:

```bash
claude plugin update yaah@yaah
claude plugin uninstall yaah@yaah
```

### OpenCode

Im Terminal, danach OpenCode neu starten:

```bash
opencode plugin add "@flojud/yaah@latest"
```

Mit `@latest` kommen Updates von selbst. Hast du yaah früher mit `github:flojud/yaa-harness` installiert, entferne diesen Eintrag aus `opencode.json`.

Die Befehle heißen genauso und arbeiten mit denselben Dateien, du kannst also zwischen beiden Programmen wechseln. Unterschiede:

- **`/yaah:init` braucht OpenCode 2.7.0.** Ältere Fassungen zeigen die Frage nicht an, mit der du die Governance ratifizierst. `/yaah:plan` und `/yaah:implement` laufen ab 2.5.1.
- **Modelle:** Alle Agents nehmen das Modell deiner Sitzung. Willst du sie aufteilen, ordne den drei Stufen in `opencode.json` Modelle zu, jede ist freiwillig. `complex` schreibt Pläne und urteilt, `mid` setzt um, `low` prüft die Planung. Scheitert `mid` zweimal an einem Task, übernimmt `complex`.

  ```json
  {
    "plugins": [
      {
        "package": "@flojud/yaah@latest",
        "options": { "models": { "complex": "anbieter/modell", "mid": "anbieter/modell", "low": "anbieter/modell" } }
      }
    ]
  }
  ```

- **Abbrechen:** Esc hält Agent und Prüfungen sofort an. Der Stand bleibt erhalten, `/yaah:implement` macht weiter.
- **Zusehen:** Die Agents stehen im Reiter „Subagents“, ihr Titel nennt Task und Versuch.

## Beispiel

Eine Rezepte-Website soll eine Einkaufsliste bekommen. Das Projekt ist ein Git-Repo mit mindestens einem Commit.

### 1. Regeln festlegen, einmal pro Projekt

```
/yaah:init
```

Das Interview ist gründlich, plane dafür Ruhe ein. Du kannst es unterbrechen und später fortsetzen. Heraus kommen Regeln wie diese:

```markdown
#### DATA-1: Keine fremden Server
NIE lädt die Website etwas von einem fremden Server. Auch keine Schriften, Karten oder Analyse.
Prüfung: automatisch
```

Was sich automatisch prüfen lässt, läuft ab jetzt nach jedem Task oder vor der Abnahme. Den Rest beantwortet das Code-Review Regel für Regel.

### 2. Feature planen

```
/yaah:plan Wer kocht, soll die Zutaten eines Rezepts mit in den Supermarkt nehmen können.
Auf jeder Rezeptseite gibt es dafür den Knopf „Auf die Einkaufsliste“. Die Liste fasst
gleiche Zutaten aus mehreren Rezepten zusammen und lässt sich abhaken. Sie ist nach dem
Neuladen noch da, ohne Konto. Nicht dabei: Listen teilen und Einheiten umrechnen.
```

Ein guter Auftrag sagt, **für wen** es ist, **was** man danach tun kann und was **nicht** dazugehört. Den technischen Weg wählt der Architekt, außer er ist dir wichtig: Dann schreib ihn dazu.

Der Plan liegt danach als Text in deinem Repo:

```
.yaah/memory/
├── governance.md          Richtung und Regeln aus /yaah:init
├── rules.json             die automatischen Prüfungen dazu
└── einkaufsliste/
    ├── request.md         dein Auftrag, wörtlich
    ├── stories.md         User Stories mit prüfbaren Kriterien
    ├── architecture.md    Aufbau und Entscheidungen
    └── tasks.json         Tasks mit Status
```

Lies vor allem, was unter „Annahmen“ und „Nicht enthalten“ steht: Dort haben Agents für dich entschieden.

### 3. Umsetzen lassen

```
/yaah:implement
```

Gearbeitet wird auf dem Branch `yaah/einkaufsliste`. Am Ende steht eines von vier Ergebnissen:

- **abgenommen:** Alles ist geprüft und in deinen Branch gemergt. Nur wenn der sich während des Laufs verändert hat, mergst du selbst.
- **nicht abgenommen:** Der Abnahme fehlt nach drei Runden noch etwas. Der Branch bleibt liegen.
- **ohne Code-Review:** Der Prüfer kam zu keinem gültigen Urteil. Der Branch bleibt liegen, ein neuer Aufruf holt das Review nach.
- **unvollständig:** Einzelne Tasks sind gescheitert, der Bericht nennt den Grund. Der Branch bleibt liegen.

Ein neuer Aufruf setzt einen liegen gebliebenen Branch fort. Willst du mittendrin abbrechen, sag es Claude, in OpenCode reicht Esc.

## Was geprüft wird

yaah erkennt selbst, was zu deinem Projekt passt, und bevorzugt deine eigenen Scripts und Configs:

- **Nach jedem Task:** Linter, Formatierung, Typen, Tests, Zugangsdaten im Code und deine Regeln. Ohne eigenen Linter gilt für geänderte Zeilen der Airbnb Style Guide (JavaScript, TypeScript) oder PEP 8 (Python).
- **Vor Review und Abnahme:** Build, End-to-End-Tests, Lücken in Abhängigkeiten und Sicherheitslücken im Code.

JavaScript, TypeScript und Python erkennt yaah direkt, andere Sprachen über ein `Makefile` mit Zielen wie `lint`, `test` und `build`. **Ohne Tests ist jeder Task rot.** Hat dein Projekt noch keine, legt der erste Task sie an.

## Gut zu wissen

- **Sauber starten:** `/yaah:implement` verlangt, dass du eigene Änderungen vorher committest oder stashst.
- **Freigaben in Claude Code:** `/yaah:init` bietet an, übliche Befehle in `.claude/settings.json` freizugeben, damit Agents nicht bei jedem nachfragen. Sie führen dann eigenen Code auf deinem Rechner aus. `git push`, Veröffentlichen und `rm` sind nicht dabei.
- **Eine Sitzung pro Lauf:** Startest du `/yaah:implement` in einem zweiten Fenster, während im ersten noch ein Lauf arbeitet, lehnt yaah ab.
- **Kein Push:** yaah committet und mergt nur lokal.
- **Verbrauch:** Ein Lauf startet viele Agents, mehrere davon mit Opus. Fang mit einem kleinen Feature an.
- **Netz:** semgrep lädt seine Regeln, und die Audits fragen Paketnamen und Versionen bei npm und PyPI ab. Eigene Server hat yaah nicht.
- **Sprache:** Interview, Dokumente und Berichte sind auf Deutsch.

## Mitentwickeln

Wie du yaah aufsetzt, testest und Änderungen einreichst, steht in [CONTRIBUTING.md](.github/CONTRIBUTING.md), Aufbau und Entscheidungen in [AGENTS.md](AGENTS.md). Sicherheitslücken meldest du bitte [privat](.github/SECURITY.md).

## Lizenz

[MIT](LICENSE.md). Übernommene Quellen und ihre Lizenzen stehen in [THIRD-PARTY.md](THIRD-PARTY.md).
