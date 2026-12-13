# Datenmodell und fachliche Logik

[Projekt](../PROJEKT.md) · [Architektur](ARCHITECTURE.md) · [Testmatrix](TESTMATRIX.md) · [Künftige Steuerlogik](STEUERMODULE.md)

**Geltungsbereich.** Dieses Kapitel beschreibt das Programmverhalten von 0.2. Die Beispiele prüfen interne Berechnungen mit erfundenen Daten. Ob ein bestimmter Aufwand in der individuellen Situation abzugsfähig ist, entscheidet die Anwendung nicht.

## 1. Begriffe mit einem gemeinsamen Beispiel

Ein Kursraum kostet 120 €. Die Rechnung ist das Original. „Miete für den Kurs am Donnerstag“ ist der Geschäftsvorgang. Eine Überweisung über 70 € und eine weitere über 50 € sind zwei Zahlungen. Das Programm hat danach ein Dokument, einen Vorgang und zwei Zahlungen. Die Jahresansicht erhält zwei Zahlungszeilen. Die Anzahl ist für jede Ebene richtig und darf nicht zur Summierung über alle Ebenen verwendet werden.

| Begriff | Bedeutung | Bereits gespeichert? |
|---|---|---|
| Beleg bzw. Original | Die tatsächlich empfangene Datei mit ihrer Prüfsumme | Ja, als `Document` |
| Vorgang | Beschreibung und vereinbarter Gesamtbetrag, ggf. mit Fälligkeit | Ja, als `Entry` |
| Zahlung | Bestätigter Teil- oder Gesamtbetrag mit Datum und Zahlungsweg | Ja, als `Payment` |
| Auswirkung | Betrag, den der Bericht einer bestimmten Ergebnisart zuweist | Zur Laufzeit aus dem aktuellen Stand errechnet |
| Korrekturstand | Zustand nach einer nachvollziehbaren Aktion | Ja, als `Audit` mit einem JSON-Abbild |
| Ausgangsrechnung | Eigenständig ausgestelltes Dokument mit eingefrorenen Daten, Nummer und Ausgabestatus | Noch kein eigenes Modell. `Entry.reference` ist eine freie Referenz |
| Steuerlicher Ansatz | Fachlich abgeleiteter Betrag mit Jahr, Regel, Herkunft und ggf. Wahlrecht | Noch kein eigenes Modell |
| Abschluss | Festgeschriebener Stand aller relevanten Eingaben und Ergebnisse für ein Jahr | Noch nicht vorhanden |

## 2. Beziehungen

```mermaid
erDiagram
    USER ||--o{ AUDIT : handelt
    ENTRY o|--o{ AUDIT : betrifft
    ENTRY o|--o{ DOCUMENT : belegt
    ENTRY ||--o{ PAYMENT : bezahlt
    ENTRY o|--o{ ENTRY : vorlage
    BUSINESS {
        int id PK
        string account
        date start
    }
    ENTRY {
        int id PK
        uuid key UK
        string kind
        date service_day
        int cents
        int percent
        int revision
        int source_id FK
        string period
    }
    PAYMENT {
        int id PK
        uuid key UK
        int entry_id FK
        date day
        int cents
        string account
    }
    DOCUMENT {
        int id PK
        int entry_id FK
        string digest UK
        binary content
    }
    AUDIT {
        int id PK
        int actor_id FK
        int entry_id FK
        json snapshot
        string digest UK
    }
```

Der Betrieb steht absichtlich ohne Verbindung in der Zeichnung. Die Views benutzen `Business.objects.get()` und erwarten genau einen Betrieb. Diese Annahme wird durch den Einrichtungsablauf gestützt. Eine Datenbankbedingung für genau einen Datensatz und ein Fremdschlüssel vom Vorgang zum Betrieb fehlen. Mehrere Betriebe einfach anzulegen würde diese Annahme brechen.

## 3. Feldkatalog

Verbindliche Felddefinitionen stehen in [models.py](../ledger/models.py). Die Beschränkungen aus [forms.py](../ledger/forms.py) ergänzen die Datenbankbedingungen. Wer Daten künftig per Import anlegt, muss dieselben fachlichen Regeln ausführen.

