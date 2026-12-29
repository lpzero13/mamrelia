"""Local 3-stage receipt extractor: E-Invoice XML/ZUGFeRD -> PDF text -> local OCR + parser.

Document contents are strictly untrusted data. This module only proposes form values
for human review and never writes to the database or alters original file bytes.
"""

import io
import re
from datetime import date
from pathlib import Path
from xml.etree.ElementTree import ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring
from django.core.exceptions import ValidationError
from django.utils import timezone
from PIL import Image, ImageOps
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from .domain import checked_image, euro_input
from .models import CATEGORIES, Business, Entry
from .templatetags.ui import amount as format_cents

MONTH_MAP = {
    # German full & abbreviated
    "januar": 1,
    "jan": 1,
    "februar": 2,
    "feb": 2,
    "märz": 3,
    "maerz": 3,
    "mär": 3,
    "mrz": 3,
    "april": 4,
    "apr": 4,
    "mai": 5,
    "juni": 6,
    "jun": 6,
    "juli": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "oktober": 10,
    "okt": 10,
    "november": 11,
    "nov": 11,
    "dezember": 12,
    "dez": 12,
    # English full & abbreviated (e.g. Amazon EU / international SaaS)
    "january": 1,
    "february": 2,
    "march": 3,
    "mar": 3,
    "may": 5,
    "june": 6,
    "july": 7,
    "october": 10,
    "oct": 10,
    "december": 12,
    "dec": 12,
}

# Ordered by specificity so exact total lines win over VAT/shipping sub-lines.
AMOUNT_PATTERNS = [
    r"(?:zahlbetrag|zu\s+zahlender\s+betrag|zu\s+zahlen|endbetrag|rechnungsbetrag|gesamtbetrag|gesamtpreis|bruttobetrag|gesamtsumme|total\s+eur|total)\s*[:.]?\s*(?:€|eur)?\s*([0-9]{1,3}(?:\.[0-9]{3})*,[0-9]{2}|[0-9]+,[0-9]{2}|[0-9]+\.[0-9]{2})\s*(?:€|eur)?",
    r"(?:summe\s*\(?inkl\.?\s*(?:ust|mwst)\.?\)?|summe\s+brutto|brutto|summe)\s*[:.]?\s*(?:€|eur)?\s*([0-9]{1,3}(?:\.[0-9]{3})*,[0-9]{2}|[0-9]+,[0-9]{2})\s*(?:€|eur)?",
]

DATE_TOKEN = (
    r"(?:"
    r"([0-3]?\d)\.([01]?\d)\.(20\d{2})"
    r"|(20\d{2})-([01]?\d)-([0-3]?\d)"
    r"|([0-3]?\d)\.?\s+([A-Za-zäöüÄÖÜß]{3,12})\.?\s+(20\d{2})"
    r")"
)

CATEGORY_KEYWORDS = [
    ("rent", ("raummiete", "studiomiete", "kursraum", "miete", "pacht")),
    ("room_extra", ("stromkosten", "heizkosten", "nebenkosten", "stadtwerke", "wasserwerk")),
    (
        "training",
        ("fortbildung", "weiterbildung", "seminar", "ausbildung", "lehrgang", "zertifikat"),
    ),
    ("phone", ("telekom", "vodafone", "o2 ", "mobilfunk", "festnetz", "internetanschluss", "dsl")),
    ("legal_tax", ("steuerberat", "rechtsanwalt", "kanzlei", "notar", "buchführung")),
    (
        "travel",
        (
            "deutsche bahn",
            "db fernverkehr",
            "hotel",
            "übernachtung",
            "lufthansa",
            "flugticket",
            "reisekosten",
        ),
    ),
    ("car_other", ("mvg", "mvv", "bvg", "hvv", "öpnv", "fahrkarte", "taxi", "uber")),
    (
        "ad",
        (
            "meta platforms",
            "google ads",
            "flyeralarm",
            "visitenkarten",
            "druckerei",
            "werbung",
            "anzeige",
        ),
    ),
    ("fees", ("versicherung", "berufshaftpflicht", "ihk", "beitrag", "kontoführung", "gebühr")),
    ("meals", ("bewirtung", "restaurant", "gastronomie")),
    (
        "it",
        (
            "software",
            "cloud",
            "hosting",
            "domain",
            "hetzner",
            "adobe",
            "microsoft",
            "canva",
            "zoom",
            "apple",
            "openai",
            "laptop",
            "drucker",
            "lizenz",
        ),
    ),
    (
        "supplies",
        (
            "fachbuch",
            "buchhandlung",
            "büromaterial",
            "pilates",
            "matte",
            "theraband",
            "rolle",
            "ball",
            "thermometer",
            "amazon",
            "arbeitsmittel",
        ),
    ),
]


