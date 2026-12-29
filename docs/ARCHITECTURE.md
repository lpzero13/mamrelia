# Technische Architektur von Version 0.2

[Projekt](../PROJEKT.md) · [Daten und Rechenregeln](FACHLOGIK.md) · [Betrieb](OPERATIONS.md) · [Entwicklung](ENTWICKLUNG.md)

## 1. Was auf dem Rechner läuft

Eine einzelne Django-Anwendung beantwortet lokale HTTP-Anfragen. Sie rendert Seiten im Serverprozess und speichert Stammdaten, Originale, Zahlungen und Protokolle in einer SQLite-Datei. Im selben Prozess prüft ein Hintergrundthread regelmäßig, ob eine Sicherung fällig ist. Die Anwendung braucht beim normalen Buchen keinen separaten Datenbankdienst, keinen Nachrichtenbroker und keinen externen Modellserver.

```mermaid
flowchart TD
    A["Start.cmd oder Demo.cmd"] --> B["start.py"]
    B --> C["Waitress auf 127.0.0.1"]
    D["Browser auf demselben Rechner"] --> C
    C --> E["Django Middleware"]
    E --> F["WhiteNoise und lokale Assets"]
    E --> G["Anmeldung, Sitzung und Zugriff"]
    G --> H["URL-Muster und Views"]
    H --> I["Formulare und Fachfunktionen"]
    H --> J["Templates mit lokalen Icons"]
    J --> D
    I --> K["Django ORM und SQLite"]
    B --> L["Zeitprüfung im Hintergrund"]
    H --> M["Sicherung auf Anforderung"]
    L --> N["ledger.backup"]
    M --> N
    K --> N
    N --> O["Geprüfte verschlüsselte Kopie"]
```

Der Browser hält nur Einstellungen zur Darstellung und Cookies. Die Datenbank ist führend. Wird ein Tab zweimal geöffnet, greifen beide Tabs auf denselben Zustand zu. Der Browser besitzt keinen lokalen Buchungsbestand, der später synchronisiert werden könnte.

## 2. Einstieg und Quellcodekarte

