import secrets
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone

from .domain import record
from .invoicing import get_tax_profile, issue_invoice
from .models import (
    Asset,
    Business,
    Customer,
    Entry,
    Invoice,
    InvoiceLine,
    Payment,
    ServiceItem,
)


@transaction.atomic
def seed():
    if not settings.DEMO or Business.objects.exists():
        return
    user = User.objects.create_user(
        username="Beispiel", password=secrets.token_urlsafe(40), is_staff=True
    )
    now = timezone.localdate()
    Business.objects.create(
        name="Mamrelia", owner="Beispielbetrieb", account="bank", pension="done"
    )
    amounts = [320, 440, 380, 550, 480, 630, 510, 400, 700, 600, 820, 410]
    costs = [80, 140, 110, 160, 90, 180, 120, 100, 170, 140, 160, 110]
    rows = []
    for month in range(1, now.month + 1):
        rows.extend(
            [
                (
                    month,
                    2,
                    "Raummiete",
                    "Atelier West",
                    costs[month - 1] * 100,
                    "cost",
                    "rent",
                    True,
                ),
                (
                    month,
                    6,
                    "Gruppenkurse" if month % 2 else "Einzelstunden",
                    "Studio Morgen",
                    amounts[month - 1] * 100,
                    "income",
                    "course",
                    True,
                ),
            ]
        )
    rows.insert(-1, (now.month, 4, "Raummiete", "Studio West", 12000, "cost", "rent", False))
    rows.extend(
        [
            (
                now.month,
                9,
                "Pilates-Anatomie",
                "Buchladen am Park",
                3490,
                "cost",
                "supplies",
                False,
            ),
            (now.month, 12, "Pilates Gruppenkurs", "Studio Nord", 24000, "income", "course", False),
        ]
    )
    for month, day_number, title, partner, cents, kind, category, paid in rows:
        day = min(now, date(now.year, month, day_number))
        entry = Entry.objects.create(
            title=title,
            partner=partner,
            day=day,
            cents=cents,
            kind=kind,
            category=category,
            proof="Beispielnachweis" if paid or kind == "income" else "",
            reference="MAM-018" if not paid and kind == "income" else "",
            due=date(now.year, now.month, 18) if not paid and kind == "income" else None,
        )
        if paid:
            Payment.objects.create(entry=entry, cents=cents, account="bank", day=day)
        record(user, "Beispiel angelegt", entry)

    tp = get_tax_profile()
    tp.street = "Beispielweg 14"
    tp.postal_code = "10115"
    tp.city = "Musterstadt"
    tp.email = "kontakt@beispielbetrieb.invalid"
    tp.tax_number = "12/345/67890"
    tp.bank_name = "Musterbank"
    tp.iban = "DE00 1234 5678 0000 0000 00"
    tp.vat_status = "small_business"
    tp.prior_year_revenue_cents = 1480000
    tp.save()

    studio = Customer.objects.create(
        name="Studio Morgen",
        contact="Frau Beispiel",
        street="Gartenstraße 8",
        postal_code="10115",
        city="Musterstadt",
        email="studio@beispiel.invalid",
        billing_mode="invoice",
    )
    Customer.objects.create(
        name="Atelier West",
        street="Parkallee 22",
        postal_code="10115",
        city="Musterstadt",
        billing_mode="credit_note",
    )
    ServiceItem.objects.create(
        title="Pilates Gruppenkurs (60 Min.)",
        description="Kursleitung vor Ort inkl. Vorbereitung",
        unit="Kurs",
        unit_cents=6500,
        vat_rate=0,
    )
    ServiceItem.objects.create(
        title="Einzeltraining Pilates",
        description="Individuelle 1:1-Einheit",
        unit="Stunde",
        unit_cents=8500,
        vat_rate=0,
    )
    inv = Invoice.objects.create(
        customer=studio,
        recipient_name=studio.name,
        recipient_address=studio.address_block,
        issue_day=now,
        service_day=now,
        due_day=now + timedelta(days=14),
        vat_status="small_business",
        vat_note=tp.effective_vat_note,
        intro_text=tp.default_intro,
        outro_text=tp.default_outro,
    )
    InvoiceLine.objects.create(
        invoice=inv,
        position=1,
        title="Pilates Gruppenkurs (60 Min.)",
        description="4 Termine im aktuellen Monat",
        quantity_hundredths=400,
        unit="Kurs",
        unit_cents=6500,
        vat_rate=0,
    )
    issue_invoice(inv.pk, user)
    Asset.objects.create(
        name="Pilates Reformer Gerät",
        category="equipment",
        purchase_day=date(now.year, 1, 15),
        cost_cents=240000,
        business_percent=100,
        method="linear",
        useful_years=5,
        note="Beispielanlage für die lineare AfA im Anlagenverzeichnis.",
    )
