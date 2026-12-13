import io
import sqlite3
import tempfile
import uuid
from pathlib import Path

from cryptography.exceptions import InvalidTag
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.test import Client, TestCase, override_settings
from django.utils import timezone
from PIL import Image

from ledger import backup
from ledger.domain import entries, euro_input, record, repeated, report, store_file
from ledger.models import Audit, Business, Document, Entry, Payment


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"], DEMO=False)
class LedgerTest(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user("test-admin", password="test", is_staff=True)
        self.client.force_login(self.manager)
        Business.objects.create(owner="Testbetrieb")
        self.base = {
            "kind": "income",
            "amount": "300,00",
            "title": "Pilates",
            "partner": "Studio A",
            "day": "2024-12-20",
            "percent": "100",
            "account": "private",
            "category": "course",
            "revision_id": 0,
            "paid_on": "2024-12-21",
            "pay_now": "on",
            "key_id": str(uuid.uuid4()),
        }

    def create(self, **params):
        values = {**self.base, "key_id": str(uuid.uuid4()), **params}
        response = self.client.post("/neu/", values)
        self.assertEqual(response.status_code, 302, response.content[:800])
        return Entry.objects.get(key=values["key_id"])

    def test_overview_period_and_tasks(self):
        self.assertContains(self.client.get("/"), "Noch keine Zahlungen")
        for i in range(5):
            self.create(partner=f"Test {i}", monthly="on", service_day="2023-12-19")
        self.create(kind="cost", category="rent", title="Raum")
        page = self.client.get("/?jahr=2024")
        self.assertEqual(page.context["sums"].profit, 120000)
        self.assertEqual(page.context["bars"][-1]["income"], 150000)
        self.assertEqual(page.context["count"], 11)
        self.assertEqual(len(self.client.get("/belege/?filter=due").context["items"]), 5)
        self.assertEqual(len(self.client.get("/belege/?filter=missing_income").context["items"]), 5)
        self.assertEqual(len(self.client.get("/belege/?filter=missing_cost").context["items"]), 1)
        self.assertEqual(self.client.get("/?jahr=1999").status_code, 404)
        self.assertContains(self.client.get("/jahr/?jahr=2024"), "Stand heute")
        self.assertContains(self.client.get("/jahr/2024/zahlungen.csv"), "2023-12-19")

    def test_money(self):
        for raw, expected in [
            ("1.234,56", 123456),
            ("4,5", 450),
            ("10", 1000),
            ("34.90", 3490),
            ("0,01", 1),
        ]:
            self.assertEqual(euro_input(raw), expected)
        for raw in ["-3", "0", "0,001", "1,222", "5.88,3", "NaN", "1e5", ""]:
            with self.assertRaises(ValidationError):
                euro_input(raw)

    def test_personal_account_and_category(self):
        a = self.create()
        b = self.create(kind="cost", category="rent", amount="120", title="Raum")
        r = report(entries(), 2024)
        self.assertEqual((a.category, b.category), ("course", "rent"))
        self.assertEqual(r["groups"], [("Kurse & Honorare", 30000), ("Raummiete", 12000)])
        self.assertEqual(
            vars(r["sums"]), {"income": 30000, "cost": 12000, "deposit": 12000, "draw": 30000}
        )
        self.assertEqual(r["sums"].profit, 18000)
        self.assertContains(self.client.get("/jahr/?jahr=2024"), "Raummiete")

    def test_open_then_split_in_two_years(self):
        item = self.create(pay_now="")
        url = f"/vorgang/{item.pk}/"
        self.assertEqual(report(entries(), 2024)["sums"].profit, 0)
        first = {
            "key": uuid.uuid4(),
            "day": "2024-12-31",
            "amount": "100",
            "revision": 1,
            "account": "bank",
        }
        for _ in range(2):
            self.assertEqual(self.client.post(url, first).status_code, 302)
        self.assertEqual(Payment.objects.count(), 1)
        self.assertEqual(item.remaining, 20000)
        self.client.post(url, {**first, "key": uuid.uuid4(), "amount": "200"})
        self.assertEqual(item.remaining, 20000)
        self.client.post(url, {**first, "key": uuid.uuid4(), "revision": 2, "amount": "200,01"})
        self.assertEqual(item.remaining, 20000)
        self.client.post(
            url, {**first, "key": uuid.uuid4(), "revision": 2, "amount": "200", "day": "2025-01-03"}
        )
        self.assertEqual(item.remaining, 0)
        self.assertEqual(
            [report(entries(), y)["sums"].profit for y in (2024, 2025)], [10000, 20000]
        )

    def test_duplicate_prevention_and_distinct_same_day(self):
        self.create(key_id=self.base["key_id"])
        self.assertEqual(self.client.post("/neu/", self.base).status_code, 302)
        self.assertEqual(Entry.objects.count(), 1)
        other = {**self.base, "key_id": str(uuid.uuid4())}
        self.assertContains(self.client.post("/neu/", other), "Ähnlicher Vorgang")
        self.client.post("/neu/", {**other, "confirm": "on"})
        self.assertEqual(Entry.objects.count(), 2)

    def test_private_share_rounds_per_entry(self):
        e = self.create(
            kind="cost", category="phone", amount="0,03", percent=50, note="Anteil Test", pay_now=""
        )
        for i in [1, 2, 3]:
            self.client.post(
                f"/vorgang/{e.pk}/",
                {
                    "day": "2025-01-01",
                    "key": uuid.uuid4(),
                    "account": "bank",
                    "amount": "0,01",
                    "revision": i,
                },
            )
        total = report(entries(), 2025)["sums"]
        self.assertEqual((total.cost, total.draw), (2, 1))

    def test_bad_categories_and_future(self):
        for fields in ({"category": "supplies"}, {"paid_on": "2099-01-01"}, {"amount": "-1"}):
            self.assertEqual(self.client.post("/neu/", {**self.base, **fields}).status_code, 200)
        self.assertFalse(Entry.objects.exists())

    def test_correction_history_void_and_protection(self):
        e = self.create()
        url = f"/vorgang/{e.pk}/"
        change = {
            **self.base,
            "title": "Geändert",
            "revision_id": 1,
            "pay_now": "",
            "reason": "Tippfehler",
        }
        self.client.post(url + "aendern/", change)
        self.client.post(url + "aendern/", {**change, "title": "Veraltet"})
        e.refresh_from_db()
        self.assertEqual(e.title, "Geändert")
        self.assertEqual(e.changes.order_by("pk").first().snapshot["entry"]["title"], "Pilates")
        self.client.post(url + "storno/", {"reason": "Test", "revision": 2})
        e.refresh_from_db()
        self.assertFalse(e.void)
        self.client.post(
            url + "storno/",
            {"reason": "Eingabefehler", "payment": e.payments.get().pk, "revision": 2},
        )
        self.client.post(url + "storno/", {"reason": "Eingabefehler", "revision": 3})
        self.assertTrue(Entry.objects.get().void)
        self.assertEqual(report(entries(), 2024)["sums"].profit, 0)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Audit.objects.update(reason="Überschrieben")

    def test_monthly_proposals_no_auto_post(self):
        e = self.create(monthly="on")
        today = timezone.localdate()
        self.assertEqual(repeated(list(entries()), today.strftime("%Y-%m")), [e])
        vals = {**self.base, "key_id": uuid.uuid4(), "day": today, "pay_now": ""}
        self.client.post(f"/neu/?copy={e.pk}&monat=1", vals)
        self.assertEqual(repeated(list(entries()), today.strftime("%Y-%m")), [])
        self.assertEqual(Payment.objects.count(), 1)

    def test_permissions(self):
        e = self.create()
        self.client.force_login(User.objects.create_user("Buchhaltung"))
        urls = [f"/vorgang/{e.pk}/aendern/", f"/vorgang/{e.pk}/storno/", "/sicherung/"]
        for url in urls:
            self.assertEqual(self.client.post(url, {}).status_code, 403)
        self.assertEqual(self.client.get("/jahr/2024/zahlungen.csv").status_code, 403)
        self.assertEqual(
            self.client.post("/einstellungen/", {"action": "profile"}).status_code, 403
        )
        self.assertEqual(Client(enforce_csrf_checks=True).post("/anmelden/", {}).status_code, 403)
        self.client.logout()
        self.assertRedirects(
            self.client.get("/datei/1/"), "/anmelden/", fetch_redirect_response=False
        )

    def test_invoice_xml_and_image(self):
        file = b'<?xml version="1.0"?><Invoice>Test</Invoice>'
        for _ in range(2):
            self.client.post("/eingang/", {"file": SimpleUploadedFile("test.xml", file)})
        doc = Document.objects.get()
        self.assertEqual(doc.content, file)
        response = self.client.get(f"/datei/{doc.pk}/")
        self.assertEqual(b"".join(response.streaming_content), file)
        self.assertIn("attachment", response.headers["Content-Disposition"])
        self.assertIn("no-store", response.headers["Cache-Control"])
        self.client.post(f"/neu/?doc={doc.pk}", self.base)
        self.assertEqual(Document.objects.get().entry, Entry.objects.get())
        entry = Entry.objects.get()
        self.client.post(
            f"/datei/{doc.pk}/loesen/",
            {"reason": "Falscher Vorgang", "entry": entry.pk, "revision": entry.revision},
        )
        self.assertIsNone(Document.objects.get().entry)
        self.assertEqual(Document.objects.get().digest, doc.digest)
        never = self.create(partner="Noch kein Nachweis")
        for tag, expected in (("missing_new", [never]), ("missing_removed", [entry])):
            self.assertEqual(self.client.get("/belege/?filter=" + tag).context["items"], expected)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Document.objects.update(content=b"new")
        buf = io.BytesIO()
        Image.new("RGB", (5, 5)).save(buf, "PNG")
        self.client.post("/eingang/", {"file": SimpleUploadedFile("foto.png", buf.getvalue())})
        img = Document.objects.get(name="foto.png")
        self.assertEqual(
            self.client.get(f"/datei/{img.pk}/bild/").headers["Content-Type"], "image/jpeg"
        )

    def test_reject_spoofed_documents(self):
        for name, value in [
            ("fake.pdf", b"<html>"),
            ("fake.png", b"Not an image"),
            ("external.xml", b"<!DOCTYPE test><test/>"),
        ]:
            self.assertEqual(
                self.client.post(
                    "/eingang/", {"file": SimpleUploadedFile(name, value)}
                ).status_code,
                200,
            )
        self.assertFalse(Document.objects.exists())

    def test_quick_search_requires_login_and_csrf(self):
        url = "/schnellsuche/"
        self.assertEqual(Client().post(url, {"q": "Kurs"}).status_code, 302)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.manager)
        self.assertEqual(strict.post(url, {"q": "Kurs"}).status_code, 403)
        self.assertEqual(self.client.get(url).status_code, 405)
        doc, _ = store_file(SimpleUploadedFile("Kurs.xml", b"<x/>"), self.manager)
        self.create(title="Kurs <Test>", note="vertraulich", service_day="2024-10-28")
        for i in range(6):
            self.create(title="Kurs", partner=f"Studio {i}")
        data = self.client.post(url, {"q": "kuRS"}).json()
        self.assertEqual(data["count"], 8)
        self.assertEqual(len(data["results"]), 5)
        self.assertEqual(data["results"][0]["url"], f"/datei/{doc.pk}/zuordnen/")
        result = self.client.post(url, {"q": "2024-10-28"}).json()["results"]
        self.assertEqual(result[0]["label"], "Kurs <Test>")
        self.assertNotIn("vertraulich", str(result))

    def test_csv_and_search(self):
        e = self.create(title="=B2", partner="Kursraum Süd")
        self.assertContains(self.client.get("/belege/?q=300"), e.title)
        result = self.client.get("/jahr/2024/zahlungen.csv").content.decode("utf-8-sig")
        self.assertIn("'=B2", result)
        self.assertIn("300,00", result)

    def test_encrypted_restore(self):
        e = self.create()
        data = b"<Invoice>Beispiel</Invoice>"
        store_file(SimpleUploadedFile("a.xml", data), self.manager, e)
        record(self.manager, "Beleg zugeordnet", e)
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            raw = tmp / "original.sqlite3"
            raw.write_bytes(connection.connection.serialize())
            key = tmp / "schluessel.key"
            key.write_bytes(bytes(range(32)))
            encrypted = tmp / "test.mam"
            backup.encrypt(raw, encrypted, key.read_bytes())
            self.assertNotIn(data, encrypted.read_bytes())
            backup.restore(encrypted, key, tmp / "restored")
            restored = tmp / "restored" / "mamrelia.sqlite3"
            self.assertEqual(backup.digest(restored), backup.digest(raw))
            with self.assertRaises(ValueError):
                backup.restore(encrypted, key, tmp / "restored")
            db = sqlite3.connect(restored)
            try:
                db.executescript("DROP TRIGGER keep_file; DELETE FROM ledger_document;")
            finally:
                db.close()
            with self.assertRaisesRegex(ValueError, "fehlt"):
                backup.validate(restored)
            damaged = bytearray(encrypted.read_bytes())
            damaged[-10] ^= 1
            encrypted.write_bytes(damaged)
            with self.assertRaises(InvalidTag):
                backup.restore(encrypted, key, tmp / "damaged")
            self.assertFalse((tmp / "damaged").exists())
