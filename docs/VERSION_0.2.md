# Mamrelia 0.2 · Oberfläche, Sicherung und Wiederanlauf

**Lokaler Entwicklungsstand vom 13. Dezember 2026** · [Projekt](../PROJEKT.md) · [Bedienung](../README.md) · [Betrieb](OPERATIONS.md) · [Übergabe](UEBERGABE.md)

![Übersicht mit erfundenen Daten](Vorschau-0.2.png)

[Ansicht im Dunkelmodus mit Monatswerten](Dunkel-0.2.png) · [Navigation am schmalen Bildschirm](Mobil-0.2.png) · [Frühere Ansicht](Vorschau.png)

## Was sich im Alltag ändert

| Aufgabe | Weg | Bedeutung |
|---|---|---|
| Entwicklung im Jahr prüfen | Jahr im Diagramm wählen und Monat anklicken oder per Tab und Enter öffnen | Die Balken zeigen betriebliche Einnahmen und Ausgaben aus Zahlungen. In der Monatsliste stehen auch erfasste private Geldbewegungen. Die Summen oben im Bericht und der CSV-Export gelten für das ganze gewählte Jahr |
| Ergebnis nachvollziehen | Gewinnkarte öffnen, Zahlungen und Vorgänge ansehen | Der Betrag ist vorläufig. Noch nicht erfasste Zahlungen ergeben einen Leerzustand. Ein tatsächlich ausgeglichenes Ergebnis wird als 0,00 € angezeigt |
| Beleg finden | Strg+K, auf dem Mac Cmd+K, oder Lupensymbol | Der Dialog nennt die Trefferzahl und bis zu fünf Vorschläge. Pfeiltasten wechseln, Enter öffnet, Escape schließt. Enter direkt im Suchfeld zeigt das vollständige Journal mit dem eingegebenen Filter |
| Nachweise vervollständigen | Zu prüfen → Fehlende Nachweise | Nach Vorgangsart, nie vorhandenem oder später entferntem Nachweis filtern. Der frühere Zustand stammt aus der Änderungshistorie. Eine vorhandene Begründung gilt in dieser Arbeitsliste als Nachweis |
| Vorlagen nutzen | Zu prüfen → Fällige Vorlagen | Nur offene Vorschläge für den aktuellen Monat. Eine Zeile öffnet die vorbelegte Erfassung. Die Übernahme erfordert eine Bestätigung |
| Zahlungsstand einordnen | Offene Posten öffnen | Ausstehende Einnahmen und Ausgaben sind jahresübergreifende aktuelle Restbeträge. Der Listenbetrag eines Vorgangs ist sein Gesamtbetrag. Der Gewinn enthält nur den wirksamen Teil gezahlter Beträge |
| Ein Datum dokumentieren | Vorgang → weitere Angaben → Leistungsdatum | Ein einzelner freiwilliger Tag. Belegdatum, Zahlung und Fälligkeit bleiben unabhängig. Das Feld steht in der Historie und am Ende der CSV |
| Kopie prüfen | Einstellungen → Datensicherung → Rückspielprobe starten | Der Vorgang benutzt die zuletzt bestätigte Datei. Einen anderen Datenträger oder eine Anmeldung auf einem zweiten Gerät separat erproben |

Die Zahl bei „Zu prüfen“ zählt Arbeitsaufträge. Ein Vorgang ohne Nachweis kann zugleich eine fällige Vorlage sein. Der Jahreswähler beeinflusst nur die Gewinnkarte und das Diagramm. Die Liste der letzten Erfassungen ist nach Anlagezeitpunkt sortiert. Die Betragsmaske blendet das Diagramm aus und verwischt markierte Beträge. Sie ersetzt keine Zugriffskontrolle. Eingaben, Originale, Suchbegriffe und Downloads können weiterhin Zahlen enthalten.

## Wechsel von 0.1

1. Vor dem normalen Start das bisherige Programm beenden, eine überprüfte Sicherung erstellen und den passenden Schlüssel sowie den bisherigen Programmstand getrennt aufbewahren. Der CLI-Schalter `--backup` führt selbst keine Migration aus. Der neue Leser unterstützt das eingerichtete Schema 0002. Eine neue, noch leere Einrichtung benötigt keinen historischen Sicherungsstand.
2. Wenn eine bestehende Fassung bereits läuft, lädt der zweite Doppelklick unter Umständen nur diese Instanz. Für den Umstieg den bisherigen Starter beenden. [Start.cmd](../Start.cmd) startet die lokale App und wendet [0003](../ledger/migrations/0003_service_day.py) an. Es gibt keine neuen Python-Pakete und keinen Buildschritt für den Browser.
3. Der Wechsel ergänzt eine leere Spalte. Die Anwendung verändert bestehende historische Abbilder und deren Prüfsummen nicht. Die nächste Vorgangsänderung verwendet Format 2. Der erste bestätigte Sicherungslauf erstellt zusätzlich `backup-status.json` im Datenverzeichnis. Bestehende `.mam`-Archive bleiben bestehen.
4. Eine neue Kopie erstellen. Vor und nach dem Wechsel einige Jahreswerte, offene Beträge und Originale prüfen und die lokale Rückspielprobe durchführen. Für eine andere Installation oder einen Rückweg den [Wiederherstellungsablauf](OPERATIONS.md) mit einem neuen Ziel verwenden. Eine ältere Kopie enthält keine nach ihrer Erstellung erfassten Änderungen.
5. Die frühere Demo wird beim Start nicht neu befüllt. Nur eine frische Demo erzeugt die neu verteilten Monatswerte bis zum aktuellen Monat. Die Bilder zeigen eine neue Demo im Dezember 2026. Kein Zurücksetzen für die Ansicht erforderlich.

