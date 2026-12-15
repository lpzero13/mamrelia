# Arbeitsplan und Abnahmekriterien

[Übergabe](UEBERGABE.md) · [Entscheidungen und offene Fragen](DISCOVERY.md) · [Tests T01–T45](TESTMATRIX.md) · [Projekt](../PROJEKT.md)

**Planungsstand 13.12.2026.** Die Reihenfolge ist eine fachlich und technisch begründete Empfehlung. Der aktuelle Benutzerauftrag hat Vorrang. Die Aufgaben sind weder eine Zeitschätzung noch eine Zusage, alle Funktionen gleichzeitig zu entwickeln.

## 1. Wie der Plan zu lesen ist

- **P0** hat Vorrang vor den jeweils betroffenen Änderungen. Beispielsweise schützt A01 den nächsten Datenbankumbau. Eine unabhängige Verbesserung an der Oberfläche kann bereits vorher sinnvoll sein.
- **P1** vervollständigt den betrieblichen Alltag. **P2** baut die jahresbezogene Steuerrechnung und den Abschluss aus. **P3** betrifft spätere Komfort- oder Haushaltsfunktionen.
- **Offen** ist bisher nicht umgesetzt. **Teilweise** hat einen benannten Vorläufer in 0.1. **Befund** wurde reproduziert. **Entscheidung** hängt von einer lokalen Präferenz oder einem noch unbekannten Sachverhalt ab.
- Bei Übernahme einer Aufgabe Status, Zuständigkeit und Einstieg in der [Übergabe](UEBERGABE.md) vermerken. Die Kennung beibehalten, wenn sich die Priorität ändert. Eine erledigte Aufgabe mit Datum, Prüfnachweis und Einschränkungen ergänzen.
- F01–F09 in der Bestandsaufnahme sind **Fragen**. Die Aufgaben F10 und F11 unten betreffen Assistenz. T01–T45 sind Szenarien aus Spec und Review.

## 2. Sicherung und Wiederanlauf

### A01 · Sicherungen über Schemaänderungen hinweg erhalten

**P0 · Umgesetzt für 0002 → 0003 am 13.12.2026.** [Reproduktion](ENTWICKLUNG.md), [Leser](../ledger/backup.py), [Aufzeichnung](../ledger/domain.py) und [Migrationslauf](../tests/restore_flow.py) sind abgeglichen. Der CLI-Test prüft eine anschließende Sicherung vor und nach der ersten Änderung. Unbekannte Versionen, Spalten, fehlende Trigger und geänderte Buchungswerte werden abgewiesen. Für weitere Formate ist jeweils eine eigene Übergangsregel nötig.

1. In einem Test eine Datenbank mit dem tatsächlichen Migrationsstand 0002, Vorgang, Teilzahlung, Korrektur und Original erzeugen. Einen bekannten Satz an Digestwerten sowie die fachlichen Summen festhalten.
2. Die heutige stillschweigende Struktur als Version 1 dokumentieren und beim Lesen erkennen. Für neue Stände eine explizite Versionsangabe vorsehen. Keine alten Hashdaten nachträglich umschreiben.
3. Neue oder umbenannte Felder nur über bekannte, getestete Übergangsregeln auflösen. Eine zusätzliche Spalte mit definiertem leerem Altwert ist ein anderer Fall als ein fehlendes historisches Pflichtfeld.
4. Trigger und Audit nach dem Schemawechsel prüfen. Unerwartete Versionen und fehlerhafte Abbilder mit verständlichem Fehler melden. Ein ungeprüfter Stand darf nicht als erfolgreiche Kopie veröffentlicht werden.

**Abnahme.** Alte Sicherung in ein neues Ziel einspielen, Migration ausführen, ohne Bearbeitung der Altzeilen sichern und wieder öffnen. Danach einen neuen Vorgang anlegen, eine alte Buchung ändern und erneut zurückspielen. Alte Digests, alte Originale und unveränderte Jahreswerte stimmen. Gezielte Abweichungen werden weiterhin erkannt. Beide Übergänge als Tests hinterlegen.

