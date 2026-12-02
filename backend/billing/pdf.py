"""Invoice / credit note PDF (ReportLab). `render_invoice_pdf` takes plain data so it can be tested without a DB."""
import io
from urllib.parse import quote

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from core.india import amount_in_words
from core.pdfkit import ACCENT, DARK, LINE, MUTED, fonts, inr, qr_drawing



def warranty_label(qty, unit="month"):
    """'15 days', '1 year', '6 months' (kept here so the PDF code stays DB-free)."""
    qty = int(qty or 0)
    if qty <= 0:
        return ""
    word = {"day": "day", "year": "year"}.get(unit or "month", "month")
    return f"{qty} {word}{'' if qty == 1 else 's'}"

def _styles():
    reg, bold, _ = fonts()
    return {
        "n": ParagraphStyle("n", fontName=reg, fontSize=8.5, leading=11, textColor=DARK),
        "s": ParagraphStyle("s", fontName=reg, fontSize=7.5, leading=9.5, textColor=MUTED),
        "b": ParagraphStyle("b", fontName=bold, fontSize=9, leading=12, textColor=DARK),
        "h": ParagraphStyle("h", fontName=bold, fontSize=16, leading=19, textColor=DARK),
        "t": ParagraphStyle("t", fontName=bold, fontSize=11, leading=14, textColor=ACCENT, alignment=2),
        "r": ParagraphStyle("r", fontName=reg, fontSize=8.5, leading=11, alignment=2),
        "rb": ParagraphStyle("rb", fontName=bold, fontSize=10, leading=13, alignment=2),
    }


def _esc(t):
    return (str(t or "")).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")


