# Bereiche der Regeln

`init.py area <KÜRZEL>` gibt einen Bereich aus. „Klären“ entscheidet nur der Nutzer. „Standard“ setzt du selbst, sofern die Zeile auf das Projekt zutrifft und keine Antwort dagegen spricht. „Prüfung“ nennt Ideen für rules.json.

## FACH

Klären:
- Welches Ergebnis darf nie falsch sein, und welcher Schaden entsteht sonst?
- Was ist die Referenz: Gesetz, Norm, Datenquelle, Vergleichsrechner, Fachperson? Wer gewinnt, wenn zwei sich widersprechen?
- Was passiert außerhalb des abgedeckten Falls: ablehnen, schätzen und kennzeichnen, weiterleiten?
- Welche Aussagen macht das Produkt nie, etwa Rechts-, Steuer- oder Gesundheitsrat?
- Rundung, Einheiten, Währung, Zeitzone, Stichtag: Welche Regel gilt überall?
- Welche Begriffe haben hier genau eine Bedeutung?
- Welche Regelwerke gelten? Alle, die yaah kennt, stehen am Ende. Frage nach Tatsachen, nie nach dem Gesetz: Betreibt es jemand privat oder geschäftlich? Für Verbraucher, Firmen oder Behörden? In welcher Branche, mit wie vielen Beschäftigten, welchem Umsatz und welcher Bilanzsumme? Wird es ausgeliefert oder nur als Webdienst betrieben? Speichert es Inhalte fremder Nutzer, nutzt es KI, liest es Geräte aus? Leite daraus ab, was gilt, und zeige es mit dem Grund. Bleibt eines unklar, sage das und behandle es als geltend, bis der Nutzer es geklärt hat.

Standard:
- Rechnet es mit Geld, dann nie mit Gleitkommazahlen.
- Jede berechnete Größe ist gegen mindestens ein Beispiel aus der Referenz getestet. Fachwerte wie Sätze und Grenzen stehen an genau einer Stelle, mit Quelle und Stand.
- Eine Regel nennt alle geltenden Regelwerke und nur diese, mit dem Namen aus der Überschrift: „IMMER hält das Produkt ein, was yaah zu DSGVO, TDDDG und BFSG unter „Im Produkt“ verlangt. NIE baut ein Agent etwas, durch das ein weiteres Regelwerk gilt, etwa eine Kommentarfunktion oder einen KI-Chat.“ `developer` und `code-reviewer` bekommen genau die genannten zu lesen. Gilt keines, steht dort nur der zweite Satz.
- Was ein geltendes Regelwerk im Produkt verlangt und einen Wert braucht, etwa eine Löschfrist, wird in DATA, SEC, UX oder OPS eine eigene Regel. Was unter „Beim Nutzer“ steht, nennst du ihm am Ende von `init` als Liste.

Prüfung: `frozen` für Referenzdaten und ihre Tests, `semgrep` gegen `float` in Geldbeträgen und gegen Fachwerte außerhalb der einen Datei.

## ARCH

Klären:
- Welche Teile gibt es, und wer darf wen importieren oder aufrufen? Wo liegt die Fachlogik, wo nie?
- Wo entsteht und liegt Zustand: Server, Browser, Datenbank, Datei?
- Welche Schnittstellen gibt es nach außen und innen, in welchem Stil, für wen? Was gilt bei Änderungen?
- Für wie viele Nutzer, Anfragen und Daten wird gebaut? Was wird dafür bewusst nicht gebaut?
- Wie werden Fehler gemeldet: Ausnahme, Rückgabewert, Fehlerformat der Schnittstelle?
- Darf ein Agent neue Ordner, Module oder Dienste anlegen, und wohin gehören sie?

Standard:
- Eingaben werden dort geprüft, wo sie ins System kommen. Keine zirkulären Importe.
- Eine veröffentlichte Schnittstelle ändert sich nur mit neuer Version.

Prüfung: `semgrep` mit `paths` für verbotene Importe je Ordner und für Netz- oder Datenbankzugriffe außerhalb ihrer Schicht.

## TECH

Klären:
- Sprache, Laufzeit, Framework, Datenbank, Oberfläche, Styling, Tests, Paketmanager, Linter: je Name und Version. Was davon steht fest, was soll weg?
- Ist die Liste der direkten Abhängigkeiten geschlossen? Darf ein Agent für Entwicklungswerkzeuge mehr als für Laufzeitpakete?
- Welche Technologie ist ausdrücklich verboten, obwohl sie naheliegt?
- Welche externen Dienste und SDKs sind erlaubt?
- Welche Lizenzen sind ausgeschlossen?