| Datei | Verantwortung | Wichtige Abhängigkeit |
|---|---|---|
| [Start.cmd](../Start.cmd), [Demo.cmd](../Demo.cmd) | Arbeitsordner, Python-Umgebung, erste Paketinstallation, Aufruf des Starters | `.venv/mamrelia.ready` markiert einmalige Installation |
| [start.py](../start.py) | Argumente, Adressbindung, Migrationen, Demo, Browser, Sicherungsthread, CLI für Sicherung und Restore | Setzt den Demomodus vor Django-Initialisierung |
| [manage.py](../manage.py) | Django-Verwaltungsbefehle und Tests | Liest dieselben Einstellungen wie die App |
| [settings.py](../mamrelia/settings.py) | Datenverzeichnis, Sitzungsgeheimnis, Datenbank, Sprache, Middleware, Authentifizierung, Uploadgrenzen | Schon der Modulimport hat Dateisystemwirkungen |
| [middleware.py](../mamrelia/middleware.py) | Seitenzugriff, Cache- und Inhaltsrichtlinien, globale Templatevariablen | Ergänzt Django-eigene CSRF-, Sitzungs- und Klickschutzmechanismen |
| [urls.py](../mamrelia/urls.py) | 44 benannte URL-Muster | Mehrere URLs teilen sich eine View mit unterschiedlichen Parametern |
| [models.py](../ledger/models.py) | Modelle (`Business`, `Entry`, `Payment`, `Document`, `Audit`, `TaxProfile`, `Customer`, `ServiceItem`, `Invoice`, `InvoiceLine`, `Asset`, `YearSnapshot`), Codes, Bedingungen | Konkrete Spalten und Werte sind auch Teil der Sicherungsprüfung |
| [forms.py](../ledger/forms.py), [forms_extra.py](../ledger/forms_extra.py) | Datumsfelder, Geldparser, Plausibilität, Konto-, Profil-, Rechnungs-, Anlagen- und Erstattungsformulare | Kategorien müssen sowohl angezeigt als auch persistiert werden |
| [views.py](../ledger/views.py), [views_invoicing.py](../ledger/views_invoicing.py), [views_euer.py](../ledger/views_euer.py) | HTTP-Abläufe, Rollenprüfung, Transaktionen, Rechnungen, Anlagen, EÜR, Live-Steuerprognose und Export | Schlanke Adapter für die fachlichen Dienste |
| [domain.py](../ledger/domain.py), [extract.py](../ledger/extract.py), [invoicing.py](../ledger/invoicing.py), [pdf.py](../ledger/pdf.py), [euer.py](../ledger/euer.py), [income_tax.py](../ledger/income_tax.py) | Zahlungsprüfung, 3-stufige Belegerkennung (ZUGFeRD/XRechnung-XML, PDF-Text, lokales OCR + Partner-Gedächtnis), Jahresberechnung, lokale PDF-Erzeugung, §-19-Prüfung, AfA/AVEÜR, EÜR, zustandslose §-32a-EStG-Prognose und ZIP-Export | Lokale Verarbeitung ohne externe Cloud-APIs; Originalbytes bleiben unverändert |
| [backup.py](../ledger/backup.py) | SQLite-Kopie, Verschlüsselung, Prüfung, Wiederherstellung, Probe und Erfolgsnachweis | Kennt konkrete Tabellen-, Spalten-, Trigger- und Aktionsnamen |
| [demo.py](../ledger/demo.py) | Beispieldatensatz in einer frischen Demo | Erstellt Verwaltungskonto, Buchungen, Steuerprofil, Kunden, Leistungen, offene Rechnung und Anlage |
| [ui.py](../ledger/templatetags/ui.py) | Deutsche Betragsdarstellung, IBAN-4er-Formatierung (`iban_fmt`) und Einbettung lokaler SVG-Symbole | Als globale Templatebibliothek registriert |
| [0001_initial.py](../ledger/migrations/0001_initial.py) bis [0006_taxprofile_account_holder.py](../ledger/migrations/0006_taxprofile_account_holder.py) | Schema (inkl. `TaxProfile.account_holder`) und 11 SQLite-Schutztrigger (inkl. ausgestellte Rechnungen und Jahresabschlüsse) | Historische Migrationsstände und alte Sicherungen bleiben prüfbar |
| [test_backup.py](../tests/test_backup.py) | Status, Speicherfehler, Schema, Kette und CLI-Wiederanlauf | [Hilfsprozess](../tests/restore_flow.py) setzt auf dem historischen Schema auf |
| [test_ledger.py](../tests/test_ledger.py) | Ausführbare Grundfälle | Nutzt Django-Testdatenbank und eigenen schnellen Test-Passworthasher |

## 3. Startreihenfolge und Nebeneffekte

1. Der Windows-Starter setzt den Projektordner als Arbeitsverzeichnis. Falls nötig legt der Python-Launcher eine virtuelle Umgebung mit Python 3.12 an. Fehlt die Markierung, installiert pip [requirements.txt](../requirements.txt). Änderungen an der Datei werden bei vorhandener Markierung nicht automatisch erkannt.
2. `start.py` setzt `DJANGO_SETTINGS_MODULE` und `MAMRELIA_DEMO`. Die Einstellungen bestimmen den Datenpfad und erstellen, falls noch nicht vorhanden, `session.key`. Jede Demoinstallation erhält einen Unterordner.
3. Der Restore- oder Backup-Modus beendet sich nach der gewählten Operation. Bei normalem Start versucht Waitress, die lokale IPv4-Adresse mit dem gewählten Port zu belegen. Bei einem zweiten Doppelklick prüft der Starter ein statisches Symbol und den Servernamen der bestehenden Instanz. Das identifiziert weder deren Datenpfad noch deren Versionsstand.
4. Bei erfolgreicher Bindung folgen `migrate` und `clearsessions`. In der Demo wird danach `seed()` aufgerufen. Ist ein Betrieb vorhanden, bleibt dessen bisheriger Inhalt erhalten.
5. Der Hintergrundthread prüft direkt nach Start und dann im Abstand von 600 Sekunden, ob Benutzer vorhanden sind und `backup.status()["stale"]` wahr ist. Bei fehlender, fehlerhafter oder mehr als einen Tag alter Bestätigung versucht er eine Sicherung. Er schließt alte Datenbankverbindungen nach einem Durchlauf.
6. Ohne `--no-browser` öffnet der Starter die lokale Adresse. Waitress verwendet vier Threads. SQLite bleibt ein gemeinsam genutzter Speicher. Die Anwendung bindet keine LAN-Adresse.

