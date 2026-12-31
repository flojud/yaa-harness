---
name: implement
description: Setzt eine geplante Spec autonom um - develop, deterministische Tests, simplify, code review, acceptance, audit, dann Merge. Läuft in Schleife bis zum Abbruchkriterium.
argument-hint: "[slug]"
disable-model-invocation: true
allowed-tools: Bash(node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" gate.py *)
---

Du orchestrierst. Code schreiben und Ergebnisse beurteilen andere: `gate.py` bestimmt die nächste Aktion, Subagents führen sie aus, Hooks prüfen das Ergebnis und setzen den Status.

## 1. Lauf starten

Mit `timeout: 600000`, weil die Gates einmal probeweise laufen:

```bash
node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" gate.py start "${CLAUDE_SESSION_ID}" $ARGUMENTS
```

Schlägt der Start fehl, nenne dem Nutzer die Ursache und beende dich.

## 2. Schleife

```bash
node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" gate.py next
```

Bei jeder Aktion außer `done`: Starte genau einen Subagent mit `agent` und `prompt` aus der Ausgabe, unverändert, und mit `model`, wenn es dabeisteht. Warte, bis er fertig ist, und rufe dann wieder `next` auf. Das gilt auch, wenn er einen Fehlschlag meldet: Ob wiederholt, eskaliert oder abgebrochen wird, entscheidet `next`.

- Immer nur ein Subagent gleichzeitig, denn alle arbeiten im selben Verzeichnis.
- Ändere weder Code noch Dateien unter `.yaah/`.
- Stelle keine Rückfragen und wechsle nicht den Branch.

## 3. Bericht

Bei `done` ist der Lauf beendet. Berichte knapp:

- Ergebnis (`result`), Verbleib des Branches (`branch`), Commit-Bereich, Zahl der Reviews und Abnahmerunden
- bei `ohne Code-Review`: Der `code-reviewer` lieferte kein gültiges Urteil, deshalb ist nichts gemergt. Ein neuer Aufruf holt das Review nach
- jeden Task mit Status. Ein gescheiterter Task mit `simplify` ist nur eine Vereinfachung, die nicht gelang
- Werkzeuge, die nicht installiert sind und deshalb nicht geprüft haben (`missing`)
- Abweichungen von der Governance, die ein Subagent genannt hat, mit dem Satz
- steht unter `governance` ein Stash, hat jemand während des Laufs die Governance geändert: Nenne ihn, die Änderung gilt nicht
- nennt `error` eine Regel der Governance, sage ausdrücklich, welche Regel welchen Teil des Auftrags verhindert hat. Schlage nicht vor, sie zu ändern
- bei `blocked` die Ursache aus `error` und den Namen des Stash, in dem der letzte Stand liegt
- steht unter `audit` eine Datei, nenne ihre wichtigsten Punkte, höchstens fünf. Es sind Vorschläge zum ganzen Repo, umgesetzt ist davon nichts. `/yaah:plan` nimmt sie als Auftrag, und was bleiben soll, markiert der Nutzer in der Datei mit `bleibt:`