def _parse_date_match(match):
    try:
        if match.group(1):
            d = date(int(match.group(3)), int(match.group(2)), int(match.group(1)))
        elif match.group(4):
            d = date(int(match.group(4)), int(match.group(5)), int(match.group(6)))
        else:
            month_key = match.group(8).strip(".").lower()
            month = MONTH_MAP.get(month_key)
            if not month:
                return None
            d = date(int(match.group(9)), month, int(match.group(7)))
        if 2000 <= d.year <= 2099:
            return d
    except ValueError:
        return None
    return None


def _parse_cents_safe(raw):
    try:
        return euro_input(raw)
    except (ValidationError, ValueError, TypeError):
        return None


def _local_tag(elem):
    return elem.tag.split("}", 1)[-1] if "}" in elem.tag else elem.tag


def _find_first_text(root, names):
    wanted = set(names)
    for elem in root.iter():
        if _local_tag(elem) in wanted and elem.text and elem.text.strip():
            return elem.text.strip()
    return ""


def _parse_xml_date(raw):
    s = (raw or "").strip()
    if re.fullmatch(r"\d{8}", s):
        try:
            return date(int(s[:4]), int(s[4:6]), int(s[6:8]))
        except ValueError:
            return None
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        try:
            return date.fromisoformat(s)
        except ValueError:
            return None
    return None


def parse_einvoice_xml(xml_bytes):
    """Extract fields from XRechnung (UBL / CII) or ZUGFeRD / Factur-X XML."""
    try:
        root = fromstring(xml_bytes, forbid_dtd=True)
    except (ParseError, DefusedXmlException, ValueError, TypeError):
        return None

    root_name = _local_tag(root)
    if root_name not in ("CrossIndustryInvoice", "Invoice", "CreditNote"):
        return None

    fields = {}

    # 1. Invoice number / reference
    if root_name == "CrossIndustryInvoice":
        for elem in root.iter():
            if _local_tag(elem) == "ExchangedDocument":
                ref = _find_first_text(elem, ("ID",))
                if ref:
                    fields["reference"] = ref[:60]
                dt = _parse_xml_date(_find_first_text(elem, ("DateTimeString",)))
                if dt:
                    fields["day"] = dt.isoformat()
                break
        for elem in root.iter():
            if _local_tag(elem) == "SellerTradeParty":
                seller = _find_first_text(elem, ("Name",))
                if seller:
                    fields["partner"] = seller[:100]
                break
        for elem in root.iter():
            if _local_tag(elem) == "SpecifiedTradeSettlementHeaderMonetarySummation":
                raw_amt = _find_first_text(elem, ("DuePayableAmount", "GrandTotalAmount"))
                cents = _parse_cents_safe(raw_amt)
                if cents:
                    fields["amount"] = format_cents(cents)
                break
        for elem in root.iter():
            if _local_tag(elem) == "SpecifiedTradePaymentTerms":
                due = _parse_xml_date(_find_first_text(elem, ("DateTimeString",)))
                if due:
                    fields["due"] = due.isoformat()
                break
        for elem in root.iter():
            if _local_tag(elem) == "ActualDeliverySupplyChainEvent":
                svc = _parse_xml_date(_find_first_text(elem, ("DateTimeString",)))
                if svc:
                    fields["service_day"] = svc.isoformat()
                break
        for elem in root.iter():
            if _local_tag(elem) == "SpecifiedTradeProduct":
                prod = _find_first_text(elem, ("Name",))
                if prod:
                    fields["title"] = prod[:120]
                break
    else:
        # UBL Invoice / CreditNote
        for child in root:
            t = _local_tag(child)
            if t == "ID" and child.text:
                fields["reference"] = child.text.strip()[:60]
            elif t == "IssueDate" and child.text:
                dt = _parse_xml_date(child.text)
                if dt:
                    fields["day"] = dt.isoformat()
            elif t == "DueDate" and child.text:
                dt = _parse_xml_date(child.text)
                if dt:
                    fields["due"] = dt.isoformat()
            elif t == "AccountingSupplierParty":
                seller = _find_first_text(child, ("RegistrationName", "Name"))
                if seller:
                    fields["partner"] = seller[:100]
            elif t == "LegalMonetaryTotal":
                raw_amt = _find_first_text(child, ("PayableAmount", "TaxInclusiveAmount"))
                cents = _parse_cents_safe(raw_amt)
                if cents:
                    fields["amount"] = format_cents(cents)
            elif t in ("InvoiceLine", "CreditNoteLine") and "title" not in fields:
                prod = _find_first_text(child, ("Name", "Description"))
                if prod:
                    fields["title"] = prod[:120]

    if not fields:
        return None
    _apply_partner_memory_and_category(fields, text_hint=" ".join(fields.values()))
    return fields