### Business und Benutzer

- `name`, `owner` speichern Betriebsname und Inhaberbezeichnung. `start` ist ein optionaler Tätigkeitsbeginn. Es gibt noch keine steuerliche Statushistorie.
- `account` belegt den Zahlungsweg künftiger Eingaben vor. Änderungen überschreiben keine vorhandene Zahlung. Eine zeitlich versionierte Kontozuordnung ist noch offen.
- `pension` kennt `open`, `pending`, `done`. `remind` ist ein manuell gesetztes Datum. Eine fällige Erinnerung erscheint für die Verwaltung, sofern der Status nicht „Geklärt“ ist. Es gibt keine automatische sozialrechtliche Feststellung und keinen aus dem Beginn errechneten Fristenkalender.
- Django verwaltet Benutzer und Passwörter. Das erste Konto hat `is_staff=True`. Über die Oberfläche ist insgesamt ein zweites Konto ohne Verwaltungsrecht möglich. `owner` ist kein Benutzer-Fremdschlüssel.

### Entry

| Felder | Bedeutung und Grenzen |
|---|---|
| `id`, `key` | Datenbankschlüssel und eindeutige UUID zur Wiederholungserkennung. Die ID ist keine Rechnungsnummer |
| `kind` | `income`, `cost`, `deposit`, `draw` bestimmen Richtung und Wirkung |
| `title`, `partner`, `reference` | Titel bis 120 Zeichen, optionaler Partner bis 100 und Referenz bis 60. Kein Kundenstamm, keine geprüfte Nummernfolge |
| `service_day` | Optionales einzelnes Leistungsdatum, 2000–2099. Rein beschreibend. Bei neuen Kopien oder Monatsvorlagen neu wählen. Ein leerer Altwert bleibt leer |
| `day`, `due` | Belegdatum, im Formular 2000–2099. Optionales Fälligkeitsdatum. Kein eigener Leistungszeitraum |
| `cents`, `percent` | Positiver Gesamtbetrag in Cent, ganzer Anteil 1–100. Nur Ausgaben können im Formular unter 100 liegen. Bei einer Aufteilung muss die Notiz gefüllt sein |
| `category` | Interner Code. Die Bezeichnung kommt aus `LABELS`. Keine amtliche Kennzahl |
| `note`, `proof` | Notiz bis 1.500 Zeichen, Nachweistext bis 250 Zeichen. Gefüllter Nachweistext beendet die technische Meldung „Nachweis fehlt“ |
| `void`, `revision`, `created` | Stornokennzeichen, Bearbeitungsstand ab 1 und Anlagezeitpunkt. Der Zeitpunkt ist kein Zahlungsdatum |
| `monthly`, `source`, `period` | Vorlage, Verweis auf den Ursprung und Monatskennung im Format JJJJ-MM. Pro aktiver Kombination von Vorlage und Periode maximal ein Folgeeintrag |

### Payment

Eine Zahlung gehört genau zu einem Vorgang. Mehrere Zahlungen können auf denselben Vorgang zeigen. Die Felder `key`, `entry_id`, `day`, `account` und `cents` sind durch einen Trigger gegen nachträgliche Updates geschützt. Bei Fehleingaben setzt die App `void` und erfasst bei Bedarf eine Ersatzbuchung. Es gibt keine eigene Revisionsnummer je Zahlung. Der Vorgang trägt den Gesamtstand.

Die Beträge sind positiv. Ein negativer Betrag ist kein alternativer Weg zur Erfassung einer Erstattung. Der aktuelle Code akzeptiert Zahlungen ab 01.01.2000 bis zum lokalen heutigen Tag. Ein Datum vor dem Belegdatum kann beispielsweise für eine Vorauszahlung vorkommen. Eine fachliche Prüfung der umsatzsteuerlichen Folgen gibt es bisher nicht.

Zahlungswege sind `bank` für das Geschäftskonto, `private` für das Privatkonto, `cash` für betriebliches Bargeld und `platform` für einen betrieblichen Plattformweg. Es gibt noch keine einzelnen Konten mit Anfangssaldo, IBAN oder Auszugskontrolle. Eine im System vorhandene Summe entspricht daher keinem bestätigten Bankkontostand.

