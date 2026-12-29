# Übergabe · Mamrelia 0.2

[Projektübersicht](../PROJEKT.md) · [Agentenhinweise](../AGENTS.md) · [Arbeitsplan](IMPLEMENTATION_PLAN.md) · [Entwicklung](ENTWICKLUNG.md)

**Stand 13.12.2026.** [Version 0.2](VERSION_0.2.md) umfasst die neue Oberfläche, Sicherung und Wiederanlauf. Dieser Ordner hat keinen zugeordneten Git-Stand. Die Versionsnummer benennt den lokalen Entwicklungsstand.

## Derzeitige Arbeitslage

| Punkt | Stand |
|---|---|
| Produkt | Windows-Anwendung im lokalen Browser, Django 5.2.20, SQLite, serverseitige Templates, JavaScript |
| Nutzbarer Umfang | Manuelle Buchungen inkl. optionalem Datei-Upload & amtlicher Anlage-EÜR-Kategorien (Standard + Erweitert), nach Monaten gruppierte Einnahmen & eigene Rechnungen (mit Live-A4-Vorschau, editierbarem Leistendem, PDF-Archiv, 1-Klick-Abhaken & Zurücksetzen), nach Monaten gruppierte Ausgaben mit Kategoriefilter, Kunden & Leistungen, §-19-UStG-Prüfung (25.000 / 100.000 €), Stornorechnungen, wirtschaftliche Erstattungen, Anlagenverzeichnis/AfA (AVEÜR), Anlage-EÜR-Übertragungshilfe, zustandslose Live-Einkommensteuer-Prognose (§ 32a EStG 2025/2026 inkl. Einzel- vs. Zusammenveranlagung & Personenzuordnung), Jahresabschluss-Snapshots, ZIP-Steuerpaket, Sicherung und Wiederherstellung |
| Verifiziert | 36 automatisierte Tests, Systemprüfung, Modellabgleich, Ruff, Dokumentationsabgleich und Migrations-/Restore-Lauf von 0002 bis 0006. [Testmatrix](TESTMATRIX.md) |
| Offene Betriebsprüfung | Vier Hinweise im Deployment-Check für HTTPS. Keine Freigabe für LAN oder Internet. Außerhalb des Geräts abgelegte Kopie und separate Schlüsselverwahrung unbekannt |
| Nächster sinnvoller Schritt | A05 für reproduzierbare Updates. A03 noch auf unabhängigem Medium prüfen. A04 deckt Passwortwechsel und Rollen nach Restore ab, der Ablauf bei verlorenem Zugang bleibt zu klären |
| Fachliche nächste Entscheidung | Gutschriften und Auszahlungsabgleich oder eigene Rechnungen zuerst? Siehe F01 im [Entscheidungsregister](DISCOVERY.md) |
| Laufende Aufgaben | Keine reserviert. A01, A02, A06 und die Beschriftung von A10 umgesetzt. A03 und A04 lokal automatisiert |
| Ausdrücklich offen | Produktivnutzung, persönliche Einstufung, externe Sicherung, Proxmox, Vault und vorhandene Integrationen wurden bei dieser Bestandsaufnahme nicht untersucht |

Es ist kein bestimmter laufender Prozess vorausgesetzt. Ein geöffneter Port besagt weder, welcher Datenordner verwendet wird, noch ob der aktuelle Quellstand läuft. Tests in einer eigenen Umgebung starten. Der letzte interaktive Entwicklungsdurchlauf nutzte auch `.local/` für synthetische Laufzeitdateien. Dieser Ordner gehört weder zur Auslieferung noch zur Dokumentation. Bei unbekannter Herkunft Dateien als privat behandeln.

## Ergebnisse und offene Grenzen

- A01 unterstützt Historien ohne Versionsfeld sowie Version 2 mit optionalem Leistungsdatum. Bei jeder weiteren Änderung am Modell die Leser, die Migration und [den Wiederanlauftest](../tests/restore_flow.py) gemeinsam erweitern.
- A02 prüft den Nachweis der letzten Kopie einschließlich Datei, Ziel, Schlüssel und Bezug zur Historie. Die lokale Rückspielprobe erfolgt über Einstellungen. Für die Wiederherstellung wird der passende Schlüssel benötigt. [Betriebsanleitung](OPERATIONS.md)
- A06 führt zu vollständigen Aufgabenlisten. Die Schnellvorschau per Strg+K bietet fünf Treffer und die komplette Suche. A10 zeigt den heutigen Bearbeitungsstand, auch bei der Wahl eines Vorjahres. Es gibt keine nachträgliche Rekonstruktion historischer Außenstände.
- Rückweg bei Problemen mit 0003 über die vor dem Umstieg separat gesicherte Version 0002 und einen neuen Datenordner. Die frühere App versteht die erweiterten Daten nicht zuverlässig. Keine echten Bestände zum Versuch migrieren.

