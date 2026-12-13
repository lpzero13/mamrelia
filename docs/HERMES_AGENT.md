# Schnittstelle für lokale Agenten (Hermes Agent) & Proxmox-Betrieb

[Übergabe](UEBERGABE.md) · [Architektur](ARCHITECTURE.md) · [Betrieb](OPERATIONS.md)

## 1. Warum niemals direkt per SQL in SQLite schreiben?

Mamrelia schützt alle Vorgänge, Zahlungen und Originale über SQLite-Trigger und eine SHA-256-verkettete Änderungshistorie (`ledger_audit`). Würde ein externer Agent direkt per `UPDATE ledger_entry ...` in die Datenbank schreiben, schlägt die nächste Sicherungsprüfung (`backup.validate`) mit einem Abweichungsfehler fehl.

Deshalb stellt Mamrelia das JSON-fähige Verwaltungskommando **`manage.py agent`** bereit. Jede Änderung läuft transaktional, prüft alle Fachregeln, erhöht `revision` und schreibt einen nachvollziehbaren Historien-Eintrag (standardmäßig unter dem reinen Protokoll-Konto `hermes` ohne Login-Rechte).

## 2. Befehle für Hermes Agent

Vor dem Aufruf `MAMRELIA_HOME` auf den Datenordner setzen (und Python aus `.venv` nutzen):

```powershell
# 1. Alle gültigen Kategorien inkl. Anlage-EÜR-Kennzahlen abrufen
.\.venv\Scripts\python.exe manage.py agent categories

# 2. Vorgänge prüfen (z. B. alle Ausgaben 2026)
.\.venv\Scripts\python.exe manage.py agent list --year 2026 --kind cost

# 3. EÜR- und §-19-Zusammenfassung lesen
.\.venv\Scripts\python.exe manage.py agent summary --year 2026

# 4. Falsch zugeordneten Vorgang sauber umkategorisieren (z. B. Raummiete von EDV nach rent)
.\.venv\Scripts\python.exe manage.py agent recategorize 42 rent --reason "Raummiete lag irrtümlich unter EDV"

# 5. Weitere beschreibende Felder korrigieren (Titel, Partner, Leistungsdatum, Notiz, Nachweis)
.\.venv\Scripts\python.exe manage.py agent update 42 --partner "Studio West" --reason "Partner ergänzt"

# 6. Neuen Vorgang auditiert anlegen (optional mit --paid-on und --key für Wiederholungsschutz)
.\.venv\Scripts\python.exe manage.py agent create-entry --kind cost --title "Raummiete" --amount "120,00" --day 2026-05-01 --category rent --reason "Automatisch aus Belegprüfung"
```

Jeder Befehl gibt strukturiertes JSON auf `stdout` aus und liefert bei Fehlern einen verständlichen Abbruch ohne halbe Datenbankänderungen.

## 3. Gemeinsamer Proxmox-App-Server (Docker + Reverse Proxy)

Statt für jede kleine Webanwendung einen eigenen Proxmox-LXC-Container zu pflegen, empfiehlt sich **ein gemeinsamer App-Host** (eine Debian/Ubuntu-VM oder ein Docker-LXC) mit **Docker Compose** je Anwendung und **Caddy** als Reverse Proxy davor:

- `MAMRELIA_HOST=0.0.0.0` (im Container, Port auf dem Host nur an `127.0.0.1:8741` binden)
- `MAMRELIA_HOSTS=euer.home.arpa` (kommagetrennte interne Domains)
- `MAMRELIA_HTTPS=1` (aktiviert `SECURE_PROXY_SSL_HEADER`, `CSRF_TRUSTED_ORIGINS` und sichere Cookies hinter Caddy/Nginx)
- `MAMRELIA_HOME=/data` und `MAMRELIA_BACKUPS=/backups` als persistente Volumes