### A02 · Sicherungsstatus aus dem tatsächlichen Ergebnis ableiten

**P0 · Lokal umgesetzt am 13.12.2026.** [Tests](../tests/test_backup.py) prüfen fehlende, fremde und ersetzte Kopien, Uhrzeiten, Ziel, Schlüssel, Historienbezug, Fehler und Rückspielprobe. [Betriebsgrenzen](OPERATIONS.md) beachten. Ein erfolgreicher Gerätewechsel braucht einen separaten Nachweis.

1. Zeit des erfolgreich geprüften Archivs, letzten Versuch, Fehler und letzte vollständige Rückspielprobe getrennt darstellen. Eine Probeentschlüsselung beim Erstellen ist kein durchgespielter Rechnerwechsel.
2. Den Nachweis eines Erfolgs erst nach der endgültigen Ablage veröffentlichen. Ablageort, Bestandskennung und Bezug zur konkreten Datei planen. Metadaten ohne Beträge und private Pfade führen.
3. Fehlende Schlüsseldatei, nicht verfügbares Ziel, falsche Generation, gelöschte Kopie und durch ein anderes Archiv ersetzte Datei unterscheiden. Keine automatische Löschung.

**Abnahme.** Ein leerer Ordner, eine neue fremde Datei, eine abgebrochene Kopie und ein fehlender Schlüssel liefern keinen grünen Status. Eine gültige Kopie wird mit richtigem Zeitpunkt erkannt. Ein neuer Fehlversuch bleibt sichtbar, obwohl es eine ältere gute Kopie gibt. Uhr und Ziel im Test kontrollieren, ohne 24 Stunden warten zu müssen.

### A03 · Wiederanlauf als wiederholbare Prüfung

**P0 · Lokaler Teil umgesetzt am 13.12.2026.** `test_two_generations_via_launcher` führt den beschriebenen Weg über drei Kopien aus. Die [Betriebsanleitung](OPERATIONS.md) beschreibt den noch offenen Versuch mit unabhängigem Medium und getrenntem Schlüssel.

Ein isolierter Test soll einen Datenbestand mit zwei Konten, XML, Bild, Teilzahlung, Storno und aktiver monatlicher Vorlage aufbauen. Der reguläre CLI-Weg sichert und stellt in einen neuen Ordner wieder her. Danach die fachlichen Ergebnisse, Rechte, Historie, aktuelle Sitzungen, Trigger und Dateien unabhängig prüfen. Eine zweite Sicherung aus dem wiederhergestellten Stand muss ebenfalls funktionieren.

**Abnahme.** Kein vorhandenes Ziel wird überschrieben. Falscher Schlüssel, beschädigte Daten, fehlendes Original und fehlender Speicherplatz führen zu einem verständlichen Abbruch. Der Test hinterlässt keine aktiven Testserver. Ein Betreiber kann die Probe mit [OPERATIONS.md](OPERATIONS.md) durchführen. Einen realen Test mit unabhängigem Medium getrennt dokumentieren.

## 3. Weitere Aufgaben für den Buchhaltungskern

