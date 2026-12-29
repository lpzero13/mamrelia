"""Views for invoices, customers, service catalog, PDF export, and payment check-off."""

import io
import uuid
from datetime import timedelta

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .domain import check_day, entries, euro_input, pay, record
from .forms import PaymentForm
from .forms_extra import CustomerForm, InvoiceForm, ServiceItemForm
from .invoicing import (
    VALID_ACCOUNT_KEYS,
    _sender_snapshot,
    cancel_invoice,
    get_tax_profile,
    issue_invoice,
    kleinunternehmer_check,
    mark_invoice_paid,
    merge_sender_snapshot,
    normalize_sender_data,
    parse_quantity_hundredths,
    recalculate_invoice,
    save_sender_defaults,
    unpay_invoice,
)
from .models import (
    CATEGORIES,
    EUER_CATEGORY_META,
    Business,
    Customer,
    Entry,
    Invoice,
    InvoiceLine,
    ServiceItem,
)
from .pdf import render_invoice_pdf
from .templatetags.ui import amount

MONTH_NAMES = [
    "",
    "Januar",
    "Februar",
    "März",
    "April",
    "Mai",
    "Juni",
    "Juli",
    "August",
    "September",
    "Oktober",
    "November",
    "Dezember",
]


def _group_by_month(rows):
    groups = []
    index = {}
    for row in sorted(rows, key=lambda r: (r["day"], r["sort_id"]), reverse=True):
        key = (row["day"].year, row["day"].month)
        if key not in index:
            group = {
                "year": key[0],
                "month": key[1],
                "label": f"{MONTH_NAMES[key[1]]} {key[0]}",
                "rows": [],
                "paid_sum": 0,
                "open_sum": 0,
                "count": 0,
            }
            index[key] = group
            groups.append(group)
        g = index[key]
        g["rows"].append(row)
        g["count"] += 1
        g["paid_sum"] += row["paid_cents"]
        g["open_sum"] += row["open_cents"]
    return groups


def _staff(request):
    if not request.user.is_staff:
        raise PermissionDenied


def _parse_lines_from_post(request):
    titles = request.POST.getlist("line_title")
    descs = request.POST.getlist("line_desc")
    qtys = request.POST.getlist("line_qty")
    units = request.POST.getlist("line_unit")
    prices = request.POST.getlist("line_price")
    vats = request.POST.getlist("line_vat")
    parsed = []
    for idx in range(len(titles)):
        title = (titles[idx] or "").strip()[:140]
        desc = (descs[idx] if idx < len(descs) else "").strip()[:400]
        raw_qty = qtys[idx] if idx < len(qtys) else "1"
        unit = (units[idx] if idx < len(units) else "Einheit").strip()[:24] or "Einheit"
        raw_price = (prices[idx] if idx < len(prices) else "").strip()
        raw_vat = vats[idx] if idx < len(vats) else "0"
        if not title and not raw_price:
            continue
        if not title:
            raise ValidationError(f"Position {idx + 1}: Bitte eine Bezeichnung angeben.")
        try:
            qty_h = parse_quantity_hundredths(raw_qty or "1")
        except ValidationError as exc:
            raise ValidationError(f"Position {idx + 1}: {exc.messages[0]}") from exc
        try:
            unit_cents = euro_input(raw_price)
        except ValidationError as exc:
            raise ValidationError(f"Position {idx + 1}: {exc.messages[0]}") from exc
        vat_rate = int(raw_vat) if str(raw_vat) in ("0", "7", "19") else 0
        parsed.append(
            InvoiceLine(
                position=len(parsed) + 1,
                title=title,
                description=desc,
                quantity_hundredths=qty_h,
                unit=unit,
                unit_cents=unit_cents,
                vat_rate=vat_rate,
            )
        )
    if not parsed:
        raise ValidationError("Bitte mindestens eine Rechnungsposition erfassen.")
    return parsed