def _extract_embedded_xml_from_pdf(reader):
    try:
        attachments = reader.attachments
    except (PdfReadError, KeyError, ValueError, TypeError, AttributeError):
        return None
    if not attachments:
        return None
    for name, content_list in attachments.items():
        if name.lower().endswith(".xml") and content_list:
            data = content_list[0] if isinstance(content_list, list) else content_list
            if isinstance(data, (bytes, bytearray)) and len(data) <= 4 * 1024 * 1024:
                parsed = parse_einvoice_xml(bytes(data))
                if parsed:
                    return parsed
    return None


def _run_tesseract(im):
    try:
        import pytesseract
    except ImportError:
        return None, "pytesseract ist nicht installiert."

    work = ImageOps.exif_transpose(im).convert("L")
    if work.width < 1200:
        scale = min(2.0, 1200.0 / max(1, work.width))
        work = work.resize(
            (int(work.width * scale), int(work.height * scale)), Image.Resampling.LANCZOS
        )
    work = ImageOps.autocontrast(work)

    for lang in ("deu+eng", "deu", "eng", None):
        try:
            kwargs = {"config": "--psm 6"}
            if lang:
                kwargs["lang"] = lang
            return pytesseract.image_to_string(work, **kwargs), ""
        except pytesseract.TesseractNotFoundError:
            return (
                None,
                "Lokales OCR (Tesseract) ist auf diesem System nicht installiert. "
                "Digitale PDFs und E-Rechnungen werden trotzdem automatisch ausgelesen.",
            )
        except (pytesseract.TesseractError, OSError, RuntimeError, ValueError):
            continue
    return None, "OCR konnte keinen Text aus dem Bild lesen."


def _clean_vendor_name(raw):
    name = re.sub(r"\s+", " ", (raw or "").strip(" :,-·•|"))
    # Trim verbose German branch suffixes while keeping the recognizable company name
    name = re.sub(r",?\s*Niederlassung\s+Deutschland.*$", "", name, flags=re.IGNORECASE).strip(" ,")
    return name[:100]


def _extract_partner(text, lines, own_names):
    # 1. Check known partners from existing Mamrelia entries (strongest match!)
    known_partners = sorted(
        {
            p.strip()
            for p in Entry.objects.filter(void=False)
            .exclude(partner="")
            .values_list("partner", flat=True)
            if len(p.strip()) >= 4
        },
        key=len,
        reverse=True,
    )
    low_text = text.casefold()
    for kp in known_partners:
        if kp.casefold() in low_text and kp.casefold() not in own_names:
            return kp

    # 2. Explicit seller headers (e.g. "Verkauft von Amazon EU S.à r.l...." or next line)
    m = re.search(
        r"(?:verkauft\s+von|ausgestellt\s+von|rechnungssteller|leistender|anbieter)(?:\s*[:\n]\s*|\s+)([^\n]{3,110})",
        text,
        flags=re.IGNORECASE,
    )
    if m:
        candidate = _clean_vendor_name(m.group(1))
        if (
            candidate
            and candidate.casefold() not in own_names
            and not candidate.lower().startswith("ust-id")
        ):
            return candidate

    # 3. Company legal-form line (GmbH, UG, AG, S.à r.l., e.K., GbR, Studio, Praxis)
    company_re = re.compile(
        r"\b(?:GmbH|UG|AG|KG|OHG|GbR|e\.K\.|e\.V\.|S\.à\s*r\.l\.|Ltd\.?|Inc\.?|Studio|Praxis)\b"
    )
    skip_re = re.compile(
        r"(?:rechnungsadresse|lieferadresse|handelsregister|amtsgericht|stiftung|sitz der|www\.|http)",
        flags=re.IGNORECASE,
    )
    for ln in lines[:40]:
        if company_re.search(ln) and not skip_re.search(ln):
            cand = _clean_vendor_name(ln.split(" - ")[0].split(" – ")[0])
            if 3 <= len(cand) <= 100 and cand.casefold() not in own_names:
                return cand

    # 4. Known domain fallback (e.g. amazon.de)
    if "amazon" in low_text:
        return "Amazon"
    return ""


