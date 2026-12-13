# Entwicklung und reproduzierbare Prüfungen

[Agentenhinweise](../AGENTS.md) · [Architektur](ARCHITECTURE.md) · [Testmatrix](TESTMATRIX.md) · [Übergabe](UEBERGABE.md)

## 1. Sauber beginnen

Die folgenden PowerShell-Beispiele werden aus dem Projektordner mit `manage.py` in einem eigenen Terminal ausgeführt. Sie verwenden eine neue Kennung und vermeiden bestehende Benutzer- und Sicherungsordner. Die Variablen gelten für das jeweilige Terminal. Nach der Prüfung das Terminal schließen. Die Verzeichnisse im temporären Ordner sind für synthetische Daten bestimmt.

```powershell
$work = Join-Path ([System.IO.Path]::GetTempPath()) ("mamrelia-test-" + [guid]::NewGuid().ToString("N"))
$env:MAMRELIA_HOME = Join-Path $work "Betrieb"
$env:MAMRELIA_BACKUPS = Join-Path $work "Sicherungen"
$env:MAMRELIA_DEMO = "0"
$env:PYTHONUTF8 = "1"
$py = ".\.venv\Scripts\python.exe"
Get-Location
Test-Path -LiteralPath $py
```

Falls die Umgebung fehlt, Python 3.12 mit Windows-Launcher voraussetzen oder den Pfad zum lokalen Python-3.12-Interpreter angeben. Der zweite Befehl lädt bei Bedarf Pakete vom Paketindex. Keine produktiven Daten sind dafür erforderlich.

```powershell
py -3.12 -m venv .venv
& $py -m pip install --disable-pip-version-check -r requirements.txt
& $py -m pip check
```

Bei bestehender Umgebung reichen für den ersten Abgleich `& $py -V` und `& $py -m pip check`. Paketversionen stehen in [requirements.txt](../requirements.txt). Bei geänderten Abhängigkeiten bewusst neu installieren und testen. Die vorhandene Markierungsdatei des Windows-Starters prüft keinen Hash der Paketliste. Ein Versionswechsel eines Pakets ist eine eigene Änderung mit Testbedarf.

## 2. Basisprüfung

```powershell
& $py manage.py check
& $py manage.py makemigrations --dry-run --check
& $py manage.py test -v 2
& $py manage.py check --deploy
```

Im dokumentierten Stand findet Django 21 Tests. Der Deployment-Check gibt vier Hinweise zu HTTPS aus, obwohl er mit Rückgabecode 0 enden kann. Die Ausgabe inhaltlich bewerten. Die Ledger-Testklasse nutzt einen schnellen Hasher. Der Test `tests.test_backup.RestoreCycle` verwendet gesonderte CLI-Prozesse, reale Django-Anmeldeformulare und Passwortwechsel mit den regulären Einstellungen. Die Testverzeichnisse enthalten ausschließlich synthetische Daten.

Ruff ist ein optionales Entwicklungswerkzeug. Wenn verfügbar, aus dem Projektordner ausführen.

```powershell
& $py -m ruff check ledger mamrelia tests start.py manage.py --no-cache
& $py -m ruff format --check ledger mamrelia tests start.py manage.py
```

Die Regeln stehen in [pyproject.toml](../pyproject.toml). Bei Änderungen an Migrationen die entstandenen SQL-Operationen und Trigger kontrollieren. Formatierung einer fremden Arbeitskopie nicht mit fachlichen Änderungen vermischen.

## 3. Lokale Durchläufe

Für einen neuen, isolierten Beispielbetrieb im gerade gewählten Arbeitsverzeichnis der Daten.

```powershell
& $py start.py --demo --no-browser --port 18742
```

