import calendar
from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.india import financial_year, is_valid_gstin, state_code_for
from site_settings.service import get_setting

from .calc import compute_invoice, compute_line, is_interstate, q2
from .models import CreditNote, Invoice, InvoiceItem, InvoicePayment, InvoiceSeries, WarrantyRecord


def add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def warranty_end(start: date, qty: int, unit: str) -> date:
    if unit == "day":
        return start + timedelta(days=qty)
    return add_months(start, qty * 12 if unit == "year" else qty)


def next_invoice_number(kind, on_date):
    inv_cfg = get_setting("invoice")
    fy = financial_year(on_date)
    prefix = {"gst": inv_cfg.get("gst_prefix", "GW"), "non_gst": inv_cfg.get("nongst_prefix", "GWN"),
              "credit": inv_cfg.get("credit_note_prefix", "GWCN")}[kind]
    width = int(inv_cfg.get("number_width") or 4)
    with transaction.atomic():
        s, _ = InvoiceSeries.objects.select_for_update().get_or_create(kind=kind, fy=fy, defaults={"prefix": prefix})
        n = s.next_number
        s.next_number += 1
        s.prefix = prefix
        s.save()
    return f"{prefix}/{fy}/{n:0{width}d}", fy


def save_draft(data, user, invoice=None):
    """Create or update a draft invoice from POS payload."""
    from catalog.models import Product
    from customers.models import Customer

    if invoice and invoice.status != Invoice.Status.DRAFT:
        raise ValidationError({"detail": "Only draft bills can be edited. Cancel with a credit note instead."})
    business = get_setting("business")
    shop_state = business.get("state_code") or state_code_for(business.get("state"))
    kind = data.get("kind") or Invoice.Kind.GST
    if kind not in Invoice.Kind.values:
        raise ValidationError({"kind": "Choose GST or Non-GST bill."})
    customer = None
    if data.get("customer"):
        customer = Customer.objects.filter(pk=data["customer"]).first()
        if not customer:
            raise ValidationError({"customer": "Customer not found."})
    gstin = (data.get("customer_gstin") if "customer_gstin" in data else (customer.gstin if customer else "")) or ""
    gstin = gstin.strip().upper()
    if gstin and not is_valid_gstin(gstin):
        raise ValidationError({"customer_gstin": "GSTIN is not valid."})
    if customer and gstin and data.get("save_gstin_to_profile") and customer.gstin != gstin:
        customer.gstin = gstin
        customer.state_code = gstin[:2]
        customer.customer_type = "business"
        customer.save(update_fields=["gstin", "state_code", "customer_type"])
    cust_state = data.get("customer_state") or (customer.state if customer else "")
    cust_state_code = gstin[:2] if gstin else (data.get("customer_state_code") or (customer.state_code if customer else "")
                                                or state_code_for(cust_state))
    interstate = kind == "gst" and is_interstate(shop_state, cust_state_code)
    inclusive = data.get("prices_include_tax", get_setting("invoice").get("prices_include_tax", True))
    items = data.get("items") or []
    if not items:
        raise ValidationError({"items": "Add at least one item."})

    inv = invoice or Invoice(created_by=user, salesperson=user)
    inv.kind = kind
    inv.date = data.get("date") or timezone.localdate()
    inv.customer = customer
    inv.customer_name = data.get("customer_name") or (customer.name if customer else "") or "Walk-in customer"
    inv.customer_phone = data.get("customer_phone") or (customer.phone if customer else "")
    inv.customer_email = data.get("customer_email") or (customer.email if customer else "")
    inv.customer_address = data.get("customer_address") or (customer.full_address if customer else "")
    inv.customer_state = cust_state
    inv.customer_state_code = cust_state_code or ""
    inv.customer_gstin = gstin if kind == "gst" else ""
    inv.business_name = data.get("business_name") or (customer.business_name if customer else "")
    inv.place_of_supply = (cust_state_code or shop_state or "")[:2]
    inv.is_interstate = interstate
    inv.prices_include_tax = bool(inclusive)
    inv.notes = data.get("notes", "")
    inv.terms = data.get("terms") or get_setting("invoice").get("terms", "")
    inv.order_id = data.get("order") or inv.order_id
    inv.exchange_id = data.get("exchange") or inv.exchange_id
    inv.repair_id = data.get("repair") or inv.repair_id
    inv.due_date = data.get("due_date") or None
    lines, rows = [], []
    for it in items:
        product = Product.all_objects.filter(pk=it.get("product")).first() if it.get("product") else None
        rate = Decimal(str(it.get("gst_rate"))) if it.get("gst_rate") not in (None, "") else (
            product.effective_gst_rate() if product else Decimal(get_setting("invoice").get("default_gst_rate") or "18"))
        if rate < 0 or rate > 40:
            raise ValidationError({"items": f"GST rate {rate}% is not valid."})
        try:
            qty = Decimal(str(it.get("qty") or 1))
            price = Decimal(str(it.get("unit_price") if it.get("unit_price") not in (None, "") else (product.price if product else 0)))
        except Exception:
            raise ValidationError({"items": "Quantity and price must be numbers."})
        if qty <= 0 or price < 0:
            raise ValidationError({"items": "Quantity must be more than 0 and price cannot be negative."})
        ln = compute_line(qty, price, rate, it.get("discount_type") or "amount", it.get("discount_value") or 0,
                          inv.prices_include_tax, interstate, gst_bill=(kind == "gst"))
        lines.append(ln)
        rows.append((it, product, qty, price, ln))
    tot = compute_invoice(lines, data.get("exchange_adjustment") or 0)
    inv.gross, inv.discount_total, inv.taxable_total = tot["gross"], tot["discount"], tot["taxable"]
    inv.cgst, inv.sgst, inv.igst = tot["cgst"], tot["sgst"], tot["igst"]
    inv.exchange_adjustment, inv.round_off, inv.total = tot["exchange_adjustment"], tot["round_off"], tot["grand_total"]
    if inv.total < 0:
        raise ValidationError({"exchange_adjustment": "Exchange value cannot be more than the bill amount."})
    with transaction.atomic():
        inv.save()
        inv.items.all().delete()
        for it, product, qty, price, ln in rows:
            InvoiceItem.objects.create(
                invoice=inv, product=product,
                description=(it.get("description") or (product.name if product else "Item"))[:255],
                hsn_code=it.get("hsn_code") or (product.effective_hsn() if product else ""),
                serial=(it.get("serial") or "")[:80], warranty_months=int(it.get("warranty_months") or (product.warranty_months if product else 0)),
                warranty_unit=(it.get("warranty_unit") if it.get("warranty_months") else None) or (product.warranty_unit if product else "month"),
                qty=qty, unit_price=price, discount_type=it.get("discount_type") or "amount",
                discount_value=Decimal(str(it.get("discount_value") or 0)), discount=ln["discount"], gst_rate=ln["gst_rate"],
                taxable=ln["taxable"], cgst=ln["cgst"], sgst=ln["sgst"], igst=ln["igst"], total=ln["total"])
        recompute_payment_status(inv)
    return inv