def render_invoice_pdf(d):
    """d: dict with shop, invoice, items, totals, tax_summary, payments, upi."""
    st = _styles()
    reg, bold, _ = fonts()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=12 * mm,
                            bottomMargin=12 * mm, title=d["invoice"]["number"], author=d["shop"]["shop_name"])
    shop, inv = d["shop"], d["invoice"]
    story = []
    logo = None
    if shop.get("logo_path"):
        try:
            logo = Image(shop["logo_path"], width=22 * mm, height=22 * mm, kind="proportional")
        except Exception:
            logo = None
    shop_block = [Paragraph(_esc(shop["shop_name"]), st["h"]),
                  Paragraph(_esc(f"{shop.get('address_line1', '')}, {shop.get('address_line2', '')}, {shop.get('city', '')}, "
                                 f"{shop.get('state', '')} - {shop.get('pincode', '')}"), st["n"]),
                  Paragraph(_esc(f"Phone: {shop.get('phone', '')}   Email: {shop.get('email', '')}"), st["n"])]
    if shop.get("gstin") and inv["kind"] == "gst":
        shop_block.append(Paragraph(f"<b>GSTIN:</b> {_esc(shop['gstin'])}   <b>State:</b> {_esc(shop.get('state'))} ({_esc(shop.get('state_code'))})", st["n"]))
    title = d.get("title") or ("TAX INVOICE" if inv["kind"] == "gst" else "BILL OF SUPPLY / INVOICE")
    meta = [Paragraph(title, st["t"]),
            Paragraph(f"<b>No:</b> {_esc(inv['number'])}", st["r"]),
            Paragraph(f"<b>Date:</b> {_esc(inv['date'])}", st["r"])]
    if inv["kind"] == "gst":
        meta.append(Paragraph(f"<b>Place of supply:</b> {_esc(inv.get('place_of_supply_name') or inv.get('place_of_supply'))}", st["r"]))
    if inv.get("status") == "cancelled":
        meta.append(Paragraph('<font color="#dc2626"><b>CANCELLED</b></font>', st["r"]))
    head = Table([[logo or "", shop_block, meta]], colWidths=[26 * mm, 95 * mm, 61 * mm])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story += [head, Spacer(1, 4 * mm)]

    bill_to = [Paragraph("BILL TO", st["s"]), Paragraph(_esc(inv.get("business_name") or inv["customer_name"]), st["b"])]
    if inv.get("business_name") and inv.get("customer_name"):
        bill_to.append(Paragraph(_esc(inv["customer_name"]), st["n"]))
    bill_to += [Paragraph(_esc(inv.get("customer_address") or ""), st["n"]),
                Paragraph(_esc(f"Phone: {inv.get('customer_phone', '')}  {inv.get('customer_email', '')}"), st["n"])]
    if inv.get("customer_gstin"):
        bill_to.append(Paragraph(f"<b>GSTIN:</b> {_esc(inv['customer_gstin'])}", st["n"]))
    extra = [Paragraph("DETAILS", st["s"]), Paragraph(_esc(f"Salesperson: {inv.get('salesperson', '')}"), st["n"])]
    if inv.get("order_no"):
        extra.append(Paragraph(_esc(f"Order: {inv['order_no']}"), st["n"]))
    if inv.get("ref"):
        extra.append(Paragraph(_esc(inv["ref"]), st["n"]))
    bt = Table([[bill_to, extra]], colWidths=[110 * mm, 72 * mm])
    bt.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fafafa")), ("PADDING", (0, 0), (-1, -1), 6)]))
    story += [bt, Spacer(1, 4 * mm)]

    gst = inv["kind"] == "gst"
    inter = inv.get("is_interstate")
    cols = ["#", "Item", "HSN", "Qty", "Rate", "Disc."]
    if gst:
        cols += ["Taxable", "IGST" if inter else "CGST+SGST", "GST"]
    cols += ["Amount"]
    rows = [[Paragraph(f"<b>{c}</b>", st["n"]) for c in cols]]
    for i, it in enumerate(d["items"], 1):
        desc = _esc(it["description"])
        if it.get("serial"):
            desc += f"<br/><font size=7 color='#6b7280'>S/N: {_esc(it['serial'])}</font>"
        if it.get("warranty_months"):
            desc += f"<br/><font size=7 color='#6b7280'>Warranty: {warranty_label(it['warranty_months'], it.get('warranty_unit'))}</font>"
        r = [str(i), Paragraph(desc, st["n"]), it.get("hsn_code") or "", str(it["qty"]).rstrip("0").rstrip("."),
             inr(it["unit_price"]), inr(it["discount"]) if float(it["discount"]) else "-"]
        if gst:
            tax = float(it["igst"]) if inter else float(it["cgst"]) + float(it["sgst"])
            r += [inr(it["taxable"]), inr(tax), f"{float(it['gst_rate']):g}%"]
        r += [inr(it["total"])]
        rows.append(r)
    widths = [6, 56, 14, 11, 21, 16] + ([22, 23, 13] if gst else []) + [24]
    scale = 182 / sum(widths)
    t = Table(rows, colWidths=[w * scale * mm for w in widths], repeatRows=1)
    t.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), reg), ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f3f0ff")), ("LINEBELOW", (0, 0), (-1, 0), 0.8, ACCENT),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, LINE), ("ALIGN", (3, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story += [t, Spacer(1, 3 * mm)]

    tot = d["totals"]
    trows = [["Gross", inr(tot["gross"])]]
    if float(tot["discount_total"]):
        trows.append(["Discount", "- " + inr(tot["discount_total"])])
    if gst:
        trows.append(["Taxable value", inr(tot["taxable_total"])])
        if inter:
            trows.append(["IGST", inr(tot["igst"])])
        else:
            trows += [["CGST", inr(tot["cgst"])], ["SGST", inr(tot["sgst"])]]
    if float(tot.get("exchange_adjustment") or 0):
        trows.append(["Exchange value (old device)", "- " + inr(tot["exchange_adjustment"])])
    if float(tot["round_off"]):
        trows.append(["Round off", inr(tot["round_off"])])
    trows.append([Paragraph("<b>Total</b>", st["b"]), Paragraph(f"<b>{inr(tot['total'])}</b>", st["rb"])])
    trows += [["Paid", inr(tot["amount_paid"])], ["Balance due", inr(tot["balance_due"])]]
    tt = Table(trows, colWidths=[45 * mm, 32 * mm])
    tt.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), reg), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                            ("ALIGN", (1, 0), (1, -1), "RIGHT"), ("LINEABOVE", (0, -3), (-1, -3), 0.8, ACCENT)]))

    left = [Paragraph(f"<b>Amount in words:</b> {_esc(amount_in_words(tot['total']))}", st["n"]), Spacer(1, 2 * mm)]
    if gst and d.get("tax_summary"):
        srows = [["GST %", "Taxable", "CGST", "SGST", "IGST"]] + [
            [f"{float(r['rate']):g}%", inr(r["taxable"]), inr(r["cgst"]), inr(r["sgst"]), inr(r["igst"])] for r in d["tax_summary"]]
        s = Table(srows, colWidths=[14 * mm, 22 * mm, 18 * mm, 18 * mm, 18 * mm])
        s.setStyle(TableStyle([("FONTNAME", (0, 0), (-1, -1), reg), ("FONTSIZE", (0, 0), (-1, -1), 7),
                               ("GRID", (0, 0), (-1, -1), 0.3, LINE), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f9fafb"))]))
        left.append(s)
    if d.get("payments"):
        left += [Spacer(1, 2 * mm), Paragraph("Payments: " + _esc(", ".join(f"{p['mode'].upper()} {inr(p['amount'])}" for p in d["payments"])), st["s"])]
    bottom = Table([[left, tt]], colWidths=[105 * mm, 77 * mm])
    bottom.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    story += [bottom, Spacer(1, 5 * mm)]

    qr_cell = ""
    upi = d.get("upi")
    if upi and upi.get("upi_id") and float(tot["balance_due"]) > 0:
        uri = (f"upi://pay?pa={quote(upi['upi_id'])}&pn={quote(upi.get('payee') or shop['shop_name'])}"
               f"&am={float(tot['balance_due']):.2f}&cu=INR&tn={quote(inv['number'])}")
        qr_cell = [qr_drawing(uri, 70), Paragraph("Scan to pay via UPI", st["s"])]
    elif d.get("verify_url"):
        qr_cell = [qr_drawing(d["verify_url"], 70), Paragraph("Scan to view this bill online", st["s"])]
    terms = [Paragraph("<b>Terms &amp; conditions</b>", st["n"]), Paragraph(_esc(inv.get("terms") or ""), st["s"])]
    if d.get("bank") and d["bank"].get("account_number"):
        b = d["bank"]
        terms.append(Paragraph(_esc(f"Bank: {b.get('bank_name')} · A/c {b.get('account_number')} · IFSC {b.get('ifsc')} · {b.get('account_name')}"), st["s"]))
    sign = [Spacer(1, 12 * mm), Paragraph(f"For <b>{_esc(shop['shop_name'])}</b>", st["r"]), Spacer(1, 8 * mm),
            Paragraph("Authorised signatory", st["r"])]
    ft = Table([[qr_cell, terms, sign]], colWidths=[28 * mm, 94 * mm, 60 * mm])
    ft.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEABOVE", (0, 0), (-1, 0), 0.6, LINE),
                            ("TOPPADDING", (0, 0), (-1, -1), 6)]))
    story += [ft, Spacer(1, 3 * mm), Paragraph(_esc(d.get("footer") or ""), ParagraphStyle("f", parent=st["s"], alignment=1))]
    if gst:
        story.append(Paragraph("This is a computer generated invoice.", ParagraphStyle("f2", parent=st["s"], alignment=1)))
    doc.build(story)
    return buf.getvalue()


