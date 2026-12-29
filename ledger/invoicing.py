"""Invoice numbering, VAT/§ 19 UStG checks, PDF archival, cancellation, and payment check-off."""

import hashlib
import re
import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .domain import entries, pay, record, report
from .models import ACCOUNTS, Business, Document, Entry, Invoice, InvoiceLine, Payment, TaxProfile
from .pdf import format_bic, format_iban, render_invoice_pdf

VALID_ACCOUNT_KEYS = {k for k, _ in ACCOUNTS}

# § 19 UStG thresholds in effect from 2025 (Jahressteuergesetz 2024):
# Prior calendar year <= 25.000 EUR, current calendar year <= 100.000 EUR.
PRIOR_YEAR_LIMIT_CENTS = 25_000 * 100
CURRENT_YEAR_LIMIT_CENTS = 100_000 * 100


def get_tax_profile():
    profile, _ = TaxProfile.objects.get_or_create(pk=1)
    return profile


def parse_quantity_hundredths(raw):
    s = str(raw or "").strip().replace(".", ",")
    if not re.fullmatch(r"[0-9]{1,5}(?:,[0-9]{1,2})?", s):
        raise ValidationError("Bitte eine positive Menge wie 1 oder 1,5 eingeben.")
    whole, _, frac = s.partition(",")
    value = int(whole) * 100 + int(frac.ljust(2, "0"))
    if value <= 0:
        raise ValidationError("Die Menge muss größer als null sein.")
    return value


