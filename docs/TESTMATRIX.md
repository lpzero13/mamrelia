# Testmatrix von der Idee bis zum Nachweis

[Arbeitsplan](IMPLEMENTATION_PLAN.md) · [Testbericht 0.1](TEST_REPORT.md) · [Ausführbare Tests](../tests/test_ledger.py) · [Prüfanleitung](ENTWICKLUNG.md)

**Stichtag 13.12.2026.** T01 bis T35 stammen aus [Spec 1.0, Abschnitt 16](SPEC_1.0.md). T36 bis T45 stammen aus [Review, Abschnitt 6](../MAMRELIA_REVIEW.md). Die IDs beschreiben Anforderungen. Eine Testmethode kann mehrere Aspekte prüfen und ein Fachfall mehrere Tests erfordern. Aus der Anzahl der Methoden lässt sich deshalb kein Abdeckungsprozentsatz ableiten.

## 1. Aktueller Prüfstand

Bei der Dokumentationsaufnahme liefen die Befehle mit eigenem temporärem Datenordner und getrenntem Sicherungsziel. Python 3.12.10, SQLite 3.49.1 und Django 5.2.20. Kein Zugriff auf produktive Belege.

| Prüfung | Beobachtung |
|---|---|
| `manage.py check` | 0 gemeldete Probleme |
| `manage.py makemigrations --dry-run --check` | Keine ausstehenden Modelländerungen erkannt |
| `manage.py test -v 2` | 36 entdeckt, 36 erfolgreich. Django-Testdatenbank und isolierte SQLite-Dateien für den CLI-Test |
| `manage.py check --deploy` | W004, W008, W012 und W016 offen. Erfolgscode bedeutet hier keine Netzwerkfreigabe |
| `python -m pip check` | Keine inkonsistenten installierten Paketabhängigkeiten gemeldet |
| `python -m ruff check ledger mamrelia tests start.py manage.py --no-cache` | Prüfung erfolgreich |
| Frische Demo, Sicherung und Wiederherstellung | 624.000 Cent Einnahmen, 156.000 Cent Ausgaben, 468.000 Cent Gewinn. Alle sieben vorgesehenen SQLite-Trigger im wiederhergestellten Testbestand |
| A01 bis A04 | Migrationsstand 0002 mit synthetischen Daten, drei CLI-Sicherungen und Restores, Rollen und Passwortwechsel. Negative Tests mit Schlüssel-, Datei-, Schema- und Speicherfehlern |
| Chromium | [Browserprotokoll und Vorschauen](VERSION_0.2.md) mit isolierter Demo und eigener Testeinrichtung |

Die frühere Browserprüfung ist im [Testbericht 0.1](TEST_REPORT.md) beschrieben. Ein realer Handytest, unabhängiger physischer Datenträger und ein tatsächlicher Proxmox-Wiederanlauf sind weiterhin offen.

## 2. Die 36 Testmethoden im Quellcode

Die Tests liegen in [test_ledger.py](../tests/test_ledger.py), [test_backup.py](../tests/test_backup.py) und [test_suite_extended.py](../tests/test_suite_extended.py). Ein Beispiel für eine gezielte Ausführung nach der [isolierten Vorbereitung](ENTWICKLUNG.md) ist `& $py manage.py test tests.test_ledger.LedgerTest.test_open_then_split_in_two_years -v 2`.

