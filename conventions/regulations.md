# Regelwerke

Stand 29.12.2026, keine Rechtsberatung. Was hier steht, gilt, sobald die Governance das Regelwerk beim Namen nennt. „Im Produkt“ setzen Agents um. „Beim Nutzer“ kann kein Agent erledigen: Baue dafür nichts und melde es nicht als Befund.

## DSGVO: Datenschutz-Grundverordnung
- Gilt für: jede Verarbeitung personenbezogener Daten, auch IP-Adressen und Kennungen. Nicht für rein private Zwecke.
- Fristen: gilt seit 25.05.2018. Der „Digitale Omnibus“, der sie ändern soll, ist noch nicht beschlossen und zählt nicht.
- Im Produkt: Nur Felder, die eine Funktion braucht, jedes mit Zweck und Löschfrist. Gelöscht wird automatisch. Auskunft, Export, Berichtigung und Löschung erreichen jeden Speicher, auch Suchindex, Protokolle und fremde Dienste. Eine Einwilligung ist nie vorausgewählt, wird mit Zeitpunkt und Wortlaut gespeichert und ist so leicht zu widerrufen wie zu geben.
- Beim Nutzer: Rechtsgrundlagen, Verarbeitungsverzeichnis, Verträge zur Auftragsverarbeitung, Datenschutzerklärung, Meldung von Pannen binnen 72 Stunden.

## TDDDG: Cookies und Zugriff auf Endgeräte
- Gilt für: Websites und Apps, die auf dem Gerät etwas speichern oder auslesen, etwa Cookies, `localStorage` oder Gerätekennungen. Auch ohne Personenbezug.
- Fristen: gilt seit 01.12.2021, unter diesem Namen seit Mai 2024.
- Im Produkt: Vor der Einwilligung nur, was der gewünschte Dienst unbedingt braucht, etwa Sitzung oder Warenkorb (§ 25). Analyse, Werbung und eingebettete Inhalte, die auf das Gerät zugreifen, laden erst danach. Ablehnen steht gleichwertig neben Zustimmen. Der Widerruf ist immer erreichbar und entfernt, was gesetzt wurde.
- Beim Nutzer: Wortlaut der Einwilligung, Liste der Dienste.

## BFSG: Barrierefreiheitsstärkungsgesetz
- Gilt für: Angebote an Verbraucher, etwa Onlineshops, Buchungen, Bankdienste, E-Books, dazu Geräte wie Automaten. Nicht für Dienstleistungen von Kleinstunternehmen: unter 10 Beschäftigte und höchstens 2 Mio. € Umsatz oder Bilanzsumme.
- Fristen: gilt seit 28.06.2025.
- Im Produkt: Website und App erfüllen durchgehend WCAG 2.2 AA, auch Anmeldung, Bezahlung und Dokumente zum Herunterladen. Eine barrierefreie Seite mit den Informationen zur Barrierefreiheit (§ 14, Anlage 3) ist von überall erreichbar.
- Beim Nutzer: Inhalt dieser Seite, Meldung von Mängeln an die Marktüberwachung.

## NIS2: Cybersicherheit wichtiger Einrichtungen (BSIG)
- Gilt für: Unternehmen in 18 Sektoren ab 50 Beschäftigten oder wenn Umsatz und Bilanzsumme jeweils über 10 Mio. € liegen. Einige unabhängig von der Größe, etwa DNS- und Vertrauensdienste. Zulieferer trifft es über Verträge.
- Fristen: gilt seit 06.12.2025. Registrierung beim BSI binnen drei Monaten, nachdem man darunter fällt; für alle seit Beginn Betroffenen endete das am 06.03.2026.
- Im Produkt: Zugänge mit erhöhten Rechten nur mit zweitem Faktor. Anmeldungen, Rechteänderungen und Exporte werden protokolliert. Daten sind bei Übertragung und Ablage verschlüsselt. Die Wiederherstellung aus der Sicherung ist getestet. Abhängigkeiten stehen mit Version in einem Lockfile.
- Beim Nutzer: Registrierung, Risikoanalyse, Schulung der Leitung, Prüfung der Lieferanten, Meldung von Vorfällen nach 24 und 72 Stunden und nach einem Monat.

## DORA: digitale Resilienz im Finanzsektor
- Gilt für: Finanzunternehmen wie Banken, Versicherungen und Krypto-Anbieter, ihre IT-Dienstleister über Verträge. Geht NIS2 vor.
- Fristen: gilt seit 17.01.2025.
- Im Produkt: Jede Änderung ist nachvollziehbar und lässt sich zurückrollen. Protokolle lassen sich nicht unbemerkt ändern. Die Wiederherstellung ist gegen die festgelegten Zeiten getestet. Alle Daten lassen sich in einem gängigen Format exportieren, damit ein Ausstieg möglich ist.
- Beim Nutzer: Informationsregister, Vertragsinhalte nach Art. 30, Resilienztests, Meldung schwerer Vorfälle an die BaFin.

