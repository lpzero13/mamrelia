from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone

from .domain import check_day, euro_input
from .models import ACCOUNTS, CATEGORIES, Business, Entry


class Date(forms.DateInput):
    def __init__(self):
        super().__init__(format="%Y-%m-%d", attrs={"type": "date"})


class Money(forms.CharField):
    def __init__(self, **kwargs):
        super().__init__(
            widget=forms.TextInput(attrs={"inputmode": "decimal", "placeholder": "0,00"}), **kwargs
        )

    def clean(self, value):
        return euro_input(super().clean(value))


class AccountForm(UserCreationForm):
    class Meta:
        model = User
        fields = ["username"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            f.help_text = ""
        self.fields[
            "password1"
        ].help_text = "Mindestens 12 Zeichen. Verwende ein eigenes, langes Passwort."


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Business
        fields = ["name", "owner", "start", "account", "pension", "remind"]
        widgets = {"start": Date(), "remind": Date()}
        labels = {
            "name": "Name des Betriebs",
            "owner": "Inhaberin oder Inhaber",
            "start": "Tätigkeitsbeginn (optional)",
            "account": "Üblicher Zahlungsweg",
            "pension": "Rentenversicherung bei Lehrtätigkeit",
            "remind": "Wiedervorlage am (optional)",
        }


class PaymentForm(forms.Form):
    key = forms.UUIDField(widget=forms.HiddenInput)
    revision = forms.IntegerField(widget=forms.HiddenInput)
    amount = Money(label="Zahlung in €")
    day = forms.DateField(
        label="Zahlungsdatum", widget=Date(), initial=timezone.localdate, validators=[check_day]
    )
    account = forms.ChoiceField(label="Zahlungsweg", choices=ACCOUNTS)


class EntryForm(forms.ModelForm):
    key_id = forms.UUIDField(widget=forms.HiddenInput)
    revision_id = forms.IntegerField(widget=forms.HiddenInput)
    amount = Money(label="Gesamtbetrag in €")
    category = forms.ChoiceField(
        label="Kategorie",
        choices=[(v, k) for group in CATEGORIES.values() for v, k in group.items()],
    )
    pay_now = forms.BooleanField(label="Bereits bezahlt", label_suffix="", required=False)
    paid_on = forms.DateField(label="Zahlungsdatum", required=False, widget=Date())
    account = forms.ChoiceField(label="Zahlungsweg", choices=ACCOUNTS, required=False)
    reason = forms.CharField(label="Grund der Korrektur", max_length=300, required=False)
    confirm = forms.BooleanField(
        label="Es handelt sich um einen eigenen, weiteren Vorgang.", label_suffix="", required=False
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kind"].choices = [c for c in self.fields["kind"].choices if c[0]]

    class Meta:
        model = Entry
        fields = [
            "kind",
            "category",
            "title",
            "partner",
            "day",
            "service_day",
            "due",
            "reference",
            "percent",
            "note",
            "proof",
            "monthly",
        ]
        widgets = {
            "day": Date(),
            "service_day": Date(),
            "due": Date(),
            "note": forms.Textarea(attrs={"rows": 2}),
            "percent": forms.NumberInput(attrs={"min": 1, "max": 100}),
            "title": forms.TextInput(attrs={"placeholder": "z. B. Miete Kursraum"}),
        }
        labels = {
            "kind": "Art",
            "title": "Beschreibung",
            "partner": "Studio, Kunde oder Anbieter",
            "day": "Belegdatum",
            "service_day": "Leistungsdatum (optional)",
            "due": "Fällig am",
            "reference": "Beleg- oder Rechnungsnummer",
            "percent": "Betrieblicher Anteil in %",
            "proof": "Nachweis oder Begründung ohne Datei",
            "note": "Notiz / Begründung der Aufteilung",
            "monthly": "Monatlich als Vorlage vorschlagen",
        }

    def clean(self):
        c = super().clean()
        kind = c.get("kind")
        if kind and c.get("category") not in CATEGORIES[kind]:
            self.add_error("category", "Die Kategorie passt nicht zur Art.")
        if kind != "cost":
            c["percent"] = 100
        if not 1 <= c.get("percent", 100) <= 100:
            self.add_error("percent", "Bitte 1 bis 100 eingeben.")
        if c.get("percent", 100) < 100 and not c.get("note"):
            self.add_error("note", "Bitte die Aufteilung begründen.")
        for field in ("day", "service_day", "due"):
            if c.get(field) and not 2000 <= c[field].year <= 2099:
                self.add_error(field, "Bitte ein Jahr von 2000 bis 2099 wählen.")
        if self.instance.pk:
            if not c.get("reason"):
                self.add_error("reason", "Bitte die Änderung begründen.")
            if c.get("pay_now"):
                raise forms.ValidationError("Zahlung bitte gesondert erfassen.")
        elif c.get("pay_now"):
            if not c.get("paid_on") or not c.get("account"):
                raise forms.ValidationError(
                    "Bitte tatsächliches Zahlungsdatum und Zahlungsweg angeben."
                )
            check_day(c["paid_on"])
        return c