def invoices(request):
    """Unified 'Einnahmen & Rechnungen' view: own invoices + manual incomes grouped by month."""
    status_filter = request.GET.get("status", "all")
    raw_yr = request.GET.get("jahr", "all")
    selected_year = int(raw_yr) if raw_yr.isascii() and raw_yr.isdigit() else None

    all_invoices = list(
        Invoice.objects.select_related("customer", "entry", "pdf_document")
        .prefetch_related("entry__payments")
        .order_by("-issue_day", "-id")
    )
    linked_entry_ids = {i.entry_id for i in all_invoices if i.entry_id}
    manual_incomes = [e for e in entries().filter(kind="income") if e.pk not in linked_entry_ids]

    unified = []
    years = set()
    for inv in all_invoices:
        years.add(inv.issue_day.year)
        is_active_inv = inv.status == "issued" and inv.kind == "invoice"
        paid_c = (inv.entry.cents - inv.entry.remaining) if (is_active_inv and inv.entry_id) else 0
        open_c = inv.remaining if is_active_inv else 0
        if inv.status == "draft":
            bucket = "draft"
        elif inv.status == "cancelled" or inv.kind == "correction":
            bucket = "cancelled"
        elif open_c > 0:
            bucket = "open"
        else:
            bucket = "paid"
        unified.append(
            {
                "type": "invoice",
                "inv": inv,
                "day": inv.issue_day,
                "sort_id": inv.pk + 1_000_000,
                "bucket": bucket,
                "paid_cents": paid_c,
                "open_cents": open_c,
                "total_cents": inv.gross_cents,
            }
        )

    for e in manual_incomes:
        years.add(e.day.year)
        paid_c = 0 if e.void else (e.cents - e.remaining)
        open_c = 0 if e.void else e.remaining
        if e.void:
            bucket = "cancelled"
        elif open_c > 0:
            bucket = "open"
        else:
            bucket = "paid"
        meta = EUER_CATEGORY_META.get(e.category, {})
        unified.append(
            {
                "type": "manual",
                "entry": e,
                "day": e.day,
                "sort_id": e.pk,
                "bucket": bucket,
                "paid_cents": paid_c,
                "open_cents": open_c,
                "total_cents": e.cents,
                "kz": meta.get("kz", ""),
                "missing_proof": not e.void and not e.proof and not e.documents.all(),
                "paid_day": (
                    max(p.day for p in e.active_payments)
                    if not e.void and not e.remaining and e.active_payments
                    else None
                ),
            }
        )

    if selected_year:
        unified = [r for r in unified if r["day"].year == selected_year]

    draft_count = sum(1 for r in unified if r["bucket"] == "draft")
    open_rows = [r for r in unified if r["bucket"] == "open"]
    paid_rows = [r for r in unified if r["bucket"] == "paid"]

    if status_filter in ("draft", "open", "paid", "cancelled"):
        shown = [r for r in unified if r["bucket"] == status_filter]
    else:
        shown = [r for r in unified if r["bucket"] != "cancelled"]

    today = timezone.localdate()
    years.add(today.year)
    profile = get_tax_profile()
    vat_check = kleinunternehmer_check(selected_year or today.year, profile=profile)
    return render(
        request,
        "invoices.html",
        {
            "nav": "invoices",
            "month_groups": _group_by_month(shown),
            "total_shown": len(shown),
            "status_filter": status_filter,
            "selected_year": selected_year,
            "years": sorted(years, reverse=True),
            "draft_count": draft_count,
            "open_count": len(open_rows),
            "open_sum": sum(r["open_cents"] for r in open_rows),
            "paid_count": len(paid_rows),
            "paid_sum": sum(r["paid_cents"] for r in unified),
            "vat_check": vat_check,
            "profile": profile,
            "business": Business.objects.get(),
            "accounts": Business._meta.get_field("account").choices,
        },
    )


