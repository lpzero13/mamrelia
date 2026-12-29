import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone

ACCOUNTS = [
    ("bank", "Geschäftskonto"),
    ("private", "Privatkonto"),
    ("cash", "Bargeld (betrieblich)"),
    ("platform", "Plattform (betrieblich)"),
]
TYPES = [("income", "Einnahme"), ("cost", "Ausgabe"), ("deposit", "Einlage"), ("draw", "Entnahme")]
STANDARD_CATEGORIES = {
    "income": {
        "course": "Kurse & Honorare",
        "other_in": "Sonstige Einnahmen",
    },
    "cost": {
        "rent": "Raummiete",
        "training": "Fortbildung",
        "supplies": "Arbeitsmittel & Fachliteratur",
        "ad": "Werbung",
        "it": "EDV",
        "phone": "Telefon & Internet",
        "fees": "Gebühren & Versicherungen",
        "travel": "Reisekosten",
        "other_out": "Sonstige Ausgaben",
    },
    "deposit": {"deposit": "Private Einlage"},
    "draw": {"draw": "Private Entnahme"},
}
EXTENDED_CATEGORIES = {
    "income": {
        "exempt_in": "Steuerfreie Einnahmen (§ 3 Nr. 26/26a EStG)",
        "asset_sale": "Verkauf von Anlagevermögen",
    },
    "cost": {
        "goods": "Waren, Roh- & Hilfsstoffe",
        "external": "Fremdleistungen / Subunternehmer",
        "room_extra": "Nebenkosten Geschäftsräume (Strom, Heizung)",
        "legal_tax": "Rechts-, Steuerberatung & Buchführung",
        "leasing": "Miete / Leasing beweglicher Geräte",
        "gifts": "Geschenke an Geschäftspartner (bis 50 €)",
        "meals": "Bewirtungsaufwendungen (70 % abziehbar)",
        "per_diem": "Verpflegungsmehraufwendungen",
        "homeoffice": "Häusliches Arbeitszimmer",
        "home_day": "Homeoffice-Tagespauschale (6 €/Tag)",
        "car_other": "Fahrtkosten (Bahn, ÖPNV, Taxi)",
        "car_private": "Fahrtkosten Privat-PKW (0,30 €/km)",
        "commute": "Entfernungspauschale (Betriebsstätte)",
    },
    "deposit": {},
    "draw": {},
}
CATEGORIES = {k: {**STANDARD_CATEGORIES[k], **EXTENDED_CATEGORIES[k]} for k in STANDARD_CATEGORIES}
LABELS = {k: v for group in CATEGORIES.values() for k, v in group.items()}

