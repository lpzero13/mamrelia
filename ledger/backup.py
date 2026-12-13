"""Consistent SQLite copy, authenticated streaming encryption and isolated restore."""

import errno
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import tempfile
import threading
import uuid
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from django.conf import settings

from .domain import audit_hash

MAGIC = b"MAMRELIA1"
lock = threading.Lock()
# If even the attempt record cannot be written (e.g. a full disk), keep a warning
# for this running process until publication works again.
unpublished = {}
FAILURES = (OSError, sqlite3.Error, InvalidTag, ValueError, KeyError, TypeError)
CHUNK = 1024 * 1024
ENTRY_V1 = {
    "id",
    "key",
    "kind",
    "title",
    "partner",
    "reference",
    "day",
    "due",
    "cents",
    "category",
    "percent",
    "note",
    "proof",
    "void",
    "revision",
    "created",
    "monthly",
    "source_id",
    "period",
}
ENTRY_V2 = ENTRY_V1 | {"service_day"}
PAYMENT = {"id", "key", "entry_id", "day", "account", "cents", "void"}
TRIGGERS = {
    "keep_" + t for t in ("audit", "history", "original", "file", "entry", "payment", "money")
}
TRIGGERS_0005 = {
    "keep_issued_invoice_del",
    "keep_issued_invoice_upd",
    "keep_snapshot_upd",
    "keep_snapshot_del",
}


def read_snapshot(data, entry_id):
    """Interpret only known formats, after checking the hash of the untouched JSON."""
    if not isinstance(data, dict):
        raise ValueError("Ungültiges Abbild")
    version = data.get("version", 1)
    if type(version) is not int or version not in (1, 2):
        raise ValueError("Unbekannte Version der Historie")
    row, payments, originals = data.get("entry"), data.get("payments"), data.get("originals")
    if (
        not isinstance(row, dict)
        or set(row) != (ENTRY_V1 if version == 1 else ENTRY_V2)
        or row["id"] != entry_id
        or not isinstance(payments, list)
        or any(
            not isinstance(p, dict) or set(p) != PAYMENT or p["entry_id"] != entry_id
            for p in payments
        )
        or not isinstance(originals, list)
        or not all(isinstance(d, str) for d in originals)
    ):
        raise ValueError(f"Unvollständige Historie für Vorgang {entry_id}")
    if len({p["id"] for p in payments}) != len(payments):
        raise ValueError("Doppelte Zahlung in der Historie")
    return {**data, "entry": {"service_day": None, **row}}