def expenses(request):
    """Dedicated 'Ausgaben' view grouped by month with category, year, and status filters."""
    status_filter = request.GET.get("status", "all")
    cat_filter = request.GET.get("kat", "all")
    raw_yr = request.GET.get("jahr", "all")
    selected_year = int(raw_yr) if raw_yr.isascii() and raw_yr.isdigit() else None

    cost_entries = list(entries().filter(kind="cost"))
    years = {timezone.localdate().year}
    rows = []
    for e in cost_entries:
        years.add(e.day.year)
        if selected_year and e.day.year != selected_year:
            continue
        if cat_filter != "all" and e.category != cat_filter:
            continue
        paid_c = 0 if e.void else (e.cents - e.remaining)
        open_c = 0 if e.void else e.remaining
        missing_proof = not e.void and not e.proof and not e.documents.all()
        if e.void:
            bucket = "cancelled"
        elif open_c > 0:
            bucket = "open"
        else:
            bucket = "paid"
        meta = EUER_CATEGORY_META.get(e.category, {})
        rows.append(
            {
                "entry": e,
                "day": e.day,
                "sort_id": e.pk,
                "bucket": bucket,
                "paid_cents": paid_c,
                "open_cents": open_c,
                "total_cents": e.cents,
                "kz": meta.get("kz", ""),
                "missing_proof": missing_proof,
                "paid_day": (
                    max(p.day for p in e.active_payments)
                    if not e.void and not e.remaining and e.active_payments
                    else None
                ),
            }
        )

    active_rows = [r for r in rows if r["bucket"] != "cancelled"]
    open_count = sum(1 for r in active_rows if r["bucket"] == "open")
    missing_count = sum(1 for r in active_rows if r["missing_proof"])
    paid_sum = sum(r["paid_cents"] for r in active_rows)
    open_sum = sum(r["open_cents"] for r in active_rows)

    if status_filter == "open":
        shown = [r for r in active_rows if r["bucket"] == "open"]
    elif status_filter == "paid":
        shown = [r for r in active_rows if r["bucket"] == "paid"]
    elif status_filter == "missing":
        shown = [r for r in active_rows if r["missing_proof"]]
    elif status_filter == "cancelled":
        shown = [r for r in rows if r["bucket"] == "cancelled"]
    else:
        shown = active_rows

    used_cats = sorted(
        {(e.category, e.category_name) for e in cost_entries if not e.void},
        key=lambda x: x[1],
    )
    return render(
        request,
        "expenses.html",
        {
            "nav": "expenses",
            "month_groups": _group_by_month(shown),
            "total_shown": len(shown),
            "status_filter": status_filter,
            "cat_filter": cat_filter,
            "used_cats": used_cats,
            "all_cost_cats": list(CATEGORIES["cost"].items()),
            "selected_year": selected_year,
            "years": sorted(years, reverse=True),
            "open_count": open_count,
            "missing_count": missing_count,
            "paid_sum": paid_sum,
            "open_sum": open_sum,
            "business": Business.objects.get(),
            "accounts": Business._meta.get_field("account").choices,
        },
    )


@require_POST
def entry_pay(request, pk):
    """Quick 1-click check-off for manual income or expense entries."""
    entry = get_object_or_404(Entry, pk=pk, void=False)
    raw_day = request.POST.get("day")
    account = request.POST.get("account") or Business.objects.get().account
    try:
        if account not in VALID_ACCOUNT_KEYS:
            raise ValidationError("Bitte einen gültigen Zahlungsweg auswählen.")
        paid_day = (
            timezone.datetime.strptime(raw_day, "%Y-%m-%d").date()
            if raw_day
            else timezone.localdate()
        )
        check_day(paid_day)
        with transaction.atomic():
            item = Entry.objects.get(pk=pk, void=False)
            pay(item, item.remaining, paid_day, account, uuid.uuid4())
            item.revision += 1
            item.save(update_fields=["revision"])
            record(request.user, "Zahlung erfasst", item)
        messages.success(
            request,
            f"„{entry.title}“ am {paid_day:%d.%m.%Y} als bezahlt abgehakt (Steuerjahr {paid_day.year}).",
        )
    except (ValueError, ValidationError) as exc:
        msg = (
            exc.messages[0]
            if isinstance(exc, ValidationError)
            else "Bitte ein gültiges Zahlungsdatum angeben."
        )
        messages.error(request, msg)
    next_url = request.POST.get("next")
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect("detail", pk=pk)