# Official BMF Anlage EÜR 2026 reference mapping (Formularstand August 2026).
EUER_CATEGORY_META = {
    "course": {
        "kz": "KZ 111/112",
        "row": "Zeile 12",
        "label": "Betriebseinnahmen (Kurse & Honorare)",
    },
    "other_in": {"kz": "KZ 111/112", "row": "Zeile 12", "label": "Sonstige Betriebseinnahmen"},
    "exempt_in": {
        "kz": "KZ 240",
        "row": "Zeile 79",
        "label": "Steuerfreie Einnahmen (§ 3 Nr. 26/26a EStG)",
    },
    "asset_sale": {
        "kz": "KZ 102",
        "row": "Zeile 19",
        "label": "Veräußerung / Entnahme Anlagevermögen",
    },
    "goods": {"kz": "KZ 100", "row": "Zeile 29", "label": "Waren, Roh- und Hilfsstoffe"},
    "external": {"kz": "KZ 110", "row": "Zeile 30", "label": "Bezogene Fremdleistungen"},
    "rent": {"kz": "KZ 150", "row": "Zeile 40", "label": "Miete / Pacht für Geschäftsräume"},
    "room_extra": {
        "kz": "KZ 151",
        "row": "Zeile 42",
        "label": "Sonstige betriebliche Raum-/Grundstückskosten",
    },
    "phone": {"kz": "KZ 280", "row": "Zeile 44", "label": "Telekommunikation (Telefon & Internet)"},
    "travel": {"kz": "KZ 221", "row": "Zeile 45", "label": "Übernachtungs- und Reisenebenkosten"},
    "training": {
        "kz": "KZ 281",
        "row": "Zeile 46",
        "label": "Fortbildungskosten (ohne Reisekosten)",
    },
    "legal_tax": {
        "kz": "KZ 194",
        "row": "Zeile 47",
        "label": "Rechts-, Steuerberatung und Buchführung",
    },
    "leasing": {
        "kz": "KZ 222",
        "row": "Zeile 48",
        "label": "Miete / Leasing beweglicher Wirtschaftsgüter (ohne Kfz)",
    },
    "fees": {"kz": "KZ 223", "row": "Zeile 50", "label": "Beiträge, Gebühren und Versicherungen"},
    "it": {"kz": "KZ 228", "row": "Zeile 51", "label": "Laufende EDV-Kosten & Software"},
    "supplies": {"kz": "KZ 229", "row": "Zeile 52", "label": "Arbeitsmittel und Fachliteratur"},
    "ad": {"kz": "KZ 224", "row": "Zeile 55", "label": "Werbekosten"},
    "other_out": {
        "kz": "KZ 183",
        "row": "Zeile 61",
        "label": "Übrige unbeschränkt abziehbare Betriebsausgaben",
    },
    "gifts": {
        "kz": "KZ 174",
        "row": "Zeile 63",
        "label": "Geschenke (abziehbarer Teil bis 50 € je Person)",
    },
    "meals": {
        "kz": "KZ 175",
        "row": "Zeile 64",
        "label": "Bewirtungsaufwendungen (abziehbarer Teil 70 %)",
    },
    "per_diem": {"kz": "KZ 171", "row": "Zeile 65", "label": "Verpflegungsmehraufwendungen"},
    "homeoffice": {
        "kz": "KZ 172",
        "row": "Zeile 66",
        "label": "Häusliches Arbeitszimmer (abziehbarer Teil)",
    },
    "home_day": {
        "kz": "KZ 163",
        "row": "Zeile 67",
        "label": "Tagespauschale für häusliche Wohnung (6 €/Tag)",
    },
    "car_other": {
        "kz": "KZ 146",
        "row": "Zeile 71",
        "label": "Sonstige tatsächliche Fahrtkosten (ÖPNV, Bahn, Taxi)",
    },
    "car_private": {
        "kz": "KZ 147",
        "row": "Zeile 72",
        "label": "Fahrtkosten nicht zum Betriebsvermögen gehörender Kfz",
    },
    "commute": {
        "kz": "KZ 176",
        "row": "Zeile 74",
        "label": "Entfernungspauschale (Wege zur ersten Betriebsstätte)",
    },
    "draw": {"kz": "KZ 122", "row": "Zeile 107", "label": "Entnahmen (gewinnneutral)"},
    "deposit": {"kz": "KZ 123", "row": "Zeile 108", "label": "Einlagen (gewinnneutral)"},
}


class Business(models.Model):
    name = models.CharField(max_length=90, default="Mamrelia")
    owner = models.CharField(max_length=100)
    start = models.DateField(null=True, blank=True)
    account = models.CharField(max_length=12, choices=ACCOUNTS, default="private")
    pension = models.CharField(
        max_length=12,
        choices=[("open", "Offen"), ("pending", "In Klärung"), ("done", "Geklärt")],
        default="open",
    )
    remind = models.DateField(null=True, blank=True)