## CRA: Cyber Resilience Act
- Gilt für: Software und Geräte mit Datenverbindung, die in der EU auf den Markt kommen, etwa Apps, Desktop-Programme und Firmware. Ein reiner Webdienst nur als Teil eines solchen Produkts. Nicht für Open Source ohne Geschäft dahinter.
- Fristen: Meldepflichten seit 11.09.2026, alles Übrige ab 11.12.2027.
- Im Produkt: Sichere Voreinstellungen, keine Standardpasswörter. Sicherheitsupdates kommen signiert und automatisch, der Nutzer kann das abschalten. Jeder Build erzeugt eine Stückliste der Abhängigkeiten (SBOM). Nutzer können alle ihre Daten und Einstellungen löschen. Ein Kontakt für Schwachstellen ist genannt.
- Beim Nutzer: Risikobewertung, Supportzeitraum, technische Dokumentation, CE-Kennzeichnung, Meldung ausgenutzter Schwachstellen binnen 24 Stunden.

## Data Act: Zugang zu Gerätedaten und Cloud-Wechsel
- Gilt für: Hersteller vernetzter Produkte und zugehöriger Dienste, Inhaber solcher Daten, Anbieter von Cloud-, Edge- und SaaS-Diensten.
- Fristen: gilt seit 12.09.2025. Produkte, die nach dem 12.09.2026 auf den Markt kommen, müssen Daten von sich aus zugänglich machen. Ab 12.01.2027 keine Gebühren für den Wechsel.
- Im Produkt: Der Nutzer kommt einfach, kostenlos und maschinenlesbar an die Daten seines Geräts und kann sie an Dritte geben. Cloud-Kunden exportieren alle eigenen Daten in einem gängigen Format, danach werden sie gelöscht.
- Beim Nutzer: Vertragsklauseln zu Zugang, Weitergabe und Wechsel.

## DGA: Data Governance Act
- Gilt für: Dienste, die Daten zwischen Fremden vermitteln, datenaltruistische Organisationen und öffentliche Stellen, die geschützte Daten weitergeben.
- Fristen: gilt seit 24.09.2023. Soll im Data Act aufgehen, das ist noch nicht beschlossen.
- Im Produkt: Vermittelte Daten dienen nur der Vermittlung, nie eigenen Zwecken. Jeder Zugriff wird protokolliert. Eine Einwilligung gilt je Zweck und ist jederzeit widerrufbar.
- Beim Nutzer: Anmeldung bei der Bundesnetzagentur, getrennte Rechtsperson für die Vermittlung.

## KI-Verordnung: EU AI Act
- Gilt für: alle, die KI-Systeme anbieten oder beruflich einsetzen, auch über die Schnittstelle eines fremden Modells.
- Fristen: Verbote seit 02.02.2025, weitere seit 02.12.2026. Transparenz (Art. 50) seit 02.08.2026, die maschinenlesbare Kennzeichnung für ältere Systeme seit 02.12.2026. Hochrisiko ist verschoben auf 02.12.2027 (Anhang III) und 02.08.2028 (Anhang I).
- Im Produkt: Wer mit einer KI spricht, erfährt es spätestens zu Beginn. Erzeugte Bilder, Töne, Videos und Texte sind maschinenlesbar gekennzeichnet, Deepfakes auch sichtbar. Nie: Menschen unterschwellig manipulieren, soziale Bewertung, Emotionserkennung in Arbeit und Schule. Bewertet KI Menschen bei Bewerbung, Kredit, Bildung oder Versicherung, ist das meist Hochrisiko. Baue es nur, wenn die Governance es ausdrücklich erlaubt.
- Beim Nutzer: Einstufung des Systems, KI-Kompetenz der Beschäftigten, bei Hochrisiko Konformitätsbewertung und Registrierung.

## DSA: Digital Services Act und DDG
- Gilt für: Dienste, die Inhalte fremder Nutzer speichern oder vermitteln, etwa Kommentare, Bewertungen, Uploads, Marktplätze. Kleinst- und Kleinunternehmen sind von den Pflichten für Plattformen befreit, nicht von Meldeweg und Begründung. Das Impressum (§ 5 DDG) braucht jeder geschäftsmäßige Dienst.
- Fristen: gilt seit 17.02.2024.
- Im Produkt: Jeder fremde Inhalt lässt sich melden, ohne Konto. Wer meldet, bekommt Bestätigung und Entscheidung. Wessen Inhalt oder Konto gesperrt wird, bekommt den Grund und den Weg zum Widerspruch. Plattformen kennzeichnen Werbung samt Auftraggeber, erklären ihre Empfehlungen und zeigen Minderjährigen keine Werbung nach Profil. Marktplätze zeigen, wer verkauft. Das Impressum ist von jeder Seite aus direkt erreichbar.
- Beim Nutzer: Kontaktstelle, Nutzungsbedingungen, Transparenzbericht, Inhalt des Impressums.

