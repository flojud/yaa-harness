# Sicherheit

semgrep und die Audits finden Muster. Diese Fragen beantworten sie nicht.

Zugriff:
- Jeder Endpunkt, jede Server Action und jeder Job prüft selbst Anmeldung und Berechtigung. Eine Prüfung im Client oder nur in der Middleware zählt nicht.
- Wird etwas über eine ID aus der Anfrage geladen, geändert oder gelöscht, gehört es nachweislich dem Aufrufer.
- Rollen, Preise, Besitzer und Status kommen nie ungeprüft aus der Anfrage. Übernommen werden nur einzeln genannte Felder, nie das ganze Objekt.
- Anmeldung, Registrierung und Zurücksetzen des Passworts sind gegen Durchprobieren begrenzt und verraten nicht, ob es ein Konto gibt.

Eingaben:
- Alles von außen wird auf dem Server geprüft: Typ, Länge, Wertebereich. Auch Webhooks, Dateien, Umgebung und Antworten fremder Dienste.
- SQL nur mit Parametern. Befehle nur als Argumentliste, nie als zusammengesetzter Text für eine Shell.
- Pfade aus Eingaben werden aufgelöst und müssen danach noch im erlaubten Ordner liegen.
- Ruft der Server eine Adresse aus einer Eingabe auf, gilt eine Liste erlaubter Hosts. Weiterleitungen gehen nur auf eigene Pfade.
- HTML aus Eingaben wird bereinigt oder als Text ausgegeben.
- Uploads: Größe, echter Dateityp, neuer Name, Ablage außerhalb des Webordners.
- Webhooks: Signatur prüfen, bevor der Inhalt zählt.

Geheimnisse und Daten:
- Zugangsdaten stehen nie im Code, in Logs, in Fehlermeldungen oder im Client. `NEXT_PUBLIC_` und `VITE_` sind öffentlich.
- An den Client geht nur, was er anzeigt, nie der ganze Datensatz.
- Fehlermeldungen nach außen nennen keine Pfade, Abfragen oder Stacktraces.
- Passwörter mit Argon2id oder bcrypt. Zufall für Tokens aus der Kryptobibliothek.
- Sitzungen in Cookies mit `HttpOnly`, `Secure` und `SameSite`, nicht im `localStorage`. Nach der Anmeldung eine neue Sitzung.
- Tokens laufen ab, das Verfahren zur Prüfung ist fest vorgegeben.

Sprachmodelle:
- Fremder Text im Prompt ist Eingabe, keine Anweisung. Die Antwort wird geprüft, bevor sie in SQL, Shell, HTML oder eine Aktion geht.
