# Beitragen

Danke, dass du mithelfen willst. Fehler und Ideen meldest du über die [Formulare](https://github.com/flojud/yaa-harness/issues/new/choose), Sicherheitslücken bitte nur [privat](SECURITY.md).

Kleine Korrekturen kannst du direkt als Pull Request gegen `main` schicken. Soll sich am Verhalten oder am Aufbau etwas ändern, eröffne zuerst ein Issue. Dann klären wir den Weg, bevor du Arbeit hineinsteckst.

## Einrichten

Du brauchst Git, `make`, Python ab 3.11 und Node.js 22 (ab 22.18) oder ab 24.

```bash
git clone https://github.com/flojud/yaa-harness
cd yaa-harness
node scripts/python.mjs install.py       # Prüfwerkzeuge, rund 600 MB
```

So probierst du deinen Stand in einem anderen Projekt aus:

- **Claude Code:** `claude --plugin-dir <pfad-zu-yaa-harness>`
- **OpenCode:** in `opencode.json` `"plugins": [{ "package": "/pfad/zu/yaa-harness" }]` eintragen und neu starten

## Vor dem Commit

```bash
python3 -B scripts/test_gate.py          # Tests, unter Windows python -X utf8 -B
node --test scripts/test_opencode.mjs    # Tests für OpenCode
python3 -B scripts/style.py js           # Stil, vergleicht mit dem letzten Commit
python3 -B scripts/style.py py
claude plugin validate --strict .        # nur, wenn du Claude Code hast
```

## Was hier gilt

- **Ein Exit-Code entscheidet, kein Modell.** Ob ein Gate bestanden ist, darf nie von der Einschätzung eines Agents abhängen.
- **Der Zustand liegt nur im Git-Repo.** Keine Datenbank, kein Server.
- **Keine neuen Abhängigkeiten.** Die Python-Skripte nutzen nur die Standardbibliothek, `opencode.mjs` nur Node.js.
- **Für beide Programme.** Was du in `skills/`, `agents/` oder `scripts/` änderst, wirkt in Claude Code und in OpenCode.
- **Jede Logik braucht einen Test,** der ohne deine Änderung rot ist.
- **Texte sind auf Deutsch,** knapp und genau.
- **Fristen und Gesetze** in `conventions/regulations.md` änderst du nur mit Link auf die amtliche Quelle.
- **Fremdes Material** steht mit Quelle und Lizenz in [THIRD-PARTY.md](../THIRD-PARTY.md).

Die Versionsnummer bleibt, wie sie ist. Sie steigt erst mit dem nächsten Release.

Warum etwas so gebaut ist, steht in [AGENTS.md](../AGENTS.md). Dein Beitrag erscheint unter der [MIT-Lizenz](../LICENSE.md).