## Historische Befunde in Version 0.1

Die folgenden Reproduktionen und Patchvorschläge beschreiben den Ausgangszustand vor 0.2. Die neuen Regressionstests decken diese Fälle ab.

### A01 · Ein neues Feld kann alte Stände unprüfbar machen

**Bedeutung.** Das Risiko entsteht bei einer Erweiterung der Datenbank. Auf dem unveränderten Schema funktionierte die Wiederherstellung. Es wurde kein Verlust echter Daten beobachtet.

**Fundstelle.** [record()](../ledger/domain.py) schreibt das damalige Modell als JSON in `Audit.snapshot`. [validate()](../ledger/backup.py) liest die Spalten der heutigen Tabelle, greift dann pro Spalte direkt auf das frühere Objekt zu und vergleicht den Wert. Das JSON enthält aktuell keine explizite Schemaversion.

**Versuch.** In einem temporären Verzeichnis wurde eine neue Demo migriert und mit `seed()` befüllt. Der Bericht ergab 6.240 € Einnahmen, 1.560 € Ausgaben und 4.680 € Gewinn. Eine neue Sicherung und deren Wiederherstellung in einen weiteren leeren Ordner waren erfolgreich. Ausschließlich in der wiederhergestellten Testkopie bekam `ledger_entry` eine zusätzliche, optionale Textspalte `future_optional`. Die erneute Prüfung endete mit `KeyError: 'future_optional'`.

**Folge.** Bereits eine Spalte mit leerem Standardwert kann dazu führen, dass neue Sicherungen des migrierten Stands bei der Probeentschlüsselung scheitern. Ein erfolgreicher Django-Migrationslauf allein reicht daher als Nachweis nicht aus. Das betrifft auch Änderungen am Zahlungsmodell.

**Guter erster Patch.** Historische und neue Aufzeichnungsformate unterscheiden. Für das bisherige Format einen expliziten Leser vorsehen. Für eine bekannte neue Spalte festlegen, welcher Ausgangswert bei alten Einträgen zulässig ist. Alte Hashwerte und Inhalte unverändert lassen. Fehlende Pflichtfelder, Abweichungen und unbekannte Formate weiterhin sichtbar ablehnen. Keine pauschale Ausnahme für unbekannte Spalten. Alte Kopie wiederherstellen, migrieren, ohne neue Buchung sichern, danach eine Änderung erfassen und erneut sichern. Beide Sicherungen in je einem neuen Ziel prüfen.

### A02 · Das Alter einer Datei ist kein erfolgreicher Sicherungslauf

**Fundstelle.** [status()](../ledger/backup.py) wertet den neuesten Änderungszeitpunkt aller `*.mam` im Zielordner aus. [periodic()](../start.py) verwendet dasselbe Ergebnis für den Start einer automatischen Sicherung. [home.html](../templates/home.html) nennt den Zeitpunkt „Sicherung geprüft“.

**Versuch.** In einem neuen leeren Testordner war `stale` wahr. Nach Anlegen einer kleinen Platzhalterdatei `synthetic.mam` mit beliebigen Testbytes wurde `stale` falsch. Eine solche Datei enthält keine wiederherstellbare Datenbank. Dieser Versuch betrifft die Statusanzeige. Die eigentliche Entschlüsselung und Prüfung einer regulär erstellten Kopie ist davon getrennt.

**Folge.** Eine kopierte oder fremde Datei kann für eine ausreichend neue Sicherung gehalten werden. Dadurch kann auch ein automatischer Lauf ausbleiben. Bei fehlendem Schlüssel und vorhandenem Archiv verweigert `create()` zudem die stillschweigende Erzeugung eines Ersatzschlüssels.

**Guter erster Patch.** Erfolgsnachweis erst nach vollständig geprüfter und endgültig abgelegter Kopie schreiben. Zeitpunkt, zugehörige Datei, Kennung des Datenbestands, Format und Prüfergebnis unterscheiden. Den letzten fehlgeschlagenen Versuch zusätzlich abbilden. Bei gelöschter oder ersetzter Datei sowie fehlendem Schlüssel einen eigenen Status anzeigen. Eine frühere erfolgreiche Prüfung und ein tatsächlich durchgeführter Wiederanlauf sind zwei verschiedene Nachweise.

## Weitere Beobachtungen aus dem Code

Diese Punkte sind Prüfaufträge. Die zwei Versuche oben liefern keine Messung für sie.