[Beispielbetrieb im Testfenster](http://127.0.0.1:18742/) öffnen und die Summen mit [demo.py](../ledger/demo.py) vergleichen. Das Programm hängt an den isolierten Datenpfad noch `Demo` an. Ein neuer Durchlauf mit demselben Pfad behält Änderungen. Zum Beenden Strg+C. Anschließend für einen leeren, ebenfalls isolierten Betrieb starten.

```powershell
& $py start.py --no-browser --port 18741
```

[Einrichtung im Testfenster](http://127.0.0.1:18741/) aufrufen. Ausschließlich ein erfundenes Profil mit einem einmaligen Testpasswort anlegen. Bei belegtem Port einen anderen freien Testport verwenden. Ein vorhandener Prozess kann auf andere Daten zeigen. Host-Cookies sind bei identischen Cookienamen zwischen verschiedenen Ports desselben Hosts nicht getrennt. Für verschiedene Testbetriebe getrennte Browserprofile oder frische Browserkontexte verwenden.

### Praktischer Abnahmelauf

| Schritt | Eingabe oder Aktion | Erwartung |
|---|---|---|
| 1 | Leerer Betrieb, Privatkonto als Vorschlag | Übersicht mit 0 € und leerer Liste |
| 2 | Neuer Kurs, 300 €, privat bezahlt | Gewinn 300 €, Entnahmen 300 €, Nachweis ggf. noch offen |
| 3 | Dieselbe kleine, synthetische XML-Datei zweimal ablegen | Ein Original. Kein zweiter Vorgang und keine Gewinnänderung |
| 4 | Original einer offenen Miete über 120 € zuordnen | Rest 120 €, Gewinn unverändert |
| 5 | 70 € und 50 € mit demselben Kalenderjahr auf Privatkonto erfassen | Rest zuerst 50 €, dann 0 €. Gewinn 180 €, Einlagen 120 € |
| 6 | Zahlungsübersicht und CSV prüfen | Drei Zahlungen. Einnahme, Ausgabe und Zusatzangaben stimmen centgenau |
| 7 | Als zweite Person anmelden | Erfassen möglich. Keine Verwaltungskorrektur, kein Sicherungs- oder CSV-Zugriff |
| 8 | Als Verwaltung Zuordnung begründet lösen und erneut setzen | Originalbytes unverändert, Revision und Historie erweitert |
| 9 | Sichern und in einen neuen Ordner wiederherstellen | Alte Zugangsdaten funktionieren, Sitzung muss neu beginnen, Beträge und Originale identisch |
| 10 | Oberfläche mit Tastatur, 320 px und Desktop testen | Navigation, Fehlermeldungen, Fokus und lange Titel in beiden Farbmodi lesbar |

Die ersten neun Schritte beschreiben einen **wiederholbaren Solltest**. Welche Varianten bereits tatsächlich gelaufen sind, steht im [Testbericht](TEST_REPORT.md) und in der [Testmatrix](TESTMATRIX.md). Das Datum muss für Zahlungen in der Vergangenheit oder am heutigen Tag liegen.

## 4. Diagnose von A01 und A02 ohne echte Daten

Das folgende Beispiel kann in einem eigenen PowerShell-Fenster direkt im Projektordner laufen. Das Skript setzt seine Umgebung selbst. Es erzeugt eine temporäre Demo, sichert sie und erweitert nur eine eigens dafür erzeugte Kopie um eine optionale Testspalte. Der zweite Teil legt einen Platzhalter in einem separaten temporären Ziel ab. Keinen vorhandenen Dateipfad einsetzen.

```powershell
@'
import os
from pathlib import Path
import sqlite3
import tempfile

with tempfile.TemporaryDirectory(prefix="mamrelia-repro-") as tmp:
    root = Path(tmp)
    os.environ.update(
        DJANGO_SETTINGS_MODULE="mamrelia.settings",
        MAMRELIA_HOME=tmp, MAMRELIA_DEMO="1",
        MAMRELIA_BACKUPS=str(root / "backups"),
    )
    import django
    django.setup()
    from django.conf import settings
    from django.core.management import call_command
    from django.db import connections
    from django.test import override_settings
    from django.utils.timezone import localdate
    from ledger import backup, demo
    from ledger.domain import entries, report

    call_command("migrate", interactive=False, verbosity=0)
    demo.seed()
    print(vars(report(entries(), localdate().year)["sums"]))
    archive = backup.create()
    backup.restore(archive, settings.KEYFILE, root / "probe")
    connections.close_all()
    path = root / "probe" / "mamrelia.sqlite3"
    backup.validate(path)
    db = sqlite3.connect(path)
    try:
        db.execute("ALTER TABLE ledger_entry ADD COLUMN future_optional TEXT")
        db.commit()
    finally:
        db.close()
    try:
        backup.validate(path)
    except Exception as exc:
        print("A01", type(exc).__name__, str(exc))
    with override_settings(BACKUPS=root / "ziel"):
        settings.BACKUPS.mkdir()
        print("A02 leer", backup.status()["stale"])
        (settings.BACKUPS / "synthetic.mam").write_bytes(b"synthetic")
        print("A02 Platzhalter", backup.status()["stale"])
'@ | .\.venv\Scripts\python.exe -B -X utf8 -
```

Version 0.1 meldete für A01 einen `KeyError` zum Feld `future_optional`. Für A02 lautete die Folge `True`, `False`. Seit 0.2 ist hier ein erklärender `ValueError` für das unbekannte Schema sowie zweimal `True` zu erwarten. Die regulär migrierte Spalte `service_day` und der echte CLI-Weg werden separat geprüft.

```powershell
& $py manage.py test tests.test_backup -v 2
& $py manage.py test tests.test_ledger.LedgerTest.test_overview_period_and_tasks tests.test_ledger.LedgerTest.test_quick_search_requires_login_and_csrf -v 2
```

[restore_flow.py](../tests/restore_flow.py) ist die Hilfsdatei des Tests. Sie benötigt die temporären Pfade ihres Elternprozesses. Neue Abbildungsformate mit einem echten alten Migrationsstand, der Sicherung unberührter Altdaten und der ersten nachträglichen Bearbeitung prüfen. Die historischen Werte und Digests bleiben erhalten.

## 5. Rezepte für typische Änderungen

### Kategorie ergänzen

1. Bedeutung und zulässige Vorgangsart klären. Einen stabilen Code in `CATEGORIES` ergänzen. Historische Codes bei Umbenennung erhalten.
2. Prüfen, ob das Formular bei Wechsel der Art die richtige Auswahl lädt. Die datenabhängige Auswahl kommt über `json_script` aus dem Server.
3. Über die HTTP-View erfassen und den Wert erneut aus der Datenbank lesen. Eine im HTML sichtbare Auswahl beweist noch keine Persistenz. Im ersten Probelauf fehlte die Kategorie in `EntryForm.Meta.fields`.
4. Historie, Kopie, Suche, Gruppen und CSV testen. Für zukünftige Formulare die steuerliche Bedeutung getrennt von der Darstellung dokumentieren.

### Feld oder Modell hinzufügen

Datenbedeutung, Zugehörigkeit, Pflichtstatus und Altwert vor dem Schemaentwurf festlegen. Danach Migration erstellen und in einer synthetischen Kopie testen. Prüfen, ob SQLite eine Tabelle neu aufbaut und dabei Schutztrigger verloren gehen. Deren Vorhandensein und das Verhalten gegen unzulässige Änderungen testen. Die Versionsverträglichkeit der Historie einschließlich Sicherung vor und nach der Migration gehört in denselben Test. Eine neue Tabelle wird von der physischen Kopie erfasst, aber die fachliche Prüfung kennt sie noch nicht automatisch.

### Neue betriebliche Aktion

Berechtigung in der View anwenden, Schreibzugriff über POST mit CSRF, UUID oder anderen Wiederholungsschutz fachlich festlegen. Datensatz im Schreibkontext neu lesen, Revision und Restbetrag prüfen, zugehörige Änderungen mit dem Historieneintrag gemeinsam abschließen. Abbruch nach Zwischenschritt simulieren. Wiederholung, veraltete Eingabe und ungültige Kombinationen testen. Bei externen Dateien oder Diensten einen eindeutigen Zustand für abgebrochene Vorgänge entwerfen.

### Änderung am Bericht

Zuerst ein kleines Beispiel mit Rechnung, Teilzahlung, Datum und erwarteten Einzelwirkungen festhalten. Gleiche Wirkung in Übersicht, Jahr und Export nachweisen. Grenzfälle von null Cent Anteil, Rundungsrest, Storno und Zahlung in mehreren Jahren berücksichtigen. Keine Monats- oder Jahresfilterung vor der kumulativen Verteilung einbauen.

## 6. Dokumentation gegen den Stand im Ordner prüfen

Im Projektordner genügt dafür Python 3.12 ohne installierte Anwendung.

```powershell
py -3.12 -B docs/check_docs.py
```

[check_docs.py](check_docs.py) liest die Dokumentation und ausgewählte Quelldateien als Text. Es startet Django nicht. Die Prüfung umfasst lokale Markdown-Verweise, die unveränderte Spec, benannte URL-Muster, dokumentierte Testmethoden, die historischen Testnummern und Verweise auf Arbeitspakete. Bei neuen Funktionen prüft ein Agent zusätzlich den Inhalt der zugehörigen Beschreibung. Das Skript kann keine fachliche Richtigkeit beurteilen. Externe Links ruft es nicht auf.

## 7. Was an den nächsten Agenten geht

Welche Datei wurde geändert, welcher Test belegt den Effekt, welche Datenformate sind betroffen, wie lässt sich zurückkehren und was blieb offen? Die [Übergabe](UEBERGABE.md) enthält dafür eine Vorlage. Ein erneuter Testbericht nennt Datum, Umgebung, exakte Befehle, beobachtete Ergebnisse und Einschränkungen. Vorab definierte Erwartungen dürfen nicht als bestandene Tests erscheinen.