## Was tatsächlich geprüft wurde

Sämtliche nachfolgenden Prüfungen liefen mit künstlichen Daten in getrennten temporären Ordnern. Eine tatsächliche Installation des Betreibers wurde nicht geöffnet, migriert oder wiederhergestellt.

### Automatisierte Abläufe

- 21 Tests erfolgreich, Django-Systemprüfung ohne Befund, keine offenen Modelländerungen. Ruff und `pip check` erfolgreich. Die [Testmatrix](TESTMATRIX.md) beschreibt jede Methode. Im Deployment-Check bleiben W004, W008, W012 und W016 offen. Geprüft wurde der Betrieb auf 127.0.0.1.
- Der Test [RestoreCycle](../tests/test_backup.py) lässt mit [restore_flow.py](../tests/restore_flow.py) einen Altbestand auf dem Migrationsstand 0002 entstehen. Vier historische Digests, XML und Bild, eine Korrektur, 100 € aktive Teilzahlung, 200 € Rest, eine stornierte Zahlung, zwei Konten und eine Monatsvorlage bleiben über die Migration prüfbar.
- Der Weg führt über die echte CLI zu drei Kopien. Die zweite entsteht nach der Migration vor jeder Bearbeitung. Für die dritte wird der alte Vorgang um das Leistungsdatum ergänzt und eine weitere Einnahme im Folgejahr angelegt. Beide Konten wechseln ihre Passwörter. Nach der Wiederherstellung scheitern die früheren Passwörter, die neuen funktionieren. Rechte, leere Sitzungstabelle, Beträge, Trigger und Dateien werden kontrolliert.
- Falscher Schlüssel, beschädigtes Archiv und vorhandenes Ziel werden abgewiesen. Fehler bei der Verschlüsselung und bei der Veröffentlichung des Nachweises wurden mit simuliertem Platzmangel geprüft. Der Test hat keinen echten Datenträger gefüllt.

### Browserprüfung mit Chromium

- In einer frischen Demo ergaben die zwölf Monate 6.240,00 € Einnahmen, 1.560,00 € Ausgaben und 4.680,00 € Gewinn. Test der Monatsauswahl März, Wechsel ins leere Vorjahr, zwei fehlende Nachweise und Filter „Noch nie nachgewiesen“. Dunkelmodus, Ausblenden des Verlaufs über einen Neuladevorgang, Schnellsuche „Pilates“ mit zwei Treffern, Pfeiltaste, Enter und Escape geprüft.
- Auf Übersicht, Belegliste, Jahresbericht, Neuaufnahme, Belegeingang, Einstellungen, offenen Posten und Detailseite bei 320, 390, 540, 700, 780, 968, 1.130 und 1.360 CSS-Pixeln die Dokumentbreite geprüft. Kein horizontales Überlaufen. Die Bildschirmbilder sind separate Aufnahmen.
- Bei 320 px eine zweite leere Installation eingerichtet. Einnahme über 500 € mit langem Titel, Leistungs- und Belegdatum im Dezember 2025, Teilzahlung von 130 € im Januar 2026. Im aktuellen Jahr wurden 130 € Ergebnis und 370 € Außenstand angezeigt. XML im Eingang abgelegt und dem Vorgang zugeordnet, Sicherung angelegt, lokale Rückspielprobe erfolgreich, anschließend abgemeldet.

## Grenzen und Folgearbeiten

- Die [Entscheidungen](DISCOVERY.md) erläutern die Wahl der Abbildungsformate, des Sicherungsnachweises und der lokalen Darstellung. Die Kosten der Suche und der Dateiprüfung bei großen Originalen sind bislang ungemessen.
- Automatisierte Wiederherstellung und Browserprobe fanden auf demselben Rechner statt. Ein unabhängiges Medium, ein echtes Mobilgerät, ein Verlust des Rechners und ein Betrieb auf Proxmox wurden nicht getestet.
- Für den nächsten technischen Schritt empfiehlt sich A05 mit eindeutigem Programmstand, Vorabkopie und geprüftem Rückweg. Für eine fachliche Erweiterung ist die Abrechnungsart aus F01 maßgeblich. Eine vollständige steuerliche EÜR und die private Steuerprognose bleiben eigene Vorhaben.
