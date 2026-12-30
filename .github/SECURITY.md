# Sicherheit

## Unterstützte Version

Korrekturen gibt es nur für die neueste Version auf `main`.

## Eine Lücke melden

Bitte nicht als Issue, sondern über die [private Meldung](https://github.com/flojud/yaa-harness/security/advisories/new) auf GitHub. Sie ist nur für dich und das Projekt sichtbar.

Hilfreich sind:

- Version von yaah und von Claude Code oder OpenCode
- Schritte, mit denen sich die Lücke zeigen lässt
- was jemand damit erreichen könnte

Entferne vorher Zugangsdaten und private Inhalte aus Ausgaben. Eine feste Antwortfrist gibt es nicht, das Projekt entsteht nebenbei. Veröffentliche die Lücke bitte erst, wenn eine korrigierte Version erschienen ist.

## Was dazugehört

- Ein Projekt, ein Auftrag oder eine Datei bringt yaah dazu, Befehle auszuführen, die nicht zu seinen Prüfungen gehören.
- Ein Agent ändert die Governance oder ihre Prüfungen, ohne dass du zustimmst.
- Rote Gates gelten als bestanden, oder ungeprüfter Code wird gemergt.
- Zugangsdaten landen in Commits, Berichten oder bei Dritten.
- Die Installation der Prüfwerkzeuge lädt etwas anderes als das, was in den Lockdateien steht.

## Bekannte Grenzen

Das ist so gebaut und keine Lücke:

- yaah führt den Code deines Projekts aus, etwa seine Tests und Scripts. Nutze es nur in Projekten, denen du vertraust.
- Agents mit Shell können Dateien an den Pfadsperren vorbei lesen und ändern. Änderungen an der Governance landen während eines Laufs im Stash, außerhalb eines Laufs fängt sie nichts ab.
