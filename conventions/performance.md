# Performance

Ein Befund zählt nur mit einer Menge oder Lage, in der es wirklich langsam wird.

Überall:
- Keine Abfrage pro Element einer Liste, sondern eine für alle. Abfragen holen nur nötige Felder und haben eine Obergrenze oder Seiten.
- Neue Filter und Sortierungen auf großen Tabellen haben einen Index.
- Unabhängiges Warten läuft gleichzeitig, mit Obergrenze. Fremde Aufrufe haben ein Zeitlimit.
- Caches, Listen und Warteschlangen im Speicher haben eine Grenze. Große Dateien laufen als Strom.
- Timer, Listener, Verbindungen und Abos werden wieder geschlossen.

Im Browser, Ziel LCP bis 2,5 s, INP bis 200 ms, CLS bis 0,1:
- Der Hauptinhalt kommt fertig vom Server, nicht erst durch einen Abruf nach dem Laden.
- Das größte Bild oben lädt sofort und mit Vorrang (`fetchpriority="high"`), Bilder weiter unten mit `loading="lazy"`.
- Bilder haben Maße, passende Größen (`srcset`) und AVIF oder WebP. Nachgeladenes hat reservierten Platz.
- Skripte im Kopf mit `defer`, `async` oder `type="module"`. Schriften mit `font-display` und nur mit nötigen Zeichen.
- Nur was Bedienung braucht, läuft im Client: `"use client"` so weit unten wie möglich. Seiten und schwere Teile werden erst bei Bedarf geladen.
- Keine große Bibliothek für eine kleine Aufgabe, keine Sammelimporte, die ein ganzes Paket ziehen.
- Listen haben stabile Schlüssel, sehr lange zeigen nur den sichtbaren Teil.
- Animiert werden nur `transform` und `opacity`. Lange Rechnungen blockieren keine Eingabe.
