import contextlib
import csv
import hashlib
import uuid
from datetime import date

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from . import backup
from .domain import entries, pay, preview, record, repeated, report, store_file
from .euer import euer_report, year_checklist
from .extract import extract_receipt_data
from .forms import AccountForm, EntryForm, PaymentForm, ProfileForm
from .forms_extra import RefundForm, TaxProfileForm
from .invoicing import get_tax_profile, kleinunternehmer_check
from .models import (
    CATEGORIES,
    EUER_CATEGORY_META,
    EXTENDED_CATEGORIES,
    STANDARD_CATEGORIES,
    Asset,
    Audit,
    Business,
    Document,
    Entry,
    Invoice,
    Payment,
    YearSnapshot,
)
from .templatetags.ui import amount


def staff(request):
    if not request.user.is_staff:
        raise PermissionDenied


def number(raw, default=0):
    return int(raw) if raw and raw.isascii() and raw.isdigit() and len(raw) < 15 else default


def setup(request):
    if User.objects.exists():
        return redirect("login")
    f = AccountForm(request.POST or None)
    profile = ProfileForm(request.POST or None)
    if request.method == "POST" and f.is_valid() and profile.is_valid():
        with transaction.atomic():
            if User.objects.exists():
                return redirect("login")
            user = f.save(commit=False)
            user.is_staff = True
            user.save()
            profile.save()
            record(user, "Betrieb eingerichtet", data=Business.objects.values().get())
        login(request, user)
        messages.success(
            request, "Dein Betrieb ist eingerichtet. Du kannst jetzt den ersten Beleg erfassen."
        )
        return redirect("home")
    return render(request, "welcome.html", {"form": f, "profile": profile})


def sign_in(request):
    if request.user.is_authenticated:
        return redirect("home")
    if not User.objects.exists():
        return redirect("setup")
    if settings.DEMO and request.method == "GET":
        login(request, User.objects.get(username="Beispiel"))
        return redirect("home")
    f = AuthenticationForm(request, data=request.POST or None)
    if request.method == "POST":
        key = "access-failures"
        if cache.get(key, 0) >= 8:
            return render(request, "welcome.html", {"locked": True}, status=429)
        if f.is_valid():
            cache.delete(key)
            login(request, f.get_user())
            return redirect("home")
        cache.set(key, cache.get(key, 0) + 1, 120)
    return render(request, "welcome.html", {"form": f})


@require_POST
def sign_out(request):
    logout(request)
    return redirect("login")


def inbox():
    return Document.objects.defer("content").filter(entry=None, hidden=False).order_by("-added")


def missing(e):
    return not e.proof and not e.documents.all()


def reporting_period(request, today, items):
    yr = number(request.GET.get("jahr"), today.year)
    if not 2000 <= yr <= 2099:
        raise Http404
    years = {today.year, today.year - 1, yr}
    for e in items:
        years.add(e.day.year)
        years.update(p.day.year for p in e.active_payments)
    return yr, sorted(years, reverse=True)


def chart(months, year, today):
    maximum = max(max(m.income, m.cost) for m in months.values())
    # Keep cent precision even for a very small amount. Round only the axis.
    step = max(1, (maximum + 3) // 4)
    unit = 10 ** (len(str(step)) - 1)
    step = next(n * unit for n in (1, 2, 3, 4, 5, 6, 8, 10) if n * unit >= step)
    labels = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]
    bars = []
    for i, t in months.items():
        bars.append(
            {
                "date": date(year, i, 1),
                "label": labels[i - 1],
                "future": (year, i) > (today.year, today.month),
                "income": t.income,
                "cost": t.cost,
                "profit": t.profit,
                "in_height": f"{25 * t.income / step:.5f}",
                "out_height": f"{25 * t.cost / step:.5f}",
            }
        )
    return bars, [amount(i * step).removesuffix(",00") for i in range(4, -1, -1)]


