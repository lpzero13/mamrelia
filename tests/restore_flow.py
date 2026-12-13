"""Subprocess fixture for test_two_generations_via_launcher. Synthetic, isolated data only."""

import hashlib
import io
import json
import os
import sys
import uuid
from datetime import date
from pathlib import Path

import django
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.test import Client
from django.utils import timezone
from PIL import Image


def exercise(phase, root):
    from django.contrib.sessions.models import Session

    from ledger import backup
    from ledger.domain import audit_hash, entries, repeated, report
    from ledger.models import Audit, Document, Entry, Payment

    assert settings.HOME.parent == root and not settings.DEMO
    reference = root / "expected.json"
    xml = b"<Invoice>Example</Invoice>"
    buf = io.BytesIO()
    Image.new("RGB", (4, 3), "orange").save(buf, "PNG")
    originals = [xml, buf.getvalue()]
    password = "Synthetic-demo-481!"
    client = Client(HTTP_HOST="localhost")
    if phase == "legacy":
        assert not Path(connection.settings_dict["NAME"]).exists()
        for app in ("auth", "sessions", "ledger"):
            call_command("migrate", app, *(["0002"] if app == "ledger" else []), verbosity=0)
        state = MigrationExecutor(connection).loader.project_state([("ledger", "0002_protect")])
        legacy = state.apps
        user = get_user_model().objects.create_user("Leitung", password=password, is_staff=True)
        get_user_model().objects.create_user("Zweit", password=password)
        legacy.get_model("ledger", "Business").objects.create(owner="Probe")
        old = legacy.get_model("ledger", "Entry")
        row = old.objects.create(
            kind="income",
            day="2024-12-10",
            title="Kurs",
            category="course",
            cents=30000,
            monthly=True,
        )
        Payment.objects.create(day="2024-12-11", entry_id=row.pk, cents=10000, account="bank")
        Payment.objects.create(
            day="2024-12-12", entry_id=row.pk, cents=100, account="bank", void=True
        )
        chain = []

        def log(action, data=None):
            pk = None
            if data is None:
                pk = row.pk
                data = {
                    "entry": old.objects.values().get(),
                    "payments": list(Payment.objects.order_by("pk").values()),
                    "originals": list(Document.objects.values_list("digest", flat=True)),
                }
            data = json.loads(json.dumps(data, default=str))
            prev = chain[-1] if chain else ""
            stamp = timezone.now()
            value = audit_hash(prev, stamp.isoformat(), user.pk, pk, action, "", data)
            Audit.objects.create(
                actor=user,
                created=stamp,
                action=action,
                entry_id=pk,
                snapshot=data,
                previous=prev,
                digest=value,
            )
            chain.append(value)

        for name, mime, content in zip(
            ("a.xml", "b.png"), ("application/xml", "image/png"), originals, strict=False
        ):
            doc = Document.objects.create(
                entry_id=row.pk,
                content=content,
                mime=mime,
                name=name,
                digest=hashlib.sha256(content).hexdigest(),
            )
            log("Original gespeichert", {"id": doc.pk, "name": name, "digest": doc.digest})
        log("Erfasst")
        row.title = "Gruppenkurs"
        row.revision += 1
        row.save()
        log("Korrigiert")
        reference.write_text(json.dumps(chain))
        assert client.login(username="Leitung", password=password) and Session.objects.exists()
        return

    call_command("migrate", verbosity=0)
    assert not Session.objects.exists()
    backup.validate(connection.settings_dict["NAME"])
    original_chain = json.loads(reference.read_text())
    assert list(Audit.objects.order_by("id").values_list("digest", flat=True))[:4] == original_chain
    assert list(Document.objects.order_by("id").values_list("content", flat=True)) == originals
    item = Entry.objects.get(monthly=True)
    assert item.remaining == 20000 and Payment.objects.filter(void=True).count() == 1
    assert repeated(entries(), "2025-01") == [item]
    assert report(entries(), 2024)["sums"].profit == 10000
    assert get_user_model().objects.count() == 2
    try:
        with transaction.atomic():
            Payment.objects.update(cents=700)
    except IntegrityError:
        pass
    else:
        raise AssertionError("Schutztrigger fehlt")
    if phase == "migrate":
        assert item.service_day is None and Audit.objects.count() == 4
        return

    def sign_in(name):
        changed = "Synthetic-revised-731!" + str(len(name))
        old = {"username": name, "password": password}
        new = {"username": name, "password": changed}
        if phase == "change":
            assert client.post("/anmelden/", old).status_code == 302
            result = client.post(
                "/einstellungen/",
                {
                    "action": "password",
                    "old_password": password,
                    "new_password1": changed,
                    "new_password2": changed,
                },
            )
            assert result.status_code == 302 and client.get("/").status_code == 200
            client.post("/abmelden/")
        assert client.post("/anmelden/", old).status_code == 200
        assert client.get("/vorgang/1/").status_code == 302
        assert client.post("/anmelden/", new).status_code == 302

    sign_in("Zweit")
    assert client.get("/vorgang/1/").status_code == 200
    assert client.get("/vorgang/1/aendern/").status_code == 403
    assert client.post("/sicherung/", {"action": "probe"}).status_code == 403
    assert client.get("/jahr/2024/zahlungen.csv").status_code == 403
    client.post("/abmelden/")
    sign_in("Leitung")
    assert client.get("/jahr/2024/zahlungen.csv").status_code == 200
    if phase == "change":
        values = {
            "kind": "income",
            "amount": "300",
            "title": "Training",
            "category": "course",
            "percent": 100,
            "day": "2024-12-10",
            "key_id": uuid.uuid4(),
            "revision_id": item.revision,
            "monthly": "on",
            "service_day": "2024-12-08",
            "reason": "Leistung ergänzt",
        }
        assert client.post("/vorgang/1/aendern/", values).status_code == 302
        values.update(
            title="Neu",
            key_id=uuid.uuid4(),
            day="2025-01-03",
            monthly="",
            pay_now="on",
            paid_on="2025-01-06",
            account="bank",
            revision_id=0,
        )
        assert client.post("/neu/", values).status_code == 302
    item.refresh_from_db()
    assert item.title == "Training" and item.service_day == date(2024, 12, 8)
    assert Audit.objects.count() == 8 and Audit.objects.last().snapshot["version"] == 2
    assert report(entries(), 2025)["sums"].profit == 30000


if __name__ == "__main__":
    os.environ["DJANGO_SETTINGS_MODULE"] = "mamrelia.settings"
    django.setup()
    exercise(sys.argv[1], Path(sys.argv[2]))
