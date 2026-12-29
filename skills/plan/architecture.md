# architecture und tech review

`architecture.md` legt fest, wie die Stories in dieses Projekt passen. Danach arbeiten mehrere Agents nacheinander, die nur dieses Dokument teilen.

## Form

```markdown
# Architektur

## Aufbau
Welche Dateien und Module entstehen oder sich ändern, ihre Aufgabe, Schnittstellen und Daten.

## Entscheidungen

### E1: Titel
Gewählt: … weil …

Verworfen: … weil …

## Regeln
- SEC-1: wie die Architektur sie einhält.
- Nicht berührt: UX-1, UX-2, …

## Tests
Wie die Kriterien geprüft werden und auf welcher Ebene.

## Annahmen
- Was offen war und wie es entschieden wurde. Sonst: Keine.
```

## Regeln

- Lies zuerst den betroffenen Code. Vorhandene Muster, Module und Abhängigkeiten gehen vor neuen.
- Eine Entscheidung ist, was andere Wege ausschließt: neue Abhängigkeit, Schnittstelle, Datenformat, Modulgrenze. Triff sie in dieser Reihenfolge:
  1. Sammle die echten Alternativen in dieser Reihenfolge: nichts bauen, Vorhandenes im Projekt, Standardbibliothek, Plattform (HTML, CSS, Datenbank, Framework), vorhandene Abhängigkeit, eigener Code, neue Abhängigkeit.
  2. Streiche jede, die eine Regel der Governance bricht, und nenne unter „Verworfen“ deren Nummer. Regeln gelten ausnahmslos: Bleibt keine Alternative übrig, geht dieser Teil des Auftrags nicht. Er wandert in `stories.md` mit der Nummer nach „Nicht enthalten“, seine Kriterien entfallen.
  3. Ordne den Rest nach Spannungspaaren und Grundprinzipien.
  4. Wähle unter den besten frei nach technischem Nutzen. Schweigt die Governance, erfinde keine Regel.
- Jede Regel der Governance steht mit ihrer Nummer unter „Regeln“, entweder mit dem Weg, wie sie eingehalten wird, oder unter „Nicht berührt“. Hat das Projekt keine Regeln, entfällt der Abschnitt.
- Gibt es nichts zu entscheiden, steht unter „Entscheidungen“ genau das.
- Nur was die Stories brauchen. Keine Vorsorge für später.
- Jede neue Abhängigkeit, Schicht, Schnittstelle oder Einstellung ist eine Entscheidung. „Gewählt“ nennt, was sie heute braucht, „Verworfen“ die einfachere Alternative und woran sie konkret scheitert. Scheitert sie nicht, nimm sie.
- Am Ende dieser Datei stehen Checklisten. Lege fest, was mehrere Tasks gleich lösen müssen, etwa wo die Berechtigung geprüft wird. Den Rest beachtet, wer den Code schreibt, also schreib sie nicht ab.
- Danach folgen Regelwerke. Es gelten die, die die Governance beim Namen nennt: Lege fest, wo umgesetzt wird, was sie „Im Produkt“ verlangen, soweit der Auftrag es berührt. Belegen Auftrag und Repo, dass durch die Änderung ein weiteres gilt, und verbietet keine Regel das, plane dessen Punkte mit ein und nenne es unter „Annahmen“ mit dem Auslöser. Der Nutzer entscheidet dann, ob es in die Governance gehört. Alle übrigen lässt du unerwähnt.
- Nenne Namen, Signaturen und Datenfelder, auf die sich mehrere Tasks verlassen.
- Zeigt sich ein Fehler in `stories.md`, korrigiere ihn dort.

## Prüfung

1. Lässt sich jedes Kriterium mit diesem Aufbau erfüllen und testen?
2. Hält der Aufbau jede Regel ein, die unter „Regeln“ steht, so wie es dort behauptet wird? Ist eine unter „Nicht berührt“ doch berührt? Ein Regelbruch ist immer ein Befund. Nutzt etwas, das eine Grenze oder ein Grundprinzip verwirft, obwohl es einen Weg in ihrer Richtung gäbe? Zitiere den Satz und nenne den Weg.
3. Stimmt, was über den vorhandenen Code behauptet wird? Sieh nach: Gibt es die genannten Dateien, Funktionen und Muster?
4. Ist etwas neu gebaut, das es im Projekt, in der Standardbibliothek oder in einer vorhandenen Abhängigkeit schon gibt? Ist etwas dabei, das keine Story braucht? Fehlt bei einer neuen Abhängigkeit oder Schicht der Grund, warum die einfachere Alternative scheitert?
5. Fehlt eine Festlegung, die zwei Tasks verschieden treffen könnten, etwa ein Name, Format oder Fehlerverhalten?
6. Bricht die Änderung bestehende Aufrufer, Daten oder Schnittstellen, ohne dass es dasteht?
7. Widerspricht eine Festlegung einem Punkt der Checklisten am Ende oder eines Regelwerks, das die Governance nennt? Dass ein Punkt nicht erwähnt ist, ist kein Befund. Ein Regelwerk, das die Governance nicht nennt, ist nur dann einer, wenn Auftrag oder Repo den Auslöser wörtlich belegen und er unter „Annahmen“ fehlt.
