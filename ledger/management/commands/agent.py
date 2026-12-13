"""Audited JSON CLI interface for external local agents (e.g. Hermes Agent).

Never write raw SQL to mamrelia.sqlite3 — all mutations must go through this command
so revision numbers, validation rules, SQLite triggers, and the SHA-256 audit chain stay intact.
"""

import json
import uuid
from datetime import date

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from ledger.domain import check_day, entries, euro_input, pay, record
from ledger.euer import euer_report
from ledger.invoicing import kleinunternehmer_check
from ledger.models import ACCOUNTS, CATEGORIES, EUER_CATEGORY_META, Entry


def _get_or_create_actor(username):
    name = (username or "hermes").strip()[:40] or "hermes"
    user = User.objects.filter(username=name).first()
    if user:
        return user
    # Non-login bot account so every agent edit is clearly attributable in the Audit trail.
    user = User(username=name, is_active=False, is_staff=False)
    user.set_unusable_password()
    user.save()
    return user


def _serialize_entry(e):
    meta = EUER_CATEGORY_META.get(e.category, {})
    return {
        "id": e.pk,
        "revision": e.revision,
        "kind": e.kind,
        "title": e.title,
        "partner": e.partner,
        "reference": e.reference,
        "day": e.day.isoformat(),
        "service_day": e.service_day.isoformat() if e.service_day else None,
        "due": e.due.isoformat() if e.due else None,
        "cents": e.cents,
        "remaining_cents": e.remaining,
        "state": e.state,
        "category": e.category,
        "category_name": e.category_name,
        "euer_kz": meta.get("kz", ""),
        "euer_row": meta.get("row", ""),
        "percent": e.percent,
        "note": e.note,
        "proof": e.proof,
        "has_proof": bool(e.proof or e.documents.all()),
        "void": e.void,
        "payments": [
            {
                "id": p.pk,
                "day": p.day.isoformat(),
                "cents": p.cents,
                "account": p.account,
                "void": p.void,
            }
            for p in e.payments.all()
        ],
    }