@require_POST
def entry_unpay(request, pk):
    """Reset accidental payment(s) on a manual entry back to open with full audit log."""
    try:
        with transaction.atomic():
            item = get_object_or_404(Entry, pk=pk, void=False)
            active = list(item.payments.filter(void=False))
            if not active:
                raise ValidationError("Keine aktive Zahlung zum Zurücksetzen vorhanden.")
            for p in active:
                p.void = True
                p.save(update_fields=["void"])
            item.revision += 1
            item.save(update_fields=["revision"])
            record(
                request.user,
                "Zahlung zurückgesetzt",
                item,
                "Versehentlich als bezahlt markiert",
            )
        messages.success(request, f"„{item.title}“ wurde wieder auf „Offen“ gesetzt.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    next_url = request.POST.get("next")
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect("detail", pk=pk)


def invoice_edit(request, pk=None):
    profile = get_tax_profile()
    today = timezone.localdate()
    obj = get_object_or_404(Invoice, pk=pk) if pk else None
    if obj and obj.status != "draft":
        messages.warning(request, "Ausgestellte Rechnungen können nicht mehr bearbeitet werden.")
        return redirect("invoice_detail", pk=obj.pk)

    initial = {
        "issue_day": today,
        "service_day": today,
        "due_day": today + timedelta(days=profile.payment_terms_days),
        "vat_note": profile.effective_vat_note,
        "intro_text": profile.default_intro,
        "outro_text": profile.default_outro,
    }
    starter_line = {
        "title": "",
        "desc": "",
        "qty": "1",
        "unit": "Einheit",
        "price": "",
        "vat": 19 if profile.vat_status == "standard" else 0,
    }
    if obj:
        existing_lines = [
            {
                "title": ln.title,
                "desc": ln.description,
                "qty": ln.quantity_display,
                "unit": ln.unit,
                "price": amount(ln.unit_cents),
                "vat": ln.vat_rate,
            }
            for ln in obj.lines.all()
        ] or [dict(starter_line)]
    else:
        existing_lines = [dict(starter_line)]

    business = Business.objects.get()
    sender_defaults = _sender_snapshot(business, profile)
    sender_data = (
        merge_sender_snapshot(sender_defaults, obj.sender_snapshot)
        if obj
        else dict(sender_defaults)
    )

    submit_action = request.POST.get("submit_action", "") if request.method == "POST" else ""
    save_sender_default = (
        True
        if request.method != "POST" or submit_action == "save_sender"
        else request.POST.get("save_sender_default") == "1"
    )
    sender_saved = False
    credit_note_warning = False
    line_error = ""

    if request.method == "POST":
        sender_data = normalize_sender_data(request.POST, sender_data)
        post_titles = request.POST.getlist("line_title")
        if post_titles:
            post_descs = request.POST.getlist("line_desc")
            post_qtys = request.POST.getlist("line_qty")
            post_units = request.POST.getlist("line_unit")
            post_prices = request.POST.getlist("line_price")
            post_vats = request.POST.getlist("line_vat")
            existing_lines = [
                {
                    "title": post_titles[i],
                    "desc": post_descs[i] if i < len(post_descs) else "",
                    "qty": post_qtys[i] if i < len(post_qtys) else "1",
                    "unit": post_units[i] if i < len(post_units) else "Einheit",
                    "price": post_prices[i] if i < len(post_prices) else "",
                    "vat": int(post_vats[i])
                    if i < len(post_vats) and post_vats[i] in ("0", "7", "19")
                    else 0,
                }
                for i in range(len(post_titles))
            ]

    if request.method == "POST" and submit_action == "save_sender":
        _staff(request)
        with transaction.atomic():
            save_sender_defaults(request.user, business, profile, sender_data)
            if obj:
                obj.sender_snapshot = sender_data
                obj.save(update_fields=["sender_snapshot"])
        success_msg = "Absender- & Bankdaten als Standard für künftige Rechnungen gespeichert."
        wants_json = request.headers.get(
            "X-Requested-With"
        ) == "XMLHttpRequest" or "application/json" in request.headers.get("Accept", "")
        if wants_json:
            return JsonResponse({"ok": True, "message": success_msg, "sender": sender_data})
        messages.success(request, success_msg)
        sender_saved = True
        preserved = dict(initial) if not obj else {}
        for fname in InvoiceForm.Meta.fields:
            if fname in request.POST:
                val = request.POST.get(fname, "")
                if val != "" or fname not in ("issue_day",):
                    preserved[fname] = val
        form = InvoiceForm(instance=obj, initial=preserved)
    else:
        form = InvoiceForm(request.POST or None, instance=obj, initial=initial if not obj else None)

    if request.method == "POST" and submit_action != "save_sender" and form.is_valid():
        try:
            lines = _parse_lines_from_post(request)
            with transaction.atomic():
                inv = form.save(commit=False)
                inv.vat_status = profile.vat_status
                inv.sender_snapshot = sender_data
                if inv.customer and inv.customer.billing_mode == "credit_note":
                    credit_note_warning = True
                recalculate_invoice(inv, lines)
                inv.save()
                inv.lines.all().delete()
                for ln in lines:
                    ln.invoice = inv
                    ln.save()
                if save_sender_default and request.user.is_staff:
                    save_sender_defaults(request.user, business, profile, sender_data)
            if submit_action == "issue":
                try:
                    inv = issue_invoice(inv.pk, request.user)
                except ValidationError as exc:
                    messages.warning(
                        request,
                        f"Entwurf #{inv.pk} wurde gespeichert, konnte aber noch nicht ausgestellt werden: {exc.messages[0]}",
                    )
                    return redirect("invoice_detail", pk=inv.pk)
                messages.success(
                    request,
                    f"Rechnung {inv.number} ausgestellt, als PDF archiviert und als offener Posten angelegt.",
                )
                return redirect("invoice_detail", pk=inv.pk)
            if credit_note_warning:
                messages.warning(
                    request,
                    "Hinweis: Für diesen Partner ist „Gutschrift durch Partner“ hinterlegt. "
                    "Bitte vor dem Ausstellen Doppelabrechnung prüfen.",
                )
            else:
                messages.success(request, "Rechnungsentwurf gespeichert.")
            return redirect("invoice_detail", pk=inv.pk)
        except ValidationError as exc:
            line_error = exc.messages[0]

    customers_data = {
        str(c.pk): {
            "name": c.name,
            "address": c.address_block,
            "billing_mode": c.billing_mode,
        }
        for c in Customer.objects.filter(active=True)
    }
    services_data = [
        {
            "id": s.pk,
            "title": s.title,
            "desc": s.description,
            "unit": s.unit,
            "price": amount(s.unit_cents),
            "vat": s.vat_rate if profile.vat_status == "standard" else 0,
        }
        for s in ServiceItem.objects.filter(active=True)
    ]
    preview_year = obj.issue_day.year if obj else today.year
    sender_preview = {
        **sender_data,
        "next_number": f"{(profile.invoice_prefix or 'RE-').strip()}{preview_year}-{max(1, profile.next_invoice_seq):03d}",
    }
    sender_details_open = sender_saved or not (
        sender_data.get("street") and sender_data.get("city") and sender_data.get("iban")
    )
    text_details_open = bool(
        form.is_bound and any(f in form.errors for f in ("vat_note", "intro_text", "outro_text"))
    )
    return render(
        request,
        "invoice_edit.html",
        {
            "nav": "invoices",
            "form": form,
            "obj": obj,
            "lines": existing_lines,
            "line_error": line_error,
            "profile": profile,
            "sender_preview": sender_preview,
            "save_sender_default": save_sender_default,
            "sender_saved": sender_saved,
            "sender_details_open": sender_details_open,
            "text_details_open": text_details_open,
            "customers_data": customers_data,
            "services_data": services_data,
        },
    )


def invoice_detail(request, pk):
    inv = get_object_or_404(
        Invoice.objects.select_related(
            "customer", "entry", "pdf_document", "cancels"
        ).prefetch_related("lines", "entry__payments", "corrections"),
        pk=pk,
    )
    profile = get_tax_profile()
    business = Business.objects.get()
    if inv.status == "draft":
        sender = merge_sender_snapshot(_sender_snapshot(business, profile), inv.sender_snapshot)
    else:
        empty_sender = dict.fromkeys(_sender_snapshot(business, profile), "")
        sender = merge_sender_snapshot(empty_sender, inv.sender_snapshot)
    sender["account_holder_effective"] = (
        sender.get("account_holder") or sender.get("owner") or sender.get("business_name") or ""
    )
    has_bank = bool(sender.get("bank_name") or sender.get("iban") or sender.get("bic"))
    pay_form = None
    if inv.status == "issued" and inv.kind == "invoice" and inv.entry_id and inv.remaining > 0:
        pay_form = PaymentForm(
            initial={
                "key": uuid.uuid4(),
                "revision": inv.entry.revision,
                "amount": amount(inv.remaining),
                "day": timezone.localdate(),
                "account": business.account,
            }
        )
    return render(
        request,
        "invoice_detail.html",
        {
            "nav": "invoices",
            "inv": inv,
            "profile": profile,
            "sender": sender,
            "has_bank": has_bank,
            "pay_form": pay_form,
        },
    )


@require_POST
def invoice_issue(request, pk):
    inv = get_object_or_404(Invoice, pk=pk)
    try:
        inv = issue_invoice(inv.pk, request.user)
        messages.success(
            request,
            f"Rechnung {inv.number} ausgestellt, als PDF archiviert und als offener Posten eingetragen.",
        )
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    return redirect("invoice_detail", pk=pk)


@require_POST
def invoice_pay(request, pk):
    inv = get_object_or_404(Invoice.objects.select_related("entry"), pk=pk)
    if "amount" in request.POST or "key" in request.POST:
        form = PaymentForm(request.POST)
        if form.is_valid():
            c = form.cleaned_data
            try:
                mark_invoice_paid(
                    inv.pk,
                    request.user,
                    c["day"],
                    c["account"],
                    c["amount"],
                    c["key"],
                    expected_revision=c["revision"],
                )
                messages.success(
                    request,
                    f"Zahlung vom {c['day']:%d.%m.%Y} für {inv.number} verbucht (wirksam im Steuerjahr {c['day'].year}).",
                )
            except ValidationError as exc:
                messages.error(request, exc.messages[0])
        else:
            first_err = next(iter(form.errors.values()))[0]
            messages.error(request, first_err)
    else:
        # Quick 1-click check-off from the invoice list (no PaymentForm fields posted)
        raw_day = request.POST.get("day")
        raw_account = request.POST.get("account") or Business.objects.get().account
        try:
            paid_day = (
                timezone.datetime.strptime(raw_day, "%Y-%m-%d").date()
                if raw_day
                else timezone.localdate()
            )
            check_day(paid_day)
            mark_invoice_paid(inv.pk, request.user, paid_day, raw_account)
            messages.success(
                request,
                f"Rechnung {inv.number} am {paid_day:%d.%m.%Y} als bezahlt abgehakt (Steuerjahr {paid_day.year}).",
            )
        except (ValueError, ValidationError) as exc:
            msg = (
                exc.messages[0]
                if isinstance(exc, ValidationError)
                else "Bitte gültiges Zahlungsdatum angeben."
            )
            messages.error(request, msg)
    next_url = request.POST.get("next")
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect("invoice_detail", pk=pk)


@require_POST
def invoice_unpay(request, pk):
    raw_pid = request.POST.get("payment")
    pid = int(raw_pid) if raw_pid and raw_pid.isascii() and raw_pid.isdigit() else None
    reason = request.POST.get("reason", "").strip() or "Versehentlich als bezahlt markiert"
    try:
        inv = unpay_invoice(pk, request.user, payment_pk=pid, reason=reason)
        messages.success(request, f"Rechnung {inv.number} wurde wieder auf „Offen“ gesetzt.")
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    next_url = request.POST.get("next")
    if next_url and next_url.startswith("/") and not next_url.startswith("//"):
        return redirect(next_url)
    return redirect("invoice_detail", pk=pk)


@require_POST
def invoice_delete_draft(request, pk):
    """Allow deleting unissued draft invoices cleanly (issued invoices are trigger-protected)."""
    inv = get_object_or_404(Invoice, pk=pk)
    if inv.status != "draft":
        messages.error(
            request,
            "Ausgestellte Rechnungen dürfen nicht gelöscht werden. Bitte stattdessen eine Stornorechnung erstellen.",
        )
        return redirect("invoice_detail", pk=pk)
    with transaction.atomic():
        inv.delete()
    messages.success(request, "Rechnungsentwurf gelöscht.")
    return redirect("invoices")


@require_POST
def invoice_cancel(request, pk):
    _staff(request)
    reason = request.POST.get("reason", "").strip()
    try:
        corr, had_payments = cancel_invoice(pk, request.user, reason)
        if had_payments:
            messages.warning(
                request,
                f"Stornorechnung {corr.number} erstellt. Da bereits eine Zahlung erfasst war, "
                "bitte eine tatsächliche Rückzahlung gesondert als Erstattung erfassen.",
            )
        else:
            messages.success(
                request, f"Stornorechnung {corr.number} erstellt und offenen Posten storniert."
            )
        return redirect("invoice_detail", pk=corr.pk)
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
        return redirect("invoice_detail", pk=pk)


def invoice_pdf(request, pk):
    inv = get_object_or_404(Invoice.objects.select_related("pdf_document"), pk=pk)
    if inv.status != "draft" and inv.pdf_document_id:
        doc = inv.pdf_document
        return FileResponse(
            io.BytesIO(doc.content),
            as_attachment=request.GET.get("download") == "1",
            filename=doc.name,
            content_type="application/pdf",
        )
    # Preview PDF for draft without mutating state
    business = Business.objects.get()
    profile = get_tax_profile()
    inv.sender_snapshot = merge_sender_snapshot(
        _sender_snapshot(business, profile), inv.sender_snapshot
    )
    pdf_bytes = render_invoice_pdf(inv, list(inv.lines.all()))
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="Entwurf-{inv.pk}.pdf"'
    return response


def customers(request, pk=None):
    obj = get_object_or_404(Customer, pk=pk) if pk else None
    form = CustomerForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            item = form.save()
            record(
                request.user,
                "Kunde geändert" if pk else "Kunde angelegt",
                data={"id": item.pk, "name": item.name, "billing_mode": item.billing_mode},
            )
        messages.success(request, "Kunde gespeichert.")
        return redirect("customers")
    return render(
        request,
        "customers.html",
        {
            "nav": "invoices",
            "form": form,
            "obj": obj,
            "items": Customer.objects.order_by("-active", "name"),
        },
    )


def services(request, pk=None):
    obj = get_object_or_404(ServiceItem, pk=pk) if pk else None
    form = ServiceItemForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            item = form.save()
            record(
                request.user,
                "Leistung geändert" if pk else "Leistung angelegt",
                data={"id": item.pk, "title": item.title, "unit_cents": item.unit_cents},
            )
        messages.success(request, "Leistung gespeichert.")
        return redirect("services")
    return render(
        request,
        "services.html",
        {
            "nav": "invoices",
            "form": form,
            "obj": obj,
            "items": ServiceItem.objects.order_by("-active", "title"),
        },
    )