## 4. Seiten, Routen und Rechte

B = angemeldetes Buchhaltungskonto oder Verwaltung. V = nur Verwaltung über `is_staff`. Die Spalte „Ablauf“ beschreibt die vorgesehene Nutzung. Nicht jede View schränkt sämtliche anderen HTTP-Methoden ausdrücklich ein. Die zentralen Schreibhandlungen verwenden POST mit CSRF-Prüfung.

| URL-Name | Pfad | Zugriff und Ablauf |
|---|---|---|
| `home` | `/` | B · Übersicht des gewählten Zahlungsjahres, letzte Erfassungen, Prüfpunkte, offene Beträge |
| `setup` | `/einrichten/` | Nur ohne vorhandenes Konto · Profil und Verwaltungskonto in einer Transaktion erzeugen |
| `login` | `/anmelden/` | Authentifizierung. Im Demomodus automatische Anmeldung über GET |
| `logout` | `/abmelden/` | B · POST beendet die Sitzung |
| `quick_search` | `/schnellsuche/` | B · POST mit CSRF, maximal fünf Vorschläge und Gesamtzahl für den Suchbegriff, nur Metadaten |
| `journal` | `/belege/` | B · Eingang und Vorgänge, Suche und Filter |
| `open` | `/offen/` | B · dieselbe View mit `outstanding=True`, Summen der offenen Beträge |
| `upload` | `/eingang/` | B · Datei in Eingang oder über `?entry=` direkt an einen aktiven Vorgang |
| `original` | `/datei/<pk>/` | B · nach Prüfsummenvergleich als Download |
| `image` | `/datei/<pk>/bild/` | B · neu erzeugte Bildvorschau, andere Typen liefern 404 |
| `assign` | `/datei/<pk>/zuordnen/` | B · einem Vorgang zuordnen. V · zurückstellen oder zurückholen |
| `unlink` | `/datei/<pk>/loesen/` | V · POST mit Bezug, Revision und Korrekturgrund |
| `new` | `/neu/` | B · neuer Vorgang, optional mit Original, automatischer Vorbelegung aus Eingangsdokument (`?doc=`), Kopie oder monatlicher Vorlage |
| `extract_receipt` | `/beleg-auslesen/` | B · POST mit CSRF liest hochgeladene Datei (ZUGFeRD/XRechnung-XML, PDF-Text oder lokales OCR) lokal aus und liefert reine Formularvorschläge ohne Speicherung |
| `detail` | `/vorgang/<pk>/` | B · aktuell zugeordnete Daten, Historie, POST für Zahlungen |
| `edit` | `/vorgang/<pk>/aendern/` | V · bestehende Daten mit Begründung ändern |
| `cancel` | `/vorgang/<pk>/storno/` | V · POST für Fehlzahlung oder Vorgang ohne aktive Zahlungen |
| `entry_pay` | `/vorgang/<pk>/bezahlt/` | B · POST hakt einen offenen manuellen Vorgang mit Zahlungsdatum ab |
| `entry_unpay` | `/vorgang/<pk>/offen/` | B · POST setzt eine versehentlich abgehakte Zahlung auf einem manuellen Vorgang zurück |
| `refund` | `/vorgang/<pk>/erstattung/` | V · POST für wirtschaftliche Rückzahlung im tatsächlichen Zahlungsjahr |
| `invoices` | `/rechnungen/` | B · Gemeinsame Monatsübersicht für Einnahmen & eigene Rechnungen mit Filtern und direktem Abhaken |
| `expenses` | `/ausgaben/` | B · Nach Monaten gruppierte Ausgabenübersicht mit Jahres-, Kategorie-, Statusfilter und direktem Abhaken |
| `invoice_new` | `/rechnungen/neu/` | B · Neuen Rechnungsentwurf anlegen oder direkt ausstellen; V · Absender- & Bankdaten direkt oder beim Speichern als Standard sichern |
| `invoice_detail` | `/rechnungen/<pk>/` | B · Rechnungsansicht inkl. Absender-/Bankdaten, PDF-Abruf, Zahlungseingang und Storno |
| `invoice_edit` | `/rechnungen/<pk>/bearbeiten/` | B · Rechnungsentwurf bearbeiten; V · Absender- & Bankdaten als Standard sichern |
| `invoice_issue` | `/rechnungen/<pk>/ausstellen/` | B · POST vergibt Nummer, friert Daten ein, archiviert PDF und legt offenen Posten an |
| `invoice_pay` | `/rechnungen/<pk>/bezahlt/` | B · POST verbucht Zahlungseingang mit Zahlungsdatum und Konto |
| `invoice_unpay` | `/rechnungen/<pk>/offen/` | B · POST setzt eine versehentlich abgehakte Zahlung protokolliert zurück (Rechnung wieder offen) |
| `invoice_delete_draft` | `/rechnungen/<pk>/loeschen/` | B · POST löscht einen noch nicht ausgestellten Rechnungsentwurf |
| `invoice_cancel` | `/rechnungen/<pk>/storno/` | V · POST erzeugt nummerierte Stornorechnung als eigenes PDF |
| `invoice_pdf` | `/rechnungen/<pk>/pdf/` | B · Entwurfsvorschau oder unveränderliches archiviertes Rechnungs-PDF |
| `customers` | `/kunden/` | B · Kunden- und Studiostamm verwalten |
| `customer_edit` | `/kunden/<pk>/` | B · Bestehenden Kunden bearbeiten oder archivieren |
| `services` | `/leistungen/` | B · Leistungsstamm für Rechnungspositionen verwalten |
| `service_edit` | `/leistungen/<pk>/` | B · Bestehende Leistung bearbeiten oder archivieren |
| `assets` | `/anlagen/` | B · Anlagenverzeichnis (AVEÜR) ansehen; V · neue Anlage erfassen |
| `asset_detail` | `/anlagen/<pk>/` | B · Mehrjähriger Abschreibungsplan; V · Abgang oder Storno |
| `year` | `/jahr/` | B · EÜR-Übersicht, Anlage-EÜR-Zuordnung, AVEÜR, §-19-Prüfung, Abschluss und Zahlungen |
| `export` | `/jahr/<yr>/zahlungen.csv` | V · unverschlüsselte CSV mit allen aktiven Zahlungen des gewählten Jahres |
| `year_close` | `/jahr/<yr>/abschliessen/` | V · POST friert geprüften Jahresstand als unveränderliche Version ein |
| `year_export_zip` | `/jahr/<yr>/paket.zip` | V · Komplett-Steuerpaket (ZIP) mit CSVs, EÜR-PDF, Originalen und SHA-256-Manifest |
| `tax_forecast` | `/steuer/` | V · Private Einkommensteuer-Prognose (§ 32a EStG 2025/2026) mit Einzel- vs. Zusammenveranlagung |
| `prefs` | `/einstellungen/` | B · eigenes Passwort. V · Profil, zweites Konto, zurückgestellte Belege und Sicherungsstatus. Konto- und Passwortwechsel in der Demo deaktiviert |
| `backup` | `/sicherung/` | V · POST für eine geprüfte lokale Sicherung oder mit `action=probe` für das lokale Rückspielen |

