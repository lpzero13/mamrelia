"""Asset depreciation (AfA / AVEÜR), Anlage EÜR 2026 calculation, year closing, and ZIP export."""

import csv
import hashlib
import io
import json
import zipfile
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction

from .domain import check_day, entries, record, report
from .invoicing import get_tax_profile, kleinunternehmer_check
from .models import (
    CATEGORIES,
    EUER_CATEGORY_META,
    Asset,
    Business,
    Entry,
    Invoice,
    Payment,
    YearSnapshot,
)
from .pdf import render_euer_summary_pdf
from .templatetags.ui import amount


def asset_schedule(asset):
    """Return year-by-year depreciation schedule {year: dict} accurate to the cent."""
    basis = asset.basis_cents
    start_year = asset.purchase_day.year
    disposal_year = asset.disposal_day.year if asset.disposal_day else None
    schedule = {}

    if asset.method == "gwg":
        afa = basis
        disposal_book = 0
        proceeds = asset.disposal_cents or 0 if disposal_year == start_year else 0
        schedule[start_year] = {
            "start_book": 0,
            "addition": basis,
            "afa": afa,
            "disposal_book": disposal_book,
            "disposal_proceeds": proceeds,
            "end_book": 0,
        }
        if disposal_year and disposal_year > start_year and asset.disposal_cents:
            schedule[disposal_year] = {
                "start_book": 0,
                "addition": 0,
                "afa": 0,
                "disposal_book": 0,
                "disposal_proceeds": asset.disposal_cents,
                "end_book": 0,
            }
        return schedule

    if asset.method == "pool":
        # § 6 Abs. 2a EStG: 5 equal annual 20% installments regardless of month/disposal
        cum_prev = 0
        book = basis
        for idx in range(5):
            yr = start_year + idx
            cum_now = (basis * (idx + 1) + 2) // 5
            afa = cum_now - cum_prev
            cum_prev = cum_now
            start_book = 0 if idx == 0 else book
            book = max(0, book - afa)
            schedule[yr] = {
                "start_book": start_book,
                "addition": basis if idx == 0 else 0,
                "afa": afa,
                "disposal_book": 0,
                "disposal_proceeds": (asset.disposal_cents or 0 if disposal_year == yr else 0),
                "end_book": book,
            }
        if disposal_year and disposal_year > start_year + 4 and asset.disposal_cents:
            schedule[disposal_year] = {
                "start_book": 0,
                "addition": 0,
                "afa": 0,
                "disposal_book": 0,
                "disposal_proceeds": asset.disposal_cents,
                "end_book": 0,
            }
        return schedule

    # Linear AfA (§ 7 Abs. 1 EStG): pro-rata monthly from month of acquisition
    total_months = asset.useful_years * 12
    months_done = 0
    cum_prev = 0
    book = 0
    yr = start_year

    while months_done < total_months:
        addition = basis if yr == start_year else 0
        start_book = book
        available_book = start_book + addition

        if yr == start_year:
            end_m = asset.disposal_day.month if disposal_year == yr else 12
            year_months = max(1, end_m - asset.purchase_day.month + 1)
        elif disposal_year == yr:
            year_months = max(1, asset.disposal_day.month)
        else:
            year_months = 12

        year_months = min(year_months, total_months - months_done)
        months_done += year_months
        cum_now = (basis * months_done + total_months // 2) // total_months
        afa = min(available_book, cum_now - cum_prev)
        cum_prev += afa
        remaining = available_book - afa

        if disposal_year == yr:
            schedule[yr] = {
                "start_book": start_book,
                "addition": addition,
                "afa": afa,
                "disposal_book": remaining,
                "disposal_proceeds": asset.disposal_cents or 0,
                "end_book": 0,
            }
            break

        schedule[yr] = {
            "start_book": start_book,
            "addition": addition,
            "afa": afa,
            "disposal_book": 0,
            "disposal_proceeds": 0,
            "end_book": remaining,
        }
        book = remaining
        yr += 1

    # If disposed after already fully depreciated, still record sale proceeds in disposal year
    if disposal_year and disposal_year not in schedule and disposal_year >= start_year:
        schedule[disposal_year] = {
            "start_book": 0,
            "addition": 0,
            "afa": 0,
            "disposal_book": 0,
            "disposal_proceeds": asset.disposal_cents or 0,
            "end_book": 0,
        }

    return schedule


def euer_report(year, items=None, assets=None, profile=None):
    """Compute complete EÜR + AVEÜR figures for a calendar year without double-counting assets."""
    items = list(entries().filter(void=False)) if items is None else list(items)
    assets = (
        list(Asset.objects.filter(void=False).select_related("entry"))
        if assets is None
        else list(assets)
    )
    profile = profile or get_tax_profile()

    # Entries activated as assets must NOT be counted again as immediate operating expense
    activated_entry_ids = {a.entry_id for a in assets if a.entry_id}
    operating_items = [e for e in items if e.pk not in activated_entry_ids]
    excluded_items = [e for e in items if e.pk in activated_entry_ids]

    pay_report = report(operating_items, year)
    sums = pay_report["sums"]

    # Calculate per-category operating totals
    cat_totals = {}
    for entry, _p, value, _effects in pay_report["lines"]:
        if entry.kind in ("income", "cost"):
            cat_totals[entry.category] = cat_totals.get(entry.category, 0) + value

    # Calculate AVEÜR & AfA totals for the year
    aveuer_rows = []
    afa_linear_cents = 0
    afa_pool_cents = 0
    afa_gwg_cents = 0
    disposal_book_cents = 0
    disposal_proceeds_cents = 0

    for asset in assets:
        sched = asset_schedule(asset)
        if year not in sched:
            # Show fully depreciated still-held assets with 0 EUR if acquired earlier and not disposed
            if asset.purchase_day.year <= year and (
                not asset.disposal_day or asset.disposal_day.year >= year
            ):
                row = {
                    "start_book": 0,
                    "addition": 0,
                    "afa": 0,
                    "disposal_book": 0,
                    "disposal_proceeds": 0,
                    "end_book": 0,
                }
            else:
                continue
        else:
            row = sched[year]

        if asset.method == "gwg":
            afa_gwg_cents += row["afa"]
        elif asset.method == "pool":
            afa_pool_cents += row["afa"]
        else:
            afa_linear_cents += row["afa"]
        disposal_book_cents += row["disposal_book"]
        disposal_proceeds_cents += row["disposal_proceeds"]

        aveuer_rows.append(
            {
                "id": asset.pk,
                "name": asset.name,
                "category": asset.get_category_display(),
                "purchase_day": asset.purchase_day,
                "method": asset.method,
                "method_label": asset.get_method_display(),
                "useful_years": asset.useful_years,
                "basis_cents": asset.basis_cents,
                "start_book_cents": row["start_book"],
                "addition_cents": row["addition"],
                "afa_cents": row["afa"],
                "disposal_book_cents": row["disposal_book"],
                "disposal_proceeds_cents": row["disposal_proceeds"],
                "end_book_cents": row["end_book"],
            }
        )

    afa_cents = afa_linear_cents + afa_pool_cents + afa_gwg_cents
    exempt_in_cents = cat_totals.get("exempt_in", 0)
    total_income = sums.income + disposal_proceeds_cents
    total_cost = sums.cost + afa_cents + disposal_book_cents
    # § 3 Nr. 26/26a EStG tax-free income (KZ 240, Zeile 79) does not increase taxable profit
    profit_cents = total_income - total_cost - exempt_in_cents

    # Build Anlage EÜR 2026 structured lines using official BMF Kennzahlen
    income_kz = (
        "KZ 111"
        if profile.vat_status == "small_business"
        else "KZ 112"
        if profile.vat_status == "standard"
        else "KZ 111/112"
    )
    euer_lines = []
    regular_income = cat_totals.get("course", 0) + cat_totals.get("other_in", 0)
    if regular_income:
        euer_lines.append(
            {
                "section": "Einnahmen",
                "code": f"{income_kz} · Zeile 12",
                "label": "Betriebseinnahmen (bezahlte Honorare & Leistungen)",
                "cents": regular_income,
            }
        )
    if cat_totals.get("exempt_in", 0):
        meta = EUER_CATEGORY_META["exempt_in"]
        euer_lines.append(
            {
                "section": "Einnahmen",
                "code": f"{meta['kz']} · {meta['row']}",
                "label": meta["label"],
                "cents": cat_totals["exempt_in"],
            }
        )
    total_asset_sales = disposal_proceeds_cents + cat_totals.get("asset_sale", 0)
    if total_asset_sales:
        euer_lines.append(
            {
                "section": "Einnahmen",
                "code": "KZ 102 · Zeile 19",
                "label": "Veräußerungserlöse aus Anlagevermögen",
                "cents": total_asset_sales,
            }
        )
    if afa_linear_cents:
        euer_lines.append(
            {
                "section": "Ausgaben",
                "code": "KZ 130 · Zeile 34",
                "label": "AfA auf bewegliche Wirtschaftsgüter",
                "cents": afa_linear_cents,
            }
        )
    if afa_gwg_cents:
        euer_lines.append(
            {
                "section": "Ausgaben",
                "code": "KZ 132 · Zeile 37",
                "label": "Sofortabschreibung geringwertiger Wirtschaftsgüter (GWG)",
                "cents": afa_gwg_cents,
            }
        )
    if afa_pool_cents:
        euer_lines.append(
            {
                "section": "Ausgaben",
                "code": "KZ 137 · Zeile 38",
                "label": "Auflösung Sammelposten (§ 6 Abs. 2a EStG)",
                "cents": afa_pool_cents,
            }
        )
    if disposal_book_cents:
        euer_lines.append(
            {
                "section": "Ausgaben",
                "code": "KZ 135 · Zeile 39",
                "label": "Restbuchwert ausgeschiedener Anlagegüter",
                "cents": disposal_book_cents,
            }
        )
    for cat_code in CATEGORIES["cost"]:
        val = cat_totals.get(cat_code, 0)
        if val:
            meta = EUER_CATEGORY_META[cat_code]
            euer_lines.append(
                {
                    "section": "Ausgaben",
                    "code": f"{meta['kz']} · {meta['row']}",
                    "label": meta["label"],
                    "cents": val,
                }
            )
    # Include private deposits/draws from activated asset purchases so KZ 122/123 match full cash report
    excluded_sums = report(excluded_items, year)["sums"] if excluded_items else None
    excluded_year_cents = excluded_sums.cost if excluded_sums else 0
    deposit_cents = sums.deposit + (excluded_sums.deposit if excluded_sums else 0)
    draw_cents = sums.draw + (excluded_sums.draw if excluded_sums else 0)

    if draw_cents:
        euer_lines.append(
            {
                "section": "Privat",
                "code": "KZ 122 · Zeile 107",
                "label": "Entnahmen (gewinnneutral)",
                "cents": draw_cents,
            }
        )
    if deposit_cents:
        euer_lines.append(
            {
                "section": "Privat",
                "code": "KZ 123 · Zeile 108",
                "label": "Einlagen (gewinnneutral)",
                "cents": deposit_cents,
            }
        )

    canonical = {
        "year": year,
        "income_cents": total_income,
        "operating_cost_cents": sums.cost,
        "afa_cents": afa_cents,
        "disposal_book_cents": disposal_book_cents,
        "disposal_proceeds_cents": disposal_proceeds_cents,
        "profit_cents": profit_cents,
        "deposit_cents": deposit_cents,
        "draw_cents": draw_cents,
        "euer_lines": euer_lines,
        "aveuer_rows": [
            {k: (v.isoformat() if isinstance(v, date) else v) for k, v in r.items()}
            for r in aveuer_rows
        ],
    }
    fingerprint = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()

    return {
        "year": year,
        "income_cents": sums.income,
        "exempt_in_cents": exempt_in_cents,
        "total_income_cents": total_income,
        "operating_cost_cents": sums.cost,
        "afa_linear_cents": afa_linear_cents,
        "afa_gwg_cents": afa_gwg_cents,
        "afa_cents": afa_cents,
        "disposal_book_cents": disposal_book_cents,
        "disposal_proceeds_cents": disposal_proceeds_cents,
        "total_cost_cents": total_cost,
        "profit_cents": profit_cents,
        "deposit_cents": deposit_cents,
        "draw_cents": draw_cents,
        "euer_lines": euer_lines,
        "aveuer_rows": aveuer_rows,
        "excluded_year_cents": excluded_year_cents,
        "pay_report": pay_report,
        "canonical": canonical,
        "fingerprint": fingerprint,
    }


def year_checklist(year, items=None):
    """Check operational readiness before locking a year snapshot (D05)."""
    items = list(entries().filter(void=False)) if items is None else list(items)
    profile = get_tax_profile()
    missing_proof = [
        e for e in items if e.day.year == year and not e.proof and not e.documents.all()
    ]
    draft_invoices = Invoice.objects.filter(status="draft", issue_day__year=year).count()
    return {
        "missing_proof_count": len(missing_proof),
        "draft_invoices_count": draft_invoices,
        "vat_unknown": profile.vat_status == "unknown",
        "ready": not missing_proof and not draft_invoices and profile.vat_status != "unknown",
    }


@transaction.atomic
def close_year(year, user, note=""):
    """Freeze a versioned annual closing snapshot (D05)."""
    data = euer_report(year)
    vat_check = kleinunternehmer_check(year)
    latest = YearSnapshot.objects.filter(year=year).order_by("-version").first()
    version = (latest.version + 1) if latest else 1
    if latest and latest.fingerprint == data["fingerprint"]:
        raise ValidationError("Seit dem letzten Abschluss gab es keine Änderungen in diesem Jahr.")
    snap = YearSnapshot.objects.create(
        year=year,
        version=version,
        actor=user,
        note=(note or "").strip()[:400],
        summary={
            **data["canonical"],
            "vat_status": vat_check["status"],
            "vat_headline": vat_check["headline"],
        },
        fingerprint=data["fingerprint"],
    )
    from .domain import record

    record(
        user,
        f"Jahresabschluss {year} (v{version})",
        data={"year": year, "version": version, "fingerprint": data["fingerprint"]},
        reason=(note or "").strip()[:300],
    )
    return snap


def _safe_csv_cell(value):
    text = str(value if value is not None else "")
    return (
        "'" + text
        if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n"))
        else text
    )


def build_year_export_zip(year):
    """Build complete annual tax package ZIP with CSVs, PDF summary, originals, and SHA-256 MANIFEST."""
    business = Business.objects.get()
    all_items = list(entries().filter(void=False))
    euer_data = euer_report(year, items=all_items)
    vat_check = kleinunternehmer_check(year, items=all_items)
    full_pay_report = report(all_items, year)

    files = {}

    # 1. EÜR Overview CSV
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL)
    w.writerow(["Abschnitt", "Hinweis Kennzahl", "Position", "Betrag EUR"])
    for row in euer_data["euer_lines"]:
        w.writerow([row["section"], row["code"], row["label"], amount(row["cents"])])
    w.writerow(
        ["Ergebnis", "", f"Vorläufiges EÜR-Ergebnis {year}", amount(euer_data["profit_cents"])]
    )
    files[f"EUER-Uebersicht-{year}.csv"] = buf.getvalue().encode("utf-8")

    # 2. Payments CSV
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL)
    w.writerow(
        [
            "Vorgang",
            "Zahlung",
            "Zahlungsdatum",
            "Belegdatum",
            "Leistungsdatum",
            "Bezeichnung",
            "Partner",
            "Referenz",
            "Art",
            "Kategorie",
            "Zahlungsweg",
            "Zahlbetrag EUR",
            "Einnahme EUR",
            "Ausgabe EUR",
            "Einlage EUR",
            "Entnahme EUR",
            "Original SHA256",
        ]
    )
    referenced_docs = {}
    for e, p, _val, effects in full_pay_report["lines"]:
        docs = list(e.documents.all())
        for d in docs:
            referenced_docs[d.pk] = d
        w.writerow(
            [
                e.pk,
                p.pk,
                p.day,
                e.day,
                e.service_day or "",
                _safe_csv_cell(e.title),
                _safe_csv_cell(e.partner),
                _safe_csv_cell(e.reference),
                e.get_kind_display(),
                e.category_name,
                p.get_account_display(),
                amount(p.cents),
                *[amount(effects.get(k, 0)) for k in ("income", "cost", "deposit", "draw")],
                ", ".join(d.digest for d in docs),
            ]
        )
    files[f"Zahlungen-{year}.csv"] = buf.getvalue().encode("utf-8")

    # 3. AVEÜR Assets CSV
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL)
    w.writerow(
        [
            "Anlage",
            "Kategorie",
            "Anschaffung",
            "Methode",
            "Nutzungsdauer Jahre",
            "Bemessungsgrundlage EUR",
            "Anfangsbuchwert EUR",
            "Zugang EUR",
            "AfA EUR",
            "Abgang Restbuchwert EUR",
            "Verkaufserlös EUR",
            "Endbuchwert EUR",
        ]
    )
    for r in euer_data["aveuer_rows"]:
        w.writerow(
            [
                _safe_csv_cell(r["name"]),
                r["category"],
                r["purchase_day"],
                r["method_label"],
                r["useful_years"],
                amount(r["basis_cents"]),
                amount(r["start_book_cents"]),
                amount(r["addition_cents"]),
                amount(r["afa_cents"]),
                amount(r["disposal_book_cents"]),
                amount(r["disposal_proceeds_cents"]),
                amount(r["end_book_cents"]),
            ]
        )
    files[f"Anlagen-AVEUER-{year}.csv"] = buf.getvalue().encode("utf-8")

    # 4. Issued Invoices CSV
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_ALL)
    w.writerow(
        [
            "Nummer",
            "Art",
            "Status",
            "Datum",
            "Fällig",
            "Empfänger",
            "Netto EUR",
            "USt EUR",
            "Brutto EUR",
            "Zahlungsstatus",
            "PDF SHA256",
        ]
    )
    year_invoices = (
        Invoice.objects.filter(issue_day__year=year)
        .exclude(status="draft")
        .select_related("entry", "pdf_document")
    )
    for inv in year_invoices:
        if inv.pdf_document_id:
            referenced_docs[inv.pdf_document_id] = inv.pdf_document
        w.writerow(
            [
                inv.number,
                inv.get_kind_display(),
                inv.get_status_display(),
                inv.issue_day,
                inv.due_day or "",
                _safe_csv_cell(inv.recipient_name),
                amount(inv.net_cents),
                amount(inv.vat_cents),
                amount(inv.gross_cents),
                inv.payment_state,
                inv.pdf_document.digest if inv.pdf_document_id else "",
            ]
        )
    files[f"Rechnungen-{year}.csv"] = buf.getvalue().encode("utf-8")

    # 5. Summary PDF
    files[f"Zusammenfassung-{year}.pdf"] = render_euer_summary_pdf(
        year, business, euer_data, vat_check
    )

    # 6. Original documents (load binary content explicitly)
    from .models import Document

    if referenced_docs:
        for doc in Document.objects.filter(pk__in=referenced_docs.keys()).order_by("pk"):
            if hashlib.sha256(doc.content).hexdigest() != doc.digest:
                raise ValidationError(f"Original {doc.pk} beschädigt.")
            files[f"Belege/{doc.pk:04d}_{doc.name}"] = bytes(doc.content)

    # 7. MANIFEST.json with SHA-256 of every file
    manifest = {
        "year": year,
        "business": business.name,
        "euer_fingerprint": euer_data["fingerprint"],
        "profit_cents": euer_data["profit_cents"],
        "files": {
            name: {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
            for name, data in sorted(files.items())
        },
    }
    files["MANIFEST.json"] = json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in sorted(files.items()):
            zf.writestr(name, data)
    return out.getvalue()


@transaction.atomic
def create_economic_refund(original_entry_pk, user, refund_cents, refund_day, account, reason):
    """Record a real economic refund as its own entry in the refund's payment year (B04)."""
    import uuid

    check_day(refund_day)
    reason = (reason or "").strip()
    if not reason or len(reason) > 300:
        raise ValidationError("Bitte einen Grund für die Erstattung angeben.")
    orig = Entry.objects.get(pk=original_entry_pk)
    if orig.void or orig.kind not in ("income", "cost"):
        raise ValidationError("Erstattungen sind nur für aktive Einnahmen oder Ausgaben möglich.")
    paid_total = orig.cents - orig.remaining
    if paid_total <= 0:
        raise ValidationError("Für unbezahlte Vorgänge bitte direkt stornieren statt erstatten.")
    if not 0 < refund_cents <= paid_total:
        raise ValidationError(
            "Der Erstattungsbetrag darf die bisher bezahlte Summe nicht übersteigen."
        )

    counter_kind = "cost" if orig.kind == "income" else "income"
    counter_cat = "other_out" if counter_kind == "cost" else "other_in"
    refund_entry = Entry.objects.create(
        kind=counter_kind,
        title=f"Erstattung: {orig.title}"[:120],
        partner=orig.partner,
        reference=orig.reference,
        day=refund_day,
        cents=refund_cents,
        category=counter_cat,
        percent=orig.percent if counter_kind == "cost" else 100,
        proof=f"Erstattung zu Vorgang #{orig.pk}",
        note=f"Wirtschaftliche Rückzahlung zu Vorgang #{orig.pk} ({orig.title}). Grund: {reason}",
    )
    Payment.objects.create(
        entry=refund_entry,
        day=refund_day,
        account=account,
        cents=refund_cents,
        key=uuid.uuid4(),
    )
    record(user, f"Erstattung zu Vorgang #{orig.pk}", refund_entry, reason)
    return refund_entry