| ID und Priorität | Stand | Ziel und Abhängigkeiten | Nachweis für Abschluss |
|---|---|---|---|
| A04 · P1 | Teilweise geprüft am 13.12.2026 | Der Wiederanlauftest prüft beide Konten über Anmeldung, Passwortwechsel, direkte Aufrufe und neue Passwörter nach Restore | Noch offen sind der Umgang mit verlorenem Zugang und eine Entscheidung zur Sichtbarkeit zurückgestellter Belege. T52 und T53 |
| A05 · P1 | Lokal umgesetzt am 13.12.2026 | Reproduzierbare Abhängigkeitsprüfung per SHA-256 in `Start.cmd` und Migrations-/Wiederanlauftest bis 0005 | `Start.cmd` erkennt Änderungen an `requirements.txt`. Lokales Git-Repository bei Bedarf manuell initialisieren |
| A06 · P1 | Lokal umgesetzt am 13.12.2026 | Filter nach Ursache und Vorgangsart, vollständige Aufgabenlisten, leere Jahre, Schnellzugriff und Tastatur | [Oberflächentest](VERSION_0.2.md), 320 bis 1.360 px und automatisierte Suche. Echter Handytest und sehr große Listen bleiben separate Prüfungen |
| A07 · P1 | Offen | Irrtümliche Privatbelege, Aufbewahrung, Sperrvermerke und kontrollierte Entfernung klären | Entscheidung je Dokumenttyp mit Zuständigkeit. Historische Nachweise geschützt. Zurückstellen, Sichtbarkeit und zulässige Löschung im UI eindeutig getrennt. T23 |
| A08 · P1 | Offen | Diagnose und Änderungsübersicht für die Verwaltung | Technische Fehler ohne Steuerinhalte nachvollziehbar. Historie einschließlich Neuzuordnung und Änderungen ohne Vorgangsbezug auffindbar. Exportrechte separat geprüft |
| A09 · P1 | Teilweise | Zeitlich gültiger Zahlungsweg und Kontowechsel. F02, A01 | Wechsel Mitte des Jahres und privat bezahlte Ausnahme funktionieren ohne Änderung früherer Zahlungen. T06 und T36 |
| A10 · P1 | Beschriftung umgesetzt am 13.12.2026 | Monatsprüfung und Aufgaben zeigen den heutigen Stand. Monatsfilter ändert nur die Zahlungsliste | `test_overview_period_and_tasks`. Historischer Stichtagsbericht steht aus, falls benötigt |

## 4. Zahlungen, Gutschriften und Vorlagen

| ID und Priorität | Stand | Ziel und Abhängigkeiten | Nachweis für Abschluss |
|---|---|---|---|
| B01 · P1 | Teilweise | Zahlung von ihrer Zuordnung trennen und Positionsaufteilungen ermöglichen. A01, F01 | Alle 0.1-Zahlungen genau einmal übergeleitet. Zwei Raten, eine Sammelzahlung auf mehrere Vorgänge, unzugeordneter Rest und Centverteilung geprüft. T03, T08 |
| B02 · P1 | Offen | Plattformabrechnung und Studiogutschrift. F01, B01 | Fiktive 300 € Honorar und 15 € Gebühr können unter bestätigter Annahme mit 285 € Bankeingang abgestimmt werden. Keine zusätzliche Einnahme durch Auszahlung oder zweite Rechnung. T05 |
| B03 · P1 | Zurückgestellt (nicht benötigt) | Bank-CSV-Import auf Nutzerwunsch entfernt; Zahlungen werden direkt an Rechnungen und Vorgängen abgehakt | Bei späterem Bedarf wieder aufnehmbar |
| B04 · P1 | Lokal umgesetzt am 13.12.2026 | Wirtschaftliche Rückzahlung als eigener Vorgang im tatsächlichen Rückzahlungsjahr | `test_economic_refund_across_years`. Ursprüngliche Zahlung bleibt sichtbar |
| B05 · P3 | Teilweise | Vorlagen mit Start, Ende, Auslassen und Nachholen. Bedienbedarf prüfen | Monatswechsel, Schaltjahr, Pause und Ende erzeugen weder Doppelposten noch ungeprüfte Zahlungen |
| B06 · P3 | Lokal umgesetzt am 15.12.2026 | Lokale 3-stufige Belegerkennung (ZUGFeRD/XRechnung-XML → PDF-Text → lokales Tesseract-OCR + Partner-Gedächtnis) als reine Formular-Vorbelegung zur menschlichen Prüfung | `test_receipt_extraction_amazon_pdf_zugferd_and_partner_memory`. Originale bleiben unverändert; keine automatische Buchung. T24, T31 |

## 5. Rechnungen und Umsatzsteuerstatus