| Methode | Was die Methode tatsächlich prüft |
|---|---|
| `test_money` | Deutsche Betragsschreibweise, Ziffern mit Dezimalpunkt, Centbetrag und ungültige Eingaben |
| `test_personal_account_and_category` | Bezahlte Einnahme und privat bezahlte Miete, gespeicherte Kategorien, Wirkungssummen und Anzeige im Jahr |
| `test_open_then_split_in_two_years` | Offener Vorgang, wiederholte Zahlungs-UUID, veralteter Stand, zu hohe Rate und Zahlung in zwei Kalenderjahren |
| `test_duplicate_prevention_and_distinct_same_day` | Wiederholter Erfassungsauftrag und ausdrückliche Bestätigung eines zweiten gleichartigen Vorgangs |
| `test_private_share_rounds_per_entry` | Drei Zahlungen zu einem Cent bei 50 % Anteil ergeben zwei Cent Aufwand und einen Cent Entnahme |
| `test_bad_categories_and_future` | Falsche Kategorie zur Vorgangsart, Zahlung in der Zukunft und negativer Betrag abgewiesen |
| `test_correction_history_void_and_protection` | Begründete Änderung, Konflikt bei alter Revision, Reihenfolge beim Storno und Datenbankverbot für ein direktes Audit-Update |
| `test_monthly_proposals_no_auto_post` | Vorlage erzeugt Vorschlag. Nach Übernahme kein zweiter Vorschlag im Monat und keine neue automatische Zahlung |
| `test_permissions` | Unzulässige Verwaltungsaktionen, CSV, Profilschreiben, CSRF und anonymer Dateizugriff. Kein Test eines privaten Haushaltsbereichs |
| `test_invoice_xml_and_image` | XML identisch gespeichert, Duplikat vermieden, Download und Cache-Schutz, Zuordnung und Aufhebung, Filter nach zuvor vorhandenem Nachweis, geschützte Bytes und Bildvorschau |
| `test_reject_spoofed_documents` | Falsche PDF- und PNG-Inhalte sowie XML mit DTD gelangen in diesen Testfällen nicht in die Dokumenttabelle |
| `test_csv_and_search` | Suche nach einem Betrag und Entschärfung eines ausgewählten formelartigen Titels in der CSV |
| `test_encrypted_restore` | Verschlüsselung eines synthetischen SQLite-Abbilds und bytegleiche Wiederherstellung. Ein bestehender Zielordner und ein beschädigter Tag werden abgewiesen. Ein fehlendes Original wird erkannt |
| `test_overview_period_and_tasks` | Zahlungsjahr, Diagrammwerte, leeres Jahr, über drei Treffer, Typfilter, Vorlagen und optionales Leistungsdatum im CSV |
| `test_quick_search_requires_login_and_csrf` | Anonyme, fehlende CSRF-Bestätigung und falsche Methode, fünf Vorschläge, Trefferzahl, XML, Sonderzeichen und Datenumfang |
| `test_strict_snapshot_reader` | Unbekanntes Format, fehlende Werte und nicht registrierte Spalte verhindern Freigabe |
| `test_silent_field_change_and_trigger_loss` | Unprotokolliertes Leistungsdatum und entfernter Zahlungstrigger werden erkannt |
| `test_success_and_attempt_are_separate` | Simulierte Uhr, Platzhalterdatei, erfolgreicher Restore, geänderte Dateizeit, fehlender Speicherplatz beim Verschlüsseln und spätere gültige Kopie |
| `test_failed_publication_never_looks_current` | Fehlender Platz für den Nachweis selbst zeigt eine Warnung im laufenden Prozess |
| `test_archive_identity_and_availability` | Fremde, ersetzte und entfernte Kopie, anderer Schlüssel, fehlender Schlüssel, Ziel und Historienzuordnung |
| `test_two_generations_via_launcher` | [Ablauf](../tests/restore_flow.py) mit echtem 0002-Schema, synthetischen Originalen, Korrektur, Zahlung und Storno. CLI-Sicherung und Restore vor und nach 0003–0005, danach Korrektur und Neuanlage. Beide echten Login- und Passwortwechselwege, direkte Rechte, Digestwerte, Sitzungen, Summen, Originale, Trigger und Abbruchfälle |
| `test_invoice_lifecycle_pdf_and_cross_year_checkoff` | Rechnungsentwurf, Sperre bei unbekanntem USt-Status, Ausstellen mit Nummernvergabe und unveränderlichem PDF, Trigger-Schutz ausgestellter Rechnungen und jahresübergreifendes Abhaken (Dezember → Januar) |
| `test_invoice_cancellation_and_standard_vat` | Regelbesteuerung (19 % USt), Partner mit Gutschriftverfahren, nummerierte Stornorechnung als eigenes PDF und Storno des unbezahlten offenen Postens |
| `test_kleinunternehmer_thresholds` | §-19-UStG-Schwellenprüfung: unbekanntes Vorjahr, unter 25.000 €, Vorjahr überschritten und Vorschau inkl. offener Forderungen |
| `test_economic_refund_across_years` | Wirtschaftliche Erstattung nach Jahreswechsel als eigener Gegenposten ohne Veränderung des Vorjahresgewinns |
| `test_assets_afa_aveuer_and_no_double_counting` | Lineare zeitanteilige AfA, GWG-Sofortabschreibung, Anlagenabgang mit Restbuchwert/Erlös und Verhinderung von Doppelabzug in der EÜR |
| `test_year_closing_snapshot_and_zip_export` | Unveränderlicher Jahresabschluss mit Trigger-Schutz, Wiederholungsschutz und ZIP-Komplettexport mit SHA-256-Manifestprüfung aller Dateien |
| `test_hidden_doc_staff_only_and_demo_pages` | Zugriffsverbot (403) für Nicht-Verwaltung auf zurückgestellte Belege sowie vollständiger Seitenabruf aller neuen Routen |
| `test_demo_seed_creates_complete_workspace` | Isolierter Demo-Seed mit Steuerprofil, Kunden, Leistungen, ausgestellter offener Rechnung, Beispielanlage und Steuerprognose |
| `test_income_tax_tariff_splitting_progression_and_reserve` | Gesetzliche §-32a-EStG-2025/2026-Tarifgrenzen, SolZ-Freigrenzen, Einzel- vs. Zusammenveranlagung, EÜR-Steuereffekt, Rücklagen-Sparbedarf, Live-Rechnungsvorschau und Staff-Zugriffsschutz auf `/steuer/` |
| `test_manual_entry_with_optional_file_and_extended_euer_category` | Manuelle Belegerfassung auf `/neu/` mit erweiterter amtlicher EÜR-Kategorie (`legal_tax` → KZ 194 · Zeile 47) und direkt angehängter Originaldatei in derselben Transaktion |
| `test_monthly_grouped_incomes_expenses_and_quick_pay` | Monatsgruppierte Einnahmen & Rechnungen (`/rechnungen/`), Ausgaben mit Kategoriefilter (`/ausgaben/`), 1-Klick-Abhaken/Zurücksetzen auf manuellen Vorgängen sowie steuerfreie Einnahmen (§ 3 Nr. 26 EStG · KZ 240) |
| `test_hermes_agent_cli_recategorize_and_backup_integrity` | Auditiertes Umkategorisieren über `manage.py agent recategorize`, nicht anmeldefähiges Bot-Konto `hermes` sowie vollständige `backup.validate`-Integrität nach Agentenänderung |
| `test_receipt_extraction_amazon_pdf_zugferd_and_partner_memory` | Lokale 3-Stufen-Belegerkennung: digitales PDF (`/beleg-auslesen/`), eingebettetes ZUGFeRD-CII-XML im PDF, direktes UBL-XRechnung-XML mit Eingangs-Vorbelegung (`/neu/?doc=`), Partner-Gedächtnis sowie Login-/CSRF-/Methodenschutz |
| `test_invoice_sender_bank_defaults_persistence_and_pdf_formatting` | Sofortiges Speichern (`save_sender` per POST und AJAX) und Standardübernahme (`save_sender_default`) von Absender-, Steuer- und Bankdaten inkl. `TaxProfile.account_holder`, Non-Staff-Sperre (403), Erhalt von Entwurf und Bankdaten bei fehlgeschlagenem Ausstellen, 4er-IBAN-Formatierung und zweispaltige Bankbox im PDF |
| `test_audit_regressions_payment_encrypted_pdf_assets_and_euer` | Regressionstests zu Audit-Funden: `invoice_pay`-Fehlerbehandlung ohne stille Vollzahlung, `key`-Idempotenz und Revisions-/Kontoprüfung, passwortgeschütztes PDF auf `/beleg-auslesen/` ohne HTTP 500, Freigabe des `OneToOne`-Vorgangs bei Anlagenstorno, Sammelposten-Abgang nach Jahr 5, KZ-123-Konsistenz und KZ-240-Ausweis im EÜR-PDF |