Beide betrieblichen Benutzer dürfen grundsätzlich alle betrieblichen Originale und Vorgangshistorien lesen. Die Beschränkung bestimmter Aktionen auf die Verwaltung trennt keine Mandanten oder vertraulichen Haushaltsdaten. Ein in der Oberfläche versteckter Link ist keine Berechtigungsprüfung.

## 5. Von der Eingabe zur Anzeige

### Zahlung erfassen

```mermaid
sequenceDiagram
    participant U as Browser
    participant V as detail
    participant P as pay
    participant D as SQLite
    participant A as record
    U->>V: Betrag, Konto, Datum, UUID, Revision
    V->>V: PaymentForm prüfen
    V->>D: Transaktion und aktuellen Vorgang lesen
    alt UUID schon vorhanden
        V-->>U: Bestehende Detailseite
    else Revision veraltet oder Betrag ungültig
        V-->>U: Eingabe prüfen und neu laden
    else Gültige Zahlung
        V->>P: Offenen Rest und Datum prüfen
        P->>D: Zahlung speichern
        V->>D: Revision erhöhen
        V->>A: Neuen Stand festhalten
        A->>D: Auditdatensatz anfügen
        V->>D: Transaktion abschließen
        V-->>U: Umleitung zur Detailseite
    end
```