def home(request):
    today = timezone.localdate()
    active = list(entries().filter(void=False))
    year, years = reporting_period(request, today, active)
    result = report(active, year)
    euer_data = euer_report(year, items=active)
    bars, ticks = chart(result["months"], year, today)
    open_items = sorted(
        [e for e in active if e.remaining], key=lambda e: (e.due or date.max, e.day)
    )
    pending = list(inbox())
    no_proof = [e for e in active if missing(e)]
    recurring = repeated(active, today.strftime("%Y-%m"))
    profile = Business.objects.get()
    return render(
        request,
        "home.html",
        {
            "nav": "home",
            "profile": profile,
            "year": year,
            "years": years,
            "bars": bars,
            "ticks": ticks,
            "sums": result["sums"],
            "euer": euer_data,
            "has_payments": bool(result["lines"]) or bool(euer_data["afa_cents"]),
            "has_cash_payments": bool(result["lines"]),
            "incoming": sum(e.remaining for e in open_items if e.income),
            "outgoing": sum(e.remaining for e in open_items if not e.income),
            "overdue": sum(bool(e.due and e.due < today) for e in open_items),
            "open_items": open_items,
            "pending": pending,
            "no_proof": no_proof,
            "recurring": recurring,
            "count": len(no_proof) + len(recurring) + len(pending),
            "safety": backup.status(verify_hash=False) if request.user.is_staff else None,
            "reminder": profile.pension != "done" and profile.remind and profile.remind <= today,
            "recent": sorted(active, key=lambda e: (e.created, e.pk), reverse=True)[:5],
        },
    )


def lookup(items, pending, q):
    def matches(e):
        values = [
            e.partner,
            e.title,
            e.reference,
            e.category_name,
            e.note,
            e.proof,
            amount(e.cents),
            amount(e.cents).replace(".", ""),
            e.day.isoformat(),
            e.service_day.isoformat() if e.service_day else "",
        ]
        values += [d.name for d in e.documents.all()] + [amount(p.cents) for p in e.active_payments]
        return any(q.casefold() in v.casefold() for v in values)

    items = [e for e in items if matches(e)]
    pending = [d for d in pending if q.casefold() in d.name.casefold()]
    return items, pending


@require_POST
def quick_search(request):
    q = request.POST.get("q", "").strip()[:120]
    if not q:
        return JsonResponse({"count": 0, "results": []})
    items, pending = lookup(entries(), inbox(), q)
    results = [
        {"label": d.name, "detail": "Belegeingang", "url": reverse("assign", args=[d.pk])}
        for d in pending[:5]
    ]
    for e in items[: 5 - len(results)]:
        results.append(
            {
                "label": e.title,
                "detail": f"{e.day:%d.%m.%Y} · {e.partner or e.category_name} · {e.state}",
                "url": reverse("detail", args=[e.pk]),
            }
        )
    return JsonResponse({"count": len(items) + len(pending), "results": results})