def recompute_payment_status(inv):
    paid = sum((p.amount for p in inv.payments.all()), Decimal("0"))
    inv.amount_paid = q2(paid)
    inv.balance_due = q2(max(Decimal("0"), inv.total - paid))
    inv.payment_status = "paid" if inv.balance_due == 0 and inv.total > 0 else ("partial" if paid > 0 else "unpaid")
    if inv.total == 0:
        inv.payment_status = "paid"
    inv.save(update_fields=["amount_paid", "balance_due", "payment_status"])


def add_payments(inv, payments, user):
    for p in payments or []:
        amt = q2(p.get("amount") or 0)
        if amt <= 0:
            continue
        mode = p.get("mode") or "cash"
        if mode not in dict(InvoicePayment.MODES):
            raise ValidationError({"payments": f"Unknown payment mode {mode}."})
        InvoicePayment.objects.create(invoice=inv, mode=mode, amount=amt, reference=(p.get("reference") or "")[:80],
                                      date=p.get("date") or timezone.localdate(), created_by=user)
    total_paid = sum((x.amount for x in inv.payments.all()), Decimal("0"))
    if total_paid > inv.total + Decimal("0.01"):
        raise ValidationError({"payments": "Payment is more than the bill total."})
    recompute_payment_status(inv)


def finalize(inv, user, payments=None):
    from catalog.models import SerialNumber
    from catalog.stock import adjust_stock

    if inv.status != Invoice.Status.DRAFT:
        raise ValidationError({"detail": "Bill is already final."})
    if inv.kind == "gst" and inv.customer_gstin and not is_valid_gstin(inv.customer_gstin):
        raise ValidationError({"customer_gstin": "GSTIN is not valid."})
    with transaction.atomic():
        inv.number, inv.fy = next_invoice_number(inv.kind, inv.date)
        inv.status = Invoice.Status.FINAL
        inv.finalized_at = timezone.now()
        inv.save()
        skip_stock = bool(inv.order_id)  # online orders already reduced stock at checkout
        for it in inv.items.select_related("product"):
            if it.product_id and not skip_stock:
                adjust_stock(it.product_id, -int(it.qty), "sale", inv.number, user=user, allow_negative=True)
            if it.serial:
                SerialNumber.objects.filter(serial=it.serial).update(status="sold", reference=inv.number)
            if it.warranty_months:
                WarrantyRecord.objects.create(customer=inv.customer, product=it.product, invoice_item=it,
                                              product_name=it.description, serial=it.serial, start_date=inv.date,
                                              end_date=warranty_end(inv.date, it.warranty_months, it.warranty_unit))
        add_payments(inv, payments, user)
    return inv