Bei einer sofort bezahlten Neuerfassung läuft die Zahlung im selben Datenbankvorgang wie das Anlegen. Der Wiederholungsschutz sitzt dort auf der UUID des neuen Vorgangs. Bei gesonderter Zahlung verwendet die Anwendung die Zahlungs-UUID. Zwei Browserfenster können unterschiedliche UUIDs senden. Deshalb prüft die View zusätzlich Revision und offenen Betrag.

### Belegeingang

`upload` ruft innerhalb einer Transaktion `store_file` auf. Ein vorhandener Hash führt zum vorhandenen Original. Bei einer neuen Datei erzeugt die Anwendung einen ersten Protokolleintrag. Bei direkter Zuordnung erhöht sie zusätzlich die Revision und dokumentiert den neuen Stand des Vorgangs. Eine später aufgehobene Zuordnung lässt die Bytes erhalten. Ein bisher zugeordnetes Original kann einem anderen Vorgang erst nach Aufhebung erneut zugeordnet werden.

### Suche und Berichte

`entries()` lädt Zahlungen vorab und verzichtet in Listen auf das Binärfeld `Document.content`. Suche und Gruppierung laufen weitgehend im Python-Prozess. Bei der erwarteten Datenmenge ist diese einfache Struktur gut prüfbar. Vor einer Optimierung mit einem realistischen synthetischen Bestand messen. Der Jahresvergleich berechnet das Vorjahr nochmals. Ein Filter auf `Entry.day` vor der Jahresberechnung würde Zahlungen alter Rechnungen verlieren.

### Relevante Parameter

| Eingabe | Verhalten in 0.2 |
|---|---|
| `q` | Bis 120 Zeichen, Teilstring über Partner, Titel, Referenz, Kategorie, Notiz, Nachweis, Beträge, ISO-Belegdatum, ISO-Leistungsdatum und Dateinamen |
| `filter` | `all`, `inbox`, `missing`, `missing_income`, `missing_cost`, `missing_private`, `missing_new`, `missing_removed`, `templates`, `due`, `cost` oder `income`. Offene Posten haben eigene Auswahl |
| `doc`, `copy`, `art=income` | Beim Anlegen Original wählen, von einem Vorgang übernehmen oder Einnahme vorbelegen |
| `copy` und `monat` | Bei aktiver Vorlage Zuordnung zum aktuellen Kalendermonat. Der Parameter muss vorhanden sein |
| `jahr`, `monat` | Das Jahr bestimmt den Gesamtbericht. Der Monat filtert nur die angezeigten Zahlungen. Gesamtsummen und CSV bleiben Jahreswerte |

## 6. Oberfläche und Designregeln

[base.html](../templates/base.html) enthält Hauptnavigation, globale Hinweise, Rollenanzeige und Einstellungen. [home.html](../templates/home.html) zeigt Summen, offene Arbeit und die fünf zuletzt erfassten aktiven Vorgänge. [journal.html](../templates/journal.html) rendert beide Listen mit [row.html](../templates/row.html) und [docrow.html](../templates/docrow.html). [upload.html](../templates/upload.html), [assign.html](../templates/assign.html) und [document.html](../templates/document.html) bilden die Dokumentseite. [edit.html](../templates/edit.html) enthält die Erfassung, [detail.html](../templates/detail.html) die Zahlungs- und Korrekturvorgänge. [year.html](../templates/year.html), [prefs.html](../templates/prefs.html) und [welcome.html](../templates/welcome.html) decken Bericht, Betrieb und Einstieg ab.