| ID und Priorität | Stand | Ziel und Abhängigkeiten | Nachweis für Abschluss |
|---|---|---|---|
| C01 · P1 | Lokal umgesetzt am 13.12.2026 | `TaxProfile` für Absender, Bankverbindung, USt-Status (`unknown`, `small_business`, `standard`, `exempt`) und Vorjahreswerte | Einstellungen → Steuer- & Rechnungsprofil; Ausgabe bei `unknown` gesperrt |
| C02 · P1 | Lokal umgesetzt am 13.12.2026 | Kundenstamm (`Customer`), Leistungsstamm (`ServiceItem`), Rechnungsentwürfe und Warnung bei Gutschrift-Partnern | `/kunden/`, `/leistungen/`, `/rechnungen/neu/` |
| C03 · P1 | Lokal umgesetzt am 13.12.2026 | §-19-UStG-Schwellenprüfung (25.000 € / 100.000 €) inkl. weiterer Umsätze und offener Forderungen | `test_kleinunternehmer_thresholds`, Anzeige in Rechnungen und EÜR |
| C04 · P1 | Lokal umgesetzt am 13.12.2026 | Kontrollierte Rechnungsausgabe, lokaler PDF-Generator, SHA-256-Archivierung, automatischer offener Posten und direktes Zahlungsabhaken | `test_invoice_lifecycle_pdf_and_cross_year_checkoff`, SQLite-Schutztrigger 0005 |
| C05 · P1 | Teilweise | Strukturierte Eingangsrechnungen prüfen und Widersprüche anzeigen | Original-XML und Container erhalten. Beispielprofile getestet. Abweichende Darstellung blockiert automatische Übernahme. T24, T43 |
| C06 · P2 | Lokal umgesetzt am 13.12.2026 | Nummerierte Stornorechnung als eigenes PDF mit Verweis auf Originalrechnung | `test_invoice_cancellation_and_standard_vat` |

Eigene strukturierte Ausgangsrechnungen erst bei geklärtem Bedarf und geprüftem Format ergänzen. Für 0.1 gibt es keine produktive Rechnungsausgabe oder steuerlich freigegebene Textvorlage.

## 6. Jahresbezogene Steuerrechnung

| ID | Stand | Ziel und Abhängigkeiten | Nachweis für Abschluss |
|---|---|---|---|
| D01 · P2 | Lokal umgesetzt am 13.12.2026 | EÜR-Ergebnisrechnung kombiniert Zahlungen, AfA/GWG und Anlagenabgänge ohne Doppelzählung | `test_assets_afa_aveuer_and_no_double_counting` |
| D02 · P2 | Lokal umgesetzt am 13.12.2026 | Anlagenregister (`Asset`), lineare AfA, GWG, Sammelposten, Abgang/Restbuchwert und AVEÜR | `test_assets_afa_aveuer_and_no_double_counting` |
| D03 · P2 | Lokal umgesetzt am 13.12.2026 | Strukturierte Anlage-EÜR-Übertragungshilfe (KZ-Hinweise) und AVEÜR in Ansicht und Export | Interne Übertragungshilfe für ELSTER, amtliche Endprüfung bleibt beim Betreiber |
| D04 · P2 | Offen | Sonderaufzeichnungen und fachliche Prüfhinweise. F03, D01 | Enthaltene Fälle je Tätigkeit dokumentiert. Keine doppelte Tagespauschale und keine doppelte Berücksichtigung von Pauschale und Einzelaufwand. T11, T21, T35 |
| D05 · P2 | Lokal umgesetzt am 13.12.2026 | Versionierte Jahresabschlüsse (`YearSnapshot`) mit Trigger-Schutz und Änderungserkennung | `test_year_closing_snapshot_and_zip_export` |
| D06 · P2 | Lokal umgesetzt am 13.12.2026 | Komplett-Exportpaket (ZIP) mit CSVs, EÜR-PDF, Originalen und SHA-256-`MANIFEST.json` | `test_year_closing_snapshot_and_zip_export` |

## 7. Spätere Module und Betrieb