class Entry(models.Model):
    key = models.UUIDField(unique=True, default=uuid.uuid4)
    kind = models.CharField(max_length=12, choices=TYPES)
    title = models.CharField(max_length=120)
    partner = models.CharField(max_length=100, blank=True)
    reference = models.CharField(max_length=60, blank=True)
    day = models.DateField()
    service_day = models.DateField(blank=True, null=True)
    due = models.DateField(blank=True, null=True)
    cents = models.PositiveBigIntegerField()
    category = models.CharField(max_length=24)
    percent = models.PositiveSmallIntegerField(default=100)
    note = models.TextField(blank=True, max_length=1500)
    proof = models.CharField(max_length=250, blank=True)
    void = models.BooleanField(default=False)
    revision = models.PositiveIntegerField(default=1)
    created = models.DateTimeField(auto_now_add=True)
    monthly = models.BooleanField(default=False)
    source = models.ForeignKey("self", on_delete=models.PROTECT, blank=True, null=True)
    period = models.CharField(max_length=7, blank=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(cents__gt=0, percent__gte=1, percent__lte=100),
                name="entry_positive",
            ),
            models.UniqueConstraint(
                fields=["source", "period"], name="repeat_once", condition=models.Q(void=False)
            ),
        ]

    @property
    def category_name(self):
        return LABELS.get(self.category, self.category)

    @property
    def active_payments(self):
        return [p for p in self.payments.all() if not p.void]

    @property
    def remaining(self):
        return self.cents - sum(p.cents for p in self.active_payments)

    @property
    def state(self):
        if self.void:
            return "Storniert"
        if not self.remaining:
            return "Bezahlt"
        if self.due and self.due < timezone.localdate():
            return "Überfällig"
        return "Teilbezahlt" if self.remaining < self.cents else "Offen"

    @property
    def income(self):
        return self.kind in ("income", "deposit")


class Payment(models.Model):
    key = models.UUIDField(unique=True, default=uuid.uuid4)
    entry = models.ForeignKey(Entry, related_name="payments", on_delete=models.PROTECT)
    day = models.DateField()
    account = models.CharField(max_length=12, choices=ACCOUNTS)
    cents = models.PositiveBigIntegerField()
    void = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(cents__gt=0), name="payment_positive")
        ]


class Document(models.Model):
    digest = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=150)
    mime = models.CharField(max_length=45)
    content = models.BinaryField()
    added = models.DateTimeField(auto_now_add=True)
    entry = models.ForeignKey(Entry, related_name="documents", null=True, on_delete=models.PROTECT)
    hidden = models.BooleanField(default=False)


class Audit(models.Model):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created = models.DateTimeField(default=timezone.now)
    entry = models.ForeignKey(Entry, on_delete=models.PROTECT, null=True, related_name="changes")
    action = models.CharField(max_length=120)
    reason = models.CharField(max_length=300, blank=True)
    snapshot = models.JSONField(default=dict)
    previous = models.CharField(max_length=64, blank=True)
    digest = models.CharField(max_length=64, unique=True)


VAT_STATUSES = [
    ("unknown", "Noch ungeklärt"),
    ("small_business", "Kleinunternehmer (§ 19 UStG)"),
    ("standard", "Regelbesteuerung (mit USt)"),
    ("exempt", "Umsatzsteuerbefreit (§ 4 UStG)"),
]
VAT_RATES = [(0, "0 %"), (7, "7 %"), (19, "19 %")]
BILLING_MODES = [
    ("invoice", "Eigene Rechnung"),
    ("credit_note", "Gutschrift durch Partner / Studio"),
]
INVOICE_KINDS = [
    ("invoice", "Rechnung"),
    ("correction", "Stornorechnung"),
]
INVOICE_STATUSES = [
    ("draft", "Entwurf"),
    ("issued", "Ausgestellt"),
    ("cancelled", "Storniert"),
]
ASSET_CATEGORIES = [
    ("equipment", "Geräte & Kursausstattung"),
    ("it", "EDV & Technik"),
    ("furniture", "Büro- & Raumausstattung"),
    ("other", "Sonstige Anlagen"),
]
ASSET_METHODS = [
    ("linear", "Lineare AfA (§ 7 Abs. 1 EStG)"),
    ("gwg", "GWG-Sofortabschreibung (§ 6 Abs. 2 EStG, bis 800 €)"),
    ("pool", "Sammelposten (§ 6 Abs. 2a EStG, 5 Jahre)"),
]