def _extract_title(lines, partner, reference):
    # Look for first product/service line right after an invoice table header
    header_idx = None
    for idx, ln in enumerate(lines):
        low = ln.casefold()
        if (
            "beschreibung" in low or "bezeichnung" in low or "leistung" in low or "artikel" in low
        ) and (
            "menge" in low or "preis" in low or "betrag" in low or "summe" in low or "einzel" in low
        ):
            header_idx = idx
            break

    if header_idx is not None:
        skip_subheaders = (
            "(ohne ust",
            "(inkl. ust",
            "zwischensumme",
            "ust.",
            "mwst",
            "stückpreis",
            "einzelpreis",
            "gesamtpreis",
            "versandkosten",
            "asin:",
            "rabatt",
        )
        for ln in lines[header_idx + 1 : header_idx + 8]:
            clean = ln.strip()
            low = clean.casefold()
            if not clean or any(low.startswith(s) for s in skip_subheaders):
                continue
            if re.fullmatch(r"[0-9.,€%\s]+", clean):
                continue
            # Trim trailing table columns (qty / prices) and long pipe-separated SEO titles
            clean = re.split(r"\s+\|\s+", clean)[0]
            clean = re.sub(r"\s+\d+\s+[0-9.,]+\s*€.*$", "", clean).strip(" -·|")
            if len(clean) >= 4:
                return clean[:120]

    if partner and reference:
        return f"{partner} ({reference})"[:120]
    if partner:
        return f"Beleg {partner}"[:120]
    return ""


def _apply_partner_memory_and_category(fields, text_hint=""):
    fields.setdefault("kind", "cost")
    partner = fields.get("partner", "").strip()

    # 1. Partner memory: reuse the last confirmed category & kind for this partner
    if partner:
        prev = (
            Entry.objects.filter(void=False, partner__iexact=partner)
            .order_by("-day", "-id")
            .first()
        )
        if prev and prev.category in CATEGORIES.get(prev.kind, {}):
            fields["kind"] = prev.kind
            fields["category"] = prev.category
            fields["category_reason"] = f"Aus früherem Vorgang mit „{partner}“ übernommen"
            return

    # 2. Keyword heuristic for expense categories
    haystack = f"{partner} {fields.get('title', '')} {text_hint}".casefold()
    for cat_code, words in CATEGORY_KEYWORDS:
        if any(w in haystack for w in words):
            fields["category"] = cat_code
            fields["category_reason"] = "Anhand von Schlüsselwörtern im Beleg vorgeschlagen"
            return


