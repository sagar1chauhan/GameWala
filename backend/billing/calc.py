"""GST maths – pure python, no Django. Rates come from products/categories/settings (never hard-coded here).

Place of supply: same state as shop → CGST + SGST (half each); other state → IGST.
NOTE: Tax treatment must be verified by the owner's CA (see docs/INTEGRATIONS.md → GST)."""
from decimal import ROUND_HALF_UP, Decimal

D0 = Decimal("0")
D100 = Decimal("100")
CENT = Decimal("0.01")


def q2(x) -> Decimal:
    return Decimal(str(x)).quantize(CENT, rounding=ROUND_HALF_UP)


def compute_line(qty, unit_price, gst_rate=0, discount_type="amount", discount_value=0,
                 inclusive=True, interstate=False, gst_bill=True):
    qty = Decimal(str(qty or 0))
    price = Decimal(str(unit_price or 0))
    rate = Decimal(str(gst_rate or 0)) if gst_bill else D0
    gross = q2(qty * price)
    dv = Decimal(str(discount_value or 0))
    discount = q2(gross * dv / D100) if discount_type == "percent" else q2(dv)
    discount = max(D0, min(discount, gross))
    net = gross - discount
    if rate == 0:
        taxable, tax = net, D0
    elif inclusive:
        taxable = q2(net * D100 / (D100 + rate))
        tax = net - taxable
    else:
        taxable = net
        tax = q2(net * rate / D100)
    if interstate:
        cgst = sgst = D0
        igst = tax
    else:
        cgst = q2(tax / 2)
        sgst = tax - cgst
        igst = D0
    return {"gross": gross, "discount": discount, "taxable": taxable, "gst_rate": rate, "cgst": cgst,
            "sgst": sgst, "igst": igst, "tax": tax, "total": taxable + tax}


def compute_invoice(lines, exchange_adjustment=0, round_off=True):
    """lines: list of dicts returned by compute_line. Returns totals + tax summary by rate."""
    t = {k: D0 for k in ("gross", "discount", "taxable", "cgst", "sgst", "igst", "tax", "total")}
    by_rate = {}
    for ln in lines:
        for k in t:
            t[k] += ln[k]
        r = by_rate.setdefault(str(ln["gst_rate"]), {"rate": ln["gst_rate"], "taxable": D0, "cgst": D0, "sgst": D0, "igst": D0})
        for k in ("taxable", "cgst", "sgst", "igst"):
            r[k] += ln[k]
    exch = q2(exchange_adjustment or 0)
    payable = t["total"] - exch
    rounded = payable.quantize(Decimal("1"), rounding=ROUND_HALF_UP) if round_off else payable
    return {**t, "exchange_adjustment": exch, "round_off": rounded - payable, "grand_total": rounded,
            "tax_summary": sorted(by_rate.values(), key=lambda r: r["rate"])}


def is_interstate(shop_state_code, customer_state_code):
    """No customer state known → treat as local sale (B2C at counter)."""
    if not customer_state_code or not shop_state_code:
        return False
    return str(shop_state_code).zfill(2) != str(customer_state_code).zfill(2)