class TaxProfile(models.Model):
    street = models.CharField(max_length=120, blank=True)
    postal_code = models.CharField(max_length=16, blank=True)
    city = models.CharField(max_length=80, blank=True)
    email = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    tax_number = models.CharField(max_length=60, blank=True)
    account_holder = models.CharField(max_length=120, blank=True)
    bank_name = models.CharField(max_length=100, blank=True)
    iban = models.CharField(max_length=42, blank=True)
    bic = models.CharField(max_length=20, blank=True)
    vat_status = models.CharField(max_length=20, choices=VAT_STATUSES, default="unknown")
    vat_note = models.CharField(max_length=300, blank=True)
    vat_effective_from = models.DateField(null=True, blank=True)
    prior_year_revenue_cents = models.PositiveBigIntegerField(null=True, blank=True)
    other_business_revenue_cents = models.PositiveBigIntegerField(default=0)
    invoice_prefix = models.CharField(max_length=16, default="RE-")
    next_invoice_seq = models.PositiveIntegerField(default=1)
    payment_terms_days = models.PositiveSmallIntegerField(default=14)
    default_intro = models.CharField(
        max_length=400,
        blank=True,
        default="Vielen Dank für Ihr Vertrauen. Für die erbrachten Leistungen berechne ich wie folgt:",
    )
    default_outro = models.CharField(
        max_length=400,
        blank=True,
        default="Bitte überweisen Sie den Rechnungsbetrag unter Angabe der Rechnungsnummer auf das unten genannte Konto.",
    )

    @property
    def effective_vat_note(self):
        if self.vat_note:
            return self.vat_note
        if self.vat_status == "small_business":
            return "Gemäß § 19 UStG wird keine Umsatzsteuer berechnet."
        if self.vat_status == "exempt":
            return "Umsatzsteuerbefreite Leistung gemäß § 4 UStG."
        return ""

    @property
    def has_sender_address(self):
        return bool(self.street and self.postal_code and self.city)