Standard:
- NUR ein Paketmanager, sein Lockfile ist versioniert.
- Zu jedem Teil des Projekts gehört ein Testwerkzeug, denn ohne Tests ist jeder Task rot.
- Der Code-Stil braucht keine Regel. Hat das Projekt einen Linter, läuft der. Sonst prüft yaah geänderte Zeilen selbst: JavaScript und TypeScript nach dem Airbnb Style Guide, Python nach PEP 8.

Versionen stehen in Manifest, Lockfile oder Dockerfile: `requires-python = ">=3.11"` heißt „ab 3.11“, auch wenn auf diesem Rechner 3.13 läuft. Bei 0.x zählt die zweite Stelle mit. Nennt das Projekt keine, frage den Paketmanager nach der aktuellen stabilen, etwa mit `npm view next version`. Nimm sie nie aus dem Gedächtnis.

Prüfung: `packages` mit allen direkten Abhängigkeiten, auch denen für die Entwicklung. `absent` für Lockfiles und Configs fremder Werkzeuge.

## DATA

Klären:
- Welche personenbezogenen Daten entstehen, Feld für Feld? Welche davon sind verzichtbar?
- Wo liegen sie, wie lange, wer löscht sie und wodurch?
- Welcher Dienst bekommt welche Daten? Ausdrücklich fragen: Sprachmodelle, Fehlerberichte, Analyse, E-Mail, Schriften und Skripte von fremden Servern.
- Gibt es Tracking oder Cookies, und wofür?
- Welche Daten dürfen in Logs, Tests und Beispiele?
- Darf eine Migration Daten löschen oder umschreiben? Wer gibt das frei?

Standard:
- Nur Daten, die eine Funktion braucht. Echte Personendaten nie in Tests, Beispielen, Logs oder Git.
- Personenbezogene Daten anderer: Löschfrist, Auskunft, Export und Löschung sind möglich. Vertrag zur Auftragsverarbeitung mit jedem Dienst, der sie bekommt. Datenschutzerklärung nennt alle Dienste.
- Vor der Einwilligung läuft nichts, was nicht unbedingt nötig ist. Ablehnen ist so leicht wie Zustimmen.

Prüfung: `semgrep` gegen Netzaufrufe außerhalb der erlaubten Stelle, gegen fremde Hosts in Vorlagen und gegen Personendaten in Log-Aufrufen.

## SEC

Klären:
- Welcher Schaden wäre der schlimmste, und wer könnte ihn auslösen?
- Wer darf hinein und wie: ohne Login, Passwort mit zweitem Faktor, OAuth, Passkey? Welche Rollen gibt es, und was darf jede?
- Von wo ist das System erreichbar: nur lokal, internes Netz, Internet?
- Wo liegen Zugangsdaten, und wer kommt heran?
- Dürfen Nutzer Dateien hochladen, Text mit Formatierung eingeben oder Adressen angeben, die der Server aufruft?
- Was gilt bei Missbrauch: Begrenzung der Anfragen, Sperre, Meldung?

Standard:
- Zugangsdaten nie in Git, Logs oder im Browser. Bekannte Sicherheitslücken werden geschlossen, auch wenn das eine neue Hauptversion kostet.
- Text wird nie als Code oder Shell-Befehl ausgeführt. SQL nur mit Parametern. Ausgaben gegen XSS maskiert.
- Im Netz: nur HTTPS. Rechte prüft der Server bei jeder Anfrage. Sicherheits-Header samt Content-Security-Policy.
- Login: fertige, geprüfte Lösung. Passwörter nur gehasht. Sitzungen laufen ab, Cookies sind `HttpOnly`, `Secure` und `SameSite`.

Prüfung: `semgrep` gegen `eval`, `shell=True`, `innerHTML`, zusammengesetztes SQL und fremde Bind-Adressen. `absent` für `.env` und Schlüsseldateien.

## UX

Ohne Oberfläche gilt der Bereich für Befehle, Ausgaben und Fehlermeldungen.

Klären:
- Welches Gerät zuerst, welche Breiten müssen funktionieren?
- Wie viel weiß der Nutzer, in welcher Lage ist er, welches Ziel erreicht er in wie vielen Schritten?
- Welches Designsystem, welche Farben, Schriften und Abstände? Darf ein Agent neue Komponenten oder Werte erfinden?
- Haltung: ruhig, dicht, verspielt? Was kommt nie vor, etwa Pop-ups, Animationen, Emojis, Verläufe?
- Sprache und Anrede. Gibt es mehrere Sprachen?
- Was sieht der Nutzer beim Laden, ohne Daten, bei Fehlern und ohne Netz?