def parse_invoice_text(text, filename=""):
    """Extract structured German/bilingual receipt fields from raw PDF or OCR text."""
    fields = {}
    if not text or not text.strip():
        return fields

    normalized = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00a0", " ")
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in normalized.splitlines() if ln.strip()]

    own_names = set()
    biz = Business.objects.first()
    if biz:
        for val in (biz.name, biz.owner):
            if val and val.strip():
                own_names.add(val.strip().casefold())

    # 1. Amount (prioritize explicit total keywords, then fallback to largest Euro value)
    for pat in AMOUNT_PATTERNS:
        hits = list(re.finditer(pat, normalized, flags=re.IGNORECASE))
        valid_cents = [c for h in hits if (c := _parse_cents_safe(h.group(1))) and c > 0]
        if valid_cents:
            fields["amount"] = format_cents(valid_cents[-1])
            break
    if "amount" not in fields:
        euro_hits = re.findall(
            r"(?:€|EUR)\s*([0-9]{1,3}(?:\.[0-9]{3})*,[0-9]{2}|[0-9]+,[0-9]{2})"
            r"|([0-9]{1,3}(?:\.[0-9]{3})*,[0-9]{2}|[0-9]+,[0-9]{2})\s*(?:€|EUR)",
            normalized,
        )
        candidates = [
            c for a, b in euro_hits if (c := _parse_cents_safe(a or b)) and 0 < c < 10_000_000_00
        ]
        if candidates:
            fields["amount"] = format_cents(max(candidates))

    # 2. Dates (invoice date, combined invoice/delivery date, service date, due date)
    max_year = timezone.localdate().year + 1

    def find_labeled_date(label_regex):
        m = re.search(
            label_regex + r"[\s:/\-]{0,20}" + DATE_TOKEN,
            normalized,
            flags=re.IGNORECASE,
        )
        if not m:
            return None
        return _parse_date_match(m)

    combined_day = find_labeled_date(r"rechnungsdatum\s*/\s*(?:liefer|leistungs)datum")
    if combined_day and combined_day.year <= max_year:
        fields["day"] = combined_day.isoformat()
        fields["service_day"] = combined_day.isoformat()
    else:
        inv_day = find_labeled_date(r"(?:rechnungsdatum|belegdatum|invoice\s+date|datum)")
        if inv_day and inv_day.year <= max_year:
            fields["day"] = inv_day.isoformat()
        svc_day = find_labeled_date(r"(?:leistungsdatum|lieferdatum|delivery\s+date)")
        if svc_day and svc_day.year <= max_year:
            fields["service_day"] = svc_day.isoformat()

    due_day = find_labeled_date(r"(?:zahlbar\s+bis|fällig\s+am|fälligkeitsdatum|due\s+date)")
    if due_day:
        fields["due"] = due_day.isoformat()

    # Fallback date: first valid date in document (excluding far future)
    if "day" not in fields:
        for m in re.finditer(DATE_TOKEN, normalized):
            d = _parse_date_match(m)
            if d and d.year <= max_year:
                fields["day"] = d.isoformat()
                break

    # 3. Invoice / receipt reference number
    ref_match = re.search(
        r"(?<!zahlungs)(?<!bestell)(?:rechnungsnummer|rechnungs-?nr\.?|rechnung\s+nr\.?|rg\.?-?nr\.?|beleg-?nr\.?|invoice\s+(?:no\.?|number))\s*[:#]?\s*([A-Z0-9][A-Z0-9/\-_.]{2,45})",
        normalized,
        flags=re.IGNORECASE,
    )
    if ref_match:
        ref = ref_match.group(1).strip(".,;:")
        if not ref.lower().startswith(("http", "www")):
            fields["reference"] = ref[:60]

    # 4. Partner / vendor
    partner = _extract_partner(normalized, lines, own_names)
    if partner:
        fields["partner"] = partner

    # 5. Title from first line item or partner/filename fallback
    title = _extract_title(lines, partner, fields.get("reference", ""))
    if not title and filename:
        stem = re.sub(r"[_\-]+", " ", Path(filename).stem).strip()
        if stem:
            title = stem[:120]
    if title:
        fields["title"] = title

    # 6. Partner memory & category suggestion
    _apply_partner_memory_and_category(fields, text_hint=normalized[:2000])
    return fields


