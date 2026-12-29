# planning und plan review

`tasks.json` zerlegt die Arbeit. Jeden Task setzt ein eigener Agent mit leerem Gedächtnis um. Er kennt nur seinen Task, `stories.md`, `architecture.md`, die Governance und den Code.

## Form

```json
{
  "tasks": [
    {
      "id": "T1",
      "title": "Kurz, wird zur Commit-Nachricht",
      "description": "Was entsteht oder sich ändert, in welchen Dateien, welche Tests dazugehören und wann es fertig ist",
      "covers": ["A1", "A3"],
      "depends_on": []
    }
  ]
}
```

`covers` nennt die Kriterien aus `stories.md`, zu denen der Task beiträgt. Jedes Kriterium steht in mindestens einem Task. Reine Vorarbeit hat eine leere Liste.

## Regeln

- Nach jedem Task laufen Lint, Typprüfung und alle Tests, danach wird committet. Jeder Task muss das Projekt also lauffähig und grün hinterlassen. Code und seine Tests gehören in denselben Task.
- Hat das Projekt noch keine Tests, legt der erste Task sie an. Ohne sie ist jeder Task rot.
- Schneide entlang der Stories: lieber ein dünner Durchstich, der etwas kann, als erst alle Daten, dann alle Logik, dann die Oberfläche.
- Ein Task ist so groß, dass ein Agent ihn in einem Zug schafft: eine Sache, wenige Dateien. Kleinteiliger als nötig kostet nur.
- `depends_on` nennt nur echte Voraussetzungen. Scheitert ein Task, werden alle abhängigen übersprungen.
- Verweise auf `stories.md` und `architecture.md`, statt sie abzuschreiben.

## Prüfung

1. Erfüllen die Tasks zusammen jedes Kriterium wirklich, nicht nur laut `covers`?
2. Kann ein Agent jeden Task ohne Rückfrage umsetzen? Sind Dateien, Verhalten und Tests klar?
3. Bleibt das Projekt nach jedem einzelnen Task grün, oder braucht einer etwas, das erst später kommt?
4. Fehlt eine Abhängigkeit, oder ist eine unnötig?
5. Passt jeder Task zu `architecture.md`, mit denselben Namen und Schnittstellen?
6. Gibt es Tasks, die nichts zu Auftrag oder Kriterien beitragen, zu groß sind oder sich überschneiden?
