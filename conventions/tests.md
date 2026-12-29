# Tests

- Ein Test prüft Verhalten, das jemand bemerkt, nicht den inneren Aufbau. Er bleibt grün, wenn sich nur die Umsetzung ändert.
- Er wird rot, wenn das Verhalten kaputt ist. Ein Test, der ohne den neuen Code auch grün wäre, zählt nicht.
- Er vergleicht mit dem genauen erwarteten Wert. `toBeTruthy()`, `is not None` oder „wirft keinen Fehler“ reicht nur, wenn genau das die Anforderung ist.
- Bei erwarteten Fehlern prüft er Art und Inhalt.
- An jeder Grenze steht ein Fall knapp darunter, darauf und knapp darüber. Dazu leer, null, ein Element und Sonderzeichen, soweit sie vorkommen können.
- Bei Schnittstellen: Antwort, Statuscode und Fehlerformat, fehlende und falsche Berechtigung.
- Ein behobener Fehler bekommt einen Test, der vorher rot war.
- Kein Test hängt von einem anderen, der Reihenfolge, der Uhrzeit, dem Zufall oder dem Netz ab.
- Ersetzt wird nur an der Außengrenze: Netz, Uhr, fremde Dienste. Eigene Logik läuft echt.
- Testdaten sind erfunden und so klein wie möglich, nie echte Personen.
- Der Name nennt Fall und Ergebnis: `lehnt abgelaufene Tokens ab`, nicht `test1`.

Im Browser:
- Elemente über Rolle, Beschriftung oder Text finden, nicht über CSS-Klassen oder XPath.
- Nie feste Wartezeiten (`waitForTimeout`, `sleep`), sondern auf den Zustand warten.