def journal(request, outstanding=False):
    items = list(entries())
    q = request.GET.get("q", "").strip()[:120]
    tag = request.GET.get("filter", "all")
    if tag == "due" and not outstanding:
        items = repeated(items, timezone.localdate().strftime("%Y-%m"))
    if outstanding:
        items = sorted(
            [e for e in items if not e.void and e.remaining],
            key=lambda e: (e.due or date.max, e.day),
        )
        tag = "all"
    pending = list(inbox()) if tag in ["all", "inbox"] and not outstanding else []
    if q:
        items, pending = lookup(items, pending, q)
    if tag == "inbox":
        items = []
    elif tag in (
        "missing",
        "missing_income",
        "missing_cost",
        "missing_private",
        "missing_new",
        "missing_removed",
    ):
        items = [e for e in items if not e.void and missing(e)]
        if tag in ("missing_new", "missing_removed"):
            previously_proven = set(
                Audit.objects.filter(entry_id__in=[e.pk for e in items])
                .exclude(snapshot__originals=[], snapshot__entry__proof="")
                .values_list("entry_id", flat=True)
            )
            items = [e for e in items if (e.pk in previously_proven) == (tag == "missing_removed")]
        elif tag == "missing_private":
            items = [e for e in items if e.kind in ("deposit", "draw")]
        elif tag != "missing":
            items = [e for e in items if e.kind == tag.removeprefix("missing_")]
    elif tag == "templates":
        items = [e for e in items if not e.void and e.monthly]
    elif tag in ("cost", "income"):
        items = [e for e in items if e.kind == tag and not e.void]
    return render(
        request,
        "journal.html",
        {
            "nav": "open"
            if outstanding
            else "templates"
            if tag in ("templates", "due")
            else "journal",
            "items": items,
            "pending": pending,
            "tag": tag,
            "q": q,
            "outstanding": outstanding,
            "incoming": sum(e.remaining for e in items if e.income),
            "outgoing": sum(e.remaining for e in items if not e.income),
        },
    )


def upload(request):
    target = number(request.GET.get("entry"))
    if request.method == "POST":
        try:
            with transaction.atomic():
                obj = get_object_or_404(Entry, pk=target, void=False) if target else None
                doc, new = store_file(request.FILES.get("file"), request.user, obj)
                if new and obj:
                    obj.revision += 1
                    obj.save(update_fields=["revision"])
                    record(request.user, "Original ergänzt", obj)
            if not new:
                messages.warning(
                    request, "Dieses Original ist bereits gespeichert. Keine zweite Kopie angelegt."
                )
            else:
                messages.success(request, "Original gespeichert.")
            if doc.entry_id:
                return redirect("detail", pk=doc.entry_id)
            if request.POST.get("action") == "later":
                return redirect("journal")
            return redirect("assign", pk=doc.pk)
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
    return render(request, "upload.html", {"nav": "journal", "target": target})


def original(request, pk, image=False):
    doc = get_object_or_404(Document, pk=pk)
    if doc.hidden:
        staff(request)
    if hashlib.sha256(doc.content).hexdigest() != doc.digest:
        return HttpResponse("Prüfsumme stimmt nicht. Bitte Sicherung überprüfen.", status=409)
    if image:
        if not doc.mime.startswith("image/"):
            raise Http404
        return HttpResponse(preview(doc.content), content_type="image/jpeg")
    import io

    return FileResponse(
        io.BytesIO(doc.content),
        as_attachment=True,
        filename=doc.name,
        content_type="application/octet-stream",
    )


def assign(request, pk):
    with transaction.atomic():
        doc = get_object_or_404(Document.objects.defer("content"), pk=pk)
        if doc.hidden:
            staff(request)
        if doc.entry_id:
            return redirect("detail", pk=doc.entry_id)
        if request.method == "POST":
            if request.POST.get("action") == "hide":
                staff(request)
                doc.hidden = not doc.hidden
                doc.save(update_fields=["hidden"])
                record(request.user, "Eingang geändert", data={"id": pk, "hidden": doc.hidden})
                return redirect("journal")
            entry = get_object_or_404(Entry, pk=number(request.POST.get("entry")), void=False)
            doc.entry = entry
            doc.hidden = False
            doc.save(update_fields=["entry", "hidden"])
            entry.revision += 1
            entry.save(update_fields=["revision"])
            record(request.user, "Beleg zugeordnet", entry)
            return redirect("detail", pk=entry.pk)
    return render(
        request,
        "assign.html",
        {
            "nav": "journal",
            "doc": doc,
            "items": Entry.objects.filter(void=False).order_by("-day", "-id"),
        },
    )