def validate(path):
    db = sqlite3.connect(path)
    try:
        with db:
            if (
                db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
                or db.execute("PRAGMA foreign_key_check").fetchone()
            ):
                raise ValueError("Datenbank beschädigt")
            columns = {r[1] for r in db.execute("PRAGMA table_info(ledger_entry)")}
            migrated = db.execute(
                "SELECT 1 FROM django_migrations WHERE app='ledger' AND name='0003_service_day'"
            ).fetchone()
            if (
                columns != (ENTRY_V2 if migrated else ENTRY_V1)
                or {r[1] for r in db.execute("PRAGMA table_info(ledger_payment)")} != PAYMENT
            ):
                raise ValueError("Unbekanntes Schema für Vorgänge oder Zahlungen")
            docs = {}
            for pk, expected, data in db.execute("SELECT id,digest,content FROM ledger_document"):
                if hashlib.sha256(data).hexdigest() != expected:
                    raise ValueError(f"Original {pk} beschädigt")
                docs[pk] = expected
            prev = ""
            snapshots = {}
            for when, user, entry, action, reason, body, prior, digest in db.execute(
                "SELECT created,actor_id,entry_id,action,reason,snapshot,previous,digest FROM ledger_audit ORDER BY id"
            ):
                stamp = datetime.fromisoformat(when).replace(tzinfo=UTC).isoformat()
                data = json.loads(body)
                if prior != prev or digest != audit_hash(
                    prior, stamp, user, entry, action, reason, data
                ):
                    raise ValueError("Historie beschädigt")
                prev = digest
                if entry is not None:
                    snapshots[entry] = read_snapshot(data, entry)
                    if not migrated and data.get("version", 1) != 1:
                        raise ValueError("Historie passt nicht zum Schema")
                if action == "Original gespeichert" and docs.get(data["id"]) != data["digest"]:
                    raise ValueError(f"Original {data['id']} fehlt")

            def compare(table, expected):
                db.row_factory = sqlite3.Row
                for row in db.execute(f"SELECT * FROM {table}"):
                    obj = expected.pop(row["id"], None)
                    if not obj:
                        raise ValueError(f"Historie fehlt in {table} für {row['id']}")
                    # Iterating sqlite3.Row directly yields values instead of column names.
                    fields = row.keys()
                    for field in fields:
                        value = obj[field]
                        if field == "key":
                            value = uuid.UUID(str(value)).hex
                        if field == "created":
                            value = str(
                                datetime.fromisoformat(value).astimezone(UTC).replace(tzinfo=None)
                            )
                        if row[field] != value:
                            raise ValueError(f"{table} {row['id']} weicht von der Historie ab")
                if expected:
                    raise ValueError(f"Fehlender Datensatz in {table}")

            compare("ledger_entry", {pk: data["entry"] for pk, data in snapshots.items()})
            compare(
                "ledger_payment",
                {p["id"]: p for data in snapshots.values() for p in data["payments"]},
            )
            for entry_id, data in snapshots.items():
                linked = [
                    r[0]
                    for r in db.execute(
                        "SELECT digest FROM ledger_document WHERE entry_id=?", (entry_id,)
                    )
                ]
                if sorted(linked) != sorted(data["originals"]):
                    raise ValueError(f"Belegzuordnung für {entry_id} weicht ab")
            existing_triggers = {
                r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='trigger'")
            }
            protected_v5 = db.execute(
                "SELECT 1 FROM django_migrations WHERE app='ledger' AND name='0005_protect_issued'"
            ).fetchone()
            required_triggers = TRIGGERS | (TRIGGERS_0005 if protected_v5 else set())
            if not required_triggers.issubset(existing_triggers):
                raise ValueError("Schutztrigger fehlt")
    finally:
        db.close()


def key_bytes(path):
    key = Path(path).read_bytes()
    if len(key) != 32:
        raise ValueError("Falsches Schlüsselformat")
    return key


def encrypt(src, out, key):
    nonce = secrets.token_bytes(12)
    cipher = Cipher(algorithms.AES(key), modes.GCM(nonce)).encryptor()
    cipher.authenticate_additional_data(MAGIC)
    with src.open("rb") as source, out.open("xb") as target:
        target.write(MAGIC + nonce)
        while chunk := source.read(CHUNK):
            target.write(cipher.update(chunk))
        target.write(cipher.finalize() + cipher.tag)
        target.flush()
        os.fsync(target.fileno())


def decrypt(src, out, key):
    with src.open("rb") as source, out.open("xb") as target:
        if source.read(len(MAGIC)) != MAGIC:
            raise ValueError("Keine Mamrelia-Sicherung")
        nonce = source.read(12)
        start = source.tell()
        size = source.seek(-16, 2) - start
        tag = source.read(16)
        source.seek(start)
        cipher = Cipher(algorithms.AES(key), modes.GCM(nonce, tag)).decryptor()
        cipher.authenticate_additional_data(MAGIC)
        while size > 0:
            chunk = source.read(min(CHUNK, size))
            if not chunk:
                raise ValueError("Unvollständige Datei")
            size -= len(chunk)
            target.write(cipher.update(chunk))
        target.write(cipher.finalize())
    validate(out)


def now():
    return datetime.now(UTC)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").digest()


def message(exc):
    if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
        return "Zu wenig Speicherplatz für die Sicherung oder Prüfung."
    if isinstance(exc, InvalidTag):
        return "Schlüssel passt nicht oder das Archiv ist beschädigt."
    if isinstance(exc, FileNotFoundError):
        return "Datei oder Sicherungsziel nicht gefunden."
    if isinstance(exc, ValueError) and str(exc) in (
        "Schlüssel fehlt",
        "Falsches Schlüsselformat",
        "Schlüssel passt nicht",
        "Ziel muss ein neuer, noch nicht existierender Ordner sein.",
        "Unbekanntes Schema für Vorgänge oder Zahlungen",
        "Unbekannte Version der Historie",
        "Schutztrigger fehlt",
        "Historie beschädigt",
        "Kein eingerichteter Datenbestand.",
        "Sicherungsziel nicht erreichbar.",
    ):
        return str(exc)
    return "Prüfung fehlgeschlagen. Ziel, Schlüssel und Datenbestand kontrollieren."