def compute_line_amounts(quantity_hundredths, unit_cents, vat_rate, apply_vat):
    """Compute cent-exact line amounts using half-up integer rounding."""
    raw = quantity_hundredths * unit_cents
    sign = -1 if raw < 0 else 1
    net_cents = sign * ((abs(raw) + 50) // 100)
    effective_rate = vat_rate if apply_vat else 0
    vat_cents = sign * ((abs(net_cents) * effective_rate + 50) // 100)
    return net_cents, vat_cents, net_cents + vat_cents


def recalculate_invoice(invoice, lines=None):
    if lines is None:
        lines = list(invoice.lines.all())
    apply_vat = invoice.vat_status == "standard"
    net_total = vat_total = gross_total = 0
    for idx, line in enumerate(lines, start=1):
        net, vat, gross = compute_line_amounts(
            line.quantity_hundredths, line.unit_cents, line.vat_rate, apply_vat
        )
        line.position = idx
        line.net_cents = net
        line.vat_cents = vat
        line.gross_cents = gross
        net_total += net
        vat_total += vat
        gross_total += gross
    invoice.net_cents = net_total
    invoice.vat_cents = vat_total
    invoice.gross_cents = gross_total
    return lines


def kleinunternehmer_check(year, items=None, profile=None):
    """Evaluate § 19 UStG thresholds transparently without silent tax assumptions."""
    profile = profile or get_tax_profile()
    items = list(entries().filter(void=False)) if items is None else items
    current_paid = report(items, year)["sums"].income
    prev_paid = report(items, year - 1)["sums"].income
    other = profile.other_business_revenue_cents or 0
    current_total = current_paid + other
    open_income = sum(e.remaining for e in items if e.kind == "income" and e.remaining)
    projected = current_total + open_income

    prior_known = profile.prior_year_revenue_cents is not None or prev_paid > 0
    prior_cents = (
        profile.prior_year_revenue_cents
        if profile.prior_year_revenue_cents is not None
        else prev_paid
    )

    level = "ok"
    badge = profile.get_vat_status_display()
    meter_limit = PRIOR_YEAR_LIMIT_CENTS
    meter_label = "25.000 € (Vorjahresgrenze fürs Folgejahr)"
    if profile.vat_status == "unknown":
        level = "warning"
        headline = "Umsatzsteuerstatus noch ungeklärt. Bitte vor dem Ausstellen eigener Rechnungen in den Einstellungen festlegen."
    elif profile.vat_status == "standard":
        level = "info"
        headline = (
            "Regelbesteuerung aktiv. Rechnungen weisen Umsatzsteuer (19 % / 7 %) gesondert aus."
        )
    elif profile.vat_status == "exempt":
        level = "info"
        headline = (
            "Umsatzsteuerbefreiung (§ 4 UStG) hinterlegt. Befreiungsgrund bitte je Leistung prüfen."
        )
    else:
        if not prior_known:
            level = "warning"
            headline = (
                "Vorjahresumsatz noch nicht hinterlegt. Für eine belastbare §-19-Prüfung "
                "bitte den Vorjahresumsatz (auch 0,00 € bei Neugründung) im Steuerprofil angeben."
            )
        elif prior_cents > PRIOR_YEAR_LIMIT_CENTS:
            level = "danger"
            badge = "Kein Kleinunternehmer (Vorjahr > 25.000 €)"
            headline = (
                "Die Vorjahresgrenze von 25.000 € wurde überschritten. Damit gilt ab 01.01. "
                "dieses Jahres die Regelbesteuerung (mit USt) — bitte Steuerprofil umstellen!"
            )
        elif current_total > CURRENT_YEAR_LIMIT_CENTS:
            level = "danger"
            badge = "Grenze 100.000 € überschritten!"
            meter_limit = CURRENT_YEAR_LIMIT_CENTS
            meter_label = "100.000 € (Sofortgrenze § 19 UStG)"
            headline = (
                "Der bezahlte Umsatz liegt über 100.000 €. Nach § 19 UStG (ab 2025) entfällt die "
                "Kleinunternehmerregelung sofort ab dem Umsatz, der 100.000 € überschreitet — "
                "bitte umgehend auf Regelbesteuerung umstellen!"
            )
        elif projected > CURRENT_YEAR_LIMIT_CENTS:
            level = "danger"
            badge = "Achtung: > 100.000 € mit offenen Posten!"
            meter_limit = CURRENT_YEAR_LIMIT_CENTS
            meter_label = "100.000 € (Sofortgrenze § 19 UStG)"
            headline = (
                f"Mit den offenen Forderungen wird die harte 100.000-€-Grenze überschritten! "
                "Nach § 19 UStG (ab 2025) entfällt der Kleinunternehmerstatus sofort ab genau dem "
                f"Umsatz über 100.000 € (spätestens ab {year + 1} gilt ohnehin Regelbesteuerung)."
            )
        elif current_total > PRIOR_YEAR_LIMIT_CENTS:
            level = "warning"
            badge = f"Ab {year + 1} Regelbesteuerung"
            meter_limit = CURRENT_YEAR_LIMIT_CENTS
            meter_label = "100.000 € (Sofortgrenze im laufenden Jahr)"
            headline = (
                f"Der bezahlte Umsatz liegt über 25.000 €. Für den Rest von {year} gilt noch "
                f"§ 19 UStG (solange ≤ 100.000 €), ab 01.01.{year + 1} tritt jedoch zwingend "
                "die Regelbesteuerung ein."
            )
        elif projected > PRIOR_YEAR_LIMIT_CENTS:
            level = "warning"
            badge = f"Voraussichtlich ab {year + 1} Regelbesteuerung"
            headline = (
                f"Mit offenen Forderungen wird die 25.000-€-Grenze überschritten — "
                f"für {year + 1} die Regelbesteuerung einplanen."
            )
        elif current_total >= int(PRIOR_YEAR_LIMIT_CENTS * 0.8):
            level = "warning"
            headline = f"Über 80 % der 25.000-€-Grenze erreicht (relevant für {year + 1})."
        else:
            level = "ok"
            headline = (
                "Innerhalb der Grenzen des § 19 UStG (25.000 € Vorjahr / 100.000 € laufendes Jahr)."
            )

    return {
        "status": profile.vat_status,
        "status_label": badge,
        "level": level,
        "headline": headline,
        "prior_known": prior_known,
        "prior_cents": prior_cents,
        "current_paid_cents": current_paid,
        "other_cents": other,
        "current_year_cents": current_total,
        "open_income_cents": open_income,
        "projected_cents": projected,
        "prior_limit_cents": PRIOR_YEAR_LIMIT_CENTS,
        "current_limit_cents": CURRENT_YEAR_LIMIT_CENTS,
        "meter_label": meter_label,
        "pct_of_prior_limit": min(100, round(current_total * 100 / meter_limit)),
    }


def _next_invoice_number(profile, issue_day, kind="invoice"):
    """Separate gapless sequences for regular invoices (RE-) and cancellations (ST-)."""
    year = issue_day.year
    if kind == "correction":
        prefix = f"ST-{year}-"
        seq = 1
        while True:
            candidate = f"{prefix}{seq:03d}"
            if not Invoice.objects.filter(number=candidate).exists():
                return candidate
            seq += 1

    prefix = (profile.invoice_prefix or "RE-").strip()
    seq = max(1, profile.next_invoice_seq)
    while True:
        candidate = f"{prefix}{year}-{seq:03d}"
        if not Invoice.objects.filter(number=candidate).exists():
            profile.next_invoice_seq = seq + 1
            profile.save(update_fields=["next_invoice_seq"])
            return candidate
        seq += 1


SENDER_FIELD_LIMITS = {
    "business_name": 90,
    "owner": 100,
    "street": 120,
    "postal_code": 16,
    "city": 80,
    "email": 120,
    "phone": 40,
    "tax_number": 60,
    "account_holder": 120,
    "bank_name": 100,
    "iban": 42,
    "bic": 20,
}


def _sender_snapshot(business, profile):
    return {
        "business_name": business.name,
        "owner": business.owner,
        "street": profile.street,
        "postal_code": profile.postal_code,
        "city": profile.city,
        "email": profile.email,
        "phone": profile.phone,
        "tax_number": profile.tax_number,
        "account_holder": profile.account_holder,
        "bank_name": profile.bank_name,
        "iban": format_iban(profile.iban),
        "bic": format_bic(profile.bic),
    }


def merge_sender_snapshot(defaults, snapshot=None):
    """Overlay non-empty snapshot fields onto current defaults and normalize IBAN/BIC."""
    merged = dict(defaults)
    for key, val in (snapshot or {}).items():
        if val not in (None, ""):
            merged[key] = val
    merged["iban"] = format_iban(merged.get("iban"))
    merged["bic"] = format_bic(merged.get("bic"))
    return merged


def normalize_sender_data(raw_data, base):
    """Extract and normalize sender_* values cleanly to exact model field limits."""
    result = dict(base)
    for field, limit in SENDER_FIELD_LIMITS.items():
        post_key = f"sender_{field}"
        if post_key in raw_data:
            val = (raw_data.get(post_key) or "").strip()
            if field == "iban":
                val = format_iban(val)
            elif field == "bic":
                val = format_bic(val)
            else:
                val = val[:limit]
            result[field] = val
    return result


def save_sender_defaults(user, business, profile, sender_data):
    """Persist sender, tax, and bank details permanently to Business & TaxProfile with audit."""
    business.name = (sender_data.get("business_name") or "").strip()[:90] or business.name
    business.owner = (sender_data.get("owner") or "").strip()[:100] or business.owner
    business.save(update_fields=["name", "owner"])
    for pf in (
        "street",
        "postal_code",
        "city",
        "email",
        "phone",
        "tax_number",
        "account_holder",
        "bank_name",
    ):
        setattr(profile, pf, (sender_data.get(pf) or "").strip()[: SENDER_FIELD_LIMITS[pf]])
    profile.iban = format_iban(sender_data.get("iban"))
    profile.bic = format_bic(sender_data.get("bic"))
    profile.save()
    record(
        user,
        "Absender- & Bankdaten als Standard gespeichert",
        data={
            "business_name": business.name,
            "owner": business.owner,
            "bank_name": profile.bank_name,
            "has_iban": bool(profile.iban),
            "has_tax_number": bool(profile.tax_number),
        },
    )


@transaction.atomic
def issue_invoice(invoice_pk, user):
    """Finalize a draft invoice: assign number, freeze data, archive PDF, create open Entry."""
    invoice = Invoice.objects.select_related("customer").get(pk=invoice_pk)
    if invoice.status != "draft":
        return invoice
    lines = list(invoice.lines.order_by("position", "id"))
    if not lines:
        raise ValidationError("Bitte mindestens eine Rechnungsposition erfassen.")
    business = Business.objects.get()
    profile = get_tax_profile()
    if profile.vat_status == "unknown":
        raise ValidationError(
            "Bitte zuerst den Umsatzsteuerstatus im Steuerprofil (Einstellungen) festlegen."
        )
    if not invoice.recipient_name.strip():
        raise ValidationError("Bitte einen Rechnungsempfänger angeben.")

    invoice.vat_status = profile.vat_status
    if not invoice.vat_note:
        invoice.vat_note = profile.effective_vat_note
    recalculate_invoice(invoice, lines)
    if invoice.gross_cents <= 0:
        raise ValidationError("Der Rechnungsbetrag muss größer als null sein.")

    for line in lines:
        line.save(update_fields=["position", "net_cents", "vat_cents", "gross_cents"])

    invoice.number = _next_invoice_number(profile, invoice.issue_day, kind="invoice")
    defaults = _sender_snapshot(business, profile)
    invoice.sender_snapshot = merge_sender_snapshot(defaults, invoice.sender_snapshot)
    if not invoice.due_day:
        invoice.due_day = invoice.issue_day + timedelta(days=profile.payment_terms_days)
    invoice.status = "issued"
    invoice.issued_at = timezone.now()

    pdf_bytes = render_invoice_pdf(invoice, lines)
    pdf_digest = hashlib.sha256(pdf_bytes).hexdigest()
    filename = re.sub(r"[^\w.\-]", "_", f"{invoice.number}.pdf")

    # Create open income Entry (no payment yet -> 0 EUR profit until paid!)
    first_title = lines[0].title if len(lines) == 1 else f"{invoice.number} · {lines[0].title}"
    entry = Entry.objects.create(
        kind="income",
        title=first_title[:120],
        partner=invoice.recipient_name[:100],
        reference=invoice.number[:60],
        day=invoice.issue_day,
        service_day=invoice.service_day,
        due=invoice.due_day,
        cents=invoice.gross_cents,
        category="course",
        percent=100,
        note=f"Automatisch aus Rechnung {invoice.number} erzeugt.",
    )
    doc = Document.objects.filter(digest=pdf_digest).first()
    if not doc:
        doc = Document.objects.create(
            name=filename,
            content=pdf_bytes,
            digest=pdf_digest,
            mime="application/pdf",
            entry=entry,
        )
        record(
            user,
            "Original gespeichert",
            data={"digest": pdf_digest, "name": filename, "id": doc.pk},
        )
    elif doc.entry_id is None:
        doc.entry = entry
        doc.save(update_fields=["entry"])

    invoice.entry = entry
    invoice.pdf_document = doc
    invoice.save()
    record(user, f"Rechnung {invoice.number} ausgestellt", entry)
    return invoice


@transaction.atomic
def mark_invoice_paid(
    invoice_pk, user, paid_day, account, cents=None, key=None, expected_revision=None
):
    """Check off an issued invoice with an actual payment date and account."""
    if account not in VALID_ACCOUNT_KEYS:
        raise ValidationError("Bitte einen gültigen Zahlungsweg auswählen.")
    invoice = Invoice.objects.select_related("entry").get(pk=invoice_pk)
    if invoice.status != "issued" or not invoice.entry_id:
        raise ValidationError("Nur ausgestellte Rechnungen können als bezahlt markiert werden.")
    if key and Payment.objects.filter(key=key).exists():
        return invoice
    entry = Entry.objects.get(pk=invoice.entry_id)
    if expected_revision is not None and expected_revision != entry.revision:
        raise ValidationError("Der Stand hat sich geändert. Bitte die Seite neu laden.")
    amount_cents = entry.remaining if cents is None else cents
    pay(entry, amount_cents, paid_day, account, key or uuid.uuid4())
    entry.revision += 1
    entry.save(update_fields=["revision"])
    record(user, f"Zahlung zu {invoice.number} erfasst", entry)
    return invoice


@transaction.atomic
def unpay_invoice(invoice_pk, user, payment_pk=None, reason="Versehentlich als bezahlt markiert"):
    """Reset payment(s) on an issued invoice back to unpaid by voiding the payment cleanly."""
    invoice = Invoice.objects.select_related("entry").get(pk=invoice_pk)
    if invoice.status != "issued" or not invoice.entry_id:
        raise ValidationError("Nur ausgestellte Rechnungen können wieder auf offen gesetzt werden.")
    entry = Entry.objects.get(pk=invoice.entry_id)
    active = entry.payments.filter(void=False)
    if payment_pk:
        active = active.filter(pk=payment_pk)
    payments_to_void = list(active)
    if not payments_to_void:
        raise ValidationError("Keine aktive Zahlung zum Zurücksetzen vorhanden.")
    clean_reason = (reason or "Versehentlich als bezahlt markiert").strip()[:300]
    for p in payments_to_void:
        p.void = True
        p.save(update_fields=["void"])
    entry.revision += 1
    entry.save(update_fields=["revision"])
    record(user, f"Zahlung zu {invoice.number} zurückgesetzt", entry, clean_reason)
    return invoice


@transaction.atomic
def cancel_invoice(invoice_pk, user, reason):
    """Issue a numbered cancellation invoice (Stornorechnung) without altering original PDF."""
    reason = (reason or "").strip()
    if not reason or len(reason) > 300:
        raise ValidationError("Bitte einen Grund für die Stornorechnung angeben.")
    original = Invoice.objects.select_related("entry").get(pk=invoice_pk)
    if original.status != "issued" or original.kind != "invoice":
        raise ValidationError("Nur ausgestellte Rechnungen können storniert werden.")
    orig_lines = list(original.lines.order_by("position", "id"))
    business = Business.objects.get()
    profile = get_tax_profile()
    today = timezone.localdate()

    corr = Invoice.objects.create(
        kind="correction",
        status="draft",
        number=_next_invoice_number(profile, today, kind="correction"),
        customer=original.customer,
        recipient_name=original.recipient_name,
        recipient_address=original.recipient_address,
        sender_snapshot=_sender_snapshot(business, profile),
        issue_day=today,
        service_day=original.service_day,
        service_end=original.service_end,
        vat_status=original.vat_status,
        vat_note=original.vat_note,
        intro_text=f"Hiermit wird die Rechnung {original.number} vom {original.issue_day:%d.%m.%Y} storniert.",
        outro_text="Sollte bereits eine Zahlung erfolgt sein, wird diese gesondert erstattet.",
        net_cents=-original.net_cents,
        vat_cents=-original.vat_cents,
        gross_cents=-original.gross_cents,
        cancels=original,
        cancel_reason=reason,
    )
    corr_lines = []
    for line in orig_lines:
        corr_lines.append(
            InvoiceLine.objects.create(
                invoice=corr,
                position=line.position,
                title=line.title,
                description=line.description,
                quantity_hundredths=line.quantity_hundredths,
                unit=line.unit,
                unit_cents=-line.unit_cents,
                vat_rate=line.vat_rate,
                net_cents=-line.net_cents,
                vat_cents=-line.vat_cents,
                gross_cents=-line.gross_cents,
            )
        )
    pdf_bytes = render_invoice_pdf(corr, corr_lines)
    pdf_digest = hashlib.sha256(pdf_bytes).hexdigest()
    filename = re.sub(r"[^\w.\-]", "_", f"{corr.number}.pdf")
    doc = Document.objects.filter(digest=pdf_digest).first()
    if not doc:
        doc = Document.objects.create(
            name=filename,
            content=pdf_bytes,
            digest=pdf_digest,
            mime="application/pdf",
            entry=None,
        )
        record(
            user,
            "Original gespeichert",
            data={"digest": pdf_digest, "name": filename, "id": doc.pk},
        )
    corr.pdf_document = doc
    corr.status = "issued"
    corr.issued_at = timezone.now()
    corr.save(update_fields=["pdf_document", "status", "issued_at"])

    # Mark original cancelled (allowed by trigger since status & cancel_reason are mutable)
    Invoice.objects.filter(pk=original.pk).update(status="cancelled", cancel_reason=reason)

    # If the linked entry has NO active payments yet, void it so it disappears from open items
    had_payments = False
    if original.entry_id:
        entry = Entry.objects.get(pk=original.entry_id)
        if not entry.active_payments and not entry.void:
            entry.void = True
            entry.revision += 1
            entry.save(update_fields=["void", "revision"])
            record(user, f"Stornorechnung {corr.number}", entry, reason)
        else:
            had_payments = True
            record(
                user,
                f"Stornorechnung {corr.number} (bereits bezahlt)",
                data={"invoice": original.number, "correction": corr.number, "reason": reason},
                reason=reason,
            )
    else:
        record(
            user,
            f"Stornorechnung {corr.number}",
            data={"invoice": original.number, "correction": corr.number, "reason": reason},
            reason=reason,
        )
    return corr, had_payments