| ID | Stand | Gegenstand | Wann sinnvoll und wann fertig? |
|---|---|---|---|
| E01 · P3 | Lokal umgesetzt am 13.12.2026 | Zustandsloses Info-Tool ohne Datenbankspeicherung privater Lohndaten, ausschließlich für Verwaltung (`is_staff`) | `test_income_tax_tariff_splitting_progression_and_reserve`. Keine privaten Daten in Datenbank oder ZIP-Export |
| E02 · P3 | Lokal umgesetzt am 13.12.2026 | Deterministische Live-Einkommensteuer-Prognose (§ 32a/§ 32b EStG 2025/2026, SolZ, KiSt), Einzel- vs. Zusammenveranlagung, Nachzahlung/Erstattung, Rücklagen-Sparbedarf und Steuereffekt der Selbstständigkeit | `test_income_tax_tariff_splitting_progression_and_reserve` |
| F10 · P3 | Offen | Nur lesende Quellensuche | F07 und ausdrücklicher Auftrag zur betreffenden Umgebung. Zeitlich passende Fundstellen reproduzierbar. Offline-Betrieb geprüft. T29, T32 |
| F11 · P3 | Offen | Lokale Hinweise und Szenarien | F10 und rechnerisch geprüfte Varianten. Quellenpflicht, Relevanz, Deduplizierung, kein autonomes Buchen und keine Übertragung vertraulicher Inhalte. T29–T32 |
| G01 · bei Bedarf | Entscheidung | Server, VM, internes HTTPS, VPN, Sicherungsziele und reales Mobilgerät | F05–F07 geklärt. Separater Testbetrieb, HTTPS-Prüfung, Wiederanlauf und Ausfall beim Upload bestanden. Kein öffentlich erreichbarer Dienst |
| G02 · bei Bedarf | Entscheidung | PostgreSQL und ggf. bestehendes Archiv | Nach belegtem Bedarf. A01, A03 und G01 berücksichtigen. Gleiche fachliche Werte, Rollen, Originale, Schutzfunktionen und Wiederherstellung vor Umschaltung belegt |

## 8. Wann ist ein Stand freigabefähig?

### Für einen lokalen Probelauf

Aktueller Code startet in einer neuen Umgebung, lässt die wichtigsten Abläufe mit synthetischen Daten zu, hält Demo und eigene Daten getrennt und unterstützt Rückspielen. Der lokale Probelauf ist für 0.1 und [0.2](VERSION_0.2.md) belegt. Ungeprüfte Funktionen bleiben sichtbar eingeschränkt.

### Für verlässlichen laufenden Betrieb

Tatsächliche Standardfälle des Betriebs sind erfasst und mit unabhängigen Beispielen verglichen. Zugriffsrechte, Korrekturen und relevante Ausfallfälle funktionieren. Sicherungsziel und Schlüsselkopie befinden sich in getrennten Ausfallbereichen. Ein Wiederanlauf wurde außerhalb der Arbeitsinstallation nachvollzogen. Der Betreiber hat den tatsächlichen Ablauf und die offenen Grenzen im [Verfahrensentwurf](VERFAHRENSDOKUMENTATION.md) konkretisiert.

### Für Jahresabschluss und Steuerplanung

Ein genau benannter Zeitraum und Regelstand sind fachlich geprüft. Alle relevanten amtlichen Werte führen zu ihrer Herleitung zurück. Nicht unterstützte Sachverhalte sind geklärt oder sichtbar ausgenommen. Der private Prognosestand nennt seine eigene Abdeckung. Eine laufende Buchhaltung ist kein Nachweis dieser Freigabe.

### Für jede technische Änderung

- [ ] Akzeptanzfall vor der Änderung beschrieben und nach der Änderung geprüft.
- [ ] Betroffene Rollen, alte Daten, Fehler- und Wiederholungswege berücksichtigt.
- [ ] Datenänderungen einschließlich Wiederherstellung und Rückweg untersucht.
- [ ] Tatsächliche Testausgaben und Restunsicherheiten dokumentiert.
- [ ] Zuständige Projektunterlagen, Testmatrix und Übergabe aktualisiert.