def invoice_data(inv):
    from django.conf import settings
    from django.core import signing

    from core.india import STATE_CODES
    from site_settings.service import get_setting

    shop = dict(get_setting("business"))
    logo = shop.get("logo_url") or ""
    if logo.startswith(settings.MEDIA_URL):
        shop["logo_path"] = str(settings.MEDIA_ROOT / logo[len(settings.MEDIA_URL):])
    inv_cfg = get_setting("invoice")
    summary = {}
    for it in inv.items.all():
        r = summary.setdefault(str(it.gst_rate), {"rate": it.gst_rate, "taxable": 0, "cgst": 0, "sgst": 0, "igst": 0})
        for k in ("taxable", "cgst", "sgst", "igst"):
            r[k] += getattr(it, k)
    token = signing.dumps({"inv": inv.pk}, salt="invoice-public")
    return {
        "shop": shop,
        "invoice": {"number": inv.number or f"DRAFT-{inv.pk}", "date": inv.date.strftime("%d %b %Y"), "kind": inv.kind,
                    "status": inv.status, "customer_name": inv.customer_name, "business_name": inv.business_name,
                    "customer_address": inv.customer_address, "customer_phone": inv.customer_phone,
                    "customer_email": inv.customer_email, "customer_gstin": inv.customer_gstin,
                    "place_of_supply": inv.place_of_supply,
                    "place_of_supply_name": f"{STATE_CODES.get(inv.place_of_supply, '')} ({inv.place_of_supply})",
                    "is_interstate": inv.is_interstate, "terms": inv.terms,
                    "salesperson": str(inv.salesperson) if inv.salesperson_id else "",
                    "order_no": inv.order.number if inv.order_id else ""},
        "items": [{"description": i.description, "hsn_code": i.hsn_code, "serial": i.serial,
                   "warranty_months": i.warranty_months, "warranty_unit": i.warranty_unit, "qty": i.qty, "unit_price": i.unit_price, "discount": i.discount,
                   "taxable": i.taxable, "cgst": i.cgst, "sgst": i.sgst, "igst": i.igst, "gst_rate": i.gst_rate,
                   "total": i.total} for i in inv.items.all()],
        "totals": {"gross": inv.gross, "discount_total": inv.discount_total, "taxable_total": inv.taxable_total,
                   "cgst": inv.cgst, "sgst": inv.sgst, "igst": inv.igst, "exchange_adjustment": inv.exchange_adjustment,
                   "round_off": inv.round_off, "total": inv.total, "amount_paid": inv.amount_paid, "balance_due": inv.balance_due},
        "tax_summary": sorted(summary.values(), key=lambda r: r["rate"]),
        "payments": [{"mode": p.mode, "amount": p.amount} for p in inv.payments.all()],
        "upi": {"upi_id": get_setting("bank").get("upi_id"), "payee": get_setting("bank").get("upi_payee_name")} if inv_cfg.get("show_upi_qr") else None,
        "bank": get_setting("bank"),
        "verify_url": f"{settings.BACKEND_URL}/api/public/invoice/{token}/pdf/",
        "footer": inv_cfg.get("footer"),
    }