@require_POST
@transaction.atomic
def unlink_document(request, pk):
    staff(request)
    doc = get_object_or_404(
        Document.objects.defer("content"), pk=pk, entry_id=number(request.POST.get("entry"))
    )
    item = doc.entry
    reason = request.POST.get("reason", "").strip()
    if not reason or len(reason) > 300 or item.revision != number(request.POST.get("revision")):
        messages.error(request, "Bitte aktuellen Stand und Begründung prüfen.")
        return redirect("detail", pk=item.pk)
    doc.entry = None
    doc.save(update_fields=["entry"])
    item.revision += 1
    item.save(update_fields=["revision"])
    record(request.user, f"Original {doc.pk} zurück im Eingang", item, reason)
    messages.success(request, "Zuordnung aufgehoben. Das Original bleibt erhalten.")
    return redirect("assign", pk=doc.pk)


@require_POST
def extract_receipt(request):
    uploaded = request.FILES.get("file")
    if not uploaded:
        return JsonResponse({"ok": False, "warning": "Keine Datei ausgewählt."}, status=400)
    if uploaded.size > 12 * 1024 * 1024:
        return JsonResponse({"ok": False, "warning": "Datei ist größer als 12 MB."}, status=400)
    result = extract_receipt_data(uploaded.read(), uploaded.name)
    return JsonResponse(result)


