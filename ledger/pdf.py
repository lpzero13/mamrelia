"""Zero-dependency local PDF 1.4 generator for DIN-5008 German invoices and EÜR reports."""

import re
from datetime import date


def format_iban(raw):
    """Format IBANs or pure numeric account numbers cleanly in uppercase 4-character blocks."""
    text = str(raw or "").strip()
    if not text:
        return ""
    compact = re.sub(r"[\s\-]+", "", text).upper()
    if re.fullmatch(r"[A-Z]{2}[0-9]{2}[A-Z0-9]{8,30}", compact) or re.fullmatch(
        r"[0-9]{6,34}", compact
    ):
        return " ".join(compact[i : i + 4] for i in range(0, len(compact), 4))[:42]
    return re.sub(r"\s+", " ", text)[:42]


def format_bic(raw):
    """Normalize a BIC/SWIFT code (uppercase, no whitespace)."""
    return re.sub(r"\s+", "", str(raw or "")).upper()[:20]


# Approximate Helvetica (Type1) glyph widths in 1/1000 em for clean alignment & wrapping.
_W_NARROW = set("ijlI1!|.,:;'` ")
_W_WIDE = set("MWmw@%€")
_W_UPPER = set("ABCDEFGHJKLNOPQRSTUVXYZÄÖÜ")
_W_DIGIT = set("0123456789")


def _char_width(ch, bold=False):
    if ch in _W_NARROW:
        w = 278 if ch != "1" else 556
    elif ch in _W_WIDE:
        w = 833 if ch in "MW" else 722
    elif ch in _W_DIGIT:
        w = 556
    elif ch in _W_UPPER:
        w = 667
    elif ch == "-":
        w = 333
    else:
        w = 520
    return int(w * (1.06 if bold else 1.0))


def text_width(text, size, bold=False):
    return sum(_char_width(c, bold) for c in text) * size / 1000.0


def _pdf_escape(text):
    clean = (
        str(text or "")
        .replace("\u2212", "-")
        .replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u00a0", " ")
    )
    raw = clean.encode("cp1252", errors="replace")
    out = []
    for b in raw:
        if b in (40, 41, 92):  # ( ) \
            out.append(f"\\{chr(b)}")
        elif 32 <= b <= 126:
            out.append(chr(b))
        else:
            out.append(f"\\{b:03o}")
    return "".join(out)


def wrap_text(text, max_width, size, bold=False):
    lines = []
    for para in str(text or "").splitlines() or [""]:
        if not para.strip():
            lines.append("")
            continue
        words = para.split(" ")
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if text_width(candidate, size, bold) <= max_width or not current:
                current = candidate
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
    return lines


def eur_str(cents):
    sign = "-" if cents < 0 else ""
    whole, frac = divmod(abs(int(cents)), 100)
    return f"{sign}{whole:,}".replace(",", ".") + f",{frac:02d} €"


def day_str(d):
    if not d:
        return ""
    if isinstance(d, date):
        return d.strftime("%d.%m.%Y")
    return str(d)