def invoice_pdf_bytes(inv):
    return render_invoice_pdf(invoice_data(inv))


def credit_note_pdf_bytes(cn):
    d = invoice_data(cn.invoice)
    d["title"] = "CREDIT NOTE"
    d["invoice"]["number"] = cn.number
    d["invoice"]["date"] = cn.date.strftime("%d %b %Y")
    d["invoice"]["ref"] = f"Against invoice {cn.invoice.number}. Reason: {cn.reason}"
    d["invoice"]["status"] = ""
    d["items"] = [{"description": r["description"], "hsn_code": "", "serial": "", "warranty_months": 0, "qty": r["qty"],
                   "unit_price": float(r["total"]) / max(float(r["qty"]), 1), "discount": 0, "taxable": r["taxable"],
                   "cgst": r["cgst"], "sgst": r["sgst"], "igst": r["igst"],
                   "gst_rate": 0, "total": r["total"]} for r in cn.items]
    d["totals"] = {"gross": cn.total, "discount_total": 0, "taxable_total": cn.taxable, "cgst": cn.cgst, "sgst": cn.sgst,
                   "igst": cn.igst, "exchange_adjustment": 0, "round_off": 0, "total": cn.total, "amount_paid": 0,
                   "balance_due": 0}
    d["tax_summary"] = []
    d["payments"] = []
    d["upi"] = None
    return render_invoice_pdf(d)