def edit(request, pk=None):
    if pk:
        staff(request)
    obj = get_object_or_404(Entry, pk=pk, void=False) if pk else None
    doc_id = number(request.GET.get("doc")) if not pk else 0
    doc = get_object_or_404(Document.objects.defer("content"), pk=doc_id) if doc_id else None
    if doc and doc.hidden:
        staff(request)
    if doc and doc.entry_id:
        return redirect("detail", pk=doc.entry_id)
    copy_id = number(request.GET.get("copy")) if not pk else 0
    source = get_object_or_404(Entry, pk=copy_id, void=False) if copy_id else None
    today = timezone.localdate()
    monthly = source and source.monthly and "monat" in request.GET
    initial = {
        "key_id": uuid.uuid4(),
        "revision_id": obj.revision if obj else 0,
        "day": today,
        "account": Business.objects.get().account,
        "kind": "cost",
        "category": "rent",
        "paid_on": today,
    }
    extracted = None
    if obj or source:
        origin = obj or source
        initial.update(kind=origin.kind, category=origin.category, amount=amount(origin.cents))
        if obj:
            initial["day"] = origin.day
        else:
            initial.update(
                partner=origin.partner, title=origin.title, percent=origin.percent, note=origin.note
            )
    elif request.GET.get("art") == "income":
        initial.update(kind="income", category="course")
    elif doc and request.method == "GET":
        doc_full = Document.objects.only("content", "name").get(pk=doc.pk)
        extracted = extract_receipt_data(bytes(doc_full.content), doc_full.name)
        ext_fields = extracted.get("fields") or {}
        if ext_fields.get("kind") in CATEGORIES:
            initial["kind"] = ext_fields["kind"]
        if ext_fields.get("category") in CATEGORIES.get(initial["kind"], {}):
            initial["category"] = ext_fields["category"]
        for key in ("amount", "partner", "title", "reference"):
            if ext_fields.get(key):
                initial[key] = ext_fields[key]
        for key in ("day", "service_day", "due"):
            if ext_fields.get(key):
                with contextlib.suppress(ValueError):
                    initial[key] = date.fromisoformat(ext_fields[key])
    form = EntryForm(request.POST or None, initial=initial, instance=obj)
    duplicate = None
    if request.method == "POST" and form.is_valid():
        c = form.cleaned_data
        try:
            with transaction.atomic():
                if pk:
                    current = get_object_or_404(Entry, pk=pk)
                    if c["revision_id"] != current.revision or current.void:
                        raise ValidationError(
                            "Der Vorgang wurde inzwischen geändert. Bitte neu öffnen."
                        )
                    if current.active_payments and (
                        current.kind != c["kind"] or current.cents - current.remaining > c["amount"]
                    ):
                        raise ValidationError("Bitte zuerst die betroffenen Zahlungen korrigieren.")
                    obj.revision = current.revision + 1
                else:
                    previous = Entry.objects.filter(key=c["key_id"]).first()
                    if previous:
                        return redirect("detail", pk=previous.pk)
                    if doc_id:
                        doc = get_object_or_404(Document.objects.defer("content"), pk=doc_id)
                        if doc.entry_id:
                            return redirect("detail", pk=doc.entry_id)
                    similar = Entry.objects.filter(
                        void=False, kind=c["kind"], partner__iexact=c["partner"]
                    )
                    duplicate = similar.filter(day=c["day"], cents=c["amount"]).first()
                    if c["reference"]:
                        duplicate = (
                            similar.filter(reference__iexact=c["reference"]).first() or duplicate
                        )
                    if duplicate and not c["confirm"]:
                        raise ValidationError(
                            "Ähnlicher Vorgang gefunden. Bitte vergleichen und nur bei Bedarf zusätzlich anlegen."
                        )
                item = form.save(commit=False)
                item.cents = c["amount"]
                if not pk:
                    item.key = c["key_id"]
                if monthly:
                    item.period = today.strftime("%Y-%m")
                    item.source = source
                    other = Entry.objects.filter(
                        source=source, period=item.period, void=False
                    ).first()
                    if other:
                        return redirect("detail", pk=other.pk)
                item.save()
                if doc:
                    doc.entry = item
                    doc.hidden = False
                    doc.save(update_fields=["entry", "hidden"])
                elif not pk and request.FILES.get("file"):
                    uploaded_doc, is_new = store_file(request.FILES.get("file"), request.user, item)
                    if not is_new and uploaded_doc.entry_id is None:
                        uploaded_doc.entry = item
                        uploaded_doc.hidden = False
                        uploaded_doc.save(update_fields=["entry", "hidden"])
                    elif not is_new and uploaded_doc.entry_id != item.pk:
                        messages.warning(
                            request,
                            f"Diese Datei war bereits bei Vorgang #{uploaded_doc.entry_id} hinterlegt und wurde nicht doppelt gespeichert.",
                        )
                if c.get("pay_now"):
                    pay(item, item.cents, c["paid_on"], c["account"], uuid.uuid4())
                record(request.user, "Korrigiert" if pk else "Erfasst", item, c.get("reason", ""))
            messages.success(request, "Änderung protokolliert." if pk else "Vorgang gespeichert.")
            return redirect("detail", pk=item.pk)
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(
        request,
        "edit.html",
        {
            "nav": "journal",
            "form": form,
            "obj": obj,
            "doc": doc,
            "duplicate": duplicate,
            "categories": CATEGORIES,
            "standard_categories": STANDARD_CATEGORIES,
            "extended_categories": EXTENDED_CATEGORIES,
            "euer_meta": EUER_CATEGORY_META,
            "monthly": monthly,
            "extracted": extracted,
        },
    )


def detail(request, pk):
    entry = get_object_or_404(entries(), pk=pk)
    form = PaymentForm(
        request.POST or None,
        initial={
            "key": uuid.uuid4(),
            "revision": entry.revision,
            "amount": amount(entry.remaining),
            "account": Business.objects.get().account,
        },
    )
    if request.method == "POST" and form.is_valid():
        c = form.cleaned_data
        try:
            with transaction.atomic():
                item = get_object_or_404(Entry, pk=pk)
                if Payment.objects.filter(key=c["key"]).exists():
                    return redirect("detail", pk=pk)
                if c["revision"] != item.revision:
                    raise ValidationError("Der Stand hat sich geändert. Bitte die Seite neu laden.")
                pay(item, c["amount"], c["day"], c["account"], c["key"])
                item.revision += 1
                item.save(update_fields=["revision"])
                record(request.user, "Zahlung erfasst", item)
            messages.success(request, "Zahlung erfasst und Jahresübersicht aktualisiert.")
            return redirect("detail", pk=pk)
        except ValidationError as exc:
            form.add_error(None, exc)
    return render(
        request,
        "detail.html",
        {
            "nav": "journal",
            "e": entry,
            "form": form,
            "changes": entry.changes.select_related("actor").order_by("-id"),
            "linked_invoice": Invoice.objects.filter(entry=entry).first(),
            "linked_asset": Asset.objects.filter(entry=entry, void=False).first(),
            "refund_form": RefundForm(
                initial={
                    "amount": amount(entry.cents - entry.remaining),
                    "day": timezone.localdate(),
                    "account": Business.objects.get().account,
                }
            )
            if not entry.void and entry.kind in ("income", "cost") and entry.cents > entry.remaining
            else None,
        },
    )


