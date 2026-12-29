"""Views for assets/AfA, economic refunds, year closing, ZIP export, and live tax calculator."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .domain import entries, record
from .euer import (
    asset_schedule,
    build_year_export_zip,
    close_year,
    create_economic_refund,
    euer_report,
)
from .forms_extra import AssetDisposalForm, AssetForm, RefundForm
from .income_tax import ForecastInput, compute_household_forecast, tariff_json_for_year
from .models import Asset, Entry


def _staff(request):
    if not request.user.is_staff:
        raise PermissionDenied


def assets(request):
    today = timezone.localdate()
    initial = {"purchase_day": today, "business_percent": 100, "useful_years": 3}
    entry_id = request.GET.get("entry")
    if entry_id and entry_id.isdigit():
        linked = Entry.objects.filter(
            pk=int(entry_id), void=False, kind="cost", asset__isnull=True
        ).first()
        if linked:
            from .templatetags.ui import amount

            initial.update(
                name=linked.title,
                purchase_day=linked.day,
                cost_eur=amount(linked.cents),
                business_percent=linked.percent,
                entry=linked.pk,
                method="gwg" if linked.cents <= 80000 else "linear",
                useful_years=1 if linked.cents <= 80000 else 3,
            )

    form = AssetForm(request.POST or None, initial=initial)
    if request.method == "POST":
        _staff(request)
        if form.is_valid():
            with transaction.atomic():
                asset = form.save()
                record(
                    request.user,
                    "Anlage erfasst",
                    asset.entry if asset.entry_id else None,
                    data={
                        "asset_id": asset.pk,
                        "name": asset.name,
                        "cost_cents": asset.cost_cents,
                        "method": asset.method,
                        "useful_years": asset.useful_years,
                    },
                )
            messages.success(request, f"Anlage „{asset.name}“ gespeichert.")
            return redirect("asset_detail", pk=asset.pk)

    all_assets = list(Asset.objects.filter(void=False).select_related("entry"))
    rows = []
    total_afa_this_year = 0
    total_book_this_year = 0
    for a in all_assets:
        sched = asset_schedule(a)
        cur = sched.get(today.year, {"afa": 0, "end_book": 0})
        total_afa_this_year += cur["afa"]
        total_book_this_year += cur["end_book"]
        rows.append({"asset": a, "afa_this_year": cur["afa"], "end_book": cur["end_book"]})

    return render(
        request,
        "assets.html",
        {
            "nav": "assets",
            "form": form,
            "rows": rows,
            "year": today.year,
            "total_afa": total_afa_this_year,
            "total_book": total_book_this_year,
        },
    )


def asset_detail(request, pk):
    asset = get_object_or_404(Asset.objects.select_related("entry"), pk=pk)
    sched = asset_schedule(asset)
    disposal_form = AssetDisposalForm(request.POST or None)
    if request.method == "POST":
        _staff(request)
        action = request.POST.get("action")
        if (
            action == "dispose"
            and not asset.void
            and not asset.disposal_day
            and disposal_form.is_valid()
        ):
            d = disposal_form.cleaned_data
            if d["disposal_day"] < asset.purchase_day:
                disposal_form.add_error(
                    "disposal_day", "Abgangsdatum darf nicht vor dem Anschaffungsdatum liegen."
                )
            else:
                with transaction.atomic():
                    asset.disposal_day = d["disposal_day"]
                    asset.disposal_cents = d["disposal_eur"] or 0
                    asset.save(update_fields=["disposal_day", "disposal_cents"])
                    record(
                        request.user,
                        "Anlagenabgang erfasst",
                        data={
                            "asset_id": asset.pk,
                            "disposal_day": asset.disposal_day.isoformat(),
                            "disposal_cents": asset.disposal_cents,
                        },
                    )
                messages.success(request, "Anlagenabgang gespeichert.")
                return redirect("asset_detail", pk=asset.pk)
        elif action == "void" and not asset.void:
            with transaction.atomic():
                old_entry_id = asset.entry_id
                asset.void = True
                asset.entry = None
                asset.save(update_fields=["void", "entry"])
                record(
                    request.user,
                    "Anlage storniert",
                    data={"asset_id": asset.pk, "released_entry_id": old_entry_id},
                )
            messages.success(request, "Anlage storniert.")
            return redirect("assets")

    return render(
        request,
        "asset_detail.html",
        {
            "nav": "assets",
            "asset": asset,
            "schedule": sorted(sched.items()),
            "disposal_form": disposal_form,
        },
    )


@require_POST
def refund(request, pk):
    _staff(request)
    form = RefundForm(request.POST)
    if form.is_valid():
        c = form.cleaned_data
        try:
            item = create_economic_refund(
                pk, request.user, c["amount"], c["day"], c["account"], c["reason"]
            )
            messages.success(
                request,
                f"Wirtschaftliche Erstattung als eigener Vorgang #{item.pk} im Jahr {c['day'].year} erfasst.",
            )
            return redirect("detail", pk=item.pk)
        except ValidationError as exc:
            messages.error(request, exc.messages[0])
    else:
        first_err = next(iter(form.errors.values()))[0]
        messages.error(request, first_err)
    return redirect("detail", pk=pk)


@require_POST
def year_close(request, yr):
    _staff(request)
    if not 2000 <= yr <= 2099:
        raise Http404
    note = request.POST.get("note", "").strip()
    try:
        snap = close_year(yr, request.user, note=note)
        messages.success(request, f"Jahresabschluss {yr} (Version {snap.version}) festgeschrieben.")
    except ValidationError as exc:
        messages.warning(request, exc.messages[0])
    return redirect(f"/jahr/?jahr={yr}#abschluss")


def year_export_zip(request, yr):
    _staff(request)
    if not 2000 <= yr <= 2099:
        raise Http404
    try:
        zip_bytes = build_year_export_zip(yr)
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
        return redirect(f"/jahr/?jahr={yr}")
    response = HttpResponse(zip_bytes, content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="Mamrelia-Steuerpaket-{yr}.zip"'
    return response


def tax_forecast(request):
    """Stateless live income tax info calculator (§ 32a EStG) — stores nothing in DB."""
    _staff(request)
    today = timezone.localdate()
    raw_yr = request.GET.get("jahr")
    yr = int(raw_yr) if raw_yr and raw_yr.isascii() and raw_yr.isdigit() else today.year
    if not 2000 <= yr <= 2099:
        raise Http404

    all_items = list(entries().filter(void=False))
    years = {today.year, today.year - 1, yr}
    for e in all_items:
        years.add(e.day.year)
        years.update(p.day.year for p in e.active_payments)
    years = sorted(years, reverse=True)

    euer_data = euer_report(yr, items=all_items)
    calc = compute_household_forecast(ForecastInput(year=yr), euer_data["profit_cents"])
    tariff_data = tariff_json_for_year(yr)
    tariff_data["euer_profit_cents"] = euer_data["profit_cents"]
    return render(
        request,
        "tax_forecast.html",
        {
            "nav": "tax_forecast",
            "year": yr,
            "years": years,
            "calc": calc,
            "tariff_data": tariff_data,
        },
    )