class Customer(models.Model):
    name = models.CharField(max_length=120)
    contact = models.CharField(max_length=100, blank=True)
    street = models.CharField(max_length=120, blank=True)
    postal_code = models.CharField(max_length=16, blank=True)
    city = models.CharField(max_length=80, blank=True)
    email = models.CharField(max_length=120, blank=True)
    billing_mode = models.CharField(max_length=20, choices=BILLING_MODES, default="invoice")
    note = models.TextField(max_length=500, blank=True)
    active = models.BooleanField(default=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.name

    @property
    def address_block(self):
        lines = []
        if self.contact:
            lines.append(self.contact)
        if self.street:
            lines.append(self.street)
        city_line = " ".join(part for part in (self.postal_code, self.city) if part)
        if city_line:
            lines.append(city_line)
        return "\n".join(lines)


class ServiceItem(models.Model):
    title = models.CharField(max_length=120)
    description = models.CharField(max_length=400, blank=True)
    unit = models.CharField(max_length=24, default="Einheit")
    unit_cents = models.PositiveBigIntegerField()
    vat_rate = models.PositiveSmallIntegerField(choices=VAT_RATES, default=0)
    category = models.CharField(max_length=24, default="course")
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["title", "id"]
        constraints = [
            models.CheckConstraint(condition=models.Q(unit_cents__gt=0), name="service_positive")
        ]

    def __str__(self):
        return self.title


class Invoice(models.Model):
    key = models.UUIDField(unique=True, default=uuid.uuid4)
    kind = models.CharField(max_length=16, choices=INVOICE_KINDS, default="invoice")
    status = models.CharField(max_length=16, choices=INVOICE_STATUSES, default="draft")
    number = models.CharField(max_length=40, blank=True)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, null=True, blank=True)
    recipient_name = models.CharField(max_length=140)
    recipient_address = models.TextField(max_length=400, blank=True)
    sender_snapshot = models.JSONField(default=dict)
    issue_day = models.DateField()
    service_day = models.DateField(null=True, blank=True)
    service_end = models.DateField(null=True, blank=True)
    due_day = models.DateField(null=True, blank=True)
    vat_status = models.CharField(max_length=20, choices=VAT_STATUSES, default="unknown")
    vat_note = models.CharField(max_length=300, blank=True)
    intro_text = models.TextField(max_length=500, blank=True)
    outro_text = models.TextField(max_length=500, blank=True)
    net_cents = models.BigIntegerField(default=0)
    vat_cents = models.BigIntegerField(default=0)
    gross_cents = models.BigIntegerField(default=0)
    entry = models.OneToOneField(
        Entry, on_delete=models.PROTECT, null=True, blank=True, related_name="invoice"
    )
    pdf_document = models.ForeignKey(
        Document, on_delete=models.PROTECT, null=True, blank=True, related_name="invoices"
    )
    cancels = models.ForeignKey(
        "self", on_delete=models.PROTECT, null=True, blank=True, related_name="corrections"
    )
    cancel_reason = models.CharField(max_length=300, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    issued_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-issue_day", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["number"],
                name="invoice_number_unique",
                condition=~models.Q(number=""),
            )
        ]

    @property
    def display_title(self):
        prefix = "Stornorechnung" if self.kind == "correction" else "Rechnung"
        return f"{prefix} {self.number}" if self.number else f"{prefix}-Entwurf #{self.pk}"

    @property
    def payment_state(self):
        if self.status == "draft":
            return "Entwurf"
        if self.kind == "correction":
            return "Stornorechnung"
        if self.status == "cancelled":
            return "Storniert"
        if self.entry_id:
            return self.entry.state
        return "Ausgestellt"

    @property
    def remaining(self):
        if self.entry_id:
            return self.entry.remaining
        return max(0, self.gross_cents)

    @property
    def paid_day(self):
        if not self.entry_id or self.entry.remaining or not self.entry.active_payments:
            return None
        return max(p.day for p in self.entry.active_payments)


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    position = models.PositiveSmallIntegerField(default=1)
    title = models.CharField(max_length=140)
    description = models.CharField(max_length=400, blank=True)
    quantity_hundredths = models.PositiveIntegerField(default=100)
    unit = models.CharField(max_length=24, default="Einheit")
    unit_cents = models.BigIntegerField()
    vat_rate = models.PositiveSmallIntegerField(choices=VAT_RATES, default=0)
    net_cents = models.BigIntegerField(default=0)
    vat_cents = models.BigIntegerField(default=0)
    gross_cents = models.BigIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]

    @property
    def quantity_display(self):
        whole, frac = divmod(self.quantity_hundredths, 100)
        if frac == 0:
            return str(whole)
        return f"{whole},{frac:02d}".rstrip("0")


class Asset(models.Model):
    name = models.CharField(max_length=140)
    category = models.CharField(max_length=20, choices=ASSET_CATEGORIES, default="equipment")
    purchase_day = models.DateField()
    cost_cents = models.PositiveBigIntegerField()
    business_percent = models.PositiveSmallIntegerField(default=100)
    method = models.CharField(max_length=16, choices=ASSET_METHODS, default="linear")
    useful_years = models.PositiveSmallIntegerField(default=3)
    entry = models.OneToOneField(
        Entry, on_delete=models.PROTECT, null=True, blank=True, related_name="asset"
    )
    disposal_day = models.DateField(null=True, blank=True)
    disposal_cents = models.PositiveBigIntegerField(null=True, blank=True)
    note = models.TextField(max_length=1000, blank=True)
    void = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-purchase_day", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    cost_cents__gt=0,
                    business_percent__gte=1,
                    business_percent__lte=100,
                    useful_years__gte=1,
                    useful_years__lte=50,
                ),
                name="asset_valid",
            )
        ]

    @property
    def basis_cents(self):
        return (self.cost_cents * self.business_percent + 50) // 100


class YearSnapshot(models.Model):
    year = models.PositiveSmallIntegerField()
    version = models.PositiveSmallIntegerField(default=1)
    created = models.DateTimeField(auto_now_add=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    note = models.CharField(max_length=400, blank=True)
    summary = models.JSONField(default=dict)
    fingerprint = models.CharField(max_length=64)

    class Meta:
        ordering = ["-year", "-version"]
        constraints = [
            models.UniqueConstraint(fields=["year", "version"], name="year_snapshot_unique")
        ]
