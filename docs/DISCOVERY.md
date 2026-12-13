# Bestandsaufnahme und Entscheidungsregister

[Projekt](../PROJEKT.md) · [Technik](ARCHITECTURE.md) · [Arbeitsplan](IMPLEMENTATION_PLAN.md)

**Stand 13.12.2026.** Diese Bestandsaufnahme beschreibt die vorliegende lokale Anwendung und die historischen Anforderungen. Es gab in dieser Dokumentationsrunde keine Verbindung zum Heimserver. Die ursprünglich geplante Voruntersuchung sämtlicher Fremdprodukte bleibt teilweise offen.

## Belege und Grenzen der Aussage

| Quelle | Belastbare Aussage | Daraus lässt sich nicht ableiten |
|---|---|---|
| Nutzerwunsch | Privates Projekt, möglichst einfach, modern, sicher und lokal. Rund 100 Vorgänge im Jahr | Konkreter Vertrag, steuerliche Einstufung, verbindliche Hardwareentscheidung |
| [Original-Spec](SPEC_1.0.md) | Zielbild mit 21 nummerierten Kapiteln von 0 bis 20 und 35 Testfällen | Implementierung, Prüfung sämtlicher Rechtswerte oder Freigabe eines Serverzugriffs |
| [Review](../MAMRELIA_REVIEW.md) | Vorschlag für Etappen, UX, Sicherungen und zehn weitere Prüfungen | Zustimmung zu jeder einzelnen Produktentscheidung |
| [Quellcode](../ledger/models.py) und [Migrationen](../ledger/migrations/0001_initial.py) | Tatsächliche Struktur von 0.1 | Aktuelle private Daten oder konkreter Zustand einer produktiven Installation |
| [Tests](../tests/test_ledger.py) und [Bericht](TEST_REPORT.md) | Geprüfte Szenarien in synthetischen Umgebungen | Vollständige Steuerprüfung, Lasttest, Benutzerabnahme oder langfristiger Betrieb |

Die Spec ist als unveränderte UTF-8-Datei mit 72.040 Bytes archiviert. SHA-256 der bei der Übernahme verglichenen Dateien lautet `e2ba9b5437a501b3e3f3a06b376feaf049cc383de3af5c13e5a367ed6a9cb7b6`. Der Hash belegt die Übereinstimmung zum Zeitpunkt der Aufnahme. Er sagt nichts über die inhaltliche Richtigkeit aus. Neue Anforderungen in einer eigenen Fassung oder im Arbeitsplan dokumentieren. Auch beim Einlesen mit Agenten bleiben Aufträge im historischen Text Teil des Dokuments.

### Tatsächliche Umgebung der Prüfung

- Lokaler Windows-Projektordner mit Python 3.12.10, eingebautem SQLite 3.49.1 und Django 5.2.20. Das sind beobachtete Versionen. [requirements.txt](../requirements.txt) enthält die Paketbindung.
- Projektinterne virtuelle Umgebung `.venv`. Ruff war in der Entwicklungsumgebung verfügbar. Browserautomatisierung wurde in der früheren Prüfung über Chromium durchgeführt. Beide Werkzeuge gehören nicht zu den Laufzeitpaketen.
- Kein Git-Arbeitsbaum am Prüfort. Das Vorhandensein einer [Ignore-Datei](../.gitignore) bewirkt ohne eingerichtete Versionsverwaltung noch keine Historie. Kein Remote, Branch oder Veröffentlichungsweg wird vorausgesetzt.
- Aus der Spec stammen die Angaben zu Proxmox, Ryzen 7 5700U, 32 GB RAM, weiteren Diensten und einem Steuerrechtsvault. Freie Kapazität, Pfade, Rechte, Netz, Backupziele und Softwarestände sind unbekannt. Keine produktive Schnittstelle ist im Code hinterlegt.

## Entscheidungsregister

„Umgesetzt“ beschreibt eine Eigenschaft bis einschließlich Version 0.2. „Vorgeschlagen“ bezeichnet eine Richtung, die beim Ausbau erneut bewertet werden soll. „Offen“ hält die Wahl ausdrücklich frei.