Standard:
- WCAG 2.2 AA: vollständig per Tastatur bedienbar, sichtbarer Fokus, Kontrast mindestens 4,5:1, Beschriftung an jedem Feld, Farbe nie als einziges Signal.
- Responsive ab 320 px ohne seitliches Scrollen, für Handys zuerst. Klickflächen mindestens 24 × 24 px.
- Farben, Schriften und Abstände nur aus den Design-Tokens. Fehlermeldungen sagen, was zu tun ist.
- Keine Tricks: nichts vorausgewählt, was dem Nutzer schadet, keine versteckten Kosten.

Prüfung: `semgrep` gegen Farbwerte außerhalb der Token-Datei, gegen verbotene Anrede und Elemente. `command` für axe oder Playwright.

## PERF

Klären:
- Welche Handlung muss sich sofort anfühlen, und ab wann ist sie zu langsam? Zahl, Datenmenge und Gerät gehören dazu.
- Wie groß werden die Daten im schlimmsten echten Fall?
- Was wird geopfert, wenn Tempo gegen Funktion, Genauigkeit oder Aussehen steht?
- Gibt es Grenzen für Speicher, Paketgröße oder Kosten pro Aufruf?

Standard:
- Web: LCP bis 2,5 s, INP bis 200 ms, CLS bis 0,1. Bilder haben Maße und ein passendes Format.
- Server: keine Datenbankabfrage in einer Schleife. Listen sind begrenzt. Jeder Netzaufruf hat ein Zeitlimit.

Prüfung: `command` für Lighthouse CI, Größenlimits oder einen Benchmark mit fester Schwelle. `semgrep` gegen Netzaufrufe ohne Zeitlimit. Eine Zahl ohne Messung prüft der code-reviewer, das ist schwächer. Biete an, dass der erste Auftrag die Messung einrichtet.

## QA

Klären:
- Was muss immer getestet sein, was ausdrücklich nicht? Welche Ebene zählt: Einheit, Integration, Browser?
- Gibt es eine Mindestabdeckung, und für welche Ordner?
- Dürfen Tests Netz, Uhrzeit oder echte Dienste nutzen? Was wird nachgebaut, was nie?
- Welche vorhandenen Tests, Schwellen und Configs darf kein Agent ändern?
- Sprache von Code, Kommentaren und Dokumentation. Wann ist ein Kommentar erlaubt?
- Grenzen für Datei- und Funktionslänge, Umgang mit TODO und totem Code?

Standard:
- Neues Verhalten hat einen Test, ein behobener Fehler einen, der ihn vorher zeigt.
- Tests, Schwellen und Regeln werden nie abgeschwächt, übersprungen oder stummgeschaltet.
- Fehler werden nie still verschluckt.

Prüfung: `semgrep` gegen `skip`, `only`, `noqa`, `eslint-disable`, `@ts-ignore` und leere `except`- oder `catch`-Blöcke. `frozen` für Referenztests und Linter-Configs.

## OPS

Klären:
- Wo läuft es, welche Umgebungen gibt es, was darf es kosten?
- Wie wird veröffentlicht, wer löst es aus, wie geht es zurück?
- Wer bemerkt einen Fehler und wodurch, etwa Sentry? Was wird gemessen und womit, etwa Matomo oder Plausible?
- Was wird gesichert, wie oft, und wurde das Einspielen geprobt?
- Wer pflegt das Projekt? Wann kommen Updates und neue Hauptversionen?
- Welche Dokumentation muss mit dem Code aktuell bleiben?

Standard:
- Öffentlich betrieben: Veröffentlicht wird NUR über CI nach grünen Tests. Fehler werden automatisch gemeldet, ohne personenbezogene Daten. Es gibt ein geprobtes Backup.
- Konfiguration kommt aus der Umgebung, jede Variable steht in einer Beispieldatei ohne echten Wert.

Prüfung: `frozen` für Deployment- und CI-Dateien, `semgrep` gegen feste Hosts und Pfade.

## AGENT

Klären:
- Was hat ein Agent hier oder in einem anderen Projekt schon falsch gemacht, das nie wieder passieren darf?
- Welche Dateien und Ordner fasst kein Agent an?
- Darf ein Agent aufräumen, umbenennen oder umbauen, was nicht zum Task gehört?
- Was löst er nie aus: Mails, Zahlungen, Veröffentlichung, Änderungen an echten Daten?
- Wann ist eine Lösung zu groß? Neue Abstraktion, neue Datei, neue Einstellung: ab wann erlaubt?
- Was tut er, wenn zwei Wege gleich gut sind?

Standard:
- Nur Änderungen, die der Task braucht. Vorhandenes geht vor Neuem.
- Erzeugte Dateien werden nie von Hand geändert.

Prüfung: `frozen` für gesperrte Dateien, `absent` für Dateien, die Agents gern hinterlassen.