def extract_receipt_data(data, filename):
    """Run the 3-stage local extraction pipeline on raw uploaded bytes."""
    suffix = Path(filename or "").suffix.lower()
    result = {
        "ok": True,
        "source": "none",
        "source_label": "",
        "fields": {},
        "raw_text": "",
        "warning": "",
    }

    if not data or len(data) > 12 * 1024 * 1024:
        return {**result, "ok": False, "warning": "Datei ist leer oder größer als 12 MB."}

    # Stage 1: Direct XML E-Invoice
    if suffix == ".xml":
        if len(data) > 4 * 1024 * 1024:
            return {**result, "ok": False, "warning": "XML-Datei ist größer als 4 MB."}
        parsed = parse_einvoice_xml(data)
        if parsed:
            result.update(
                source="e_invoice",
                source_label="Aus E-Rechnung (XML) ausgelesen — höchste Genauigkeit",
                fields=parsed,
            )
            return result
        return {
            **result,
            "warning": "XML wurde gespeichert, entspricht aber keinem erkannten XRechnung-/ZUGFeRD-Format.",
        }

    # Stage 1b & 2: PDF (check embedded ZUGFeRD XML first, then PDF text, then embedded image OCR)
    if suffix == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(data))
        except (PdfReadError, OSError, ValueError, TypeError):
            return {**result, "ok": False, "warning": "PDF konnte nicht gelesen werden."}

        if getattr(reader, "is_encrypted", False):
            return {
                **result,
                "ok": False,
                "warning": (
                    "Das PDF ist passwortgeschützt und kann nicht automatisch ausgelesen werden. "
                    "Die Datei kann trotzdem als Original gespeichert werden."
                ),
            }

        embedded = _extract_embedded_xml_from_pdf(reader)
        if embedded:
            result.update(
                source="e_invoice",
                source_label="Aus eingebetteter ZUGFeRD-/Factur-X-XML ausgelesen",
                fields=embedded,
            )
            return result

        try:
            pages_text = list(reader.pages[:5])
        except (PdfReadError, KeyError, ValueError, TypeError, AttributeError, NotImplementedError):
            return {
                **result,
                "ok": False,
                "warning": "PDF-Seiten konnten nicht gelesen werden. Bitte Felder manuell ausfüllen.",
            }

        page_texts = []
        for page in pages_text:
            try:
                txt = page.extract_text() or ""
                if txt.strip():
                    page_texts.append(txt)
            except (PdfReadError, KeyError, ValueError, TypeError, AttributeError):
                continue
        combined = "\n".join(page_texts).strip()
        if len(re.sub(r"\s+", "", combined)) >= 25:
            fields = parse_invoice_text(combined, filename=filename)
            result.update(
                source="pdf_text",
                source_label="Aus PDF-Text ausgelesen — bitte kurz prüfen",
                fields=fields,
                raw_text=combined[:4000],
            )
            return result

        # Stage 3 fallback for scanned image-only PDFs: extract embedded images and OCR
        ocr_chunks = []
        ocr_warn = ""
        for page in pages_text[:2]:
            try:
                imgs = list(page.images)[:2]
            except (
                PdfReadError,
                KeyError,
                ValueError,
                TypeError,
                AttributeError,
                NotImplementedError,
            ):
                imgs = []
            for img_file in imgs:
                try:
                    im = checked_image(img_file.data)
                    txt, warn = _run_tesseract(im)
                    if warn:
                        ocr_warn = warn
                        break
                    if txt and txt.strip():
                        ocr_chunks.append(txt)
                except (
                    ValidationError,
                    PdfReadError,
                    OSError,
                    ValueError,
                    TypeError,
                    NotImplementedError,
                ):
                    continue
            if ocr_warn:
                break
        if ocr_chunks:
            ocr_text = "\n".join(ocr_chunks).strip()
            result.update(
                source="ocr",
                source_label="Per lokalem OCR aus gescanntem PDF ausgelesen — bitte prüfen",
                fields=parse_invoice_text(ocr_text, filename=filename),
                raw_text=ocr_text[:4000],
            )
            return result
        result["warning"] = (
            ocr_warn or "Das PDF enthält keinen lesbaren Text. Bitte Felder manuell ausfüllen."
        )
        return result

    # Stage 3: Image upload (JPG / PNG)
    if suffix in (".jpg", ".jpeg", ".png"):
        try:
            im = checked_image(data)
        except (ValidationError, OSError, ValueError):
            return {**result, "ok": False, "warning": "Bild konnte nicht gelesen werden."}
        txt, warn = _run_tesseract(im)
        if warn:
            result["warning"] = warn
            return result
        if txt and txt.strip():
            result.update(
                source="ocr",
                source_label="Per lokalem OCR aus Bild ausgelesen — bitte prüfen",
                fields=parse_invoice_text(txt, filename=filename),
                raw_text=txt[:4000],
            )
            return result
        result["warning"] = "Aus dem Bild konnte kein Text erkannt werden. Bitte manuell ausfüllen."
        return result

    return {
        **result,
        "ok": False,
        "warning": "Dateityp wird für automatisches Auslesen nicht unterstützt.",
    }