- Die Einzelansicht zeigt die Historie eines Vorgangs. Eine Gesamtansicht für Protokolle ohne Vorgangsbezug fehlt. Die Prüfung deckt nicht sämtliche Felder und Tabellen ab.
- Die Rollen teilen sich einen Datenbestand. Ein zurückgestelltes Dokument bleibt über seine Datei-Adresse für angemeldete Konten zugänglich. „Zurückstellen“ ist keine Zugriffsbeschränkung.
- Die Belegsuche übermittelt Suchtext als GET-Parameter. Der Text kann im Browserverlauf auftauchen. Vor einem Reverse Proxy auch dessen Protokollierung konzipieren.
- Der Startvorgang migriert automatisch. `Start.cmd` prüft die Existenz einer Markierungsdatei zur Paketinstallation. Eine Änderung von `requirements.txt` allein löst keine Neuinstallation aus.
- Korrekturen verändern rückwirkend alle neu berechneten Auswertungen. Es gibt keine geschlossenen Jahre, archivierten Steuerstände oder historischen offenen Posten zum Stichtag.
- Die bisherige Demo ist persistent. Die Sollwerte gelten für eine frische Demo im Jahr der Datenerzeugung. Bereits bearbeitete Beispieldaten liefern andere Summen.

## Handwechsel

Die folgenden Angaben reichen für die nächste Person oder den nächsten Agenten. Aktuellen Stand oben anpassen, wesentliche Meilensteine unten in zeitlicher Reihenfolge ergänzen. Einträge dürfen keine echten Beträge, Kontonamen oder personenbezogenen Werte enthalten.

```text
Datum und Arbeitsgrundlage
Aufgaben-ID und Ziel
Status und ggf. aktuell zuständiger Agent
Betroffene Dateien und konkurrierende Arbeiten
Was sich am Verhalten geändert hat
Was ausdrücklich unverändert blieb
Durchgeführte Tests und tatsächlich beobachtetes Ergebnis
Datenformat, Migration, Rückweg und Sicherungsnachweis
Offene Risiken, Entscheidungen und nächste konkrete Handlung
```

| Stand | Meilenstein | Beleg |
|---|---|---|
| 13.12.2026 | Zielbild für private Buchhaltung, Steuerplanung und lokale Assistenz | [Spec 1.0](SPEC_1.0.md) |
| 13.12.2026 | Kleinere Etappen, Privatkonto und zusätzliche Abnahmetests vorgeschlagen | [Review](../MAMRELIA_REVIEW.md) |
| 13.12.2026 | Lokale Version 0.1 mit getrenntem Beispielbetrieb und Wiederherstellung | [Testbericht](TEST_REPORT.md) |
| 13.12.2026 | Ist-Stand abgeglichen, A01 und A02 isoliert reproduziert, Übergabe und Plan erstellt | [Testmatrix](TESTMATRIX.md) und diese Seite |
| 13.12.2026 | 0.2 mit interaktiver Übersicht, Schnellzugriff, Migration 0003, Sicherungsnachweis und automatisiertem Wiederanlauf | [Versionsbericht](VERSION_0.2.md) |
| 13.12.2026 | 0.3 mit Rechnungen & PDF-Archiv, Live-Rechnungsvorschau, Zahlungsabhaken, §-19-Prüfung, Erstattungen, Anlagen/AfA, EÜR-Übersicht, zustandsloser Live-Einkommensteuer-Prognose (§ 32a EStG), Jahresabschluss & ZIP-Steuerpaket (Migrationen 0004–0005, Dark-Mode-Standard) | [Testmatrix](TESTMATRIX.md) und [Arbeitsplan](IMPLEMENTATION_PLAN.md) |
| 15.12.2026 | Lokale 3-stufige Belegerkennung (B06: ZUGFeRD/XRechnung-XML, PDF-Text, Tesseract-OCR im Docker-Image + Partner-Gedächtnis) als Vorbelegung in `/neu/` und `/beleg-auslesen/` inkl. Hermes-Agent-CLI und Docker/Dockge-Bereitstellung | [Testmatrix](TESTMATRIX.md) und [Architektur](ARCHITECTURE.md) |
| 29.12.2026 | Dauerhafte Absender-, Steuer- & Bankdaten-Speicherung direkt auf `/rechnungen/neu/` und `/rechnungen/<pk>/bearbeiten/` (`save_sender` + standardmäßig aktives `save_sender_default`), `TaxProfile.account_holder` (Migration 0006), 4er-IBAN-Normalisierung und zweispaltige Bankbox im Rechnungs-PDF | [Testmatrix](TESTMATRIX.md) und [Architektur](ARCHITECTURE.md) |