`test_encrypted_restore` nutzt eine serialisierte Testdatenbank. `RestoreCycle` startet die CLI mit temporären Datenverzeichnissen, ohne einen Server zu starten. Die Altbestandsdaten bestehen aus einem tatsächlichen Migrationsstand und gezielt aufgebauten Historieneinträgen. Ein echter vollständiger Verlust des Rechners wurde nicht simuliert.

## 3. Abgleich aller 45 Anforderungen

**Belegt** bezeichnet den konkret beschriebenen Kernfall. **Teilweise** benennt einen prüfbaren Ausschnitt. **Offen** bedeutet, dass der geforderte Nachweis fehlt. Die dritte Spalte nennt die wichtigste verbleibende Arbeit. Bei offenen Rechtsfragen sind die Sollwerte vor Implementierung erneut zu bestätigen.

| Fall | Stand | Nachweis oder fehlender Schritt |
|---|---|---|
| T01 | Teilweise | Der generelle Jahreswechsel ist über T03 abgedeckt. Eigener Referenzfall für die einmalige Dezemberfortbildung mit Zahlung am 05.01. fehlt. D01 |
| T02 | Offen | Wiederkehrende Zahlung mit Fälligkeit, wirtschaftlicher Zuordnung und sämtlichen Ausnahmebedingungen über den Jahreswechsel prüfen. D01 |
| T03 | Belegt | 300 € Forderung, 100 € im ersten und 200 € im zweiten Jahr. Offener Rest und Jahreswerte im Teilzahlungstest. Die tatsächliche Rechnungsausgabe bleibt C04 |
| T04 | Teilweise | Datei-Hash und doppelte Formularaufträge geprüft. Wiederholung und Überlappung eines Bankimports fehlen. B03 |
| T05 | Offen | Studio- oder Plattformgutschrift, verrechnete Gebühr und Bankeingang als abgestimmter Fall. B02 |
| T06 | Teilweise | Privat bezahlte Miete ist geprüft. Explizite Einzahlung aufs Geschäftskonto und Ausnahmen als eigene Fälle ergänzen. A09 |
| T07 | Offen | Beispielgerät mit enthaltener Umsatzsteuer, Grenzprüfung und tatsächlicher Abschreibungsbasis getrennt belegen. D02 |
| T08 | Offen | Zwei Gegenstände in einem Beleg, Einzelbewertung und selbständige Nutzbarkeit. B01 und D02 |
| T09 | Offen | Aktivierung, Jahresübertrag, Verkauf, Erlös und Restbuchwert ohne doppelte AfA. D02 |
| T10 | Offen | Jahresweite Entscheidung beim Sammelposten mit mehreren Wirtschaftsgütern und Abgang. D02 |
| T11 | Offen | Mehrere Tätigkeiten derselben Person, 220 Testtage und zutreffende Jahresgrenze. D04 |
| T12 | Offen | Kategorie Raummiete vorhanden. Exakte Zuordnung zu 2026-Zeile 40/KZ 150 und Tagespauschale 67/KZ 163 samt Formularprüfung fehlt. D03 |
| T13 | Offen | Gleichlautende Kennzahlen in verschiedenen Abschnitten und nicht additive Davon-Felder. D03 |
| T14 | Offen | Ungeprüfter Folgejahrgang erlaubt nur vorläufige Ansicht, kein als amtlich bezeichneter Abschluss. D03 |
| T15 | Offen | Gründung und Übergang direkt unter, auf und über die einschlägige Grenze. C03 |
| T16 | Offen | Bestehender Betrieb mit zulässigem Vorjahr und Risiko für das Folgejahr. C03 |
| T17 | Offen | Exakte laufende Grenze und anschließend der vollständig zu prüfende Umsatz. C03 |
| T18 | Offen | Vorjahreswert schließt bisherige Rechnungsvorlage aus. C01 und C03 |
| T19 | Offen | Mehrere Tätigkeiten derselben Person mit Anlagenverkauf und Ausnahmen. C01 und C03 |
| T20 | Offen | Anzahlung, Teilzahlung, Rückerstattung und Storno im Umsatzsteuerkontext. Die Zahlungsaufteilung allein genügt nicht. B04 und C03 |
| T21 | Offen | Ausländische Softwareleistung als begründeter Prüffall trotz Kleinunternehmerstatus. C03 |
| T22 | Offen | Historische Empfängerdaten und unveränderte ausgestellte PDF-Fassung nach Stammdatenänderung. C04 |
| T23 | Teilweise | Geschützte Historie, Storno und unveränderte Belegbytes geprüft. Entwürfe, Festschreibung, Aufbewahrung und zulässige Löschung fehlen. A07 und D05 |
| T24 | Teilweise | Einfaches XML bleibt bytegleich. Keine Profilprüfung mit echtem strukturellem Testformat oder eingebetteter ZUGFeRD-Datei. C05 |
| T25 | Offen | Haushaltsfall mit zwei Arbeitslöhnen und einmalig übernommener EÜR. E02 |
| T26 | Offen | Lohnsteuer, Vorauszahlungen, private Versicherungsbeiträge und Erstattungen. E02 |
| T27 | Offen | Kind, Elterngeld und Progressionswirkung oder ausdrücklich unvollständiger Rechenstand. E02 |
| T28 | Offen | Jahresbezogene Tarifgrenzen und Rundung im Grund- und Splittingfall. E02 |
| T29 | Offen | Unbelegte Aussage und falscher Geltungszeitraum verhindern übernehmbaren Hinweis. F10 und F11 |
| T30 | Offen | Wiederholung, kleine Vorteile und wesentliche Risiken getrennt behandeln. F11 |
| T31 | Teilweise | Ungültige Dateien und XML mit DTD abgewiesen. Isolierter Parserbetrieb und Einfluss unzuverlässiger Modelltexte noch offen. B06 und F11 |
| T32 | Offen | Die heutige App hat keine Vault-Abhängigkeit. Ausfallversuch nach tatsächlicher Anbindung wiederholen. F10 |
| T33 | Teilweise | Verschlüsselung, Rückspielprobe, Wiederanmeldung und XML geprüft. Künftige Rechnungen, Formulare und vollständiger Wiederanlauf auf anderem Gerät fehlen. A03 und D06 |
| T34 | Offen | Frühere Vorgangsrevisionen vorhanden, aber keine Jahresversion und keine Erkennung abhängiger Folgejahre. D05 |
| T35 | Offen | Zulässigkeit und Wahl zwischen tatsächlichem Aufwand und Betriebsausgabenpauschale. D04 |
| T36 | Teilweise | 300 € Einnahme, 120 € Ausgabe, 180 € Gewinn, 300 € Entnahmen und 120 € Einlagen belegt. Zweifacher Zahlungsabgleich über echten Import fehlt. A09 und B03 |
| T37 | Teilweise | Zweiter gleicher manueller Vorgang lässt sich bestätigen. Bei zwei echten gleich hohen Zahlungen ohne Bank-ID fehlt die Importwiederholung. B03 |
| T38 | Offen | Doppelklickschutz für Vorgänge ersetzt keinen parallelen Rechnungsausgabetest. C04 |
| T39 | Offen | Nach älterer Sicherung neuere ausgegebene Nummer erkennen und Neuausgabe bis zum Abgleich verhindern. C04 |
| T40 | Offen | Wiederholter Übertrag Zeile 91, nachträglich korrigierte Miete und geänderte Übertragungsmarken. D03 und D05 |
| T41 | Offen | Betrieblicher Abschluss bei fehlenden privaten Angaben und dokumentierter offener Forderung. D05 |
| T42 | Offen | Bestehende betriebliche Rechte teilweise geprüft. Für Haushaltsdaten fehlen Modell, Rechte und eigener Exporttest. E01 |
| T43 | Offen | Unterschiedliche Beträge in Bildteil und eingebettetem XML erkennen. C05 |
| T44 | Offen | Erwarteter Saldo 300 €, verbleibender Sparbedarf 220 € nach 80 € echter Rücklage. E02 |
| T45 | Belegt | Fehlendes Original wird in einer bewusst beschädigten Testkopie erkannt und mit Referenz gemeldet. Weitere Variante mit geänderten Bytes ergänzen. A03 |

