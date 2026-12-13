# Betrieb, Datenschutz und Wiederherstellung

[Bedienung](../README.md) · [Entwicklung mit Testdaten](ENTWICKLUNG.md) · [Verfahrensentwurf](VERFAHRENSDOKUMENTATION.md) · [Befunde A01 und A02](UEBERGABE.md)

## 1. Betriebsgrenze

Version 0.1 ist für einen Windows-Rechner mit lokalem Browser eingerichtet. Der Starter bindet an die IPv4-Loopback-Adresse. Der normale Betrieb liegt auf [Port 8741](http://127.0.0.1:8741/), die Demo auf [Port 8742](http://127.0.0.1:8742/). Die Links funktionieren bei laufendem Starter. Sie sagen nichts über den gerade verwendeten Datenpfad aus. Die Demo meldet automatisch als Verwaltung an. Nur fiktive Daten verwenden.

Die erste Person, die bei noch leerer Installation die Einrichtung abschließt, erhält Verwaltungsrechte. Die Einrichtung am eigenen geschützten Rechner direkt abschließen. Automatische Migrationen laufen vor der Bedienung. Vor jedem Versionswechsel mit dem bisher funktionierenden Programm eine Kopie anlegen und deren Wiederherstellbarkeit prüfen.

## 2. Konfiguration und Speicherorte

| Einstellung | Vorgabe | Zweck und Stolperstein |
|---|---|---|
| `MAMRELIA_HOME` | `%LOCALAPPDATA%\Mamrelia`, bei fehlendem LOCALAPPDATA unter dem Benutzerverzeichnis | Basis für Sitzungsschlüssel, Datenbank und Standardziel. Einen absoluten lokalen Pfad wählen |
| `MAMRELIA_DEMO` | `start.py` setzt den Wert aus `--demo` | Hängt `Demo` an den Basispfad. Bei `manage.py` kann die Umgebungsvariable direkt wirken |
| `MAMRELIA_BACKUPS` | `Sicherungen` unter dem jeweiligen Datenordner | Eigener Zielordner für die reguläre Installation. Demo verwendet stets ihren eigenen Unterordner |
| `--port` | 8741 bzw. 8742 | Ändert nur den Port. Daten bleiben im gewählten Ordner |
| `--no-browser` | deaktiviert | Unterdrückt das Öffnen des Browsers |
| `--backup` | eigene CLI-Operation | Erstellt eine vollständige Kopie des gewählten Datenbestands. Der normale Server startet dabei nicht |
| `--restore DATEI SCHLÜSSEL ZIEL` | eigene CLI-Operation | Ziel muss neu sein. Die Anwendung wird anschließend separat gestartet |

| Datei | Inhalt | Behandlung |
|---|---|---|
| `mamrelia.sqlite3` | Datensätze, Benutzer, Protokolle, Belegbytes, Django-Tabellen | Lokale Klartextdatei. Zugriff über Windows-Konto und geschützten Datenträger begrenzen |
| `session.key` | Lokales Django-Geheimnis | Für die Laufzeit erforderlich. Wird bei fehlender Datei neu erzeugt. Nicht der Entschlüsselungsschlüssel für Sicherungen |
| `Wiederherstellung.key` | 32 zufällige Bytes beim ersten Sicherungslauf | Original für weitere Kopien behalten. Separates, gesichertes Duplikat an anderem Ort aufbewahren |
| `backup-status.json` | Letzter Sicherungsversuch, Erfolg, Bezug zur Historie, Archiv und letzter lokaler Probenerfolg | Im Datenordner. Die Datei enthält keine Beträge, Klartextpfade oder Zugangsschlüssel. Für den Restore genügen Archiv und zugehöriger Schlüssel |
| `*.mam` | Gesamtkopie einer Datenbank ohne aktive Sitzungsdatensätze | Verschlüsselt. Vertraulich behandeln und nach Generation dem passenden Schlüssel zuordnen |
| `*.partial` | Noch nicht freigegebene Sicherungsdatei | Kein erfolgreicher Sicherungsnachweis. Nach Unterbrechung zuerst einen vollständigen neuen Lauf prüfen |
| Temporäre Dateien | Arbeitskopie und entschlüsselte Prüfdaten während einer Sicherung | Unter dem Datenordner und beim Restore neben dem Ziel entsteht zeitweise Klartext |
| CSV und heruntergeladene Originale | Kopien im Downloadordner des Browsers | Außerhalb der App unverschlüsselt. Keine automatische Verwaltung oder Rücknahme durch Mamrelia |

Die Quelldateien, das Python-Umfeld und die Schlüssel gehören nicht zur wiederhergestellten SQLite-Datei. Eine spätere Neuinstallation braucht daher auch einen reproduzierbaren Programmstand. Die kleine Zahl von Buchungen ist kein guter Maßstab für die Sicherungsgröße. Bei einer beispielhaften 200-MB-Datenbank ergeben 30 unkomprimierte tägliche Kopien ungefähr 6 GB. Das Verfahren legt Vollkopien an und löscht keine älteren Generationen.

## 3. Sicherung von Anfang bis Ende

1. `backup.create()` nutzt eine lokale Prozesssperre. Sie koordiniert Aufrufe im selben Python-Prozess. Eine gleichzeitige separate CLI-Instanz ist davon unabhängig.
2. Das Standardziel wird bei Bedarf angelegt. Bei einem eigenen Erstziel muss der übergeordnete Ordner existieren. Ein nach bestätigter Sicherung nicht erreichbares externes Ziel wird als Fehler gemeldet. Fehlt der Schlüssel bei vorhandenem Archiv oder Erfolgsnachweis, bricht der Lauf ab. Keine Schlüsseldatei durch eine zufällige neue Datei ersetzen.
3. Die [SQLite-Backup-API](https://www.sqlite.org/backup.html) kopiert den Datenstand in eine temporäre Datei. Die Tabelle der aktiven Django-Sitzungen wird in dieser Kopie geleert. Der aktive Betrieb wird dadurch nicht abgemeldet.
4. Eine neue Nonce wird erzeugt. Die App verschlüsselt blockweise mit AES-256-GCM in eine Datei mit der Endung `.partial`. Der Code befindet sich in [backup.py](../ledger/backup.py).
5. Die temporäre Sicherung wird erneut entschlüsselt. Nach erfolgreicher Authentifizierung prüft die Anwendung SQLite-Integrität, Fremdschlüssel, Prüfsummen der Originale, Kette der Auditdaten, zuletzt protokollierte Werte und Zuordnungen.
6. Ein SHA-256-Vergleich der entschlüsselten Datenbank mit der zuvor angelegten Arbeitskopie muss übereinstimmen. Erst dann erhält die Sicherung ihren endgültigen Namen mit UTC-Zeit und zufälligem Suffix.
7. Nach dem Umbenennen veröffentlicht die App atomar einen mit dem Schlüssel authentifizierten Nachweis. Das Anlegen einer leeren Datei oder eine veränderte Dateizeit kann keinen Erfolg vortäuschen.

### Technische Lesart der aktuellen Datei

| Abschnitt in Reihenfolge | Länge | Bedeutung |
|---|---:|---|
| `MAMRELIA1` | 9 Bytes | Dateikennung und authentifizierte Zusatzdaten |
| Nonce | 12 Bytes | Je Sicherung zufällig erzeugt |
| Verschlüsselte Daten | variabel | Inhalt der vollständigen SQLite-Kopie |
| GCM-Tag | 16 Bytes | Authentifizierungswert beim Abschluss der Entschlüsselung |

Die Dateikennung versioniert das äußere Format. Die Anwendung prüft die Spalten gegen den bekannten Migrationsstand und liest Vorgangsabbilder der Formate 1 und 2. Bei Vorgängen und Zahlungen vergleicht sie die gespeicherten Werte einschließlich UUID und Erstellungszeit, soweit vorhanden. Sie erwartet die sieben Namen der Schutztrigger. Das belegt weder die vollständige Wirkung eines geänderten Triggers noch eine lückenlose inhaltliche Überprüfung von Benutzerkonten, Betriebsprofil und allen Metadaten.

### Erfolgsanzeige und Takt

Die automatische Prüfung läuft bei aktivem Starter und mindestens einem Konto. Sie beginnt beim Start und wiederholt sich nach jeweils 600 Sekunden. Während die Anwendung beendet ist, gibt es keinen eigenen Hintergrunddienst. Bei Ausfall des Ziels oder ausgeschaltetem Rechner vergrößert sich der Abstand. Die 24 Stunden aus dem Zielbild sind keine garantierte Obergrenze für den Datenverlust. Nach wichtigen Buchungen eine zusätzliche manuelle Kopie anlegen.

Die Statusanzeige prüft die letzte bestätigte Kopie anhand des signierten Nachweises, des Schlüssels, eines Fingerabdrucks des Zielpfads, einer Referenz auf die Auditkette und der SHA-256-Prüfsumme der verschlüsselten Datei. Die Referenz besteht aus der letzten Audit-ID der Kopie und ihrem Digest. Spätere gültige Buchungen lassen diese Referenz bestehen. Der Zeitwert stammt vom erfolgreichen Abschluss. Ein neuer Fehlversuch bleibt daneben sichtbar. Wenn selbst das Protokoll nicht mehr geschrieben werden kann, merkt sich nur der laufende Prozess diesen Fehler. Ein Neustart kann den Hinweis verlieren.

Die Anzeige liest beim Aufruf als Verwaltung das bestätigte Archiv vollständig. Bei großen Fotobeständen oder langsamen Medien die Laufzeit messen. Die Angabe zum lokalen Ziel vergleicht nur Pfade. Ein anderer Ordner auf derselben Festplatte ist weiterhin derselbe Ausfallbereich. Den Dienst und einen separaten Sicherungsbefehl möglichst nacheinander einsetzen, da die Sperre pro Prozess gilt.

### Rückspielprobe im Alltag

1. Als Verwaltung unter **Einstellungen → Datensicherung** die letzte bestätigte Kopie ansehen und nach wichtigen Eingaben eine neue erstellen. Bestehende Kopien aus 0.1 bleiben verwendbar. Ohne gespeicherten Nachweis fordert die Anzeige eine neue Sicherung an.
2. **Rückspielprobe starten** entschlüsselt die bestätigte Kopie über den regulären Restore in einen neuen temporären Unterordner. Der wieder geöffnete Stand muss zum Archiv passen. Geprüft werden auch ein aktives Verwaltungskonto, ein Betriebsprofil und eine leere Sitzungstabelle. Der temporäre Klartext wird anschließend regulär aufgeräumt. Die Probe ändert die aktive Datenbank nicht.
3. Der Zeitstempel bezeichnet die letzte erfolgreiche lokale Probe. Nach einer weiteren Sicherung markiert die Oberfläche den älteren Bezug. Ein fehlgeschlagener Probelauf zeigt einen Fehler und setzt keinen neuen Erfolg. Ein Start der Anwendung, die Anmeldung mit den gesicherten Passwörtern und eine unabhängige Kopie werden separat geprüft.
4. Für den noch ausstehenden externen Test die Archivkopie vom unabhängigen Medium und den getrennt aufbewahrten Schlüssel verwenden. Auf einem vertrauenswürdigen Testgerät mit passendem Softwarestand in einen neuen Ordner wiederherstellen, den folgenden Ablauf durchführen und die Beobachtungen mit Datum, Programmstand und Ergebnis im privaten Betriebsprotokoll vermerken. Keine Passwörter oder echten Buchungen ins Projekt übernehmen.

## 4. Wiederherstellung in ein neues Ziel

Die [README](../README.md) enthält die ausführbaren PowerShell-Befehle. Für Entwicklung ausschließlich synthetische Kopien verwenden. Bei einem echten Verlust keine riskanten Änderungen am noch vorhandenen Original vornehmen.

1. Programmversion, gewünschte Kopie, passenden Schlüssel und freien Speicher verifizieren. Laufenden Betrieb geordnet beenden. Letzten bekannten guten Stand getrennt erhalten.
2. Einen **noch nicht vorhandenen** Zielordner wählen. `MAMRELIA_HOME` erst nach erfolgreichem Restore auf dieses Ziel setzen. Andernfalls kann der Import der Einstellungen das Ziel bereits anlegen und die Wiederherstellung verweigern.
3. `Start.cmd --restore` mit den drei Pfaden aufrufen. Bei falschem Schlüssel, fehlender Datei, abweichendem Format oder fehlgeschlagener Integritätsprüfung abbrechen. Die Ausgabe und Fehlertypen ohne vertrauliche Pfade dokumentieren.
4. Ein eigenes Terminal für die Probe nutzen. Den neuen Datenpfad einstellen und ein alternatives oder leeres Sicherungsziel wählen. Alte Dateien und neue Schlüsselgenerationen nicht unkontrolliert vermischen.
5. Mit der passenden Programmversion starten. Eine neue Sitzung mit einem Konto des gesicherten Zeitpunkts beginnen. Rechte und Konten seit diesem Zeitpunkt prüfen. Bei Versionswechseln automatische Migrationen zunächst nur auf einer Kopie laufen lassen.
6. Einzelne Originale herunterladen und anhand der Prüfsumme vergleichen. Anzahl aktiver und stornierter Vorgänge, Zahlungswerte, Privatbewegungen, offene Forderungen, Jahresgewinn, Verlauf und CSV gegen einen unabhängig dokumentierten Stand prüfen.
7. Neue Sicherung des wiederhergestellten Datenbestands anlegen. Im neuen Datenordner erzeugt die Anwendung beim ersten erfolgreichen Lauf in ein leeres Ziel einen eigenen Wiederherstellungsschlüssel. Alte Kopien benötigen ihren bisherigen Schlüssel. Beide Generationen unterscheidbar aufbewahren.
8. Erst nach fachlichem Abgleich fehlende Vorgänge seit dem Sicherungszeitpunkt kontrolliert nacherfassen. Genau einen produktiven Stand bestimmen. Die Probe niemals parallel als zweite Arbeitsdatenbank weiterführen.

**Für spätere Rechnungsausgabe** muss vor einer neuen Nummernvergabe der seit der letzten Sicherung ausgelieferte Rechnungsbestand abgeglichen werden. Eine Sicherung vom Vortag kennt eine danach versandte Rechnung nicht. Der heutige Stand hat noch keine Ausgabe oder entsprechenden Sperrmechanismus.

## 5. Störungen und geeignete Reaktion

| Beobachtung | Erst prüfen | Was zu vermeiden ist |
|---|---|---|
| Beim Start erscheint unerwartet die Ersteinrichtung | Gestartetes Programm, Modus, Windows-Benutzer und konfigurierten Datenordner vergleichen | Nicht einfach ein zweites Profil anlegen |
| Nach dem Doppelklick erscheint ein alter Stand | Laufenden Prozess, Port und Datenpfad unterscheiden. Geordnet schließen und richtigen Starter verwenden | Kein unkontrollierter Start mehrerer Instanzen auf derselben Datei |
| Keine aktuelle Sicherung | Erreichbarkeit, Schreibrechte, Platz, passenden Schlüssel und Zeitstempel prüfen. Manuell sichern und in neues Ziel testen | Keine Platzhalterdatei erzeugen oder Zeitstempel verändern |
| Kopie lässt sich nicht entschlüsseln | Schlüsselgeneration, Dateivollständigkeit und frühere geprüfte Generation kontrollieren | Keine ungesicherte Ersetzung des Schlüssels |
| Sicherung scheitert nach einer Migration | Originalversion, Trigger, alte JSON-Felder und [A01](UEBERGABE.md) prüfen | Keine Historienwerte überschreiben oder Prüfung abschalten |
| Originaldownload liefert Status 409 | Integrität im isolierten Wiederanlauf vergleichen und abweichenden Datensatz eingrenzen | Keinen neuen Hash für ungeklärte Bytes als Reparatur speichern |
| Zahlung fehlt im Jahresbericht | Zahlungsdatum, Rest, Stornokennzeichen, tatsächliche Zuordnung, Anteil und Filter prüfen | Keine zweite Zahlung allein zur Korrektur der Anzeige anlegen |
| Browser meldet einen abgelaufenen Vorgang | In neuer Sitzung den tatsächlichen Speicherstand kontrollieren und Formular erneut öffnen | Nicht mehrfach unkontrolliert absenden |
| Kennwortverlust | Gesicherte Identität und lokalen administrativen Zugang mit dem Betreiber klären | Keine Standardzugänge oder echte Kennwörter in Dokumentation und Protokollen |

## 6. Schutzbedarf

Die App speichert steuerlich relevante Daten. Die Rollen schützen einzelne Aktionen, die Windows-Dateiberechtigungen schützen den lokalen Bestand. Vollzugriff auf Dateien und laufenden Rechner liegt außerhalb der Garantien der Anwendung. Hashketten ohne unabhängig aufbewahrten Vergleichswert können Vollständigkeit und Echtheit nicht gegen jede nachträgliche Änderung belegen.

- Anmeldung über Django mit Argon2 als erstem Hasher. Der Passwortdialog verlangt mindestens zwölf Zeichen und führt weitere Prüfungen aus. Der globale Zähler für fehlgeschlagene Anmeldungen im Prozess kann nach acht Fehlversuchen für 120 Sekunden auch andere Benutzer betreffen.
- Unterschiedliche Sitzungs- und CSRF-Cookienamen für Demo und regulären Betrieb. Acht Stunden Sitzungsalter und Beendigung beim Schließen des Browsers sind konfiguriert. Auf gemeinsam genutzten Rechnern bewusst abmelden.
- Die Middleware setzt Cache-Schutz für Anwendungsseiten, eine lokale Inhaltsrichtlinie und Berechtigungsbeschränkungen. Django prüft CSRF und verhindert die Anzeige in fremden Frames. WhiteNoise liefert statische Ressourcen separat.
- Dateien werden in der Datenbank untergebracht. JPEG und PNG werden dekodiert, auf einen Frame und maximal 30 Millionen Pixel begrenzt. Die Vorschau wird auf höchstens 1.200 × 1.600 Pixel verkleinert. PDF wird anhand Anfangs- und Endemarkierung grob erkannt. XML wird ohne DTD eingelesen. Weder Rechnungsschema noch vollständige PDF-Struktur werden validiert.
- Die 12-MiB-Dateigrenze, 4-MiB-XML-Grenze und das 13-MiB-Request-Limit des Starters sind verschiedene Grenzen. Ein Upload enthält höchstens eine Datei. Belegfotos können im Mobilgerät oder in dessen automatischer Fotosicherung verbleiben.
- In `LOGGING` werden zwei Django-Logger verworfen. Das beweist keine vollständige Geheimhaltung anderer Protokolle. Browserhistorie, Betriebssystem, Proxy, Downloads und künftige Hintergrunddienste getrennt betrachten. Für Fehlerdiagnosen anonymisierte Ereignisarten und technische Kennungen vorsehen.
- Zurückgestellte Belege bleiben gespeichert. Für irrtümlich hochgeladene private Inhalte, Sperrvermerke, aufbewahrungspflichtige Unterlagen und Kopien fehlt ein vollständiges Löschkonzept. Dieser Punkt ist vor personenbezogenem Dauerbetrieb zu klären.

## 7. Späterer Umzug auf Proxmox

**Plan, kein vorhandenes Deployment.** Die folgenden Schritte beschreiben einen möglichen Umstieg nach gesondertem Auftrag. Die Architekturentscheidung bleibt bis zur Erhebung der tatsächlichen Umgebung offen.

1. Zulässige Umgebung und verfügbare Ressourcen erfassen. Vorhandenes VPN, interne Namensauflösung, Zertifikate, Sicherungsziele und laufende Dienste dokumentieren. Keine Zugangsdaten in den Projektordner übernehmen.
2. Getrennte Testumgebung aufsetzen. Dienstkonto mit minimalen Rechten, keine öffentliche Freigabe, interner Reverse Proxy mit TLS, kontrollierte Hostnamen, sichere Cookies und Prüfung des Verkehrswegs zwischen Proxy und App. Demo außerhalb des Produktivbetriebs halten.
3. Die vier aktuellen Django-Hinweise W004, W008, W012 und W016 im Zielaufbau bewerten und beheben. Die HTTPS-Konfiguration an der tatsächlichen Bereitstellung testen. Das bloße Ändern der Bind-Adresse ist kein Umzugsplan.
4. Bei SQLite bleibt die Datenbank lokal auf einem Datenträger der Anwendung. Bei PostgreSQL sind Datenmodell, Schutztrigger, Transaktionseigenschaften, Rollen, Sperrkonzept der Auditkette und vollständige Backup-/Restore-Verfahren zu portieren. Eine `.mam` ist ein SQLite-Abbild und kein PostgreSQL-Dump.
5. Mit synthetischen Testdaten parallel lesen, Zahlungen erfassen, Konflikte provozieren, Originale zurückspielen, Verbindung unterbrechen und erneute Aufrufe prüfen. Reale Geräte im Heimnetz und über VPN getrennt testen.
6. Für den Umzug Schreibpause, letzte geprüfte Kopie, Export, Import, Vergleich, Freigabe und Rückweg dokumentieren. Bei einer Abweichung alten Stand bis zur Klärung unverändert führen. Nach Umstellung eine einzige schreibende Installation festlegen.
7. Unabhängige Sicherung und Wiederanlauf außerhalb der VM nachweisen. Erst danach weitere Dienste wie OCR, Paperless oder Vault verbinden. Ein Snapshot auf demselben Host allein deckt den Verlust dieses Hosts nicht ab.

Die [Django-Checkliste](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/), [PostgreSQL-Rechte](https://www.postgresql.org/docs/current/ddl-priv.html) und [PostgreSQL-Sicherung](https://www.postgresql.org/docs/current/backup-dump.html) sind technische Ausgangspunkte. Den konkreten Stand der gewählten Zielversion vor der Umsetzung prüfen.