### Document

`digest` ist die eindeutige SHA-256-Prüfsumme der unveränderten Eingabebytes. Weitere Felder sind bereinigter Name, erkannter MIME-Typ, Binärinhalt, Eingangszeitpunkt, optionale Zuordnung zum Vorgang und `hidden` für zurückgestellte Belege. Ein Vorgang darf mehrere Belege haben. Ein Beleg kann gleichzeitig nur einem Vorgang zugeordnet sein.

Ein exakt wiederholter Upload führt zum existierenden Datensatz. Ein anderes Foto desselben Papiers hat typischerweise andere Bytes und kann dadurch als neue Datei ankommen. Bei einer vorhandenen Datei prüft man den aktuellen Bezug vor einer neuen Zuordnung. Eine inhaltliche Dokumenterkennung über OCR fehlt.

### Audit

`actor` ist das Benutzerkonto. `created` ist der Zeitpunkt der Aktion. `entry` darf bei übergreifenden Aktionen fehlen. `action` und `reason` beschreiben Handlung und Begründung. `snapshot` enthält bei einem Vorgangsereignis die aktuellen Felder unter `entry`, sämtliche Zahlungen einschließlich stornierter Datensätze unter `payments` und die zugeordneten Originalprüfsummen unter `originals`. Andere Ereignisse speichern eigene Nutzdaten. Neue Vorgangsabbilder enthalten `version=2`. Die Prüfroutine verifiziert erst den Hash des ursprünglichen JSON. Für das frühere Format ohne Versionsangabe behandelt sie allein das fehlende `service_day` beim Vergleich als `NULL`. Unbekannte Formate und fehlende Pflichtfelder führen zum Abbruch.

`previous` verweist auf den Digest des zuletzt angelegten Protokolleintrags über alle Vorgänge hinweg. Die erste Referenz ist leer. `audit_hash()` serialisiert die Werte in der Reihenfolge Vorgänger, ISO-Zeit, Benutzer-ID, Vorgangs-ID, Aktion, Grund, Abbild. Dabei verwendet das Programm Python-JSON mit sortierten Objektschlüsseln und `default=str`. Über die Bytes wird SHA-256 gebildet. Bei Formatänderungen müssen Zeitdarstellung, Reihenfolge und JSON-Konventionen historisch reproduzierbar bleiben.

## 4. Status und Rechenweg

### Offen, bezahlt oder storniert

Der offene Rest ist der Vorgangsbetrag abzüglich der Summe aller aktiven Zahlungen. Der Status wird beim Lesen berechnet. Das Stornokennzeichen hat Vorrang. Bei Rest null folgt „Bezahlt“. Liegt das Fälligkeitsdatum vor dem heutigen Tag, zeigt die Anwendung bei bestehendem Rest „Überfällig“. Sonst gelten „Teilbezahlt“ bzw. „Offen“. Ein teilweise gezahlter, überfälliger Vorgang ist deshalb in der Oberfläche überfällig. Der genaue Rest bleibt erhalten.

Ein fehlender Nachweis liegt genau dann vor, wenn kein Nachweistext und kein zugeordneter Beleg vorliegen. Diese Prüfung bewertet weder den Inhalt der Datei noch die rechtliche Eignung des Texts. Ein bezahlter Vorgang ohne Beleg kann bereits in die Summen eingehen und zugleich zur Prüfung erscheinen.

### Geld und Rundung

`euro_input()` verarbeitet zum Beispiel `1.234,56`, `34.90`, `4,5` oder `10`. Ein Punkt vor genau drei Ziffern wird als Tausendertrennzeichen behandelt. Für den Centbetrag gibt es keine Fließkommarechnung. Anzeigen nutzen [amount und eur](../ledger/templatetags/ui.py).

Für jeden aktiven Vorgang geht `report()` alle aktiven Zahlungen in aufsteigender Reihenfolge von Datum und ID durch. Angenommen, `P` ist die bis zu diesem Zeitpunkt kumulierte Zahlung in Cent und `a` der betriebliche Anteil in ganzen Prozent.

```text
Kumuliert anzusetzen = (P × a + 50) ganzzahlig geteilt durch 100
Wert dieser Zahlung = kumuliert anzusetzen − bisher zugeordneter Betrag
```