[app.css](../static/app.css) verwendet Farbvariablen, lokale DM Sans und tabellarische Ziffern. Unterhalb von 966 px wechselt die Seitenleiste zur unteren Navigation. Bei höchstens 770 px stehen Gewinn und Diagramm untereinander. Die Landschaft in [valley.svg](../static/valley.svg) hat keine Datenbedeutung. Das Balkendiagramm verwendet die von `report()` ermittelten Monatswerte. `chart()` berechnet die Achse und reine Darstellungshöhen. Die verlinkten Monate bleiben über die Tastatur erreichbar. Die Zahlen in Aufgaben und offenen Posten sind vom gewählten Berichtsjahr unabhängig.

[appearance.js](../static/appearance.js) setzt den Farbmodus und die Betragsmaske vor dem ersten Zeichnen. [app.js](../static/app.js) öffnet den Dialog per Strg+K oder Cmd+K, wartet 180 ms nach einer Eingabe und ruft die Vorschläge mit CSRF-geschütztem POST ab. Abgelöste Anfragen werden abgebrochen. Die Ausgabe verwendet Textknoten. Die vollständige Suche übermittelt den Begriff als GET-Parameter an das Journal. Beide Wege verwenden `lookup()`. Die Ergebnismenge ist nicht paginiert. Bei umfangreicheren Beständen die Suchkosten messen.

Die Schrift [DM Sans](../static/fonts/dm-sans-latin-wght-normal.woff2) aus @fontsource-variable/dm-sans 5.3.1 liegt mit [Lizenz](../static/fonts/LICENSE) im Projekt. Das [Markenzeichen](../static/mark.svg) und die Landschaft sind eigene lokale SVG-Dateien. Die App benötigt zur Laufzeit keinen externen Schriftdienst und keinen Node-Prozess.

[app.js](../static/app.js) schaltet die Darstellung, merkt sich den Farbmodus im lokalen Browserspeicher und den Unschärfemodus im Sitzungsspeicher. Es aktualisiert die verfügbaren Kategorien, Felder für die Sofortzahlung und den Privatanteil. Drag-and-drop und das Kameraattribut ergänzen das Dateifeld. Die Validierung geschieht zusätzlich serverseitig. Das Unschärfesymbol betrifft bestimmte Anzeigeelemente. Die Zahlen bleiben technisch im Dokument und in Formularen vorhanden.

Die lokal bezogenen SVG-Dateien stammen aus lucide-static 1.91.0 mit [Lizenz](../static/icons/LICENSE.txt). Der Template-Tag bettet vertrauenswürdige lokale Dateien als Markup ein. Benutzer-Uploads gehören nie in dieses Verzeichnis.

## 7. Geplante Architekturentwicklung

Der nächste Schritt ist die Trennung von Schreibabläufen, Berechnung und Anzeige dort, wo die Logik unübersichtlich wird. Die Views können schlanke Adapter werden. Fachliche Dienste führen eine vollständige Transaktion aus und liefern ein prüfbares Ergebnis. Zusätzliche Django-Apps sind sinnvoll, sobald Rechnungen, Steuermodule oder private Daten eigene Berechtigungen und Lebenszyklen haben. Heute existiert nur die fachliche App `ledger`.

Eine Proxmox-Installation könnte denselben Monolithen mit internem HTTPS und einem separaten Datenbankdienst nutzen. Vorher sind insbesondere der SQLite-spezifische Schreibmodus, die sieben Schutztrigger, die Berechnung der jeweils letzten Historienreferenz und die Sicherungslogik zu ersetzen oder anzupassen. Der [Betriebsplan](OPERATIONS.md) beschreibt die Voraussetzungen. Die [Entscheidungen](DISCOVERY.md) halten offen, ob der Umzug überhaupt benötigt wird.