## 4. Weitere Regressionstests

Diese Szenarien ergänzen die historischen Nummern. T46 und T47 haben seit 0.2 automatisierte Nachweise in [test_backup.py](../tests/test_backup.py). T50 ist durch Namen der sieben Trigger und einzelne Schreibverbote teilweise abgesichert. Ein vollständiger Tabellenumbau bleibt zu testen.

| ID | Eingabe oder Störung | Erwartete Eigenschaft |
|---|---|---|
| T46 | Migration eines alten, danach unberührten Vorgangs mit neuem optionalem Feld | Eine offiziell unterstützte Migration erhält die Prüf- und Sicherungsfähigkeit einschließlich aller Digestwerte. A01 |
| T47 | Fremde frische Archivdatei, fehlender Schlüssel, verschobene oder unvollständige Kopie | Keine falsche Erfolgsmeldung, verständlicher Wiederherstellungsweg. A02 |
| T48 | Drei Teilzahlungen à 1 Cent zu 50 % über Silvester | Ein Cent Anteil im ersten und ein Cent im zweiten Jahr bei einer Rate im Dezember. Keine Neurundung beim Jahresfilter |
| T49 | Zwei gleichzeitig geöffnete Zahlungsdialoge mit gleicher Revision und verschiedenen UUIDs | Nur der passende Aktualisierungsstand wird angenommen. Kein negativer Rest. Mit echten parallelen Verbindungen testen |
| T50 | Neue SQLite-Migration baut eine Tabelle um | Alle vorgesehenen sieben Schutzwirkungen bestehen weiterhin oder werden durch dokumentierte gleichwertige Regeln ersetzt |
| T51 | Abbruch nach Änderung des Vorgangs vor dem Audit-Eintrag | Rollback lässt keine Teiländerung stehen. Wiederholung genau einmal wirksam |
| T52 | Benutzerwechsel und direkte Datei-Adresse eines zurückgestellten Dokuments | Tatsächlicher Zugriff entspricht der konkret beschlossenen Berechtigung. Ausblenden ist keine Datenisolation |
| T53 | Alter Sicherungsstand, abweichendes Passwort oder deaktiviertes Konto seit dem Sicherungszeitpunkt | Nach Wiederanlauf muss der Betreiber den tatsächlich gültigen Berechtigungsstand verifizieren können |

Für jeden neuen Nachweis das Szenario, die konkrete Testmethode oder den manuellen Bericht, Eingabefassung, tatsächliche Ausgabe und noch verbleibende Varianten nachtragen.