@require_POST
@transaction.atomic
def cancel(request, pk):
    staff(request)
    item = get_object_or_404(Entry, pk=pk)
    reason = request.POST.get("reason", "").strip()
    if (
        not reason
        or len(reason) > 300
        or item.void
        or item.revision != number(request.POST.get("revision"))
    ):
        messages.error(request, "Bitte aktuellen Stand und Begründung prüfen.")
        return redirect("detail", pk=pk)
    if request.POST.get("payment"):
        payment = get_object_or_404(
            Payment, pk=number(request.POST["payment"]), entry=item, void=False
        )
        payment.void = True
        payment.save(update_fields=["void"])
        action = "Fehlzahlung storniert"
    else:
        if item.active_payments:
            messages.error(
                request,
                "Zuerst fehlerhafte Zahlungen einzeln stornieren. Reale Rückzahlungen sind gesonderte Vorgänge.",
            )
            return redirect("detail", pk=pk)
        action = "Vorgang storniert"
        item.void = True
    item.revision += 1
    item.save(update_fields=["revision", "void"])
    record(request.user, action, item, reason)
    return redirect("detail", pk=pk)


def year(request):
    today = timezone.localdate()
    items = list(entries().filter(void=False))
    yr, years = reporting_period(request, today, items)
    result = report(items, yr)
    has_payments = bool(result["lines"])
    month = number(request.GET.get("monat"))
    if month > 12:
        raise Http404
    if 1 <= month <= 12:
        result["lines"] = [row for row in result["lines"] if row[1].day.month == month]
    review = []
    for i, totals in result["months"].items():
        if (yr, i) > (today.year, today.month):
            break
        group = [e for e in items if (e.day.year, e.day.month) == (yr, i)]
        review.append(
            (
                date(yr, i, 1),
                totals,
                sum(missing(e) for e in group),
                sum(bool(e.remaining) for e in group),
            )
        )
    euer_data = euer_report(yr, items=items)
    vat_check = kleinunternehmer_check(yr, items=items)
    checklist = year_checklist(yr, items=items)
    snapshots = list(YearSnapshot.objects.filter(year=yr).select_related("actor"))
    latest_snapshot = snapshots[0] if snapshots else None
    snapshot_changed = bool(
        latest_snapshot and latest_snapshot.fingerprint != euer_data["fingerprint"]
    )
    return render(
        request,
        "year.html",
        dict(
            nav="year",
            year=yr,
            years=years,
            has_payments=has_payments,
            selected_month=date(yr, month, 1) if month else None,
            month=month,
            review=review[::-1],
            prev=report(items, yr - 1)["sums"],
            euer=euer_data,
            vat_check=vat_check,
            checklist=checklist,
            snapshots=snapshots,
            latest_snapshot=latest_snapshot,
            snapshot_changed=snapshot_changed,
            **result,
        ),
    )


def safe_cell(value):
    text = str(value)
    return (
        "'" + text
        if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n"))
        else text
    )