def metadata():
    try:
        data = json.loads((settings.HOME / "backup-status.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError("Ungültiger Sicherungsstatus")
    return data


def publish(data):
    with tempfile.NamedTemporaryFile(dir=settings.HOME, delete=False) as f:
        path = Path(f.name)
    try:
        with path.open("wb") as stream:
            stream.write(json.dumps(data).encode())
            stream.flush()
            os.fsync(stream.fileno())
        path.replace(settings.HOME / "backup-status.json")
    finally:
        path.unlink(missing_ok=True)


def fingerprint(value):
    return hashlib.sha256(value).hexdigest()


def signature(receipt, key):
    return hmac.digest(key, json.dumps(receipt, sort_keys=True).encode(), "sha256").hex()


def checkpoint(path, index=None):
    # A descendant of the archive must still contain the same audit row.
    with closing(sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        row = db.execute(
            "SELECT id, digest FROM ledger_audit WHERE id=? OR ? IS NULL ORDER BY id DESC LIMIT 1",
            (index, index),
        ).fetchone()
        return list(row) if row else None


def status(verify_hash=True):
    state = {
        "last": None,
        "attempt": None,
        "probe": None,
        "stale": True,
        "local": settings.BACKUPS == settings.HOME / "Sicherungen",
        "error": "",
        "valid": False,
        "probe_current": False,
    }

    def issue(text):
        return {**state, "error": text}

    try:
        data = metadata()
        if settings.HOME in unpublished:
            data.update(unpublished[settings.HOME])
        if data.get("attempt"):
            state["attempt"] = datetime.fromisoformat(data["attempt"])
        if not settings.BACKUPS.is_dir() and (data or not state["local"]):
            return issue("Sicherungsziel nicht erreichbar.")
        receipt = data.get("receipt")
        if not receipt:
            if not settings.KEYFILE.exists() and any(settings.BACKUPS.glob("*.mam")):
                return issue("Schlüssel fehlt. Vorhandene Archive aufbewahren.")
            return issue(data.get("error") or "Noch keine bestätigte Sicherung.")
        if not settings.KEYFILE.is_file():
            return issue("Schlüssel fehlt.")
        key = key_bytes(settings.KEYFILE)
        if not hmac.compare_digest(signature(receipt, key), data["signature"]):
            return issue("Schlüssel passt nicht oder der Sicherungsnachweis wurde verändert.")
        if receipt["target"] != fingerprint(os.fsencode(settings.BACKUPS)):
            return issue("Die Kopie gehört an ein anderes Ziel.")
        if receipt["checkpoint"] != checkpoint(
            settings.DATABASES["default"]["NAME"], receipt["checkpoint"][0]
        ):
            return issue("Kopie gehört zu einem anderen Datenbestand.")
        path = settings.BACKUPS / receipt["name"]
        if not path.is_file():
            return issue("Bestätigte Sicherung wurde gelöscht oder verschoben.")
        if verify_hash:
            if digest(path).hex() != receipt["digest"]:
                return issue("Bestätigte Sicherung wurde verändert oder ersetzt.")
        elif "size" in receipt and path.stat().st_size != receipt["size"]:
            return issue("Bestätigte Sicherung wurde verändert oder ersetzt.")
        state.update(last=datetime.fromisoformat(receipt["stamp"]), valid=True, name=path.name)
        if data.get("probe") and hmac.compare_digest(
            signature(data["probe"], key), data["probe_signature"]
        ):
            state["probe"] = datetime.fromisoformat(data["probe"]["stamp"])
            state["probe_current"] = data["probe"]["digest"] == receipt["digest"]
        if data.get("error"):
            return issue(data["error"])
        age = now() - state["last"]
        if age < timedelta(0) or age > timedelta(days=1):
            return issue("Keine aktuelle Sicherung aus den letzten 24 Stunden.")
        state["stale"] = False
        return state
    except FAILURES + (IndexError, AttributeError):
        return issue("Sicherungsnachweis, Schlüssel oder Ziel nicht lesbar.")


def create():
    with lock:
        info = metadata()
        info.update(attempt=now().isoformat(), error="Sicherung läuft oder wurde unterbrochen.")
        try:
            publish(info)
            unpublished.pop(settings.HOME, None)
            dest, receipt, key = _create(info)
            publish({**info, "receipt": receipt, "signature": signature(receipt, key), "error": ""})
            return dest
        except FAILURES as exc:
            try:
                publish({**info, "error": message(exc)})
            except OSError:
                unpublished[settings.HOME] = {"attempt": info["attempt"], "error": message(exc)}
            raise


def _create(info):
    with tempfile.TemporaryDirectory(dir=settings.HOME) as tmp:
        folder = settings.BACKUPS
        if folder == settings.HOME / "Sicherungen" or (
            not info.get("receipt") and folder.parent.is_dir()
        ):
            folder.mkdir(exist_ok=True, mode=0o700)
        elif not folder.is_dir():
            raise ValueError("Sicherungsziel nicht erreichbar.")
        keyfile = settings.KEYFILE
        if not keyfile.exists():
            if info.get("receipt") or any(folder.glob("*.mam")):
                raise ValueError("Schlüssel fehlt")
            with keyfile.open("xb") as f:
                f.write(secrets.token_bytes(32))
            keyfile.chmod(0o600)
        key = key_bytes(keyfile)
        if info.get("receipt") and not hmac.compare_digest(
            signature(info["receipt"], key), info["signature"]
        ):
            raise ValueError("Schlüssel passt nicht")
        snap = Path(tmp) / "snap.db"
        with (
            closing(sqlite3.connect(settings.DATABASES["default"]["NAME"])) as source,
            closing(sqlite3.connect(snap)) as target,
        ):
            source.backup(target, pages=128)
            target.execute("DELETE FROM django_session")
            target.commit()
        marker = checkpoint(snap)
        if marker is None:
            raise ValueError("Kein eingerichteter Datenbestand.")
        dest = folder / (now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(4) + ".mam")
        temp = dest.with_suffix(".partial")
        try:
            encrypt(snap, temp, key)
            check = Path(tmp) / "check.db"
            decrypt(temp, check, key)
            if digest(check) != digest(snap):
                raise ValueError("Abweichende Kopie")
            archive_hash = digest(temp).hex()
            temp.rename(dest)
        finally:
            temp.unlink(missing_ok=True)
        return (
            dest,
            {
                "name": dest.name,
                "digest": archive_hash,
                "size": dest.stat().st_size,
                "stamp": now().isoformat(),
                "target": fingerprint(os.fsencode(folder)),
                "checkpoint": marker,
            },
            key,
        )


def probe():
    """Exercise the actual restore path, without opening or migrating the active database."""
    with lock, tempfile.TemporaryDirectory(dir=settings.HOME) as tmp:
        state = status()
        if not state["valid"]:
            raise ValueError("Keine bestätigte Kopie für die Probe.")
        info = metadata()
        receipt = info["receipt"]
        dest = Path(tmp) / "probe"
        source = settings.BACKUPS / receipt["name"]
        restore(source, settings.KEYFILE, dest)
        path = dest / "mamrelia.sqlite3"
        validate(path)
        with closing(sqlite3.connect(path)) as db:
            if (
                db.execute("SELECT COUNT(*) FROM django_session").fetchone()[0]
                or not db.execute("SELECT 1 FROM auth_user WHERE is_active AND is_staff").fetchone()
                or db.execute("SELECT COUNT(*) FROM ledger_business").fetchone()[0] != 1
                or checkpoint(path) != receipt["checkpoint"]
                or digest(source).hex() != receipt["digest"]
            ):
                raise ValueError("Rückspielprobe fehlgeschlagen")
        result = {"stamp": now().isoformat(), "digest": receipt["digest"]}
        publish(
            {
                **info,
                "probe": result,
                "probe_signature": signature(result, key_bytes(settings.KEYFILE)),
            }
        )


def restore(source, key, directory):
    directory = Path(directory).resolve()
    if directory.exists():
        raise ValueError("Ziel muss ein neuer, noch nicht existierender Ordner sein.")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        restored = Path(tmp) / "mamrelia.sqlite3"
        decrypt(Path(source), restored, key_bytes(key))
        directory.mkdir(mode=0o700)
        restored.rename(directory / "mamrelia.sqlite3")
