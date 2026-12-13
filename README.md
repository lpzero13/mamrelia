# Mamrelia · Erste lokale Version

**Zur Projektdokumentation** · [Idee, Stand und Wegweiser](PROJEKT.md) · [Einstieg für Agenten](AGENTS.md) · [Aktuelle Übergabe](docs/UEBERGABE.md) · [Offene Aufgaben](docs/IMPLEMENTATION_PLAN.md)

Kleine deutschsprachige Buchhaltung für den eigenen Betrieb. Für Windows mit Python 3.12. Der Browser greift ausschließlich über die Loopback-Adresse des eigenen Rechners zu. Die Datenbank liegt außerhalb des Projektordners. Das Startprogramm benötigt beim ersten Einrichten der Python-Umgebung Internet für die Pakete. Für den laufenden Betrieb braucht es keine externen Dienste.

## Start

- **Demo.cmd** öffnet die getrennte [Demo mit Beispieldaten](http://127.0.0.1:8742/). Sie meldet lokal automatisch an und speichert Änderungen im Demo-Ordner. Hier ausschließlich erfundene Angaben nutzen.
- **Start.cmd** öffnet die [eigene Buchhaltung](http://127.0.0.1:8741/). Beim ersten Start den Betrieb und das Verwaltungskonto einrichten. Es gibt kein voreingestelltes Passwort. Den noch offenen Einrichtungsdialog direkt abschließen. Unter Einstellungen ist ein zweites Konto für die laufende Erfassung möglich.
- Das Startfenster während der Nutzung geöffnet lassen. Mit Strg+C beenden. Im eigenen Bereich über die Seitenleiste oder in den Einstellungen abmelden. Die Sitzung läuft nach acht Stunden ab. Der Browser kann Sitzungen beim Neustart wiederherstellen.
- Der helle und dunkle Modus sind über das Mond- oder Sonnensymbol erreichbar. Das Auge verdeckt die angezeigten Summen. Eingabefelder und heruntergeladene Dokumente bleiben lesbar.

## Schnellzugriff in Version 0.2

- **Strg+K** öffnet die lokale Suche. Mit den Pfeiltasten einen Vorschlag wählen, mit Enter öffnen und mit Esc schließen. Enter im Eingabefeld öffnet die gesamte Trefferliste. Am Handy das Lupensymbol antippen.
- **Jahr im Diagramm** wählen, um Gewinn und Verlauf zu wechseln. Ein Klick auf einen Monat zeigt die betreffenden Zahlungen. Die Gewinnkarte führt zum ganzen Jahr. Die Listen darunter zeigen aktuelle Aufgaben, Außenstände und die letzten Erfassungen für alle Jahre.
- **Zu prüfen** öffnet für jede Aufgabe alle passenden Einträge. Fehlende Nachweise lassen sich nach Vorgangsart oder bisherigem Verlauf eingrenzen.
- **Beim Umstieg von 0.1** vor dem ersten Start eine geprüfte Sicherung und den zugehörigen Schlüssel separat aufbewahren. Beim normalen Start ergänzt Migration 0003 das optionale Leistungsdatum. Weitere Hinweise im [Versionsbericht](docs/VERSION_0.2.md).

## Erster Durchlauf

1. Über **Beleg erfassen** ein Original ablegen. Das Speichern im Eingang erzeugt noch keine Buchung. Belege ohne zugeordneten Vorgang erscheinen unter „Zu prüfen“. Die Dateigröße ist auf 12 MB begrenzt, XML auf 4 MB. Unterstützt sind JPEG, PNG, PDF und XML. Nur Bilder haben eine integrierte Vorschau. PDF- und XML-Dateien werden unverändert archiviert und als Download angeboten. Es gibt noch keine Rechnungsvalidierung. Unbekannte Dateien nur mit geeigneter Software öffnen.
2. Unter **Vorgang** eine Einnahme, Ausgabe, Einlage oder Entnahme anlegen. Alternativ ein Original im Eingang einem vorhandenen Vorgang zuordnen. Weitere Angaben wie das optionale Leistungsdatum lassen sich aufklappen. Das Zahlungsdatum bestimmt weiterhin das Zahlungsjahr. Ein fehlender Nachweis bleibt in der Prüfliste. Prozentanteile bei Ausgaben sind für einfache, begründete Aufteilungen vorgesehen.
3. **Bereits bezahlt** nur bei bestätigtem Zahlungsdatum wählen. Für Teilzahlungen den Vorgang offen speichern und dann jeden Teilbetrag über die Detailansicht eintragen. Das Konto wird je Zahlung gespeichert. Bei Einlagen und Entnahmen das betriebliche Gegenkonto auswählen.
4. Über **Belege** nach Bezeichnung, Partner, Betrag, Referenz, Datum im Format JJJJ-MM-TT oder Dateinamen suchen. Eine monatliche Vorlage schlägt im laufenden Monat einen weiteren Vorgang vor, sobald der Ursprungsmonat vorbei ist. Die Freigabe und das Zahlungsdatum bleiben manuell.
5. Die **Jahresübersicht** summiert bestätigte Zahlungen nach Datum. Die Monatsprüfung zeigt fehlende Nachweise und heute noch offene Posten nach Belegdatum. Die Vergleichszahlen des Vorjahres enthalten nur die vorhandenen Einträge. Von jeder Zahlung führt ein Link zur Historie und zum Original.
6. Bei Fehlern als Verwaltung mit Begründung korrigieren. Falsch eingetragene Zahlungen einzeln stornieren und bei Bedarf neu erfassen. Für eine falsch zugeordnete Datei im betreffenden Vorgang „Falsche Zuordnung korrigieren“ öffnen. Eine echte Rückzahlung ist keine Fehleingabe. Sonderfälle vor der steuerlichen Verwendung separat klären.

## Daten und Sicherungen

Standardordner ist `%LOCALAPPDATA%\Mamrelia`. Die eigene SQLite-Datenbank heißt `mamrelia.sqlite3`. Der Unterordner `Demo` enthält die getrennten Beispieldaten. Die Originalbelege sind in der jeweiligen Datenbank gespeichert. Die aktive Datenbank liegt im Klartext auf dem lokalen Datenträger. Ein geschütztes Windows-Konto und Laufwerkverschlüsselung sind für sensible Daten wichtig. Keine aktive Datenbank auf Netz- oder Sync-Laufwerken betreiben. Keine Datenverzeichnisse einchecken.

**Unter Einstellungen die erste Sicherung anstoßen.** Danach überprüft die laufende Anwendung alle zehn Minuten, ob eine Sicherung älter als 24 Stunden ist oder fehlt. Bei ausgeschaltetem Rechner oder beendeter Anwendung erfolgt keine automatische Sicherung. Ein zusätzlicher Aufruf von `Start.cmd --backup` erstellt eine Sicherung ohne Browser. Es gibt keine automatische Löschung. Bei vielen Fotos regelmäßig den Speicherplatz prüfen.

- Im Unterordner `Sicherungen` liegen vollständige verschlüsselte Dateien mit Endung `.mam`. Die Erstellung nutzt die SQLite-Backup-API und AES-256-GCM. Aktive Sitzungen werden aus der Kopie entfernt. Die Prüfung umfasst Entschlüsselung, Dateivergleich, Datenbankintegrität, Fremdschlüssel, Originale, Änderungskette und aktuelle Buchungswerte.
- Die Datei `Wiederherstellung.key` entsteht bei der ersten Sicherung. **Eine Kopie dieses Schlüssels sicher und getrennt vom Sicherungsmedium aufbewahren.** Der laufende Dienst benötigt das Original im Datenordner. Die lokale Kopie alleine hilft bei Rechnerverlust nicht. Regelmäßig eine Sicherung auf ein unabhängiges Medium kopieren und getrennt aufbewahren.
- Die Umgebungsvariable `MAMRELIA_BACKUPS` kann vor dem Start auf einen eigenen Zielordner für die verschlüsselten Kopien gesetzt werden. Pro Installation einen eigenen leeren Ordner verwenden. Die Anzeige prüft die gespeicherte Bestätigung, den Schlüssel, den Bezug zum Datenbestand und die Datei. Ein neuer Fehlversuch bleibt neben der letzten gültigen Kopie sichtbar.
- Unter **Einstellungen → Datensicherung → Rückspielprobe starten** die letzte bestätigte Kopie lokal in einem temporären Verzeichnis öffnen und prüfen. Ein tatsächlicher Gerätetausch mit getrennt verwahrtem Schlüssel ist eine zusätzliche [Betriebsprüfung](docs/OPERATIONS.md).
- Der Jahres-CSV-Export ist eine unverschlüsselte Übersicht der Zahlungen. Er enthält weder die Originale noch die vollständige Historie.

## Wiederherstellung testen

Die Anwendung beenden, Sicherung und passenden Schlüssel bereithalten. In PowerShell im Projektordner ausführen. Die Pfade sind Beispiele. Der Zielordner darf noch nicht existieren.

```powershell
.\Start.cmd --restore "E:\Sicherung\Datei.mam" "F:\Schluessel\Wiederherstellung.key" "$env:LOCALAPPDATA\Mamrelia-Probe"
$env:MAMRELIA_HOME = "$env:LOCALAPPDATA\Mamrelia-Probe"
Remove-Item Env:MAMRELIA_BACKUPS -ErrorAction SilentlyContinue
.\Start.cmd
```

Mit dem Konto der gesicherten Fassung anmelden. Jahresergebnis, einzelne Zahlungen und Originale mit dem Ausgangsstand vergleichen. Die wiederhergestellte Installation erhält für künftige Sicherungen einen neuen Schlüssel. Auch diesen getrennt sichern. Die bisherigen Sicherungen brauchen weiterhin den alten Schlüssel. Für den normalen Betrieb das Testfenster schließen und Start.cmd wieder aus dem Explorer öffnen. Zur dauerhaften Verwendung eines wiederhergestellten Ordners die Variable MAMRELIA_HOME für den Start entsprechend setzen. Vor dem Weiterarbeiten die Änderungen seit dem Sicherungszeitpunkt abgleichen.

## Geltungsbereich der Version 0.2

Unterstützt werden einfache Euro-Zahlungen, eine Zuordnung je Zahlung, mehrere Teilzahlungen pro Vorgang und einfache private Anteile. Geldbeträge werden als Cent gespeichert. Bei Teilzahlungen wird die anteilige Wirkung kumulativ auf Cent gerundet. Bei privater Bezahlung betrieblicher Ausgaben wird die Einlage zusätzlich erfasst, bei privat vereinnahmtem Honorar die Entnahme. Weiterführende Fälle wie gemischte Konten, Pauschalen, Abschreibungen oder Umsatzsteuer können eine gesonderte Beurteilung erfordern. Siehe [ELSTER-Hilfe 2026 zu Zeilen 107 und 108](https://www.elster.de/elsterweb/helpGlobal?themaGlobal=help_euer_ufa_77_2026).

Die Übersicht ist vorläufig. Noch offen sind Rechnungsausgabe, automatische Kleinunternehmerprüfung, Bankimport, OCR, Sammelzahlungen auf mehrere Vorgänge, Sonderfälle am Jahreswechsel, Anlagen, Festschreibung, amtliche EÜR und AVEÜR, Haushalt und KI. Die Historie mit Prüfsummen und Datenbankregeln schützt vor versehentlichen Änderungen im normalen Ablauf. Wer volle Dateirechte auf dem Rechner hat, kann die Datenbank verändern. Eine GoBD-Konformität wird nicht zugesichert.

Die Anwendung ist für den eigenen Rechner eingerichtet. Keinen Port im LAN oder Internet freigeben. Ein Umzug auf Proxmox mit HTTPS, Zugriffsschutz, separatem Sicherungsziel und gegebenenfalls PostgreSQL ist ein eigenständiger Schritt. Der responsive Aufbau allein ermöglicht noch keinen Zugriff vom Handy.

## Entwicklung

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
```

Die Tests verwenden eine temporäre Datenbank und synthetische Daten. Bei einer frischen Installation zuerst Start.cmd ausführen, um die Umgebung einzurichten. Vor Updates immer sichern. Die Icons stammen aus lucide-static 1.91.0 und liegen lokal mit [Lizenz](static/icons/LICENSE.txt). Weitere Hinweise stehen im [Testbericht](docs/TEST_REPORT.md).