def export(request, yr):
    staff(request)
    if not 2000 <= yr <= 2099:
        raise Http404
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="Mamrelia-Zahlungen-{yr}.csv"'
    response.write("\ufeff")
    out = csv.writer(response, delimiter=";", quoting=csv.QUOTE_ALL)
    out.writerow(
        [
            "Vorgang",
            "Zahlung",
            "Zahlungsdatum",
            "Belegdatum",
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
            "Leistungsdatum",
        ]
    )
    for e, p, _value, effects in report(entries(), yr)["lines"]:
        out.writerow(
            [
                e.pk,
                p.pk,
                p.day,
                e.day,
                safe_cell(e.title),
                safe_cell(e.partner),
                safe_cell(e.reference),
                e.get_kind_display(),
                e.category_name,
                p.get_account_display(),
                amount(p.cents),
                *[amount(effects.get(k, 0)) for k in ("income", "cost", "deposit", "draw")],
                ", ".join(d.digest for d in e.documents.all()),
                e.service_day,
            ]
        )
    return response


def preferences(request):
    user = request.user
    action = request.POST.get("action")
    tax_profile_obj = get_tax_profile()
    profile = ProfileForm(
        request.POST if action == "profile" else None, instance=Business.objects.get()
    )
    tax_form = TaxProfileForm(
        request.POST if action == "tax_profile" else None, instance=tax_profile_obj
    )
    account = AccountForm(request.POST if action == "account" else None)
    pwd = PasswordChangeForm(user, request.POST if action == "password" else None)
    if request.method == "POST":
        if action != "password":
            staff(request)
        if action == "profile" and profile.is_valid():
            with transaction.atomic():
                profile.save()
                record(user, "Betriebsdaten geändert", data=Business.objects.values().get())
            messages.success(request, "Einstellungen gespeichert.")
            return redirect("prefs")
        if action == "tax_profile" and tax_form.is_valid():
            with transaction.atomic():
                tp = tax_form.save()
                record(
                    user,
                    "Steuer- & Rechnungsprofil geändert",
                    data={"vat_status": tp.vat_status, "invoice_prefix": tp.invoice_prefix},
                )
            messages.success(request, "Steuer- und Rechnungsprofil gespeichert.")
            return redirect("/einstellungen/#steuerprofil")
        if action == "account" and not settings.DEMO and account.is_valid():
            with transaction.atomic():
                if User.objects.filter(is_active=True).count() >= 2:
                    raise PermissionDenied
                extra = account.save()
                record(user, "Zweites Konto eingerichtet", data={"user": extra.pk})
            messages.success(request, "Zweites Konto eingerichtet.")
            return redirect("prefs")
        if action == "password" and not settings.DEMO and pwd.is_valid():
            with transaction.atomic():
                pwd.save()
                record(user, "Passwort geändert", data={"user": user.pk})
            update_session_auth_hash(request, user)
            messages.success(request, "Passwort geändert.")
            return redirect("prefs")
    return render(
        request,
        "prefs.html",
        {
            "nav": "prefs",
            "profile": profile,
            "tax_form": tax_form,
            "account": account,
            "pwd": pwd,
            "safety": backup.status() if user.is_staff else None,
            "keypath": settings.KEYFILE,
            "folder": settings.BACKUPS,
            "users": User.objects.filter(is_active=True).order_by("pk"),
            "hidden": Document.objects.filter(hidden=True).defer("content"),
        },
    )


@require_POST
def save_backup(request):
    staff(request)
    try:
        if request.POST.get("action") == "probe":
            backup.probe()
            messages.success(
                request, "Rückspielprobe in einem eigenen temporären Ordner erfolgreich."
            )
            return redirect("prefs")
        path = backup.create()
    except backup.FAILURES as exc:
        messages.error(request, backup.message(exc))
    else:
        messages.success(request, f"Sicherung erfolgreich entschlüsselt und geprüft. {path.name}")
    return redirect("/einstellungen/#backup")