Erst nach dieser Berechnung wird nach dem Zahlungsjahr gefiltert. Bei 3 Cent in drei Raten zu 50 % ergeben sich kumuliert 1, 1 und 2 Cent. Die einzelnen Anteile sind 1, 0 und 1 Cent. Drei einzeln aufgerundete Raten würden zusammen 3 Cent liefern. Liegt die erste Rate im Dezember und der Rest im Januar, müssen die Werte im zweiten Jahr auf der früheren Rate aufbauen.

### Wirkungen nach Vorgangsart

| Vorgang und Weg | Zahlung | Ergebniswirkung | Ergänzende Angabe |
|---|---:|---:|---|
| Honorar, geschäftlich | 300 € | +300 € | Keine |
| Honorar, privat vereinnahmt | 300 € | +300 € | Entnahme 300 € |
| Raummiete, vollständig betrieblich, privat gezahlt | 120 € | −120 € | Einlage 120 € |
| Telefon, 60 % betrieblich, vom Geschäftskonto | 50 € | −30 € | Entnahme 20 € |
| Telefon, 60 % betrieblich, privat gezahlt | 50 € | −30 € | Einlage 30 € |
| Private Einlage auf das Geschäftskonto | 80 € | 0 € | Einlage 80 € |
| Entnahme aus betrieblichem Bargeld | 25 € | 0 € | Entnahme 25 € |

Die Zeilen sind voneinander unabhängige Beispiele. Bei den Zeilen zwei und drei zusammen ergibt sich ein Gewinn von 180 €, eine Entnahme von 300 € und eine Einlage von 120 €. Der [Test zum Privatkonto](../tests/test_ledger.py) prüft genau dieses Zahlenbeispiel. Die ergänzenden Werte werden abgeleitet und erzeugen keine zweite Zahlungszeile. Derselbe Sachverhalt darf deshalb nicht nochmals als manuelle Einlage oder Entnahme erfasst werden.

Bei einem Vorgang der Art Einlage oder Entnahme verlangt die Zahlungsprüfung einen betrieblichen Gegenweg. Das gilt auch bei im Profil voreingestelltem Privatkonto. Die Eigenschaft `Entry.income` bezeichnet hier die Geldrichtung. Sie ist bei Einlagen ebenfalls wahr und darf nicht als Filter für steuerliche Betriebseinnahmen verwendet werden.

### Kategorien und Ausgaben

| Art | Interne Codes |
|---|---|
| Einnahmen | `course` für Kurse und Honorare, `other_in` für sonstige Einnahmen |
| Ausgaben | `rent`, `training`, `supplies`, `ad`, `it`, `phone`, `fees`, `travel`, `other_out` |
| Geldbewegungen | `deposit` und `draw` |

Die Jahresgruppen verwenden derzeit den angezeigten Kategorienamen als Schlüssel. Auch eigenständige Einlagen und Entnahmen können eigene Gruppen bilden. Ein einfaches Aufsummieren aller Gruppen liefert keinen Gewinn. Dieser stammt ausschließlich aus `Totals.income - Totals.cost`. Für spätere Formularzuordnungen stabile semantische Codes verwenden. Umbenennungen dürfen historische Bedeutungen nicht verschieben.

## 5. Auswertungen und Zeitbezug

| Ausgabe | Welche Uhr gilt? | Häufiger Irrtum |
|---|---|---|
| Übersicht | Gewinn im ausgewählten Kalenderjahr nach Zahlungsdatum | Offene Posten und Prüfbedarf können auch aus früheren Jahren stammen |
| Zuletzt erfasst | Erstellungszeit des Vorgangs | Eine heutige Korrektur macht einen alten Vorgang nicht automatisch zum neuesten |
| Offene Posten | Heutiger Rest über alle nicht stornierten Vorgänge | Kein Stichtagsbericht zum vergangenen 31.12. |
| Monatsprüfung | Ergebnis nach Zahlungsmonat, fehlende Nachweise und aktueller Rest nach Belegmonat | Ein Dezemberbeleg mit Januarzahlung kann an zwei unterschiedlichen Stellen sinnvoll erscheinen |
| Jahresansicht | Aktiv zugeordnete Zahlung des Jahres | Der Monatsfilter wirkt auf die Liste. Der Ergebnisblock bleibt ein Jahresblock |
| Vorjahr | Heute aus aktuell vorhandenen Daten neu berechnet | Eine Null kann auch fehlenden Bestand bedeuten |
| Zahlungs-CSV | Aktive Zahlungen des ganzen gewählten Jahres | Keine Belegkopien, offenen Beträge ohne Zahlung oder vollständige Änderungshistorie |

