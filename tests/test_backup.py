import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase

from ledger import backup
from ledger.domain import record
from ledger.models import Audit, Business, Entry


class ArchiveTests(TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.target = self.root / "Kopien"
        self.target.mkdir()
        self.key = self.root / "key"
        self.db = self.root / "mamrelia.sqlite3"
        self.enable = self.settings(HOME=self.root, BACKUPS=self.target, KEYFILE=self.key)
        self.enable.enable()
        self.addCleanup(self.enable.disable)
        self.admin = User.objects.create_user("Admin", is_staff=True)
        Business.objects.create(owner="Beispiel")
        e = Entry.objects.create(
            title="Test", day="2024-12-01", kind="income", category="course", cents=5000
        )
        record(self.admin, "Test", e)
        self.db.write_bytes(connection.connection.serialize())
        self.path = patch.dict(settings.DATABASES["default"], NAME=str(self.db))
        self.path.start()
        self.addCleanup(self.path.stop)

    def test_strict_snapshot_reader(self):
        data = Audit.objects.get().snapshot
        for changes in ({"version": 99}, {"entry": {}}, {"payments": [{}]}, {"originals": None}):
            with self.assertRaises(ValueError):
                backup.read_snapshot({**data, **changes}, data["entry"]["id"])
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("ALTER TABLE ledger_entry ADD COLUMN future_optional TEXT")
        with self.assertRaisesRegex(ValueError, "Schema"):
            backup.create()
        self.assertFalse(list(self.target.iterdir()))

    def test_silent_field_change_and_trigger_loss(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("UPDATE ledger_entry SET service_day='2024-12-01';")
            with self.assertRaisesRegex(ValueError, "weicht"):
                backup.validate(self.db)
            db.executescript("UPDATE ledger_entry SET service_day=NULL; DROP TRIGGER keep_money;")
            with self.assertRaisesRegex(ValueError, "Schutztrigger"):
                backup.create()
        self.assertFalse(list(self.target.iterdir()))

    def test_success_and_attempt_are_separate(self):
        stamp = datetime(2026, 12, 1, tzinfo=UTC)
        self.assertTrue(backup.status()["stale"])
        fake = self.target / "leer.mam"
        fake.touch()
        self.assertTrue(backup.status()["stale"])
        fake.unlink()
        with patch("ledger.backup.now", return_value=stamp):
            path = backup.create()
            self.assertFalse(backup.status()["stale"])
            self.assertIsNone(backup.status()["probe"])
            backup.probe()
            self.assertEqual(backup.status()["probe"], stamp)
            os.utime(path, (1, 1))
            self.assertEqual(backup.status()["last"], stamp)
        later = stamp + timedelta(hours=2)
        with patch("ledger.backup.now", return_value=later):
            with (
                patch("ledger.backup.encrypt", side_effect=OSError(28, "disk full")),
                self.assertRaises(OSError),
            ):
                backup.create()
            status = backup.status()
            self.assertTrue(status["stale"])
            self.assertEqual((status["last"], status["attempt"]), (stamp, later))
            self.assertIn("Speicherplatz", status["error"])
            self.assertEqual(list(self.target.iterdir()), [path])
            backup.create()
            self.assertFalse(backup.status()["stale"])
            self.assertFalse(backup.status()["probe_current"])
        with patch("ledger.backup.now", return_value=later + timedelta(hours=25)):
            self.assertTrue(backup.status()["stale"])

    def test_failed_publication_never_looks_current(self):
        backup.create()
        with (
            patch("ledger.backup.publish", side_effect=OSError(28, "disk full")),
            self.assertRaises(OSError),
        ):
            backup.create()
        self.assertTrue(backup.status()["stale"])
        self.assertIn("Speicherplatz", backup.status()["error"])
        backup.create()
        self.assertFalse(backup.status()["stale"])

    def test_archive_identity_and_availability(self):
        path = backup.create()
        good = path.read_bytes()
        path.write_bytes(bytes(len(good)))
        self.assertIn("verändert", backup.status()["error"])
        path.unlink()
        self.assertIn("gelöscht", backup.status()["error"])
        path.write_bytes(good)
        key = self.key.read_bytes()
        self.key.write_bytes(bytes(32))
        self.assertIn("passt", backup.status()["error"])
        self.key.unlink()
        self.assertIn("Schlüssel fehlt", backup.status()["error"])
        with self.assertRaises(ValueError):
            backup.create()
        self.assertFalse(self.key.exists())
        self.key.write_bytes(key)
        backup.create()
        with self.settings(BACKUPS=self.root / "weg"):
            self.assertIn("erreichbar", backup.status()["error"])
        with self.settings(BACKUPS=self.root):
            self.assertIn("anderes Ziel", backup.status()["error"])
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("DROP TRIGGER keep_audit; UPDATE ledger_audit SET digest='other';")
        self.assertIn("Datenbestand", backup.status()["error"])
        info = json.loads((self.root / "backup-status.json").read_text())
        self.assertNotIn(str(self.root), str(info))


class RestoreCycle(unittest.TestCase):
    def test_two_generations_via_launcher(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            old, updated, copy, final = [folder / n for n in ("alt", "neu", "kopie", "final")]

            def run(home, *args, fail=False):
                env = dict(
                    os.environ,
                    MAMRELIA_HOME=str(home),
                    MAMRELIA_DEMO="0",
                    MAMRELIA_BACKUPS=str(home / "Sicherungen"),
                    PYTHONUTF8="1",
                )
                result = subprocess.run(
                    [sys.executable, *args],
                    env=env,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    timeout=60,
                    cwd=settings.BASE_DIR,
                )
                self.assertEqual(result.returncode == 0, not fail, result.stderr)
                if fail:
                    self.assertNotIn("Traceback", result.stderr)
                return result.stdout.strip()

            def fixture(home, phase):
                run(home, "-m", "tests.restore_flow", phase, folder)

            def archive(home):
                return Path(run(home, "start.py", "--backup")), home / "Wiederherstellung.key"

            fixture(old, "legacy")
            first, key = archive(old)
            wrong = folder / "wrong.key"
            wrong.write_bytes(bytes(32))
            bad = folder / "broken.mam"
            shutil.copyfile(first, bad)
            with bad.open("r+b") as f:
                f.truncate(80)
            for item, k, dest in [(first, wrong, updated), (bad, key, updated), (first, key, old)]:
                run(old, "start.py", "--restore", item, k, dest, fail=True)
                self.assertFalse(updated.exists())
            run(old, "start.py", "--restore", first, key, updated)
            fixture(updated, "migrate")
            second, key = archive(updated)
            run(updated, "start.py", "--restore", second, key, copy)
            fixture(copy, "change")
            third, key = archive(copy)
            run(copy, "start.py", "--restore", third, key, final)
            fixture(final, "verify")
