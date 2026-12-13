import hashlib
import io
import json
import re
import warnings
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from defusedxml.ElementTree import fromstring
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone
from PIL import Image, ImageOps

from .models import Audit, Document, Entry, Payment


def entries():
    return Entry.objects.prefetch_related(
        "payments", Prefetch("documents", queryset=Document.objects.defer("content"))
    ).order_by("-day", "-id")


def audit_hash(previous, when, actor, entry, action, reason, snapshot):
    values = [previous, when, actor, entry, action, reason, snapshot]
    return hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()


def record(user, action, entry=None, reason="", data=None):
    if not transaction.get_connection().in_atomic_block:
        raise RuntimeError("Historie benötigt eine Transaktion")
    prev = Audit.objects.order_by("-pk").values_list("digest", flat=True).first() or ""
    if entry:
        data = {
            "version": 2,
            "entry": Entry.objects.values().get(pk=entry.pk),
            "payments": list(Payment.objects.filter(entry=entry).order_by("id").values()),
            "originals": list(
                Document.objects.filter(entry=entry).values_list("digest", flat=True)
            ),
        }
    snapshot = json.loads(json.dumps(data or {}, default=str))
    when = timezone.now()
    obj = entry.pk if entry else None
    digest = audit_hash(prev, when.isoformat(), user.pk, obj, action, reason, snapshot)
    Audit.objects.create(
        actor=user,
        created=when,
        action=action,
        entry=entry,
        reason=reason,
        snapshot=snapshot,
        previous=prev,
        digest=digest,
    )


def euro_input(raw):
    s = str(raw or "").strip()
    if not re.fullmatch(r"(?:[0-9]{1,9}|[0-9]{1,3}(?:\.[0-9]{3}){1,2})(?:,[0-9]{1,2})?", s):
        if not re.fullmatch(r"[0-9]{1,9}\.[0-9]{1,2}", s):
            raise ValidationError("Bitte einen positiven Betrag wie 125,50 eingeben.")
        s = s.replace(".", ",")
    whole, _, fraction = s.replace(".", "").partition(",")
    cents = int(whole) * 100 + int(fraction.ljust(2, "0"))
    if not cents:
        raise ValidationError("Der Betrag muss größer als null sein.")
    return cents


def check_day(day):
    if not date(2000, 1, 1) <= day <= timezone.localdate():
        raise ValidationError("Das Zahlungsdatum muss zwischen 01.01.2000 und heute liegen.")


def pay(entry, cents, day, account, key):
    check_day(day)
    if entry.void or not 0 < cents <= entry.remaining:
        raise ValidationError("Die Zahlung übersteigt den noch offenen Betrag.")
    if entry.kind in ("deposit", "draw") and account == "private":
        raise ValidationError(
            "Bitte für Einlage oder Entnahme das betriebliche Gegenkonto auswählen."
        )
    return Payment.objects.create(entry=entry, cents=cents, day=day, account=account, key=key)


@dataclass
class Totals:
    income: int = 0
    cost: int = 0
    deposit: int = 0
    draw: int = 0

    @property
    def profit(self):
        return self.income - self.cost

    def add(self, kind, value):
        setattr(self, kind, getattr(self, kind) + value)


def report(items, year):
    """Round the cumulative deductible amount once per entry, including prior years."""
    sums = Totals()
    lines = []
    groups = {}
    months = {i: Totals() for i in range(1, 13)}
    for entry in items:
        if entry.void:
            continue
        paid = allocated = 0
        for p in sorted(entry.active_payments, key=lambda p: (p.day, p.pk)):
            paid += p.cents
            portion = (paid * entry.percent + 50) // 100
            value = portion - allocated
            allocated = portion
            if p.day.year != year:
                continue
            effects = {entry.kind: value}
            if entry.kind in ("income", "cost"):
                if p.account == "private":
                    effects["draw" if entry.income else "deposit"] = value
                elif entry.kind == "cost" and p.cents != value:
                    effects["draw"] = p.cents - value
            for kind, n in effects.items():
                sums.add(kind, n)
                months[p.day.month].add(kind, n)
            groups[entry.category_name] = groups.get(entry.category_name, 0) + value
            lines.append((entry, p, value, effects))
    lines.sort(key=lambda x: (x[1].day, x[1].pk), reverse=True)
    return {"sums": sums, "lines": lines, "groups": sorted(groups.items()), "months": months}


def repeated(items, month):
    existing = {(e.source_id, e.period) for e in items if not e.void}
    return [
        e
        for e in items
        if e.monthly
        and not e.void
        and e.day.strftime("%Y-%m") < month
        and (e.pk, month) not in existing
    ]


def checked_image(data):
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)
        im = Image.open(io.BytesIO(data), formats=["JPEG", "PNG"])
        if im.width * im.height > 30000000 or getattr(im, "n_frames", 1) > 1:
            raise ValueError()
        im.load()
        return im


def preview(data):
    im = ImageOps.exif_transpose(checked_image(data))
    im.thumbnail((1200, 1600))
    out = io.BytesIO()
    im.convert("RGB").save(out, "JPEG", quality=86)
    return out.getvalue()


def store_file(file, user, entry=None):
    if not file or file.size > 12 * 1024 * 1024 or file.size < 1:
        raise ValidationError("Bitte eine Datei mit maximal 12 MB auswählen.")
    data = file.read()
    digest = hashlib.sha256(data).hexdigest()
    old = Document.objects.defer("content").filter(digest=digest).first()
    if old:
        return old, False
    suffix = Path(file.name).suffix.lower()
    try:
        if suffix in (".jpg", ".jpeg", ".png"):
            im = checked_image(data)
            if im.format != ("PNG" if suffix == ".png" else "JPEG"):
                raise ValueError()
            mime = Image.MIME[im.format]
        elif suffix == ".pdf" and data.startswith(b"%PDF-") and b"%%EOF" in data[-2048:]:
            # Only handle as opaque attachment. Do not execute or render PDF content.
            mime = "application/pdf"
        elif suffix == ".xml" and len(data) <= 4 * 1024 * 1024:
            fromstring(data, forbid_dtd=True)
            mime = "application/xml"
        else:
            raise ValueError()
    except Exception as exc:
        raise ValidationError(
            "Datei nicht lesbar. Unterstützt werden JPG, PNG, PDF und XML bis 4 MB ohne DTD."
        ) from exc
    name = re.sub(r"[^\w .()\-]", "_", Path(file.name).stem)[:135] + suffix
    doc = Document.objects.create(name=name, content=data, digest=digest, mime=mime, entry=entry)
    record(user, "Original gespeichert", data={"digest": digest, "name": name, "id": doc.pk})
    return doc, True