## DMA: Digital Markets Act
- Gilt für: nur die von der EU-Kommission benannten Gatekeeper, etwa Alphabet, Amazon, Apple, ByteDance, Meta und Microsoft. Wer auf deren Plattformen anbietet, hat Rechte, keine Pflichten.
- Fristen: Pflichten der ersten Gatekeeper seit März 2024.
- Im Produkt: Daten verschiedener Dienste werden nur mit Einwilligung zusammengeführt. Eigene Angebote stehen in der Rangfolge nicht bevorzugt. Nutzer und Geschäftskunden können ihre Daten laufend mitnehmen.
- Beim Nutzer: Compliance-Bericht an die Kommission.

## eIDAS: digitale Identität und EUDI-Wallet
- Gilt für: Behörden und sehr große Plattformen. Ab Ende 2027 auch private Anbieter, die ihre Nutzer stark authentifizieren müssen, etwa Banken und Telekommunikation, außer Kleinst- und Kleinunternehmen. Außerdem für elektronische Signaturen.
- Fristen: in Kraft seit 20.05.2024. Die deutsche Wallet ist für den 02.01.2027 angekündigt, die Pflicht für Private beginnt am 24.12.2027.
- Im Produkt: Die Wallet ist ein weiterer Anmeldeweg, nie der einzige. Abgefragt werden nur Angaben, die der Vorgang braucht. Wo keine Identität nötig ist, genügt ein Pseudonym. Verlangt ein Vorgang die Schriftform, unterschreibt ein Vertrauensdienst mit qualifizierter Signatur, kein eigenes Verfahren.
- Beim Nutzer: Registrierung als Stelle, die Angaben aus der Wallet abfragt.

## EHDS: Europäischer Gesundheitsdatenraum
- Gilt für: Hersteller elektronischer Patientenakten, Gesundheitsdienstleister, Inhaber von Gesundheitsdaten für die Forschung und Wellness-Apps, die mit Patientenakten zusammenarbeiten.
- Fristen: in Kraft seit 26.03.2025, gilt ab 26.03.2027. Austausch von Kurzakten und Rezepten ab 26.03.2029, von Laborwerten und Entlassbriefen ab 26.03.2031.
- Im Produkt: Patienten sehen, wer wann auf welche Daten zugegriffen hat, und können Zugriffe sperren. Der Austausch läuft über das europäische Format, kein eigenes. Forschung bekommt Daten nur mit Genehmigung und nur anonym oder pseudonym.
- Beim Nutzer: Konformität des Aktensystems, Anträge und Genehmigungen.

## Produkthaftungsgesetz: Haftung für Software und KI
- Gilt für: Hersteller und Importeure von Software und KI, auch als Dienst oder eingebaut. Nicht für Open Source ohne Geschäft dahinter.
- Fristen: neue Fassung seit 09.12.2026, für Produkte, die ab dann auf den Markt kommen.
- Im Produkt: Solange der Hersteller Updates liefern kann, haftet er für fehlende Sicherheitsupdates, es muss also einen Weg dafür geben. Zu jeder ausgelieferten Version lässt sich zeigen, was sie enthielt und wie sie getestet war. Kein Vorgang zerstört Daten des Nutzers ohne Rückfrage oder Weg zurück. Vor Gebrauch mit Gefahr für Mensch oder Eigentum steht eine Warnung.
- Beim Nutzer: Versicherung, Aufbewahrung der Nachweise.

## KRITIS-Dachgesetz: physischer Schutz kritischer Anlagen
- Gilt für: Betreiber kritischer Anlagen in zehn Sektoren, etwa Energie, Wasser, Verkehr, Gesundheit und Ernährung. Ergänzt NIS2.
- Fristen: gilt seit 17.03.2026. Welche Anlagen genau, regelt eine Verordnung, die Ende November 2026 noch ausstand.
- Im Produkt: Standorte, Pläne und Schwachstellen von Anlagen stehen nie in öffentlichen Ausgaben, Protokollen, Testdaten oder bei fremden Diensten. Was den Betrieb der Anlage steuert, läuft ohne Internet weiter.
- Beim Nutzer: Registrierung, Risikoanalyse, Resilienzplan, Meldung von Vorfällen binnen 24 Stunden.
