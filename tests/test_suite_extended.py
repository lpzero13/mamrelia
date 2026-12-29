"""Tests for invoicing, PDF archival, § 19 UStG, bank CSV, refunds, assets/AfA, EÜR, and ZIP."""

import hashlib
import io
import json
import zipfile
from datetime import date

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings

from ledger.demo import seed
from ledger.domain import entries, report, store_file
from ledger.euer import (
    asset_schedule,
    build_year_export_zip,
    close_year,
    create_economic_refund,
    euer_report,
)
from ledger.income_tax import (
    ForecastInput,
    compute_household_forecast,
    est_grundtarif_eur,
    solz_cents,
)
from ledger.invoicing import (
    cancel_invoice,
    get_tax_profile,
    issue_invoice,
    kleinunternehmer_check,
    mark_invoice_paid,
)
from ledger.models import (
    Asset,
    Business,
    Customer,
    Entry,
    Invoice,
    InvoiceLine,
    Payment,
    ServiceItem,
    YearSnapshot,
)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"], DEMO=False)
class ExtendedSuiteTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user("test-admin", password="test", is_staff=True)
        self.client.force_login(self.manager)
        Business.objects.create(name="Mamrelia", owner="Musterperson", account="bank")

    def test_invoice_lifecycle_pdf_and_cross_year_checkoff(self):
        tp = get_tax_profile()
        tp.street = "Musterstraße 5"
        tp.postal_code = "10115"
        tp.city = "Musterstadt"
        tp.iban = "DE00123456780000000000"
        tp.save()

        # Draft creation via HTTP with custom per-invoice sender / Leistende(r)
        resp = self.client.post(
            "/rechnungen/neu/",
            {
                "sender_business_name": "Pilates Praxis Süd",
                "sender_owner": "Erika Musterfrau",
                "sender_street": "Sonnenweg 3",
                "sender_postal_code": "10115",
                "sender_city": "Musterstadt",
                "recipient_name": "Studio Südstadt",
                "recipient_address": "Lindenallee 10\n10115 Musterstadt",
                "issue_day": "2025-12-20",
                "service_day": "2025-12-18",
                "due_day": "2026-01-05",
                "line_title": ["Pilates Einzelstunde (Übung)"],
                "line_desc": ["4 Einheiten à 75 €"],
                "line_qty": ["4"],
                "line_unit": ["Stunde"],
                "line_price": ["75,00"],
                "line_vat": ["0"],
                "submit_action": "draft",
            },
        )
        self.assertEqual(resp.status_code, 302)
        inv = Invoice.objects.get()
        self.assertEqual(inv.status, "draft")
        self.assertEqual(inv.gross_cents, 30000)
        self.assertEqual(inv.sender_snapshot["owner"], "Erika Musterfrau")

        # Cannot issue while VAT status is unknown
        with self.assertRaises(ValidationError):
            issue_invoice(inv.pk, self.manager)

        # Configure small business status and issue
        tp.vat_status = "small_business"
        tp.prior_year_revenue_cents = 1000000
        tp.save()
        inv = issue_invoice(inv.pk, self.manager)
        self.assertEqual(inv.status, "issued")
        self.assertEqual(inv.number, "RE-2025-001")
        self.assertIsNotNone(inv.pdf_document_id)
        self.assertIsNotNone(inv.entry_id)

        # PDF bytes valid and immutable even after sender address changes
        original_pdf = bytes(inv.pdf_document.content)
        self.assertTrue(original_pdf.startswith(b"%PDF-1.4"))
        self.assertIn(b"%%EOF", original_pdf[-128:])
        tp.street = "Geänderte Straße 99"
        tp.save()
        pdf_resp = self.client.get(f"/rechnungen/{inv.pk}/pdf/")
        self.assertEqual(pdf_resp.status_code, 200)
        self.assertEqual(b"".join(pdf_resp.streaming_content), original_pdf)

        # Unpaid invoice does NOT count as profit in 2025
        self.assertEqual(report(entries(), 2025)["sums"].profit, 0)
        self.assertEqual(inv.payment_state, "Überfällig")

        # Trigger protects issued invoice from modification or deletion
        with self.assertRaises(IntegrityError), transaction.atomic():
            Invoice.objects.filter(pk=inv.pk).update(gross_cents=99999)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Invoice.objects.filter(pk=inv.pk).delete()

        # Check off as paid in January 2026 -> counts in 2026, not 2025!
        pay_resp = self.client.post(
            f"/rechnungen/{inv.pk}/bezahlt/",
            {"day": "2026-01-04", "account": "bank"},
        )
        self.assertEqual(pay_resp.status_code, 302)
        inv.refresh_from_db()
        self.assertEqual(inv.payment_state, "Bezahlt")
        self.assertEqual(inv.paid_day, date(2026, 1, 4))
        self.assertEqual(report(entries(), 2025)["sums"].profit, 0)
        self.assertEqual(report(entries(), 2026)["sums"].profit, 30000)

        # Reset accidental payment back to unpaid -> 2026 profit returns to 0 and invoice is open again
        unpay_resp = self.client.post(f"/rechnungen/{inv.pk}/offen/", {})
        self.assertEqual(unpay_resp.status_code, 302)
        inv.refresh_from_db()
        self.assertEqual(inv.remaining, 30000)
        self.assertEqual(report(entries(), 2026)["sums"].profit, 0)

    def test_invoice_cancellation_and_standard_vat(self):
        tp = get_tax_profile()
        tp.vat_status = "standard"
        tp.save()
        cust = Customer.objects.create(name="Partner GmbH", billing_mode="credit_note")
        inv = Invoice.objects.create(
            customer=cust,
            recipient_name=cust.name,
            issue_day=date(2026, 2, 10),
            vat_status="standard",
        )
        InvoiceLine.objects.create(
            invoice=inv,
            position=1,
            title="Workshop",
            quantity_hundredths=200,
            unit="Stunde",
            unit_cents=10000,
            vat_rate=19,
        )
        inv = issue_invoice(inv.pk, self.manager)
        self.assertEqual((inv.net_cents, inv.vat_cents, inv.gross_cents), (20000, 3800, 23800))

        # Cancel unpaid invoice -> creates ST-2026-001 PDF and voids linked open entry
        corr, had_payments = cancel_invoice(inv.pk, self.manager, "Termin verschoben")
        self.assertFalse(had_payments)
        self.assertEqual(corr.kind, "correction")
        self.assertEqual(corr.number, "ST-2026-001")
        self.assertEqual(corr.gross_cents, -23800)
        self.assertTrue(corr.pdf_document.content.startswith(b"%PDF-1.4"))
        inv.refresh_from_db()
        self.assertEqual(inv.status, "cancelled")
        self.assertTrue(Entry.objects.get(pk=inv.entry_id).void)

        # Next regular invoice continues RE sequence (RE-2026-002, NOT burnt by ST-2026-001!)
        inv2 = Invoice.objects.create(
            customer=cust,
            recipient_name=cust.name,
            issue_day=date(2026, 2, 12),
            vat_status="standard",
        )
        InvoiceLine.objects.create(
            invoice=inv2,
            position=1,
            title="Kurs 2",
            quantity_hundredths=100,
            unit_cents=10000,
            vat_rate=19,
        )
        inv2 = issue_invoice(inv2.pk, self.manager)
        self.assertEqual(inv2.number, "RE-2026-002")

        # Unissued draft can be deleted cleanly
        draft = Invoice.objects.create(recipient_name="Entwurf Test", issue_day=date(2026, 2, 15))
        self.assertEqual(self.client.post(f"/rechnungen/{draft.pk}/loeschen/", {}).status_code, 302)
        self.assertFalse(Invoice.objects.filter(pk=draft.pk).exists())

    def test_kleinunternehmer_thresholds(self):
        tp = get_tax_profile()
        tp.vat_status = "small_business"
        tp.prior_year_revenue_cents = None
        tp.save()
        # Unknown prior year triggers warning
        self.assertEqual(kleinunternehmer_check(2026)["level"], "warning")

        # Valid prior year within 25.000 EUR -> ok
        tp.prior_year_revenue_cents = 1800000
        tp.save()
        self.assertEqual(kleinunternehmer_check(2026)["level"], "ok")

        # Prior year > 25.000 EUR -> danger
        tp.prior_year_revenue_cents = 2600000
        tp.save()
        self.assertEqual(kleinunternehmer_check(2026)["level"], "danger")

        # Reset prior year, add open invoice pushing projected > 25.000 EUR -> warning
        tp.prior_year_revenue_cents = 1500000
        tp.save()
        Entry.objects.create(
            kind="income",
            title="Großauftrag offen",
            day=date(2026, 3, 1),
            cents=2600000,
            category="course",
        )
        self.assertEqual(kleinunternehmer_check(2026)["level"], "warning")

        # Paid 50.000 EUR + open 60.000 EUR (> 100.000 EUR total) -> danger!
        paid_big = Entry.objects.create(
            kind="income",
            title="Kurs bezahlt",
            day=date(2026, 4, 1),
            cents=5000000,
            category="course",
        )
        Payment.objects.create(entry=paid_big, day=date(2026, 4, 1), account="bank", cents=5000000)
        self.assertEqual(kleinunternehmer_check(2026)["level"], "warning")  # 76k <= 100k
        Entry.objects.create(
            kind="income",
            title="Kurs 2 offen",
            day=date(2026, 4, 2),
            cents=6000000,
            category="course",
        )
        check_100k = kleinunternehmer_check(2026)
        self.assertEqual(check_100k["level"], "danger")
        self.assertIn("100.000", check_100k["status_label"])

    def test_economic_refund_across_years(self):
        # Economic refund on paid income in another year (2025 -> refund in 2026)
        e25 = Entry.objects.create(
            kind="income", title="Jahreskurs", day=date(2025, 12, 1), cents=40000, category="course"
        )
        Payment.objects.create(entry=e25, day=date(2025, 12, 10), account="bank", cents=40000)
        ref = create_economic_refund(
            e25.pk, self.manager, 10000, date(2026, 2, 1), "bank", "Teilstorno Kurs"
        )
        self.assertEqual(ref.kind, "cost")
        self.assertEqual(report(entries(), 2025)["sums"].profit, 40000)
        self.assertEqual(report(entries(), 2026)["sums"].cost, 10000)

    def test_assets_afa_aveuer_and_no_double_counting(self):
        # Buy 1.200 EUR equipment in July 2025, paid immediately, activated as linear 3-year asset
        purchase = Entry.objects.create(
            kind="cost",
            title="Laptop",
            day=date(2025, 7, 10),
            cents=120000,
            category="it",
        )
        Payment.objects.create(entry=purchase, day=date(2025, 7, 10), account="bank", cents=120000)
        asset = Asset.objects.create(
            name="Laptop",
            category="it",
            purchase_day=date(2025, 7, 10),
            cost_cents=120000,
            business_percent=100,
            method="linear",
            useful_years=3,
            entry=purchase,
        )
        sched = asset_schedule(asset)
        self.assertEqual(sched[2025]["afa"], 20000)  # 6/36
        self.assertEqual(sched[2026]["afa"], 40000)  # 12/36
        self.assertEqual(sched[2027]["afa"], 40000)  # 12/36
        self.assertEqual(sched[2028]["afa"], 20000)  # 6/36
        self.assertEqual(sum(r["afa"] for r in sched.values()), 120000)

        # EÜR 2025 must NOT double-count the 1.200 EUR purchase! Only 200 EUR AfA applies!
        data25 = euer_report(2025)
        self.assertEqual(data25["operating_cost_cents"], 0)
        self.assertEqual(data25["afa_cents"], 20000)
        self.assertEqual(data25["excluded_year_cents"], 120000)
        self.assertEqual(data25["profit_cents"], -20000)

        # Test GWG and disposal calculation
        gwg = Asset.objects.create(
            name="Matte Set",
            purchase_day=date(2026, 2, 1),
            cost_cents=50000,
            method="gwg",
            useful_years=1,
        )
        self.assertEqual(asset_schedule(gwg)[2026]["afa"], 50000)
        asset.disposal_day = date(2026, 6, 15)
        asset.disposal_cents = 70000
        asset.save()
        sched_disp = asset_schedule(asset)
        self.assertEqual(sched_disp[2026]["afa"], 20000)  # 6 months in 2026
        self.assertEqual(sched_disp[2026]["disposal_book"], 80000)  # 1000 - 200
        self.assertEqual(sched_disp[2026]["disposal_proceeds"], 70000)
        self.assertEqual(sched_disp[2026]["end_book"], 0)

    def test_year_closing_snapshot_and_zip_export(self):
        tp = get_tax_profile()
        tp.vat_status = "small_business"
        tp.prior_year_revenue_cents = 500000
        tp.save()
        inv = Invoice.objects.create(
            recipient_name="Studio Test",
            issue_day=date(2026, 3, 1),
            vat_status="small_business",
        )
        InvoiceLine.objects.create(
            invoice=inv, position=1, title="Kurs", quantity_hundredths=100, unit_cents=15000
        )
        inv = issue_invoice(inv.pk, self.manager)
        mark_invoice_paid(inv.pk, self.manager, date(2026, 3, 5), "bank")

        snap = close_year(2026, self.manager, note="Geprüft")
        self.assertEqual(snap.version, 1)
        # Immutable snapshot trigger check
        with self.assertRaises(IntegrityError), transaction.atomic():
            YearSnapshot.objects.filter(pk=snap.pk).update(note="Manipuliert")
        with self.assertRaises(IntegrityError), transaction.atomic():
            YearSnapshot.objects.filter(pk=snap.pk).delete()

        # Re-closing without changes fails cleanly
        with self.assertRaises(ValidationError):
            close_year(2026, self.manager)

        # ZIP package contains CSVs, PDF, archived original PDF, and verified MANIFEST.json
        raw_zip = build_year_export_zip(2026)
        with zipfile.ZipFile(io.BytesIO(raw_zip)) as zf:
            names = set(zf.namelist())
            self.assertIn("EUER-Uebersicht-2026.csv", names)
            self.assertIn("Zahlungen-2026.csv", names)
            self.assertIn("Anlagen-AVEUER-2026.csv", names)
            self.assertIn("Rechnungen-2026.csv", names)
            self.assertIn("Zusammenfassung-2026.pdf", names)
            self.assertIn("MANIFEST.json", names)
            manifest = json.loads(zf.read("MANIFEST.json").decode("utf-8"))
            for fname, meta in manifest["files"].items():
                self.assertEqual(hashlib.sha256(zf.read(fname)).hexdigest(), meta["sha256"])

    def test_hidden_doc_staff_only_and_demo_pages(self):
        doc, _ = store_file(SimpleUploadedFile("privat.xml", b"<x/>"), self.manager)
        doc.hidden = True
        doc.save(update_fields=["hidden"])
        staff_less = User.objects.create_user("Buchhaltung2")
        self.client.force_login(staff_less)
        self.assertEqual(self.client.get(f"/datei/{doc.pk}/").status_code, 403)
        self.assertEqual(self.client.get(f"/datei/{doc.pk}/zuordnen/").status_code, 403)

        # Verify all new pages render cleanly with demo data
        self.client.force_login(self.manager)
        for url in (
            "/",
            "/rechnungen/",
            "/rechnungen/neu/",
            "/kunden/",
            "/leistungen/",
            "/anlagen/",
            "/jahr/",
            "/steuer/",
            "/einstellungen/",
        ):
            self.assertEqual(self.client.get(url).status_code, 200, f"Failed on {url}")

    @override_settings(DEMO=True)
    def test_demo_seed_creates_complete_workspace(self):
        Business.objects.all().delete()
        User.objects.all().delete()
        seed()
        self.assertEqual(Invoice.objects.count(), 1)
        self.assertEqual(Customer.objects.count(), 2)
        self.assertEqual(ServiceItem.objects.count(), 2)
        self.assertEqual(Asset.objects.count(), 1)
        self.assertEqual(Invoice.objects.get().status, "issued")

    def test_income_tax_tariff_splitting_progression_and_reserve(self):
        # Exact § 32a EStG 2025 / 2026 Grundfreibetrag & SolZ exemption checks
        self.assertEqual(est_grundtarif_eur(12096, 2025), 0)
        self.assertGreater(est_grundtarif_eur(12500, 2025), 0)
        self.assertEqual(est_grundtarif_eur(12348, 2026), 0)
        self.assertGreater(est_grundtarif_eur(12600, 2026), 0)
        self.assertEqual(solz_cents(20350, 2026, splitting=False), 0)
        self.assertGreater(solz_cents(21000, 2026, splitting=False), 0)
        self.assertEqual(solz_cents(40700, 2026, splitting=True), 0)

        # Unequal incomes -> Splitting saves significant tax (stateless dataclass input)
        fc = ForecastInput(
            year=2026,
            married=True,
            a_gross_wage_cents=1500000,
            a_deductions_cents=250000,
            a_wage_tax_paid_cents=30000,
            b_gross_wage_cents=7000000,
            b_deductions_cents=1000000,
            b_wage_tax_paid_cents=1400000,
            prepayments_cents=10000,
            reserve_cents=80000,
        )
        res = compute_household_forecast(fc, euer_profit_cents=600000)
        self.assertEqual(res["recommendation"], "joint")
        self.assertGreater(res["savings_cents"], 50000)
        self.assertGreater(res["biz_tax_delta_cents"], 0)
        # Assigning business profit to higher-earning Person B changes single assessment tax!
        fc_b = ForecastInput(
            year=2026,
            married=True,
            business_owner="b",
            a_gross_wage_cents=1500000,
            a_deductions_cents=250000,
            b_gross_wage_cents=7000000,
            b_deductions_cents=1000000,
        )
        res_b = compute_household_forecast(fc_b, euer_profit_cents=600000)
        self.assertGreater(res_b["single"]["total_tax_cents"], res["single"]["total_tax_cents"])
        self.assertEqual(res_b["joint"]["total_tax_cents"], res["joint"]["total_tax_cents"])
        if res["best"]["balance_cents"] > 80000:
            self.assertEqual(
                res["best"]["remaining_savings_need_cents"],
                res["best"]["balance_cents"] - 80000,
            )

        # Live preview present on /rechnungen/neu/ and /steuer/ is stateless & staff-only
        self.assertContains(self.client.get("/rechnungen/neu/"), 'id="invoice-preview"')
        self.assertContains(self.client.get("/steuer/?jahr=2026"), 'id="tax-calc"')
        non_staff = User.objects.create_user("Mitarbeit")
        self.client.force_login(non_staff)
        self.assertEqual(self.client.get("/steuer/").status_code, 403)

    def test_manual_entry_with_optional_file_and_extended_euer_category(self):
        import uuid

        xml = b"<Receipt>Steuerberatung</Receipt>"
        resp = self.client.post(
            "/neu/",
            {
                "kind": "cost",
                "amount": "180,00",
                "title": "Steuerberatung Jahresabschluss",
                "partner": "Kanzlei Beispiel",
                "day": "2026-04-10",
                "category": "legal_tax",
                "percent": "100",
                "revision_id": 0,
                "key_id": str(uuid.uuid4()),
                "pay_now": "on",
                "paid_on": "2026-04-11",
                "account": "bank",
                "file": SimpleUploadedFile("kanzlei.xml", xml),
            },
        )
        self.assertEqual(resp.status_code, 302)
        entry = Entry.objects.get(category="legal_tax")
        self.assertEqual(entry.documents.count(), 1)
        self.assertEqual(entry.documents.get().content, xml)
        euer = euer_report(2026)
        codes = {row["code"]: row["cents"] for row in euer["euer_lines"]}
        self.assertEqual(codes.get("KZ 194 · Zeile 47"), 18000)

    def test_monthly_grouped_incomes_expenses_and_quick_pay(self):
        # Create one manual open income, one manual open expense, and one tax-free § 3 Nr. 26 income
        inc = Entry.objects.create(
            kind="income",
            title="Workshop Studio",
            partner="Studio West",
            day=date(2026, 5, 10),
            cents=45000,
            category="course",
        )
        cost = Entry.objects.create(
            kind="cost",
            title="Miete Mai",
            partner="Atelier",
            day=date(2026, 5, 2),
            cents=15000,
            category="rent",
        )
        exempt = Entry.objects.create(
            kind="income",
            title="Übungsleiterpauschale",
            day=date(2026, 5, 15),
            cents=100000,
            category="exempt_in",
        )
        Payment.objects.create(entry=exempt, day=date(2026, 5, 15), account="bank", cents=100000)

        # Unified Einnahmen view includes manual incomes grouped under Mai 2026
        r_in = self.client.get("/rechnungen/")
        self.assertEqual(r_in.status_code, 200)
        self.assertContains(r_in, "Mai 2026")
        self.assertContains(r_in, "Workshop Studio")

        # Ausgaben view groups expenses by month and supports category filter
        r_out = self.client.get("/ausgaben/?kat=rent")
        self.assertEqual(r_out.status_code, 200)
        self.assertContains(r_out, "Mai 2026")
        self.assertContains(r_out, "Miete Mai")

        # 1-click quick pay & unpay on manual entries
        self.assertEqual(
            self.client.post(
                f"/vorgang/{inc.pk}/bezahlt/", {"day": "2026-05-12", "account": "bank"}
            ).status_code,
            302,
        )
        inc.refresh_from_db()
        self.assertEqual(inc.remaining, 0)
        self.assertEqual(self.client.post(f"/vorgang/{inc.pk}/offen/", {}).status_code, 302)
        inc.refresh_from_db()
        self.assertEqual(inc.remaining, 45000)

        # Tax-free § 3 Nr. 26 income does not increase taxable EÜR profit
        self.assertEqual(euer_report(2026)["profit_cents"], 0)
        self.assertEqual(
            self.client.post(
                f"/vorgang/{cost.pk}/bezahlt/", {"day": "2026-05-03", "account": "bank"}
            ).status_code,
            302,
        )
        self.assertEqual(euer_report(2026)["profit_cents"], -15000)

    def test_hermes_agent_cli_recategorize_and_backup_integrity(self):
        import tempfile
        from pathlib import Path

        from django.core.management import call_command
        from django.db import connection

        from ledger import backup

        e = Entry.objects.create(
            kind="cost",
            title="Raummiete Studio West",
            partner="Studio West",
            day=date(2026, 6, 1),
            cents=12000,
            category="it",  # intentionally wrong category!
        )
        from ledger.domain import record

        record(self.manager, "Erfasst", e)

        out = io.StringIO()
        call_command(
            "agent",
            "recategorize",
            str(e.pk),
            "rent",
            "--reason",
            "Raummiete lag unter EDV",
            "--actor",
            "hermes",
            stdout=out,
        )
        result = json.loads(out.getvalue())
        self.assertTrue(result["changed"])
        self.assertEqual(result["entry"]["category"], "rent")
        self.assertEqual(result["entry"]["euer_kz"], "KZ 150")
        self.assertEqual(result["entry"]["revision"], 2)

        # Hermes bot user cannot log in and audit chain remains 100% backup-valid
        bot = User.objects.get(username="hermes")
        self.assertFalse(bot.is_active)
        self.assertFalse(bot.has_usable_password())
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "check.sqlite3"
            db_path.write_bytes(connection.connection.serialize())
            backup.validate(db_path)

        # Verify categories and list JSON subcommands
        out_cats = io.StringIO()
        call_command("agent", "categories", stdout=out_cats)
        cats_json = json.loads(out_cats.getvalue())
        self.assertTrue(any(c["code"] == "rent" for c in cats_json["cost"]))

    def test_receipt_extraction_amazon_pdf_zugferd_and_partner_memory(self):
        from django.test import Client
        from pypdf import PdfReader, PdfWriter

        from ledger.domain import store_file
        from ledger.extract import extract_receipt_data, parse_invoice_text
        from ledger.pdf import PDFCanvas

        # 1. Synthetic Amazon-style digital PDF via PDFCanvas + POST /beleg-auslesen/
        cv = PDFCanvas()
        lines = [
            "Rechnung",
            "Bezahlt",
            "Verkauft von Amazon EU S.a r.l., Niederlassung Deutschland",
            "Rechnungsdatum",
            "/Lieferdatum 29 November 2026",
            "Rechnungsnummer DE99TEST12345",
            "Gesamtpreis 48,90 EUR",
            "Beschreibung Menge Stueckpreis",
            "(ohne USt.)",
            "Zwischensumme",
            "Pilates-Matte Komfort 180cm | Rutschfest | Extra Dick",
            "Zahlbetrag 48,90 EUR",
        ]
        y = 780
        for ln in lines:
            cv.draw_text(50, y, ln, size=10)
            y -= 16
        pdf_bytes = cv.build()

        resp = self.client.post(
            "/beleg-auslesen/",
            {
                "file": SimpleUploadedFile(
                    "beleg_demo.pdf", pdf_bytes, content_type="application/pdf"
                )
            },
        )
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["source"], "pdf_text")
        f = payload["fields"]
        self.assertEqual(f["amount"], "48,90")
        self.assertEqual(f["day"], "2026-11-29")
        self.assertEqual(f["service_day"], "2026-11-29")
        self.assertEqual(f["reference"], "DE99TEST12345")
        self.assertEqual(f["partner"], "Amazon EU S.a r.l.")
        self.assertEqual(f["title"], "Pilates-Matte Komfort 180cm")
        self.assertEqual(f["category"], "supplies")

        # 2. ZUGFeRD / Factur-X CII XML embedded inside a PDF attachment
        cii_xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<rsm:CrossIndustryInvoice xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100"'
            b' xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100"'
            b' xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100">'
            b"<rsm:ExchangedDocument><ram:ID>ZF-2026-42</ram:ID>"
            b"<ram:IssueDateTime><udt:DateTimeString>20260715</udt:DateTimeString></ram:IssueDateTime>"
            b"</rsm:ExchangedDocument>"
            b"<rsm:SupplyChainTradeTransaction>"
            b"<ram:IncludedSupplyChainTradeLineItem><ram:SpecifiedTradeProduct>"
            b"<ram:Name>Studio-Software Jahreslizenz</ram:Name>"
            b"</ram:SpecifiedTradeProduct></ram:IncludedSupplyChainTradeLineItem>"
            b"<ram:ApplicableHeaderTradeAgreement><ram:SellerTradeParty>"
            b"<ram:Name>Cloud Beispiel GmbH</ram:Name>"
            b"</ram:SellerTradeParty></ram:ApplicableHeaderTradeAgreement>"
            b"<ram:ApplicableHeaderTradeDelivery><ram:ActualDeliverySupplyChainEvent>"
            b"<ram:OccurrenceDateTime><udt:DateTimeString>20260710</udt:DateTimeString></ram:OccurrenceDateTime>"
            b"</ram:ActualDeliverySupplyChainEvent></ram:ApplicableHeaderTradeDelivery>"
            b"<ram:ApplicableHeaderTradeSettlement>"
            b"<ram:SpecifiedTradePaymentTerms><ram:DueDateDateTime>"
            b"<udt:DateTimeString>20260729</udt:DateTimeString></ram:DueDateDateTime>"
            b"</ram:SpecifiedTradePaymentTerms>"
            b"<ram:SpecifiedTradeSettlementHeaderMonetarySummation>"
            b"<ram:DuePayableAmount>119.00</ram:DuePayableAmount>"
            b"</ram:SpecifiedTradeSettlementHeaderMonetarySummation>"
            b"</ram:ApplicableHeaderTradeSettlement>"
            b"</rsm:SupplyChainTradeTransaction></rsm:CrossIndustryInvoice>"
        )
        writer = PdfWriter()
        writer.append(PdfReader(io.BytesIO(pdf_bytes)))
        writer.add_attachment("factur-x.xml", cii_xml)
        zugferd_buf = io.BytesIO()
        writer.write(zugferd_buf)
        zf = extract_receipt_data(zugferd_buf.getvalue(), "zugferd.pdf")
        self.assertEqual(zf["source"], "e_invoice")
        self.assertEqual(zf["fields"]["reference"], "ZF-2026-42")
        self.assertEqual(zf["fields"]["amount"], "119,00")
        self.assertEqual(zf["fields"]["day"], "2026-07-15")
        self.assertEqual(zf["fields"]["service_day"], "2026-07-10")
        self.assertEqual(zf["fields"]["due"], "2026-07-29")
        self.assertEqual(zf["fields"]["partner"], "Cloud Beispiel GmbH")
        self.assertEqual(zf["fields"]["category"], "it")

        # 3. Direct UBL XRechnung XML + inbox auto-prefill (/neu/?doc=<pk>)
        ubl_xml = (
            b'<?xml version="1.0" encoding="UTF-8"?>'
            b'<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"'
            b' xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"'
            b' xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">'
            b"<cbc:ID>XR-2026-99</cbc:ID><cbc:IssueDate>2026-08-03</cbc:IssueDate>"
            b"<cbc:DueDate>2026-08-17</cbc:DueDate>"
            b"<cac:AccountingSupplierParty><cac:Party><cac:PartyLegalEntity>"
            b"<cbc:RegistrationName>Kanzlei Muster</cbc:RegistrationName>"
            b"</cac:PartyLegalEntity></cac:Party></cac:AccountingSupplierParty>"
            b"<cac:LegalMonetaryTotal><cbc:PayableAmount>250.00</cbc:PayableAmount></cac:LegalMonetaryTotal>"
            b"<cac:InvoiceLine><cac:Item><cbc:Name>Steuerberatung Q2</cbc:Name></cac:Item></cac:InvoiceLine>"
            b"</Invoice>"
        )
        doc, _ = store_file(SimpleUploadedFile("xr.xml", ubl_xml), self.manager)
        prefill_resp = self.client.get(f"/neu/?doc={doc.pk}")
        self.assertEqual(prefill_resp.status_code, 200)
        self.assertContains(prefill_resp, "XR-2026-99")
        self.assertContains(prefill_resp, "250,00")
        self.assertContains(prefill_resp, "Kanzlei Muster")
        self.assertContains(prefill_resp, "Steuerberatung Q2")

        # 4. Partner memory reuses previous confirmed category for known partner
        Entry.objects.create(
            kind="cost",
            title="Raum August",
            partner="Atelier Nord GmbH",
            day=date(2026, 8, 1),
            cents=30000,
            category="rent",
        )
        mem = parse_invoice_text(
            "Rechnung\nAtelier Nord GmbH\nDatum: 01.09.2026\nGesamtbetrag: 300,00 €"
        )
        self.assertEqual(mem["partner"], "Atelier Nord GmbH")
        self.assertEqual(mem["category"], "rent")
        self.assertIn("früherem Vorgang", mem["category_reason"])

        # 5. Endpoint HTTP method, login, and CSRF enforcement
        self.assertEqual(self.client.get("/beleg-auslesen/").status_code, 405)
        anon = Client()
        self.assertEqual(anon.post("/beleg-auslesen/").status_code, 302)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.manager)
        self.assertEqual(csrf_client.post("/beleg-auslesen/").status_code, 403)

    def test_invoice_sender_bank_defaults_persistence_and_pdf_formatting(self):
        from pypdf import PdfReader

        from ledger.models import Audit
        from ledger.pdf import format_bic, format_iban

        self.assertEqual(format_iban("de00123456780000000000"), "DE00 1234 5678 0000 0000 00")
        self.assertEqual(format_iban("1234567890"), "1234 5678 90")
        self.assertEqual(format_bic(" mustdeffxxx "), "MUSTDEFFXXX")

        # 1. GET /rechnungen/neu/ defaults save_sender_default=True and opens sender details if empty
        get_resp = self.client.get("/rechnungen/neu/")
        self.assertEqual(get_resp.status_code, 200)
        self.assertTrue(get_resp.context["save_sender_default"])
        self.assertTrue(get_resp.context["sender_details_open"])

        # 2. Direct "save_sender" action persists Business + TaxProfile without needing invoice lines
        save_resp = self.client.post(
            "/rechnungen/neu/",
            {
                "submit_action": "save_sender",
                "sender_business_name": "Praxis Balance",
                "sender_owner": "Erika Musterfrau",
                "sender_street": "Parkweg 12",
                "sender_postal_code": "10115",
                "sender_city": "Musterstadt",
                "sender_email": "hallo@beispiel.invalid",
                "sender_phone": "030 123456",
                "sender_tax_number": "12/345/67890",
                "sender_account_holder": "Erika Musterfrau",
                "sender_bank_name": "Musterbank Süd",
                "sender_iban": "de00123456780000000000",
                "sender_bic": "mustdeffxxx",
                "recipient_name": "Zwischenstand Studio",
                "line_title": [""],
                "line_price": [""],
            },
        )
        self.assertEqual(save_resp.status_code, 200)
        self.assertTrue(save_resp.context["sender_saved"])
        self.assertFalse(save_resp.context["form"].errors)
        self.assertContains(save_resp, "Zwischenstand Studio")

        biz = Business.objects.get()
        tp = get_tax_profile()
        self.assertEqual(biz.name, "Praxis Balance")
        self.assertEqual(biz.owner, "Erika Musterfrau")
        self.assertEqual(tp.account_holder, "Erika Musterfrau")
        self.assertEqual(tp.bank_name, "Musterbank Süd")
        self.assertEqual(tp.iban, "DE00 1234 5678 0000 0000 00")
        self.assertEqual(tp.bic, "MUSTDEFFXXX")
        self.assertTrue(
            Audit.objects.filter(action="Absender- & Bankdaten als Standard gespeichert").exists()
        )

        # 3. AJAX save_sender returns JSON and updates defaults cleanly
        ajax_resp = self.client.post(
            "/rechnungen/neu/",
            {
                "submit_action": "save_sender",
                "sender_business_name": "Praxis Balance",
                "sender_owner": "Erika Musterfrau",
                "sender_account_holder": "Erika Musterfrau",
                "sender_bank_name": "Musterbank Nord",
                "sender_iban": "de00 1234 5678 0000 0000 00",
                "sender_bic": "mustdeffxxx",
            },
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(ajax_resp.status_code, 200)
        self.assertTrue(ajax_resp.json()["ok"])
        self.assertEqual(ajax_resp.json()["sender"]["bank_name"], "Musterbank Nord")

        # 4. Opening a brand-new invoice prefills all saved sender & bank defaults
        fresh_resp = self.client.get("/rechnungen/neu/")
        self.assertEqual(fresh_resp.context["sender_preview"]["bank_name"], "Musterbank Nord")
        self.assertEqual(
            fresh_resp.context["sender_preview"]["iban"], "DE00 1234 5678 0000 0000 00"
        )
        self.assertEqual(fresh_resp.context["sender_preview"]["account_holder"], "Erika Musterfrau")

        # 5. Non-staff cannot save global defaults (403 on save_sender; ignored on draft)
        non_staff = User.objects.create_user("Buchhaltung-Test", password="test")
        self.client.force_login(non_staff)
        self.assertEqual(
            self.client.post(
                "/rechnungen/neu/",
                {"submit_action": "save_sender", "sender_iban": "DE99000000000000000000"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/rechnungen/neu/",
                {
                    "submit_action": "draft",
                    "save_sender_default": "1",
                    "sender_iban": "DE99000000000000000000",
                    "recipient_name": "Studio Gast",
                    "issue_day": "2026-06-01",
                    "line_title": ["Kurs"],
                    "line_qty": ["1"],
                    "line_unit": ["Stunde"],
                    "line_price": ["50,00"],
                    "line_vat": ["0"],
                },
            ).status_code,
            302,
        )
        self.assertEqual(get_tax_profile().iban, "DE00 1234 5678 0000 0000 00")

        # 6. Submitting "issue" while vat_status=="unknown" still preserves draft + new defaults
        self.client.force_login(self.manager)
        issue_fail_resp = self.client.post(
            "/rechnungen/neu/",
            {
                "submit_action": "issue",
                "save_sender_default": "1",
                "sender_business_name": "Praxis Balance",
                "sender_owner": "Erika Musterfrau",
                "sender_street": "Parkweg 12",
                "sender_postal_code": "10115",
                "sender_city": "Musterstadt",
                "sender_tax_number": "12/345/67890",
                "sender_account_holder": "Erika Musterfrau",
                "sender_bank_name": "Musterbank Nord",
                "sender_iban": "de89370400440532013000",
                "sender_bic": "cobadeffxxx",
                "recipient_name": "Studio Ost",
                "recipient_address": "Ostweg 5\n10115 Musterstadt",
                "issue_day": "2026-06-15",
                "service_day": "2026-06-14",
                "due_day": "2026-06-29",
                "line_title": ["Pilates Kurs"],
                "line_qty": ["2"],
                "line_unit": ["Stunde"],
                "line_price": ["80,00"],
                "line_vat": ["0"],
            },
        )
        self.assertEqual(issue_fail_resp.status_code, 302)
        saved_draft = Invoice.objects.get(recipient_name="Studio Ost")
        self.assertEqual(saved_draft.status, "draft")
        self.assertEqual(get_tax_profile().iban, "DE89 3704 0044 0532 0130 00")
        self.assertEqual(get_tax_profile().bic, "COBADEFFXXX")

        # 7. Now set VAT status, issue the draft, and inspect structured PDF Bankverbindung + detail context
        tp = get_tax_profile()
        tp.vat_status = "small_business"
        tp.prior_year_revenue_cents = 500000
        tp.save()
        issued = issue_invoice(saved_draft.pk, self.manager)
        pdf_text = "\n".join(
            page.extract_text() or ""
            for page in PdfReader(io.BytesIO(issued.pdf_document.content)).pages
        )
        self.assertIn("Bankverbindung", pdf_text)
        self.assertIn("Kontoinhaber", pdf_text)
        self.assertIn("Erika Musterfrau", pdf_text)
        self.assertIn("Musterbank Nord", pdf_text)
        self.assertIn("DE89 3704 0044 0532 0130 00", pdf_text)
        self.assertIn("COBADEFFXXX", pdf_text)
        self.assertIn(f"Verwendungszweck: {issued.number}", pdf_text)

        detail_resp = self.client.get(f"/rechnungen/{issued.pk}/")
        self.assertEqual(detail_resp.status_code, 200)
        self.assertTrue(detail_resp.context["has_bank"])
        self.assertEqual(detail_resp.context["sender"]["iban"], "DE89 3704 0044 0532 0130 00")
        self.assertEqual(
            detail_resp.context["sender"]["account_holder_effective"], "Erika Musterfrau"
        )

        # 8. Editing a draft with 0 lines still provides a starter line row
        empty_draft = Invoice.objects.create(
            recipient_name="Leer Entwurf", issue_day=date(2026, 6, 20)
        )
        empty_edit = self.client.get(f"/rechnungen/{empty_draft.pk}/bearbeiten/")
        self.assertEqual(empty_edit.status_code, 200)
        self.assertEqual(len(empty_edit.context["lines"]), 1)

        # 9. Settings TaxProfileForm persists account_holder and normalizes IBAN/BIC
        prefs_resp = self.client.post(
            "/einstellungen/",
            {
                "action": "tax_profile",
                "vat_status": "small_business",
                "prior_year_eur": "5000,00",
                "other_revenue_eur": "0,00",
                "street": "Parkweg 12",
                "postal_code": "10115",
                "city": "Musterstadt",
                "email": "hallo@beispiel.invalid",
                "phone": "",
                "tax_number": "12/345/67890",
                "account_holder": "Praxis Balance Inh. Musterfrau",
                "bank_name": "Musterbank West",
                "iban": "de11222233334444555566",
                "bic": "westdeffxxx",
                "invoice_prefix": "RE-",
                "next_invoice_seq": "2",
                "payment_terms_days": "14",
                "default_intro": "Danke",
                "default_outro": "Bitte überweisen",
            },
        )
        self.assertEqual(prefs_resp.status_code, 302)
        tp = get_tax_profile()
        self.assertEqual(tp.account_holder, "Praxis Balance Inh. Musterfrau")
        self.assertEqual(tp.iban, "DE11 2222 3333 4444 5555 66")
        self.assertEqual(tp.bic, "WESTDEFFXXX")

    def test_audit_regressions_payment_encrypted_pdf_assets_and_euer(self):
        import uuid

        from pypdf import PdfReader, PdfWriter

        from ledger.pdf import PDFCanvas, render_euer_summary_pdf

        # 1. invoice_pay: invalid PaymentForm amount must NOT silently pay the full invoice;
        #    duplicate key must be idempotent; stale revision & invalid account must be rejected.
        tp = get_tax_profile()
        tp.vat_status = "small_business"
        tp.prior_year_revenue_cents = 100000
        tp.save()
        inv = Invoice.objects.create(
            recipient_name="Studio Prüfung",
            issue_day=date(2026, 5, 1),
            vat_status="small_business",
        )
        InvoiceLine.objects.create(
            invoice=inv, position=1, title="Kurs", quantity_hundredths=100, unit_cents=20000
        )
        inv = issue_invoice(inv.pk, self.manager)
        pay_key = str(uuid.uuid4())
        # Invalid amount -> invoice MUST remain completely unpaid (remaining == 20000)
        resp_bad = self.client.post(
            f"/rechnungen/{inv.pk}/bezahlt/",
            {
                "key": pay_key,
                "revision": str(inv.entry.revision),
                "amount": "ungueltig",
                "day": "2026-05-05",
                "account": "bank",
            },
        )
        self.assertEqual(resp_bad.status_code, 302)
        inv.refresh_from_db()
        self.assertEqual(inv.remaining, 20000)

        # Valid partial payment + duplicate key double-click -> only paid once (no 500!)
        payload = {
            "key": pay_key,
            "revision": str(inv.entry.revision),
            "amount": "50,00",
            "day": "2026-05-05",
            "account": "bank",
        }
        self.assertEqual(
            self.client.post(f"/rechnungen/{inv.pk}/bezahlt/", payload).status_code, 302
        )
        self.assertEqual(
            self.client.post(f"/rechnungen/{inv.pk}/bezahlt/", payload).status_code, 302
        )
        inv.refresh_from_db()
        self.assertEqual(inv.remaining, 15000)

        # Stale revision rejected
        self.assertEqual(
            self.client.post(
                f"/rechnungen/{inv.pk}/bezahlt/",
                {
                    "key": str(uuid.uuid4()),
                    "revision": "1",
                    "amount": "50,00",
                    "day": "2026-05-06",
                    "account": "bank",
                },
            ).status_code,
            302,
        )
        inv.refresh_from_db()
        self.assertEqual(inv.remaining, 15000)

        # Invalid account rejected in quick check-off
        self.assertEqual(
            self.client.post(
                f"/rechnungen/{inv.pk}/bezahlt/", {"day": "2026-05-06", "account": "invalid_acc"}
            ).status_code,
            302,
        )
        inv.refresh_from_db()
        self.assertEqual(inv.remaining, 15000)

        # 2. Encrypted PDF on /beleg-auslesen/ returns clean warning JSON (no HTTP 500)
        cv = PDFCanvas()
        cv.draw_text(50, 780, "Geheim", size=10)
        writer = PdfWriter()
        writer.append(PdfReader(io.BytesIO(cv.build())))
        writer.encrypt("test-pass")
        enc_buf = io.BytesIO()
        writer.write(enc_buf)
        enc_resp = self.client.post(
            "/beleg-auslesen/",
            {
                "file": SimpleUploadedFile(
                    "geschuetzt.pdf", enc_buf.getvalue(), content_type="application/pdf"
                )
            },
        )
        self.assertEqual(enc_resp.status_code, 200)
        self.assertFalse(enc_resp.json()["ok"])
        self.assertIn("passwortgeschützt", enc_resp.json()["warning"])

        # 3. Voiding an Asset releases its OneToOne entry; dispose on void asset is ignored
        purchase = Entry.objects.create(
            kind="cost", title="Kamera", day=date(2026, 2, 1), cents=90000, category="it"
        )
        Payment.objects.create(entry=purchase, day=date(2026, 2, 1), account="private", cents=90000)
        asset = Asset.objects.create(
            name="Kamera",
            category="it",
            purchase_day=date(2026, 2, 1),
            cost_cents=90000,
            method="linear",
            useful_years=3,
            entry=purchase,
        )
        # Private-paid activated asset keeps KZ 123 (deposit_cents) consistent with full cash report
        euer_priv = euer_report(2026)
        self.assertEqual(euer_priv["deposit_cents"], 90000)
        self.assertTrue(
            any(
                row["code"] == "KZ 123 · Zeile 108" and row["cents"] == 90000
                for row in euer_priv["euer_lines"]
            )
        )

        # Void releases purchase entry so a new asset can be linked cleanly
        self.assertEqual(
            self.client.post(f"/anlagen/{asset.pk}/", {"action": "void"}).status_code, 302
        )
        asset.refresh_from_db()
        self.assertTrue(asset.void)
        self.assertIsNone(asset.entry_id)
        # Dispose on already-voided asset does not set disposal_day
        self.client.post(
            f"/anlagen/{asset.pk}/",
            {"action": "dispose", "disposal_day": "2026-06-01", "disposal_eur": "100,00"},
        )
        asset.refresh_from_db()
        self.assertIsNone(asset.disposal_day)

        # 4. Pool asset sold after year 5 still records disposal proceeds
        pool = Asset.objects.create(
            name="Sammelposten 2020",
            purchase_day=date(2020, 3, 1),
            cost_cents=50000,
            method="pool",
            useful_years=5,
            disposal_day=date(2026, 4, 1),
            disposal_cents=12000,
        )
        self.assertEqual(asset_schedule(pool)[2026]["disposal_proceeds"], 12000)

        # 5. EÜR summary PDF includes KZ 240 deduction when exempt_in_cents > 0
        exempt = Entry.objects.create(
            kind="income",
            title="Übungsleiter",
            day=date(2026, 3, 1),
            cents=50000,
            category="exempt_in",
        )
        Payment.objects.create(entry=exempt, day=date(2026, 3, 1), account="bank", cents=50000)
        euer_ex = euer_report(2026)
        pdf_euer = render_euer_summary_pdf(
            2026, Business.objects.get(), euer_ex, kleinunternehmer_check(2026)
        )
        pdf_euer_text = "\n".join(
            p.extract_text() or "" for p in PdfReader(io.BytesIO(pdf_euer)).pages
        )
        self.assertIn("KZ 240", pdf_euer_text)
