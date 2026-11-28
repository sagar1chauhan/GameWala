"""Shared ReportLab helpers (fonts with ₹ support, colours, QR)."""
import os

from reportlab.graphics.barcode import qr
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

ACCENT = colors.HexColor("#6d28d9")
DARK = colors.HexColor("#12141c")
MUTED = colors.HexColor("#6b7280")
LINE = colors.HexColor("#e5e7eb")

_FONT = None


def fonts():
    """Use DejaVu (has ₹) when available, else Helvetica and 'Rs.'"""
    global _FONT
    if _FONT:
        return _FONT
    here = os.path.dirname(__file__)
    candidates = [
        (os.path.join(here, "fonts", "DejaVuSans.ttf"), os.path.join(here, "fonts", "DejaVuSans-Bold.ttf")),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
    ]
    for reg, bold in candidates:
        if os.path.exists(reg) and os.path.exists(bold):
            try:
                pdfmetrics.registerFont(TTFont("GW", reg))
                pdfmetrics.registerFont(TTFont("GW-Bold", bold))
                _FONT = ("GW", "GW-Bold", "₹")
                return _FONT
            except Exception:
                continue
    _FONT = ("Helvetica", "Helvetica-Bold", "Rs.")
    return _FONT


def qr_drawing(text, size=80):
    w = qr.QrCodeWidget(text)
    b = w.getBounds()
    bw, bh = b[2] - b[0], b[3] - b[1]
    d = Drawing(size, size, transform=[size / bw, 0, 0, size / bh, 0, 0])
    d.add(w)
    return d


def qr_svg(text, size=220):
    from reportlab.graphics import renderSVG

    return renderSVG.drawToString(qr_drawing(text, size))


def inr(v):
    from core.india import format_inr

    return format_inr(v).replace("₹", fonts()[2])
