# user stories und product review

`stories.md` sagt, was gebaut wird und woran man erkennt, dass es fertig ist. Wie es gebaut wird, steht dort nicht.

## Form

```markdown
# Titel

## Ziel
Für wen, welches Problem, was danach besser ist.

## Stories

### S1: Titel
Als … möchte ich …, damit ….

- A1: Ein Kriterium, das man mit Ja oder Nein beantworten kann.
- A2: …

## Nicht enthalten
- Was naheliegt, aber nicht gebaut wird.
- SEC-1: Was der Auftrag verlangt, diese Regel aber verbietet.

## Governance
- Gelenkt: „Satz“ → was deshalb anders geplant ist als im Auftrag.
- Abweichung: „Satz“ → warum sich das Ziel sonst nicht erreichen lässt.
- Sonst: Keine Wirkung.

## Annahmen
- Was der Auftrag offen ließ, wie es entschieden wurde und warum. Sonst: Keine.
```

## Regeln

- Die Governance lenkt den Auftrag, sie stoppt ihn nie. Sein Ziel bleibt, sie bestimmt den Weg. Steht er quer zu ihr, suche zuerst einen anderen Weg zum selben Ziel. Gibt es keinen, kommt es darauf an, was im Weg steht:
  - Eine nummerierte Regel gilt ausnahmslos. Der Teil des Auftrags, der sie bräche, kommt mit ihrer Nummer unter „Nicht enthalten“, alles andere wird geplant.
  - Bei Grundprinzipien, Grenzen und Spannungspaaren nimm den Weg mit der kleinsten Abweichung und nenne sie unter „Governance“. Spätere Schritte ergänzen den Abschnitt.
- Der Auftrag ist die Grenze. Was er nicht verlangt, kommt unter „Nicht enthalten“ und nicht in eine Story.
- Die wichtigste Story steht zuerst. Jede ist für sich nützlich und prüfbar.
- Kriterien sind durchgehend nummeriert und beschreiben beobachtbares Verhalten, möglichst mit konkreter Eingabe und erwartetem Ergebnis. „Schnell“, „einfach“ oder „robust“ zählen nur mit einem Maß.
- Geh jede Regel der Governance einzeln durch. Berührt der Auftrag eine, deren Einhaltung man am Verhalten sieht, wird sie zu einem Kriterium mit Nummer und Messwert. Was er nicht berührt, bleibt weg.
- Zu jeder Story gehört, was bei falscher Eingabe, leerem Zustand oder Ausfall passiert, sofern es im echten Einsatz vorkommt. Absicherung gegen Fälle, die niemand auslöst, macht den Code nur länger.
- Ändert sich bestehendes Verhalten, steht dort, was gleich bleibt.
- Lässt der Auftrag etwas offen, entscheide im Sinn der Governance, sonst nach dem Muster des vorhandenen Codes, sonst für die einfachste Lösung. Halte es unter „Annahmen“ fest.
- Begriffe heißen so wie im Code und in der ganzen Datei gleich.

## Prüfung

1. Wird das Ziel des Auftrags erreicht? Steckt alles aus `request.md` in einer Story oder begründet unter „Nicht enthalten“? Kam etwas dazu, das niemand verlangt hat?
2. Ist jedes Kriterium ohne Rückfrage prüfbar, und würden zwei Entwickler dasselbe darunter verstehen?
3. Fehlen Rollen, Daten und ihre Regeln, Fehlerfälle, Grenzwerte, Berechtigungen oder gleichzeitige Änderungen, von denen das Ergebnis abhängt? Fehlt eine Regel der Governance, die der Auftrag berührt?
4. Widersprechen sich Stories, Kriterien oder Annahmen?
5. Bricht ein Kriterium eine nummerierte Regel der Governance? Das ist immer ein Befund. Folgt die Planung sonst ihrer Richtung, soweit das Ziel es zulässt, und ist jede Abweichung genannt? Dass ein Auftrag quer zur Richtung steht, ist allein kein Befund.
6. Schreibt ein Kriterium die technische Lösung vor, ohne dass der Auftrag es verlangt?
