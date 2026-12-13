# Mamrelia 0.1 · Prüfung am 13. Dezember 2026

Windows, Python 3.12.10, Django 5.2.20, SQLite, Waitress und Chromium. Alle Konten, Belege und Geschäftsvorfälle waren synthetisch. Keine Verbindung zu Proxmox, einem Bankkonto oder dem Steuerrechtsvault.

![Übersicht der Demo](Vorschau.png)

## Automatisierte Prüfung

```text
python manage.py test
Found 13 test(s).
Ran 13 tests
OK
System check identified no issues (0 silenced).

python manage.py makemigrations --check --dry-run
No changes detected

python -m pip check
No broken requirements found.
```

Der Testcode liegt unter [tests/test_ledger.py](../tests/test_ledger.py). Die 13 Fälle decken die Umrechnung von Geldbeträgen, den Privatkonto-Fall samt Kategorie, jahresübergreifende Teilzahlungen, doppelte Eingaben, Cent-Rundung, Eingabeprüfung, Korrekturen und Storno, Monatsvorlagen, Berechtigungen, Originale, ungültige Dateien, Suche und CSV sowie verschlüsselte Wiederherstellung ab. Geprüft wurde auch, dass eine manipulierte Sicherung abgewiesen wird und dass ein fehlendes Original auffällt.

## Mit der laufenden Anwendung geprüft

1. Im isolierten Testbetrieb Verwaltungskonto angelegt und über die Oberfläche ein Kurshonorar von 300 € auf dem Privatkonto erfasst.
2. XML für die Raummiete importiert, zugeordnet und 120 € als tatsächliche Zahlung erfasst. Angezeigt wurden 180 € Gewinn, 120 € Einlagen und 300 € Entnahmen. Die Kategorie wurde nach der Korrektur des Formulars auch in der Datenbank gespeichert.
3. CSV im Browser heruntergeladen. Verschlüsselte Sicherung manuell ausgelöst. Die Anwendung meldete eine erfolgreiche Prüfung.
4. Über `start.py --restore` in einem neuen Ordner wiederhergestellt und eine zweite Testinstanz mit diesem Datenordner gestartet. Anmeldung funktionierte. Gewinn erneut 180 €. XML aus der Kopie heruntergeladen und byteweise mit der Eingabe verglichen. Beleg in den Eingang zurückgelegt, neu zugeordnet, Beschreibung mit Begründung korrigiert und erneut gesichert.
5. Die Demo mit 4.680 € vorläufigem Gewinn geprüft. Übersicht, neuer Vorgang, Liste, Upload, Details, Einstellungen, Jahr und offene Posten antworteten mit HTTP 200. Bei 320, 370, 768, 1024 und 1430 Pixel Breite gab es mit den Testdaten keinen horizontalen Seitenüberlauf. Heller und dunkler Modus wurden im Browser betrachtet.

## Grenzen

- Der reguläre Django-Check ist fehlerfrei. `manage.py check --deploy` meldet vier Hinweise zu HSTS, HTTPS-Weiterleitung und sicheren Sitzungs- und CSRF-Cookies (W004, W008, W012, W016). Der Starter lauscht nur auf 127.0.0.1 und nutzt lokales HTTP. Das ist keine Freigabe für Netzwerkbetrieb.
- Kein Test mit physischer Handykamera, echten Dokumenten, einem externen Sicherungsmedium oder einem vollständigen Serverausfall. Das automatische Intervall wurde nicht über 24 Stunden beobachtet.
- Keine vollständige Prüfung des Steuerrechts, der amtlichen Formulare, der GoBD oder der noch ausstehenden Rechnungsfunktionen. Der CSV-Export ist eine Zahlungsliste. Die Datenbankdatei selbst ist unverschlüsselt.