class Command(BaseCommand):
    help = "JSON-Schnittstelle mit vollem Audit-Log für lokale Agenten (z. B. Hermes Agent)."

    def add_arguments(self, parser):
        sub = parser.add_subparsers(dest="subcommand", required=True)

        sub.add_parser("categories", help="Alle gültigen Kategorien und EÜR-Kennzahlen ausgeben.")

        p_list = sub.add_parser("list", help="Vorgänge als JSON auflisten.")
        p_list.add_argument("--year", type=int)
        p_list.add_argument("--kind", choices=("income", "cost", "deposit", "draw"))
        p_list.add_argument("--category")
        p_list.add_argument("--missing-proof", action="store_true")
        p_list.add_argument("--open-only", action="store_true")

        p_sum = sub.add_parser("summary", help="EÜR- und §-19-Zusammenfassung als JSON ausgeben.")
        p_sum.add_argument("--year", type=int, default=timezone.localdate().year)

        p_recat = sub.add_parser(
            "recategorize", help="Kategorie eines Vorgangs auditiert umbuchen."
        )
        p_recat.add_argument("entry_id", type=int)
        p_recat.add_argument("category")
        p_recat.add_argument("--reason", required=True)
        p_recat.add_argument("--actor", default="hermes")

        p_upd = sub.add_parser(
            "update",
            help="Felder eines Vorgangs (Kategorie, Titel, Partner, Notiz...) auditiert ändern.",
        )
        p_upd.add_argument("entry_id", type=int)
        p_upd.add_argument("--reason", required=True)
        p_upd.add_argument("--actor", default="hermes")
        p_upd.add_argument("--category")
        p_upd.add_argument("--title")
        p_upd.add_argument("--partner")
        p_upd.add_argument("--reference")
        p_upd.add_argument("--service-day")
        p_upd.add_argument("--note")
        p_upd.add_argument("--proof")
        p_upd.add_argument("--percent", type=int)

        p_new = sub.add_parser("create-entry", help="Neuen Vorgang auditiert anlegen.")
        p_new.add_argument("--kind", required=True, choices=("income", "cost", "deposit", "draw"))
        p_new.add_argument("--title", required=True)
        p_new.add_argument("--amount", required=True)
        p_new.add_argument("--day", required=True)
        p_new.add_argument("--category", required=True)
        p_new.add_argument("--reason", default="Durch Agent erfasst")
        p_new.add_argument("--actor", default="hermes")
        p_new.add_argument("--partner", default="")
        p_new.add_argument("--reference", default="")
        p_new.add_argument("--service-day")
        p_new.add_argument("--note", default="")
        p_new.add_argument("--proof", default="")
        p_new.add_argument("--percent", type=int, default=100)
        p_new.add_argument("--paid-on")
        p_new.add_argument("--account", choices=[c for c, _ in ACCOUNTS], default="bank")
        p_new.add_argument("--key")

    def _emit(self, payload):
        self.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2))

    def handle(self, *args, **opts):
        cmd = opts["subcommand"]
        if cmd == "categories":
            out = {
                kind: [
                    {
                        "code": code,
                        "label": label,
                        "euer_kz": EUER_CATEGORY_META.get(code, {}).get("kz", ""),
                        "euer_row": EUER_CATEGORY_META.get(code, {}).get("row", ""),
                    }
                    for code, label in group.items()
                ]
                for kind, group in CATEGORIES.items()
            }
            return self._emit(out)

        if cmd == "list":
            items = list(entries().filter(void=False))
            if opts["year"]:
                items = [e for e in items if e.day.year == opts["year"]]
            if opts["kind"]:
                items = [e for e in items if e.kind == opts["kind"]]
            if opts["category"]:
                items = [e for e in items if e.category == opts["category"]]
            if opts["missing_proof"]:
                items = [e for e in items if not e.proof and not e.documents.all()]
            if opts["open_only"]:
                items = [e for e in items if e.remaining > 0]
            return self._emit(
                {"count": len(items), "entries": [_serialize_entry(e) for e in items]}
            )

        if cmd == "summary":
            yr = opts["year"]
            items = list(entries().filter(void=False))
            euer = euer_report(yr, items=items)
            vat = kleinunternehmer_check(yr, items=items)
            return self._emit(
                {
                    "year": yr,
                    "income_cents": euer["income_cents"],
                    "operating_cost_cents": euer["operating_cost_cents"],
                    "afa_cents": euer["afa_cents"],
                    "profit_cents": euer["profit_cents"],
                    "euer_lines": euer["euer_lines"],
                    "vat_check": {
                        "status": vat["status"],
                        "level": vat["level"],
                        "status_label": vat["status_label"],
                        "headline": vat["headline"],
                        "current_year_cents": vat["current_year_cents"],
                        "projected_cents": vat["projected_cents"],
                    },
                }
            )

        if cmd in ("recategorize", "update"):
            reason = (opts["reason"] or "").strip()
            if not reason or len(reason) > 300:
                raise CommandError("Bitte eine Begründung (--reason, 1-300 Zeichen) angeben.")
            try:
                with transaction.atomic():
                    entry = Entry.objects.get(pk=opts["entry_id"])
                    if entry.void:
                        raise CommandError("Stornierte Vorgänge können nicht geändert werden.")
                    actor = _get_or_create_actor(opts["actor"])
                    changed = []

                    new_cat = opts.get("category")
                    if new_cat is not None:
                        if new_cat not in CATEGORIES[entry.kind]:
                            raise CommandError(
                                f"Kategorie '{new_cat}' passt nicht zur Vorgangsart '{entry.kind}'."
                            )
                        if entry.category != new_cat:
                            old_label = entry.category_name
                            entry.category = new_cat
                            changed.append(f"Kategorie {old_label} -> {entry.category_name}")

                    if cmd == "update":
                        for field in ("title", "partner", "reference", "note", "proof"):
                            val = opts.get(field)
                            if val is not None:
                                setattr(entry, field, val.strip())
                                changed.append(field)
                        if opts.get("service_day") is not None:
                            sd = (
                                date.fromisoformat(opts["service_day"])
                                if opts["service_day"]
                                else None
                            )
                            if sd and not 2000 <= sd.year <= 2099:
                                raise CommandError(
                                    "Leistungsdatum muss zwischen 2000 und 2099 liegen."
                                )
                            entry.service_day = sd
                            changed.append("service_day")
                        if opts.get("percent") is not None:
                            pct = opts["percent"]
                            if entry.kind != "cost" or not 1 <= pct <= 100:
                                raise CommandError(
                                    "Anteil (1-100 %) ist nur für Ausgaben zulässig."
                                )
                            entry.percent = pct
                            changed.append("percent")

                    if not changed:
                        return self._emit({"changed": False, "entry": _serialize_entry(entry)})

                    entry.revision += 1
                    entry.save()
                    action = (
                        f"Kategorie geändert ({actor.username})"
                        if cmd == "recategorize"
                        else f"Korrigiert ({actor.username})"
                    )
                    record(actor, action, entry, reason)
                refreshed = entries().get(pk=entry.pk)
                return self._emit(
                    {"changed": True, "fields": changed, "entry": _serialize_entry(refreshed)}
                )
            except Entry.DoesNotExist as exc:
                raise CommandError(f"Vorgang #{opts['entry_id']} nicht gefunden.") from exc
            except ValueError as exc:
                raise CommandError(str(exc)) from exc

        if cmd == "create-entry":
            try:
                cents = euro_input(opts["amount"])
                day = date.fromisoformat(opts["day"])
                if not 2000 <= day.year <= 2099:
                    raise ValidationError("Belegdatum muss zwischen 2000 und 2099 liegen.")
                kind = opts["kind"]
                cat = opts["category"]
                if cat not in CATEGORIES[kind]:
                    raise ValidationError(f"Kategorie '{cat}' passt nicht zu '{kind}'.")
                pct = opts["percent"] if kind == "cost" else 100
                if not 1 <= pct <= 100:
                    raise ValidationError("Anteil muss zwischen 1 und 100 liegen.")
                service_day = (
                    date.fromisoformat(opts["service_day"]) if opts.get("service_day") else None
                )
                paid_on = date.fromisoformat(opts["paid_on"]) if opts.get("paid_on") else None
                if paid_on:
                    check_day(paid_on)
                key = uuid.UUID(opts["key"]) if opts.get("key") else uuid.uuid4()
                with transaction.atomic():
                    existing = Entry.objects.filter(key=key).first()
                    if existing:
                        return self._emit(
                            {
                                "created": False,
                                "entry": _serialize_entry(entries().get(pk=existing.pk)),
                            }
                        )
                    actor = _get_or_create_actor(opts["actor"])
                    entry = Entry.objects.create(
                        key=key,
                        kind=kind,
                        title=opts["title"].strip()[:120],
                        partner=opts["partner"].strip()[:100],
                        reference=opts["reference"].strip()[:60],
                        day=day,
                        service_day=service_day,
                        cents=cents,
                        category=cat,
                        percent=pct,
                        note=opts["note"].strip()[:1500],
                        proof=opts["proof"].strip()[:250],
                    )
                    if paid_on:
                        pay(entry, cents, paid_on, opts["account"], uuid.uuid4())
                    record(actor, f"Erfasst ({actor.username})", entry, opts["reason"][:300])
                return self._emit(
                    {"created": True, "entry": _serialize_entry(entries().get(pk=entry.pk))}
                )
            except (ValidationError, ValueError) as exc:
                msg = exc.messages[0] if isinstance(exc, ValidationError) else str(exc)
                raise CommandError(msg) from exc