class PDFCanvas:
    """Minimal A4 (595.28 x 841.89 pt) multi-page PDF 1.4 canvas."""

    WIDTH = 595.28
    HEIGHT = 841.89
    LEFT = 56.0
    RIGHT = 539.28
    TOP = 790.0
    BOTTOM = 72.0

    def __init__(self, footer_lines=None):
        self.pages = []
        self.ops = []
        self.y = self.TOP
        self.footer_lines = footer_lines or []
        self._new_page()

    def _new_page(self):
        if self.ops:
            self.pages.append(self.ops)
        self.ops = []
        self.y = self.TOP

    def ensure_space(self, needed):
        if self.y - needed < self.BOTTOM:
            self._new_page()

    def set_color(self, r, g, b):
        self.ops.append(f"{r:.3f} {g:.3f} {b:.3f} rg")

    def set_stroke(self, r, g, b, width=0.6):
        self.ops.append(f"{r:.3f} {g:.3f} {b:.3f} RG {width:.2f} w")

    def line(self, x1, y1, x2, y2, color=(0.90, 0.86, 0.81), width=0.6):
        self.set_stroke(*color, width)
        self.ops.append(f"{x1:.2f} {y1:.2f} m {x2:.2f} {y2:.2f} l S")

    def rect_fill(self, x, y, w, h, color=(0.97, 0.94, 0.88)):
        self.set_color(*color)
        self.ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re f")

    def rect_stroke(self, x, y, w, h, color=(0.86, 0.80, 0.72), width=0.6):
        self.set_stroke(*color, width)
        self.ops.append(f"{x:.2f} {y:.2f} {w:.2f} {h:.2f} re S")

    def draw_text(self, x, y, text, size=10, bold=False, color=(0.18, 0.14, 0.10), align="left"):
        font = "/F2" if bold else "/F1"
        if align == "right":
            x = x - text_width(text, size, bold)
        elif align == "center":
            x = x - text_width(text, size, bold) / 2.0
        self.set_color(*color)
        self.ops.append(f"BT {font} {size:.1f} Tf {x:.2f} {y:.2f} Td ({_pdf_escape(text)}) Tj ET")

    def paragraph(self, text, size=9.5, bold=False, color=(0.18, 0.14, 0.10), leading=13.5, x=None):
        x = self.LEFT if x is None else x
        max_w = self.RIGHT - x
        for ln in wrap_text(text, max_w, size, bold):
            self.ensure_space(leading + 4)
            if ln:
                self.draw_text(x, self.y, ln, size=size, bold=bold, color=color)
            self.y -= leading

    def build(self):
        if self.ops:
            self.pages.append(self.ops)
        total = len(self.pages)
        # Render footer + page numbers onto every page
        for idx, page_ops in enumerate(self.pages, start=1):
            extra = []
            extra.append("0.900 0.860 0.810 RG 0.50 w")
            extra.append(f"{self.LEFT:.2f} 54.00 m {self.RIGHT:.2f} 54.00 l S")
            pg_label = f"Seite {idx} von {total}"
            px = self.RIGHT - text_width(pg_label, 7.5, False)
            max_first_w = px - self.LEFT - 12.0
            fy = 43.0
            for f_idx, fl in enumerate(self.footer_lines[:3]):
                line_txt = wrap_text(fl, max_first_w, 7.5, False)[0] if (f_idx == 0 and fl) else fl
                extra.append(
                    f"0.460 0.400 0.340 rg BT /F1 7.5 Tf {self.LEFT:.2f} {fy:.2f} Td "
                    f"({_pdf_escape(line_txt)}) Tj ET"
                )
                fy -= 10.0
            extra.append(
                f"0.460 0.400 0.340 rg BT /F1 7.5 Tf {px:.2f} 43.00 Td "
                f"({_pdf_escape(pg_label)}) Tj ET"
            )
            page_ops.extend(extra)

        objects = []

        def add_obj(body):
            objects.append(body)
            return len(objects)

        catalog_id = add_obj("")
        pages_id = add_obj("")
        f1_id = add_obj(
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
        )
        f2_id = add_obj(
            "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
        )

        page_ids = []
        for page_ops in self.pages:
            stream = "\n".join(page_ops).encode("ascii")
            content_id = add_obj(
                f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream"
            )
            pid = add_obj(
                f"<< /Type /Page /Parent {pages_id} 0 R "
                f"/MediaBox [0 0 {self.WIDTH:.2f} {self.HEIGHT:.2f}] "
                f"/Resources << /Font << /F1 {f1_id} 0 R /F2 {f2_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            )
            page_ids.append(pid)

        kids = " ".join(f"{pid} 0 R" for pid in page_ids)
        objects[pages_id - 1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>"
        objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>"

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for idx, obj in enumerate(objects, start=1):
            offsets.append(len(out))
            out.extend(f"{idx} 0 obj\n".encode("ascii"))
            if isinstance(obj, bytes):
                out.extend(obj)
            else:
                out.extend(obj.encode("ascii"))
            out.extend(b"\nendobj\n")

        xref_pos = len(out)
        out.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
        out.extend(b"0000000000 65535 f \n")
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        out.extend(
            (
                f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
                f"startxref\n{xref_pos}\n%%EOF\n"
            ).encode("ascii")
        )
        return bytes(out)


def render_invoice_pdf(invoice, lines):
    """Render an invoice or cancellation invoice as a clean German A4 PDF."""
    sender = invoice.sender_snapshot or {}
    biz_name = sender.get("business_name") or "Mamrelia"
    owner = sender.get("owner") or ""
    street = sender.get("street") or ""
    city_line = " ".join(p for p in (sender.get("postal_code"), sender.get("city")) if p)
    contact_parts = [p for p in (sender.get("email"), sender.get("phone")) if p]
    bank_name = (sender.get("bank_name") or "").strip()
    formatted_iban = format_iban(sender.get("iban"))
    formatted_bic = format_bic(sender.get("bic"))
    account_holder = (sender.get("account_holder") or owner or biz_name or "").strip()
    bank_parts = [
        p
        for p in (
            bank_name,
            f"IBAN: {formatted_iban}" if formatted_iban else "",
            f"BIC: {formatted_bic}" if formatted_bic else "",
        )
        if p
    ]
    footer = []
    addr_line = " · ".join(p for p in (biz_name, owner, street, city_line) if p)
    if addr_line:
        footer.append(addr_line)
    if bank_parts:
        footer.append(" · ".join(bank_parts))
    tax_line = " · ".join(
        p
        for p in (
            f"Steuernummer / USt-ID: {sender['tax_number']}" if sender.get("tax_number") else "",
            *contact_parts,
        )
        if p
    )
    if tax_line:
        footer.append(tax_line)

    c = PDFCanvas(footer_lines=footer)
    accent = (0.60, 0.42, 0.16)
    sub = (0.46, 0.40, 0.34)

    # Top brand header
    c.draw_text(c.LEFT, c.y, biz_name, size=18, bold=True, color=accent)
    if owner:
        c.draw_text(c.LEFT, c.y - 16, owner, size=9.5, color=sub)
    # Right sender block
    ry = c.y + 2
    for part in [street, city_line, *contact_parts]:
        if part:
            c.draw_text(c.RIGHT, ry, part, size=8.5, color=sub, align="right")
            ry -= 11.5

    c.y -= 42
    c.line(c.LEFT, c.y, c.RIGHT, c.y, color=(0.82, 0.87, 0.85), width=0.8)
    c.y -= 24

    # Compact return line (DIN 5008 window area)
    compact_sender = " · ".join(p for p in (biz_name, street, city_line) if p)
    if compact_sender:
        c.draw_text(c.LEFT, c.y, compact_sender, size=7.5, color=sub)
        c.y -= 14

    # Recipient left + metadata box right
    block_top = c.y
    c.draw_text(c.LEFT, c.y, invoice.recipient_name, size=10.5, bold=True)
    rec_y = c.y - 14
    for addr_ln in (invoice.recipient_address or "").splitlines():
        if addr_ln.strip():
            c.draw_text(c.LEFT, rec_y, addr_ln.strip(), size=10)
            rec_y -= 13.5

    meta = [
        ("Rechnungsnr." if invoice.kind == "invoice" else "Stornonr.", invoice.number or "ENTWURF"),
        ("Rechnungsdatum", day_str(invoice.issue_day)),
    ]
    if invoice.service_day:
        svc = day_str(invoice.service_day)
        if invoice.service_end and invoice.service_end != invoice.service_day:
            svc = f"{svc} - {day_str(invoice.service_end)}"
        meta.append(("Leistungsdatum", svc))
    if invoice.due_day and invoice.kind == "invoice":
        meta.append(("Zahlbar bis", day_str(invoice.due_day)))
    if invoice.cancels_id and invoice.cancels.number:
        meta.append(("Zu Rechnung", invoice.cancels.number))
    if sender.get("tax_number"):
        meta.append(("Steuernummer", sender["tax_number"]))

    my = block_top
    for label, val in meta:
        c.draw_text(355, my, label, size=9, color=sub)
        c.draw_text(c.RIGHT, my, val, size=9, bold=(label.endswith("nr.")), align="right")
        my -= 13.5

    c.y = min(rec_y, my) - 24

    # Title
    heading = (
        f"Stornorechnung {invoice.number}"
        if invoice.kind == "correction"
        else f"Rechnung {invoice.number or '(Entwurf)'}"
    )
    c.draw_text(c.LEFT, c.y, heading, size=15, bold=True, color=accent)
    c.y -= 22

    if invoice.intro_text:
        c.paragraph(invoice.intro_text, size=9.5, leading=13.5)
        c.y -= 10

    # Table header
    show_vat = invoice.vat_status == "standard" or invoice.vat_cents != 0
    c.ensure_space(40)
    c.rect_fill(c.LEFT, c.y - 5, c.RIGHT - c.LEFT, 20, color=(0.97, 0.94, 0.88))
    c.draw_text(c.LEFT + 6, c.y + 1, "Pos.", size=8.5, bold=True, color=accent)
    c.draw_text(c.LEFT + 34, c.y + 1, "Leistung", size=8.5, bold=True, color=accent)
    c.draw_text(332, c.y + 1, "Menge", size=8.5, bold=True, color=accent, align="right")
    c.draw_text(412, c.y + 1, "Einzelpreis", size=8.5, bold=True, color=accent, align="right")
    if show_vat:
        c.draw_text(458, c.y + 1, "USt", size=8.5, bold=True, color=accent, align="right")
    c.draw_text(c.RIGHT - 6, c.y + 1, "Betrag", size=8.5, bold=True, color=accent, align="right")
    c.y -= 20

    # Lines
    for idx, ln in enumerate(lines, start=1):
        desc_lines = wrap_text(ln.description, 185, 8.5) if ln.description else []
        title_lines = wrap_text(ln.title, 185, 9.5, bold=True)
        row_h = max(18, len(title_lines) * 12.5 + len(desc_lines) * 11 + 8)
        c.ensure_space(row_h + 10)
        top_y = c.y
        c.draw_text(c.LEFT + 6, top_y, str(idx), size=9, color=sub)
        ty = top_y
        for tl in title_lines:
            c.draw_text(c.LEFT + 34, ty, tl, size=9.5, bold=True)
            ty -= 12.5
        for dl in desc_lines:
            c.draw_text(c.LEFT + 34, ty, dl, size=8.5, color=sub)
            ty -= 11
        qty_txt = f"{ln.quantity_display} {ln.unit}".strip()
        c.draw_text(332, top_y, qty_txt, size=9, align="right")
        c.draw_text(412, top_y, eur_str(ln.unit_cents), size=9, align="right")
        if show_vat:
            c.draw_text(458, top_y, f"{ln.vat_rate} %", size=9, color=sub, align="right")
        amount_col = ln.net_cents if show_vat else ln.gross_cents
        c.draw_text(c.RIGHT - 6, top_y, eur_str(amount_col), size=9.5, bold=True, align="right")
        c.y = top_y - row_h
        c.line(c.LEFT, c.y + 5, c.RIGHT, c.y + 5, color=(0.90, 0.93, 0.92), width=0.5)

    # Totals block
    c.y -= 8
    c.ensure_space(80)
    if show_vat:
        c.draw_text(370, c.y, "Nettobetrag", size=9.5, color=sub)
        c.draw_text(c.RIGHT - 6, c.y, eur_str(invoice.net_cents), size=9.5, align="right")
        c.y -= 15
        by_rate = {}
        for ln in lines:
            by_rate[ln.vat_rate] = by_rate.get(ln.vat_rate, 0) + ln.vat_cents
        for rate, vc in sorted(by_rate.items()):
            if rate or vc:
                c.draw_text(370, c.y, f"Umsatzsteuer {rate} %", size=9.5, color=sub)
                c.draw_text(c.RIGHT - 6, c.y, eur_str(vc), size=9.5, align="right")
                c.y -= 15
    c.line(360, c.y + 6, c.RIGHT, c.y + 6, color=accent, width=1.0)
    c.y -= 8
    total_label = "Gutschriftsbetrag" if invoice.kind == "correction" else "Rechnungsbetrag"
    c.draw_text(370, c.y, total_label, size=11, bold=True, color=accent)
    c.draw_text(
        c.RIGHT - 6,
        c.y,
        eur_str(invoice.gross_cents),
        size=11.5,
        bold=True,
        color=accent,
        align="right",
    )
    c.y -= 26

    if invoice.vat_note:
        c.paragraph(invoice.vat_note, size=9, bold=True, color=sub, leading=13)
        c.y -= 8

    if invoice.cancel_reason and invoice.kind == "correction":
        c.paragraph(f"Begründung der Stornierung: {invoice.cancel_reason}", size=9, color=sub)
        c.y -= 8

    if invoice.outro_text:
        c.paragraph(invoice.outro_text, size=9.5, leading=13.5)
        c.y -= 10

    if bank_parts and invoice.kind == "invoice":
        left_rows = []
        if account_holder:
            left_rows.append(("Kontoinhaber", account_holder, True))
        if bank_name:
            left_rows.append(("Bank", bank_name, False))
        right_rows = []
        if formatted_iban:
            right_rows.append(("IBAN", formatted_iban, True))
        if formatted_bic:
            right_rows.append(("BIC", formatted_bic, False))
        n_rows = max(len(left_rows), len(right_rows), 1)
        box_h = 26.0 + n_rows * 15.0
        c.ensure_space(box_h + 12.0)
        box_top = c.y
        box_bottom = box_top - box_h
        box_w = c.RIGHT - c.LEFT
        c.rect_fill(c.LEFT, box_bottom, box_w, box_h, color=(0.97, 0.94, 0.88))
        c.rect_stroke(c.LEFT, box_bottom, box_w, box_h, color=(0.86, 0.80, 0.72), width=0.6)
        c.rect_fill(c.LEFT, box_bottom, 3.0, box_h, color=accent)
        c.draw_text(c.LEFT + 12, box_top - 14, "Bankverbindung", size=9.0, bold=True, color=accent)
        if invoice.number:
            c.draw_text(
                c.RIGHT - 10,
                box_top - 14,
                f"Verwendungszweck: {invoice.number}",
                size=8.0,
                color=sub,
                align="right",
            )
        c.line(
            c.LEFT + 12,
            box_top - 20,
            c.RIGHT - 10,
            box_top - 20,
            color=(0.88, 0.83, 0.75),
            width=0.5,
        )
        for idx in range(n_rows):
            ry = box_top - 33.0 - idx * 15.0
            if idx < len(left_rows):
                lbl, val, is_bold = left_rows[idx]
                c.draw_text(c.LEFT + 12, ry, lbl, size=8.0, color=sub)
                val_size = 8.8 if text_width(val, 8.8, is_bold) <= 152 else 7.8
                val_text = wrap_text(val, 152, val_size, is_bold)[0] if val else ""
                c.draw_text(c.LEFT + 72, ry, val_text, size=val_size, bold=is_bold)
            if idx < len(right_rows):
                lbl, val, is_bold = right_rows[idx]
                c.draw_text(292.0, ry, lbl, size=8.0, color=sub)
                val_size = 9.0 if (lbl == "IBAN" and len(val) <= 27) else 8.4
                if text_width(val, val_size, is_bold) > (c.RIGHT - 334.0):
                    val_size = 7.8
                c.draw_text(324.0, ry, val, size=val_size, bold=is_bold)
        c.y = box_bottom - 10.0

    return c.build()


def render_euer_summary_pdf(year, business, euer_data, vat_check):
    """Render a clean printable annual EÜR & AVEÜR summary PDF for tax filing."""
    c = PDFCanvas(
        footer_lines=[
            f"{business.name} · {business.owner} · EÜR-Jahreszusammenfassung {year}",
            "Interne Übertragungshilfe ohne Gewähr · Maßgeblich sind die amtlichen ELSTER-Formulare.",
        ]
    )
    accent = (0.60, 0.42, 0.16)
    sub = (0.46, 0.40, 0.34)

    c.draw_text(c.LEFT, c.y, f"EÜR-Jahresübersicht {year}", size=18, bold=True, color=accent)
    c.draw_text(c.LEFT, c.y - 18, f"{business.name} · {business.owner}", size=10, color=sub)
    c.y -= 36
    c.line(c.LEFT, c.y, c.RIGHT, c.y, color=accent, width=1.0)
    c.y -= 20

    # Key figures
    summary_rows = [
        ("Betriebseinnahmen (Zahlungen)", eur_str(euer_data["income_cents"])),
    ]
    if euer_data.get("exempt_in_cents"):
        summary_rows.append(
            (
                "Abzgl. steuerfreie Einnahmen (§ 3 Nr. 26/26a EStG, KZ 240)",
                eur_str(-euer_data["exempt_in_cents"]),
            )
        )
    summary_rows.extend(
        [
            (
                "Laufende Betriebsausgaben (ohne Anlagen)",
                eur_str(euer_data["operating_cost_cents"]),
            ),
            ("Absetzung für Abnutzung (AfA / GWG)", eur_str(euer_data["afa_cents"])),
            ("Anlagenabgänge (Restbuchwert)", eur_str(euer_data["disposal_book_cents"])),
            ("Anlagenabgänge (Verkaufserlös)", eur_str(euer_data["disposal_proceeds_cents"])),
            ("Vorläufiges EÜR-Ergebnis", eur_str(euer_data["profit_cents"])),
            ("Private Einlagen (gewinnneutral)", eur_str(euer_data["deposit_cents"])),
            ("Private Entnahmen (gewinnneutral)", eur_str(euer_data["draw_cents"])),
        ]
    )
    for label, val in summary_rows:
        is_total = label.startswith("Vorläufiges")
        if is_total:
            c.line(c.LEFT, c.y + 10, c.RIGHT, c.y + 10, color=accent, width=0.8)
        c.draw_text(
            c.LEFT,
            c.y,
            label,
            size=10,
            bold=is_total,
            color=accent if is_total else (0.18, 0.14, 0.10),
        )
        c.draw_text(
            c.RIGHT,
            c.y,
            val,
            size=10,
            bold=is_total,
            color=accent if is_total else (0.18, 0.14, 0.10),
            align="right",
        )
        c.y -= 16

    c.y -= 12
    c.draw_text(
        c.LEFT, c.y, "Anlage EÜR · Gliederung nach Positionen", size=12, bold=True, color=accent
    )
    c.y -= 18
    for row in euer_data["euer_lines"]:
        c.ensure_space(18)
        c.draw_text(c.LEFT, c.y, f"{row['code']} · {row['label']}", size=9.5)
        c.draw_text(c.RIGHT, c.y, eur_str(row["cents"]), size=9.5, bold=True, align="right")
        c.y -= 14.5

    if euer_data["aveuer_rows"]:
        c.y -= 14
        c.ensure_space(50)
        c.draw_text(c.LEFT, c.y, "Anlagenverzeichnis (AVEÜR)", size=12, bold=True, color=accent)
        c.y -= 18
        for a in euer_data["aveuer_rows"]:
            c.ensure_space(22)
            c.draw_text(
                c.LEFT,
                c.y,
                f"{a['name']} ({day_str(a['purchase_day'])}, {a['method_label']})",
                size=9,
                bold=True,
            )
            c.draw_text(
                c.RIGHT,
                c.y,
                f"AfA: {eur_str(a['afa_cents'])} · Rest: {eur_str(a['end_book_cents'])}",
                size=9,
                align="right",
            )
            c.y -= 14

    c.y -= 14
    c.ensure_space(45)
    c.draw_text(
        c.LEFT,
        c.y,
        "Umsatzsteuer- & Kleinunternehmer-Status (§ 19 UStG)",
        size=11,
        bold=True,
        color=accent,
    )
    c.y -= 16
    c.paragraph(
        f"Status: {vat_check['status_label']} · Laufender Umsatz {year}: {eur_str(vat_check['current_year_cents'])} "
        f"(inkl. offene Forderungen: {eur_str(vat_check['projected_cents'])}). {vat_check['headline']}",
        size=9,
        color=sub,
    )
    return c.build()
