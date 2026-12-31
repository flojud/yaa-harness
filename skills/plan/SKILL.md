---
name: plan
description: Plant autonom, was gebaut werden soll - user stories, architecture und planning, jeweils mit Review. Ergebnis sind die Dateien, aus denen /yaah:implement startet.
argument-hint: "<was gebaut werden soll>"
disable-model-invocation: true
allowed-tools: Bash(node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" plan.py *), Edit(.yaah/memory/**)
---

Du orchestrierst. Schreiben und prüfen andere: `plan.py` bestimmt die nächste Aktion, Subagents führen sie aus, Hooks prüfen das Ergebnis.

## Auftrag

$ARGUMENTS

## 1. Planung starten

Steht oben ein Auftrag, wähle einen kurzen, sprechenden Slug aus Kleinbuchstaben, Ziffern und Bindestrichen, der unter `.yaah/memory/` noch nicht vorkommt. Schreibe den Auftrag mit `Write` wörtlich nach `.yaah/memory/<slug>/request.md`: nichts deuten, kürzen oder ergänzen. Hat der Nutzer vorher im Gespräch etwas festgelegt, das dazugehört, hänge es unter `## Aus dem Gespräch` an.

```bash
node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" plan.py start "${CLAUDE_SESSION_ID}" <slug>
```

Ohne Auftrag lässt du den Slug weg, dann geht die unterbrochene Planung weiter. Schlägt der Start fehl, nenne dem Nutzer die Ursache und beende dich.

## 2. Schleife

```bash
node "${CLAUDE_PLUGIN_ROOT}/scripts/python.mjs" plan.py next
```

Starte genau einen Subagent mit `agent` und `prompt` aus der Ausgabe, unverändert. Warte, bis er fertig ist, und rufe dann wieder `next` auf, bis `action` `done` ist. Das gilt auch, wenn er einen Fehlschlag meldet.

- Ändere nach dem Start keine Datei und schreibe selbst nichts am Plan.
- Stelle keine Rückfragen.

## 3. Bericht

Je nach `result`:

- `geplant`: Fasse in wenigen Sätzen zusammen, was gebaut wird. Zeige danach, wie die Governance den Auftrag gelenkt hat (`governance`). Wird etwas anderes gebaut als wörtlich verlangt, sage das ausdrücklich. Es folgen die Annahmen (`assumptions`), denn hier haben Agents für den Nutzer entschieden, was nicht enthalten ist (`excluded`), abgelehnte Befunde (`rejected`) und die Tasks. Der Plan liegt uncommittet in `.yaah/memory/<slug>/` und lässt sich dort noch ändern. Nächster Schritt: `/yaah:implement <slug>`, das ihn beim Start committet.
- `gescheitert`: Nenne die Ursache aus `error`. `/yaah:plan` ohne Auftrag setzt an dieser Stelle fort.