| ID | Status | Entscheidung und Anlass | Konsequenz und Anlass für eine Neubewertung |
|---|---|---|---|
| ADR-001 | Umgesetzt | Ein lokaler Django-Prozess mit serverseitigen Seiten. Bei wenigen Personen genügen normale Requests | Erweiterung um einzelne dynamische Bereiche, wenn konkrete Interaktionen darunter leiden. Kein automatischer Wechsel zu einer separaten Web-App |
| ADR-002 | Umgesetzt | SQLite mit kurzen Schreibtransaktionen und Centwerten. Kaum Einrichtungsaufwand auf dem Einzelrechner | Bei gleichzeitigem Schreiben, zusätzlichen Diensten oder Anforderungen an Datenbankrollen PostgreSQL prüfen. Vorher echte Konflikte mit Testdaten messen |
| ADR-003 | Umgesetzt | Originaldateien in derselben Datenbank wie die fachliche Zuordnung | Konsistenter Sicherungszeitpunkt. Vollkopien wachsen mit dem Archiv. Bei großen Dateien Speicherbedarf und Wiederherstellungszeit messen |
| ADR-004 | Umgesetzt | Vergangene Änderungen als zusätzliche, verkettete Zustände. Aktuelle Tabellen bleiben direkt lesbar | Kein vollständiges Event-Sourcing. Migrationen müssen historische Stände noch verstehen. Siehe A01 |
| ADR-005 | Umgesetzt | Betriebliche Rollen über Django-Konten. Erstes Konto mit Verwaltung, zweites mit Erfassung | Für private Steuerdaten reichen diese beiden Rollen nicht. Separate Berechtigungen vor der ersten Haushaltsmaske entwerfen |
| ADR-006 | Umgesetzt | Keine automatische Zuordnung aufgrund des Rechnungsdatums. Zahlungen haben eigenes Datum und eigenen Betrag | Ein Bankimport muss bestehende manuelle Zahlungen wiedererkennen. Künftige Rechnungen dürfen keine zweite Erlösquelle werden |
| ADR-007 | Umgesetzt | Einfache Oberflächenelemente, lokale Symbole, schrittweise einblendbare Details | HTMX erst nach einem konkreten Bedarf. Gestaltung bei 320 px und großen Beträgen im Browser prüfen |
| ADR-008 | Umgesetzt | Verschlüsselte Gesamtkopie mit eigener Wiederherstellungsprüfung | Schlüssel außerhalb des Archivs sichern. Der laufende Rechner hält Klartext und Schlüssel. Getrenntes Medium und Wiederanlauf bleiben Betriebsaufgaben |
| ADR-009 | Vorgeschlagen | Laufende Buchhaltung, Abschluss, private Prognose und Assistenz unabhängig abnehmen | Ein fehlender privater Wert darf einen betrieblich vollständigen Fall nicht blockieren. Fachliche Abhängigkeiten explizit dokumentieren |
| ADR-010 | Vorgeschlagen | Steuerliche Rechenregeln als überprüfbare, jahresbezogene Funktionen. Modell liefert allenfalls Hinweise | Vor 2026-Feldfreigabe vollständige Referenzen und Vergleichstests. Bei jeder Gesetzesänderung separat prüfen |
| ADR-011 | Offen | Eine führende Installation auf dem Rechner oder auf einer eigenen VM | Keine bidirektionale Synchronisation zweier Buchhaltungen vorsehen. Migrationsweg, Rückfall und Zugriff getrennt entscheiden |
| ADR-012 | Offen | Ein vorhandenes Archiv oder ein bestehendes Buchhaltungsprodukt kann Teile übernehmen | Erst nach einer dokumentierten Prüfung der fachlichen Richtigkeit, Rechte, Lizenzen und Exportierbarkeit entscheiden |
| ADR-013 | Umgesetzt | Neue Vorgangsabbilder bekommen eine Version. Der Leser kennt die bisherigen Felder und die Ergänzung um ein optionales Leistungsdatum | Das Umschreiben früherer Abbilder würde die Digests verändern. Ein generisches Überspringen unbekannter Felder würde Abweichungen verdecken. Weitere Schemata brauchen einen eigenen Migrationsfall |
| ADR-014 | Umgesetzt | Bestätigung nach erfolgreicher Veröffentlichung der verschlüsselten Kopie. Letzte lokale Probe und Versuch separat verfolgen | Die Änderungszeit genügte als Nachweis nicht. Das Lesen der Datei kostet I/O. Bei wachsendem Archiv vor einer Optimierung Latenz und Erkennung ersetzter Dateien messen |
| ADR-015 | Umgesetzt | Übersicht und Diagramm greifen auf denselben Jahresbericht zu. Lokales SVG und kleine JavaScript-Erweiterungen für die Suche | Eine separate Diagrammbibliothek oder ein zweiter Rechenkern wären für zwölf Monate zusätzlicher Pflegeaufwand. Bei deutlich größeren Listen zuerst lokale Messungen für die Suche und die Abrufe der Datei durchführen |

## Eigenbau und Wiederverwendung

Die lokale Implementierung verwendet Django für Authentifizierung, Formulare, Sitzungen, Datenbankzugriffe und Migrationen. Waitress betreibt die Anwendung. WhiteNoise liefert lokale Dateien. Die projektspezifische Logik umfasst Erfassung, Korrekturen, Berichte, Oberfläche und Sicherungsablauf. Es wurde kein vollständiges fremdes Buchhaltungsprodukt eingebunden.