def create_credit_note(inv, items, reason, user, restock=True, refund_mode="", refund_reference=""):
    """items: [{item_id, qty}] – empty = full invoice (cancellation)."""
    from catalog.stock import adjust_stock

    if inv.status != Invoice.Status.FINAL:
        raise ValidationError({"detail": "Credit notes can only be made for final bills."})
    rows, tax = [], {"taxable": Decimal("0"), "cgst": Decimal("0"), "sgst": Decimal("0"), "igst": Decimal("0"), "total": Decimal("0")}
    all_items = {i.id: i for i in inv.items.all()}
    wanted = items or [{"item_id": i.id, "qty": i.qty - i.returned_qty} for i in all_items.values()]
    with transaction.atomic():
        for w in wanted:
            it = all_items.get(int(w.get("item_id")))
            if not it:
                raise ValidationError({"items": "Item does not belong to this bill."})
            qty = Decimal(str(w.get("qty") or 0))
            if qty <= 0:
                continue
            if qty > it.qty - it.returned_qty:
                raise ValidationError({"items": f"Only {it.qty - it.returned_qty} of {it.description} can be returned."})
            f = qty / it.qty
            row = {"item_id": it.id, "description": it.description, "qty": str(qty)}
            for k in ("taxable", "cgst", "sgst", "igst", "total"):
                v = q2(getattr(it, k) * f)
                row[k] = str(v)
                tax[k] += v
            rows.append(row)
            it.returned_qty += qty
            it.save(update_fields=["returned_qty"])
            if restock and it.product_id:
                adjust_stock(it.product_id, int(qty), "return", inv.number, note=reason, user=user)
            if it.serial:
                WarrantyRecord.objects.filter(invoice_item=it).update(void=True)
        if not rows:
            raise ValidationError({"items": "Nothing to credit."})
        number, _ = next_invoice_number("credit", timezone.localdate())
        cn = CreditNote.objects.create(number=number, invoice=inv, date=timezone.localdate(), reason=reason[:255],
                                       items=rows, refund_mode=refund_mode, refund_reference=refund_reference,
                                       restocked=restock, created_by=user, **tax)
        if all(i.returned_qty >= i.qty for i in inv.items.all()):
            inv.status = Invoice.Status.CANCELLED
            inv.cancelled_reason = reason[:255]
            inv.save(update_fields=["status", "cancelled_reason"])
    return cn