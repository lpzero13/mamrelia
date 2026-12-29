"""Forms for tax profile, customers, services, invoices, assets, and refunds."""

from django import forms
from django.utils import timezone

from .domain import check_day, euro_input
from .models import ACCOUNTS, Asset, Customer, Entry, Invoice, ServiceItem, TaxProfile
from .pdf import format_bic, format_iban
from .templatetags.ui import amount


class DateInput(forms.DateInput):
    def __init__(self):
        super().__init__(format="%Y-%m-%d", attrs={"type": "date"})


class OptionalMoney(forms.CharField):
    def __init__(self, **kwargs):
        kwargs.setdefault("required", False)
        super().__init__(
            widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0,00"}),
            **kwargs,
        )

    def clean(self, value):
        raw = super().clean(value)
        if not str(raw or "").strip():
            return None
        s = str(raw).strip()
        if s in ("0", "0,0", "0,00", "0.0", "0.00"):
            return 0
        return euro_input(s)


class PositiveMoney(forms.CharField):
    def __init__(self, **kwargs):
        super().__init__(
            widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0,00"}),
            **kwargs,
        )

    def clean(self, value):
        return euro_input(super().clean(value))


class TaxProfileForm(forms.ModelForm):
    prior_year_eur = OptionalMoney(
        label="Vorjahresumsatz in € (für § 19 UStG)",
        help_text="Leer lassen, wenn unbekannt. Bei Neugründung 0,00 eintragen.",
    )
    other_revenue_eur = OptionalMoney(
        label="Weitere selbständige Umsätze im Jahr in €",
        help_text="Falls es neben diesem Betrieb weitere eigene Umsätze gibt.",
    )

    class Meta:
        model = TaxProfile
        fields = [
            "vat_status",
            "vat_effective_from",
            "vat_note",
            "street",
            "postal_code",
            "city",
            "email",
            "phone",
            "tax_number",
            "account_holder",
            "bank_name",
            "iban",
            "bic",
            "invoice_prefix",
            "next_invoice_seq",
            "payment_terms_days",
            "default_intro",
            "default_outro",
        ]
        widgets = {
            "vat_effective_from": DateInput(),
            "default_intro": forms.Textarea(attrs={"rows": 2}),
            "default_outro": forms.Textarea(attrs={"rows": 2}),
        }
        labels = {
            "vat_status": "Umsatzsteuerstatus",
            "vat_effective_from": "Gültig ab (optional)",
            "vat_note": "Eigener Hinweis auf Rechnungen (optional)",
            "street": "Straße und Hausnummer",
            "postal_code": "PLZ",
            "city": "Ort",
            "email": "E-Mail für Rechnungen",
            "phone": "Telefon (optional)",
            "tax_number": "Steuernummer oder USt-IdNr.",
            "account_holder": "Kontoinhaber (optional)",
            "bank_name": "Bankname",
            "iban": "IBAN / Kontonummer",
            "bic": "BIC (optional)",
            "invoice_prefix": "Rechnungspräfix",
            "next_invoice_seq": "Nächste laufende Nummer",
            "payment_terms_days": "Zahlungsziel in Tagen",
            "default_intro": "Standard-Einleitungstext",
            "default_outro": "Standard-Schlusstext",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            if self.instance.prior_year_revenue_cents is not None:
                self.fields["prior_year_eur"].initial = amount(
                    self.instance.prior_year_revenue_cents
                )
            self.fields["other_revenue_eur"].initial = amount(
                self.instance.other_business_revenue_cents or 0
            )

    def clean_iban(self):
        return format_iban(self.cleaned_data.get("iban"))

    def clean_bic(self):
        return format_bic(self.cleaned_data.get("bic"))

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.prior_year_revenue_cents = self.cleaned_data.get("prior_year_eur")
        obj.other_business_revenue_cents = self.cleaned_data.get("other_revenue_eur") or 0
        if commit:
            obj.save()
        return obj


class CustomerForm(forms.ModelForm):
    class Meta:
        model = Customer
        fields = [
            "name",
            "contact",
            "street",
            "postal_code",
            "city",
            "email",
            "billing_mode",
            "note",
            "active",
        ]
        widgets = {"note": forms.Textarea(attrs={"rows": 2})}
        labels = {
            "name": "Name / Studio / Firma",
            "contact": "Ansprechperson (optional)",
            "street": "Straße und Hausnummer",
            "postal_code": "PLZ",
            "city": "Ort",
            "email": "E-Mail",
            "billing_mode": "Abrechnungsweg",
            "note": "Notiz",
            "active": "Aktiv",
        }


class ServiceItemForm(forms.ModelForm):
    unit_eur = PositiveMoney(label="Standardpreis in €")

    class Meta:
        model = ServiceItem
        fields = ["title", "description", "unit", "vat_rate", "active"]
        labels = {
            "title": "Leistungsbezeichnung",
            "description": "Beschreibung (optional)",
            "unit": "Einheit (z. B. Stunde, Kurs)",
            "vat_rate": "USt-Satz (bei Regelbesteuerung)",
            "active": "Aktiv",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            self.fields["unit_eur"].initial = amount(self.instance.unit_cents)

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.unit_cents = self.cleaned_data["unit_eur"]
        if commit:
            obj.save()
        return obj


class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = [
            "customer",
            "recipient_name",
            "recipient_address",
            "issue_day",
            "service_day",
            "service_end",
            "due_day",
            "vat_note",
            "intro_text",
            "outro_text",
        ]
        widgets = {
            "issue_day": DateInput(),
            "service_day": DateInput(),
            "service_end": DateInput(),
            "due_day": DateInput(),
            "recipient_address": forms.Textarea(attrs={"rows": 3}),
            "intro_text": forms.Textarea(attrs={"rows": 2}),
            "outro_text": forms.Textarea(attrs={"rows": 2}),
        }
        labels = {
            "customer": "Kunde aus Stamm (optional)",
            "recipient_name": "Empfängername",
            "recipient_address": "Empfängeradresse",
            "issue_day": "Rechnungsdatum",
            "service_day": "Leistungsdatum / Zeitraum von",
            "service_end": "Leistungszeitraum bis (optional)",
            "due_day": "Zahlbar bis (Fälligkeit)",
            "vat_note": "Steuerhinweis auf Rechnung",
            "intro_text": "Einleitungstext",
            "outro_text": "Schlusstext",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["customer"].queryset = Customer.objects.filter(active=True)
        self.fields["customer"].empty_label = "— Frei eingeben —"

    def clean(self):
        c = super().clean()
        for field in ("issue_day", "service_day", "service_end", "due_day"):
            if c.get(field) and not 2000 <= c[field].year <= 2099:
                self.add_error(field, "Bitte ein Jahr von 2000 bis 2099 wählen.")
        if c.get("service_day") and c.get("service_end") and c["service_end"] < c["service_day"]:
            self.add_error("service_end", "Das Enddatum darf nicht vor dem Beginn liegen.")
        return c


class AssetForm(forms.ModelForm):
    cost_eur = PositiveMoney(label="Anschaffungskosten in €")
    field_order = [
        "name",
        "category",
        "purchase_day",
        "cost_eur",
        "business_percent",
        "method",
        "useful_years",
        "entry",
        "note",
    ]

    class Meta:
        model = Asset
        fields = [
            "name",
            "category",
            "purchase_day",
            "business_percent",
            "method",
            "useful_years",
            "entry",
            "note",
        ]
        widgets = {
            "purchase_day": DateInput(),
            "business_percent": forms.NumberInput(attrs={"min": 1, "max": 100}),
            "useful_years": forms.NumberInput(attrs={"min": 1, "max": 50}),
            "note": forms.Textarea(attrs={"rows": 2}),
        }
        labels = {
            "name": "Bezeichnung der Anlage",
            "category": "Kategorie",
            "purchase_day": "Anschaffungsdatum",
            "business_percent": "Betrieblicher Anteil in %",
            "method": "Abschreibungsmethode",
            "useful_years": "Nutzungsdauer in Jahren",
            "entry": "Verknüpfter Kauf-Vorgang (verhindert Doppelabzug)",
            "note": "Notiz / Begründung",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["entry"].queryset = Entry.objects.filter(
            void=False, kind="cost", asset__isnull=True
        ).order_by("-day", "-id")
        self.fields["entry"].empty_label = "— Kein Vorgang verknüpft —"
        self.fields["entry"].label_from_instance = lambda e: (
            f"#{e.pk} · {e.day:%d.%m.%Y} · {e.title} ({amount(e.cents)} €)"
        )
        if self.instance and self.instance.pk:
            self.fields["cost_eur"].initial = amount(self.instance.cost_cents)

    def clean(self):
        c = super().clean()
        if c.get("purchase_day") and not 2000 <= c["purchase_day"].year <= 2099:
            self.add_error("purchase_day", "Bitte ein Jahr von 2000 bis 2099 wählen.")
        method = c.get("method")
        if method == "gwg":
            c["useful_years"] = 1
        elif method == "pool":
            c["useful_years"] = 5
        return c

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.cost_cents = self.cleaned_data["cost_eur"]
        if commit:
            obj.save()
        return obj


class AssetDisposalForm(forms.Form):
    disposal_day = forms.DateField(
        label="Abgangsdatum", widget=DateInput(), initial=timezone.localdate
    )
    disposal_eur = OptionalMoney(
        label="Verkaufserlös in € (optional)",
        help_text="Bei Verkauf den Erlös eintragen, bei Verschrottung/Entnahme leer oder 0,00 lassen.",
    )

    def clean_disposal_day(self):
        day = self.cleaned_data["disposal_day"]
        if not 2000 <= day.year <= 2099:
            raise forms.ValidationError("Bitte ein Jahr von 2000 bis 2099 wählen.")
        return day


class RefundForm(forms.Form):
    amount = PositiveMoney(label="Erstattungsbetrag in €")
    day = forms.DateField(
        label="Datum der Rückzahlung",
        widget=DateInput(),
        initial=timezone.localdate,
        validators=[check_day],
    )
    account = forms.ChoiceField(label="Zahlungsweg", choices=ACCOUNTS)
    reason = forms.CharField(label="Grund der Erstattung", max_length=300)