Die CSV ist UTF-8 mit BOM, Semikolon als Trennzeichen und vollständig quotierten Feldern. Die Spalten enthalten die internen IDs, beide Datumsarten, Bezeichnung, Partner, Referenz, Art, Kategorie, Zahlungsweg, Zahlungsbetrag, vier Wirkungsspalten und die Hashes zugeordneter Originale. Die zusätzliche letzte Spalte 17 nennt das optionale Leistungsdatum. Die ersten 16 Spalten behalten ihre Reihenfolge. `safe_cell()` behandelt bestimmte führende Formelzeichen bei Freitexten. Die Datei enthält geschäftliche Informationen und ist unverschlüsselt. Eine Auswertung sollte die Wirkungsspalten und deren Vorzeichenkonvention verwenden, nicht pauschal den Zahlungsbetrag addieren.

## 6. Korrektur und Wiederholung

1. **Gleicher Formularauftrag.** Bei gleicher UUID führt die Erfassung bzw. Zahlung zum bereits vorhandenen Stand. Das schützt vor typischen Wiederholungen eines POST.
2. **Ähnlicher Vorgang.** Bei gleicher Art, gleichem Partner und gleichem Datum und Betrag oder entsprechender gleicher Referenz erscheint beim Anlegen ein Vergleich. Der Nutzer kann einen zweiten echten Vorgang ausdrücklich bestätigen.
3. **Identische Originalbytes.** Maßgeblich ist der Digest der Datei. Das Modell verwendet keine eigene Datei-UUID.
4. **Monatliche Vorlage.** Die Anwendung prüft den aktuellen Monat gegen Ursprung und Periode. Beim Anlegen werden bestimmte Stammdaten kopiert. Referenz, Nachweis und Zahlung müssen erneut geklärt werden. Es gibt keine automatische Buchung und keinen vollständigen Nachholplan für ausgelassene Monate.
5. **Korrektur.** Verwaltung, nichtleere Begründung und aktuelle Revision sind erforderlich. Mit vorhandenen aktiven Zahlungen ist weder ein Wechsel der Vorgangsart noch eine Absenkung unter den gezahlten Betrag möglich. Andere zulässige Anpassungen können frühere Auswertungen verändern.
6. **Storno.** Eine versehentlich falsch eingegebene Zahlung darf mit Begründung storniert werden. Der Vorgang lässt sich erst ohne aktive Zahlungen stornieren. Reale Rückflüsse und inhaltliche Rechnungsberichtigungen benötigen künftig eigene Ereignisse.

## 7. Wo das Modell erweitert werden muss

Ein Plattformbeispiel macht die Grenze deutlich. Ein Vertrag könnte 300 € Honorar und 15 € einbehaltene Gebühr mit einer Auszahlung von 285 € vorsehen. Ob genau diese Aufteilung und welcher Zeitpunkt zutreffen, hängt vom Vertrag ab. In Version 0.1 gibt es dafür weder eine eigene Verrechnung noch die Aufteilung eines Bankumsatzes auf mehrere Positionen. Drei unabhängig erfasste Erlöse wären falsch.

Der Ausbau sollte den tatsächlichen Zahlungseingang einmal speichern, mehrere Zuordnungen mit eigenem Betrag zulassen und eine erklärte Differenz für Gebühren und Verrechnungen abbilden. Die Summe aller Zuordnungen muss mit dem bestätigten wirtschaftlichen Vorgang abgestimmt werden können. Alte Teilzahlungen brauchen dabei eine eindeutige Überleitung. Der [Arbeitsplan](IMPLEMENTATION_PLAN.md) behandelt das unter B01 bis B03.