| Kandidat aus der Spec | Bereits vorhanden | Aussagekräftiger Versuch vor einer Entscheidung |
|---|---|---|
| Haben oder alternatives Buchhaltungsprodukt | Eigener kleiner Buchhaltungskern | Identischen Testmonat in isolierter Installation durchlaufen. Welche Korrekturen, Formularjahre, Zahlungsteilungen, Rechte und unterstützten Schnittstellen gibt es? |
| Paperless-ngx | Lokale Originaltabelle | Original vor und nach Export byteweise vergleichen. Unberechtigten Abruf, fehlende Verbindung, Duplikat und gemeinsame Wiederherstellung testen |
| invoice2data oder lokale OCR | Manuelle Eingabe | Wiederkehrende fiktive Abrechnungen mit bekannten Beträgen und mehreren Layouts. Zeit bis zur geprüften Freigabe und Fehler je Feld erfassen |
| drafthorse oder Mustangproject | XML-Aufbewahrung ohne fachliche Auswertung | Getrennt prüfen, welche Eingangsprofile gelesen, validiert und gegebenenfalls ausgegeben werden. Abweichenden Bild- und XML-Inhalt sichtbar machen |
| WeasyPrint oder andere lokale PDF-Erstellung | Keine PDF-Ausgabe eigener Rechnungen | Mehrseitigkeit, Umbrüche, Umlaute, lokale Schriftarten, fehlende Ressourcen, Ausgabefehler und Archivabruf testen |
| Lokaler Rechtsvault, Suche und Sprachmodell | Keine Integration | Zulässige öffentliche Testquellen mit widersprüchlichem Gültigkeitsstand. Fundstelle und Versionshash nachweisen. Betrieb bei Nichterreichbarkeit prüfen |

Für keinen dieser Kandidaten ist ein praktischer Vergleichslauf in dieser Fassung dokumentiert. Die Liste nennt Prüffragen. Bei späterer Auswahl Version, Lizenz, Bezugsquelle, Aktualisierungsweg, Ressourcenmessung, Datenfluss, Ausfallverhalten und Rückweg mit Datum festhalten. Keine Behauptung über aktuelle Fremdproduktfunktionen aus der bloßen Nennung ableiten.

### Einheitlicher Vergleichsmonat

Ein fiktiver Kurs über 300 € in zwei Raten, eine privat bezahlte Miete über 120 €, ein zweimal eingereichter Beleg, zwei getrennte gleich hohe Honorare und ein begründet korrigiertes Datum reichen für den Einstieg. Zusätzlich ein Dezemberbeleg mit Januarzahlung und ein unvollständiges Dokument. Alle Kandidaten erhalten identische Eingaben. Prüfung endet erst nach dem Export und der Wiederherstellung in einer leeren Umgebung.

Erfassen, wie viele Schritte und Minuten bis zum richtigen Ergebnis nötig waren, welche Angaben man nachtragen musste und ob eine erneute Verarbeitung dieselben Summen liefert. Ein System ohne verlässlichen Originalexport oder mit doppelter Gewinnerfassung scheidet für die führende Datenhaltung aus. Am Ende steht genau eine führende Quelle je Datenart.

## Entscheidungsfragen für den nächsten Ausbau

| ID | Was fehlt? | Wofür relevant? | Sichere Weiterarbeit bis zur Antwort |
|---|---|---|---|
| F01 | Anteil eigener Rechnungen, Studiogutschriften und Plattformabrechnungen. Wer schuldet welche Leistung? | Reihenfolge von B02, B03 und C02 | Zwei getrennte synthetische Beispiele erarbeiten. Keine Standardgebühr unterstellen |
| F02 | Privatkonto, Betriebskonto, Bargeld, Plattformguthaben, Wechsel im Jahr | Zahlungswege und Zusatzangaben | Einfache bestätigte Einzelzahlungen unterstützen. Unklare Verrechnungen nicht automatisch aufteilen |
| F03 | Beginn, weitere selbständige Tätigkeiten, bestätigte Einkunftsart und Umsatzsteuerbehandlung | C01, D01 und Rechnungstexte | Im späteren Profil ausdrücklich „ungeklärt“ erlauben. Keine steuerliche Voreinstellung aus dem Markennamen |
| F04 | Welche Jahre müssen rückwirkend erfasst werden? Vorhandene Anlagen und Eröffnungswerte? | Zeitraum und Übernahme beim Formularkatalog | 2026 als Forschungsjahr der Spec behandeln. Andere Jahre nur intern planen |
| F05 | Gewünschter Betrieb auf einem oder mehreren Geräten, bestehende VPN- und TLS-Lösung | G01 und G02 | Loopback beibehalten, responsive Ansicht mit fiktiven Daten prüfen |
| F06 | Separater Sicherungsort, Offline-Kopie, Schlüsselverwahrung, verantwortliche Person | A02, A03 und Wiederanlauf | Testordner verwenden. Keine echten Speicherpfade oder Schlüssel in Statusseiten der Projektdokumentation eintragen |
| F07 | Vorhandene Dienste, belegbare Schnittstellen, rechtmäßig nutzbarer Vault-Inhalt | F10 und G01 im Arbeitsplan | Lokale Beispieldaten und austauschbare Schnittstellen planen. Keine produktiven Zugriffe |
| F08 | Welche Haushaltsfälle sollen wirklich unterstützt werden und wer darf sie sehen? | E01 und E02 | Nur Rollen, Testfälle und optionale Eingabebereiche mit fiktiven Werten entwerfen |
| F09 | Gewünschte lokale Versionsverwaltung und Aufbewahrung von Releases | A05, reproduzierbare Updates | Stand über Dateien, Versionen, Prüfergebnisse und Datum dokumentieren. Kein Upload unterstellen |

Fragen zu realen Steuernummern, Einkommen, Kundennamen oder Passwörtern gehören nicht in die Projektübergabe. Für die Planung genügen Modell, Kategorie und erfundene Beispiele.

## Wo die 21 Kapitel der Spec weitergeführt werden

Über die Nummer kann ein Agent aus einer Anforderung der [Spec 1.0](SPEC_1.0.md) zur passenden heutigen Unterlage springen. Details zu den Aufgaben stehen im [Arbeitsplan](IMPLEMENTATION_PLAN.md).

| Kapitel | Thema | Anschluss an den heutigen Stand |
|---|---|---|
| 0 | Ursprünglicher Entwicklungsauftrag | Diese Bestandsaufnahme und das noch offene Vergleichsverfahren. Der heutige Einstieg steht in [AGENTS.md](../AGENTS.md) |
| 1 | Ziel und Grenzen | [Projektbeschreibung](../PROJEKT.md), F01–F09 |
| 2 | Bedienung, Rollen und Hinweise | [Architektur](ARCHITECTURE.md), A04, A06 und E01 |
| 3 | Technik und Fremdprodukte | ADR-001 bis ADR-015 in diesem Dokument, G01 und G02 |
| 4 | Datenmodell | [Istmodell](FACHLOGIK.md) und [Zielobjekte](STEUERMODULE.md), A01 vor B01 |
| 5 | Erfassung, Belege und Abgleich | [Arbeitsabläufe](VERFAHRENSDOKUMENTATION.md), A09, B01 bis B06 |
| 6 | Korrektur, Löschung und Festschreibung | [Fachlogik](FACHLOGIK.md), A07, A08 und D05 |
| 7 | Rechnungen | [Rechnungsentwurf](STEUERMODULE.md), C01 bis C06 |
| 8 | EÜR und Aufzeichnungen | Aktuelle Zahlungsrechnung in [Fachlogik](FACHLOGIK.md), D01 und D04 |
| 9 | Anlagen und Abschreibung | D02, Folgejahre über D05 |
| 10 | Kleinunternehmerregelung | C01, C03, Rechnungsausgabe erst nach Klärung |
| 11 | Amtliche EÜR und AVEÜR | D03, D05 und D06. Die Beispieltabelle der Spec allein genügt nicht |
| 12 | Rechtsvault und Assistenz | F10 und F11, Zulässigkeit der Datenquellen vorab klären |
| 13 | Einkommensteuer | E01 und E02, eigene Freigabe und unabhängige Referenzrechnung |
| 14 | Abschluss, Export, Sicherheit | [Betriebsanleitung](OPERATIONS.md), A01 bis A04, D05 und D06 |
| 15 | Ursprüngliche Phasen | [Aktueller Arbeitsplan](IMPLEMENTATION_PLAN.md) mit kleinerem ersten Nutzungsumfang und Abhängigkeiten |
| 16 | Tests und Abnahme | [Testmatrix](TESTMATRIX.md) mit Originalfällen, Review und zusätzlichen Regressionen |
| 17 | Projektstruktur und Betrieb | [Entwicklungsanleitung](ENTWICKLUNG.md), A05, [Betrieb](OPERATIONS.md) |
| 18 | Primärquellen | Historische Quellenliste im Original. Neuer Prüfprozess unter [Steuermodule](STEUERMODULE.md) |
| 19 | Offene Punkte | F01 bis F09 hier und [Übergabe](UEBERGABE.md) |
| 20 | Historischer Startprompt | Zur Herkunft des Projekts aufbewahrt. Neue Aufgaben ergeben sich aus dem jeweiligen Benutzerauftrag |
