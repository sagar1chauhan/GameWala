import csv
from datetime import timedelta
from decimal import Decimal

from django.core import signing
from django.db.models import Count, Q, Sum
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from audit.service import audit_log
from core.permissions import IsStaffUser, has_perm
from core.viewsets import GWModelViewSet

from .models import CreditNote, Invoice, InvoiceItem, InvoicePayment, TaxRate, WarrantyRecord
from .pdf import credit_note_pdf_bytes, invoice_pdf_bytes
from .services import add_payments, create_credit_note, finalize, save_draft


class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        exclude = ["invoice"]


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoicePayment
        fields = ["id", "mode", "amount", "reference", "date", "created_at"]


class InvoiceSerializer(serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    salesperson_name = serializers.SerializerMethodField()
    credit_notes = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        exclude = ["deleted_at", "deleted_by", "delete_reason"]

    def get_salesperson_name(self, o):
        return str(o.salesperson) if o.salesperson_id else ""

    def get_credit_notes(self, o):
        return [{"id": c.id, "number": c.number, "total": str(c.total), "date": c.date} for c in o.credit_notes.all()]


class InvoiceListSerializer(serializers.ModelSerializer):
    salesperson_name = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = ["id", "number", "kind", "status", "date", "customer", "customer_name", "customer_phone", "customer_gstin",
                  "total", "amount_paid", "balance_due", "payment_status", "salesperson_name", "created_at"]

    def get_salesperson_name(self, o):
        return str(o.salesperson) if o.salesperson_id else ""


class InvoiceViewSet(GWModelViewSet):
    module = "billing"
    queryset = Invoice.objects.select_related("salesperson", "customer").prefetch_related("items", "payments", "credit_notes")
    search_fields = ["number", "customer_name", "customer_phone", "customer_gstin", "business_name", "items__serial"]
    filterset_fields = ["kind", "status", "payment_status", "customer", "salesperson"]
    date_filter_field = "created_at"
    scope_fields = ("salesperson", "created_by")
    action_permissions = {"finalize": "add", "payments": "edit", "cancel": "approve", "credit_note": "approve",
                          "pdf": "view", "share": "view"}

    def get_serializer_class(self):
        return InvoiceListSerializer if self.action in ("list", "export") else InvoiceSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        p = self.request.query_params
        if self.action == "list":
            if p.get("from"):
                qs = qs.filter(date__gte=p["from"])
            if p.get("to"):
                qs = qs.filter(date__lte=p["to"])
            if p.get("due") == "true":
                qs = qs.filter(balance_due__gt=0, status="final")
        return qs.distinct()

    def create(self, request, *args, **kwargs):
        inv = save_draft(request.data, request.user)
        if request.data.get("finalize"):
            finalize(inv, request.user, request.data.get("payments"))
            self._after_final(inv, request)
        audit_log(request, "create", inv, module="billing", after={"total": str(inv.total), "status": inv.status})
        return Response(InvoiceSerializer(inv).data, status=201)

    def update(self, request, *args, **kwargs):
        inv = self.get_object()
        save_draft(request.data, request.user, inv)
        audit_log(request, "update", inv, module="billing", after={"total": str(inv.total)})
        return Response(InvoiceSerializer(Invoice.objects.get(pk=inv.pk)).data)

    partial_update = update

    def _after_final(self, inv, request):
        audit_log(request, "finalize", inv, module="billing", after={"number": inv.number, "total": str(inv.total)})
        if inv.customer and request.data.get("send", True):
            from notifications.service import notify

            notify("invoice_created", customer=inv.customer, attach={"type": "invoice", "id": inv.id},
                   context={"invoice_no": inv.number, "amount": inv.total, "date": inv.date.strftime("%d %b %Y"),
                            "link": public_invoice_url(inv)}, related=f"billing.Invoice:{inv.pk}")
        if inv.exchange_id:
            ex = inv.exchange
            ex.status = "completed"
            ex.save(update_fields=["status"])

    @action(detail=True, methods=["post"])
    def finalize(self, request, pk=None):
        inv = self.get_object()
        finalize(inv, request.user, request.data.get("payments"))
        self._after_final(inv, request)
        return Response(InvoiceSerializer(inv).data)

    @action(detail=True, methods=["post"])
    def payments(self, request, pk=None):
        inv = self.get_object()
        if inv.status != "final":
            return Response({"detail": "Finalize the bill first."}, status=400)
        add_payments(inv, request.data.get("payments") or [request.data], request.user)
        audit_log(request, "payment", inv, module="billing", after=request.data)
        return Response(InvoiceSerializer(inv).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        inv = self.get_object()
        reason = (request.data.get("reason") or "").strip()
        if not reason:
            return Response({"detail": "Reason is required to cancel a bill."}, status=400)
        if inv.status == "draft":
            inv.soft_delete(request.user, reason)
            audit_log(request, "delete", inv, module="billing", extra=reason)
            return Response({"ok": True})
        cn = create_credit_note(inv, [], reason, request.user, restock=request.data.get("restock", True),
                                refund_mode=request.data.get("refund_mode", ""))
        audit_log(request, "cancel", inv, module="billing", extra=f"{reason} – credit note {cn.number}")
        return Response(InvoiceSerializer(Invoice.objects.get(pk=inv.pk)).data)

    @action(detail=True, methods=["post"], url_path="credit-note")
    def credit_note(self, request, pk=None):
        inv = self.get_object()
        cn = create_credit_note(inv, request.data.get("items") or [], request.data.get("reason") or "Return",
                                request.user, restock=request.data.get("restock", True),
                                refund_mode=request.data.get("refund_mode", ""),
                                refund_reference=request.data.get("refund_reference", ""))
        audit_log(request, "credit_note", inv, module="billing", extra=cn.number)
        return Response({"id": cn.id, "number": cn.number, "total": str(cn.total)})

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        inv = self.get_object()
        resp = HttpResponse(invoice_pdf_bytes(inv), content_type="application/pdf")
        disp = "attachment" if request.query_params.get("download") else "inline"
        resp["Content-Disposition"] = f'{disp}; filename="{(inv.number or "draft").replace("/", "-")}.pdf"'
        return resp

    @action(detail=True, methods=["post"])
    def share(self, request, pk=None):
        inv = self.get_object()
        channels = [c for c in (request.data.get("channels") or ["email"]) if c in ("sms", "email", "whatsapp")]
        from notifications.service import notify

        logs = notify("invoice_created", customer=inv.customer, phone=inv.customer_phone, email=inv.customer_email,
                      channels=channels, attach={"type": "invoice", "id": inv.id},
                      context={"invoice_no": inv.number, "amount": inv.total, "date": inv.date.strftime("%d %b %Y"),
                               "customer_name": inv.customer_name, "link": public_invoice_url(inv)})
        return Response({"queued": len(logs), "link": public_invoice_url(inv)})


def public_invoice_url(inv):
    from django.conf import settings

    return f"{settings.BACKEND_URL}/api/public/invoice/{signing.dumps({'inv': inv.pk}, salt='invoice-public')}/pdf/"


@api_view(["GET"])
@permission_classes([AllowAny])
def public_invoice_pdf(request, token):
    try:
        data = signing.loads(token, salt="invoice-public", max_age=60 * 60 * 24 * 365)
    except signing.BadSignature:
        return Response({"detail": "Invalid link."}, status=404)
    inv = get_object_or_404(Invoice, pk=data.get("inv"), status__in=["final", "cancelled"])
    resp = HttpResponse(invoice_pdf_bytes(inv), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{inv.number.replace("/", "-")}.pdf"'
    return resp


class CreditNoteSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.number", read_only=True)
    customer_name = serializers.CharField(source="invoice.customer_name", read_only=True)

    class Meta:
        model = CreditNote
        fields = "__all__"


class CreditNoteViewSet(GWModelViewSet):
    module = "billing"
    queryset = CreditNote.objects.select_related("invoice")
    serializer_class = CreditNoteSerializer
    search_fields = ["number", "invoice__number", "invoice__customer_name", "reason"]
    date_filter_field = "created_at"
    scope_fields = ()
    http_method_names = ["get"]

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        cn = self.get_object()
        resp = HttpResponse(credit_note_pdf_bytes(cn), content_type="application/pdf")
        resp["Content-Disposition"] = f'inline; filename="{cn.number.replace("/", "-")}.pdf"'
        return resp


class TaxRateSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaxRate
        fields = "__all__"


class TaxRateViewSet(GWModelViewSet):
    module = "settings"
    queryset = TaxRate.objects.all()
    serializer_class = TaxRateSerializer
    scope_fields = ()
    pagination_class = None
    ordering = ["rate"]

    def get_required_action(self, request):
        return "view" if request.method == "GET" else "edit"

    def destroy(self, request, *args, **kwargs):
        t = self.get_object()
        t.is_active = False
        t.save(update_fields=["is_active"])
        return Response(status=204)


class WarrantySerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True, default="")
    invoice_number = serializers.CharField(source="invoice_item.invoice.number", read_only=True, default="")

    class Meta:
        model = WarrantyRecord
        fields = "__all__"


class WarrantyViewSet(GWModelViewSet):
    module = "billing"
    queryset = WarrantyRecord.objects.select_related("customer", "invoice_item__invoice")
    serializer_class = WarrantySerializer
    search_fields = ["serial", "product_name", "customer__name", "customer__phone"]
    filterset_fields = ["customer", "void"]
    scope_fields = ()
    http_method_names = ["get"]


# ---------------------------------------------------------------- reports
def _range(request):
    today = timezone.localdate()
    f = request.query_params.get("from") or str(today.replace(day=1))
    t = request.query_params.get("to") or str(today)
    return f, t


def _issued(f, t):
    return Invoice.objects.filter(status__in=["final", "cancelled"], date__gte=f, date__lte=t)


def _csv(name, header, rows):
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="{name}.csv"'
    resp.write("﻿")
    w = csv.writer(resp)
    w.writerow(header)
    for r in rows:
        w.writerow(r)
    return resp


@api_view(["GET"])
@permission_classes([IsStaffUser])
def report(request, name):
    if not has_perm(request.user, "reports", "view"):
        return Response({"detail": "Not allowed."}, status=403)
    want_csv = request.query_params.get("format") == "csv"
    if want_csv and not has_perm(request.user, "reports", "export"):
        return Response({"detail": "Export not allowed."}, status=403)
    f, t = _range(request)
    inv = _issued(f, t)
    cns = CreditNote.objects.filter(date__gte=f, date__lte=t)
    if name == "sales":
        by_day = list(inv.values("date").annotate(bills=Count("id"), total=Sum("total"), tax=Sum("cgst") + Sum("sgst") + Sum("igst")).order_by("date"))
        by_staff = list(inv.values("salesperson__first_name", "salesperson__username").annotate(bills=Count("id"), total=Sum("total")).order_by("-total"))
        top = list(InvoiceItem.objects.filter(invoice__in=inv).values("description").annotate(qty=Sum("qty"), total=Sum("total")).order_by("-total")[:15])
        summary = {"bills": inv.count(), "total": inv.aggregate(s=Sum("total"))["s"] or 0,
                   "credit_notes": cns.aggregate(s=Sum("total"))["s"] or 0,
                   "gst_bills": inv.filter(kind="gst").count(), "non_gst_bills": inv.filter(kind="non_gst").count()}
        summary["net"] = Decimal(summary["total"]) - Decimal(summary["credit_notes"])
        if want_csv:
            return _csv(f"sales-{f}-{t}", ["Date", "Bills", "Total", "Tax"], [[r["date"], r["bills"], r["total"], r["tax"]] for r in by_day])
        return Response({"from": f, "to": t, "summary": summary, "by_day": by_day, "by_staff": by_staff, "top_items": top})
    if name == "gst":
        g = inv.filter(kind="gst")
        b2b = g.exclude(customer_gstin="")
        b2c = g.filter(customer_gstin="")
        rates = list(InvoiceItem.objects.filter(invoice__in=g).values("gst_rate").annotate(
            taxable=Sum("taxable"), cgst=Sum("cgst"), sgst=Sum("sgst"), igst=Sum("igst"), total=Sum("total")).order_by("gst_rate"))
        hsn = list(InvoiceItem.objects.filter(invoice__in=g).values("hsn_code", "gst_rate").annotate(
            qty=Sum("qty"), taxable=Sum("taxable"), cgst=Sum("cgst"), sgst=Sum("sgst"), igst=Sum("igst")).order_by("hsn_code"))
        part = request.query_params.get("part")
        if want_csv and part == "b2b":
            return _csv(f"gstr1-b2b-{f}-{t}", ["GSTIN", "Receiver", "Invoice No", "Date", "Invoice Value", "Place of Supply",
                                                "Rate", "Taxable", "IGST", "CGST", "SGST"],
                        [[i.invoice.customer_gstin, i.invoice.business_name or i.invoice.customer_name, i.invoice.number,
                          i.invoice.date, i.invoice.total, i.invoice.place_of_supply, i.gst_rate, i.taxable, i.igst, i.cgst, i.sgst]
                         for i in InvoiceItem.objects.filter(invoice__in=b2b).select_related("invoice").order_by("invoice__date")])
        if want_csv and part == "hsn":
            return _csv(f"gstr1-hsn-{f}-{t}", ["HSN", "Rate", "Qty", "Taxable", "IGST", "CGST", "SGST"],
                        [[r["hsn_code"], r["gst_rate"], r["qty"], r["taxable"], r["igst"], r["cgst"], r["sgst"]] for r in hsn])
        if want_csv:
            return _csv(f"gst-by-rate-{f}-{t}", ["Rate", "Taxable", "CGST", "SGST", "IGST", "Total"],
                        [[r["gst_rate"], r["taxable"], r["cgst"], r["sgst"], r["igst"], r["total"]] for r in rates])
        return Response({"from": f, "to": t, "by_rate": rates, "hsn": hsn,
                         "b2b": {"count": b2b.count(), "total": b2b.aggregate(s=Sum("total"))["s"] or 0},
                         "b2c": {"count": b2c.count(), "total": b2c.aggregate(s=Sum("total"))["s"] or 0},
                         "interstate": g.filter(is_interstate=True).aggregate(igst=Sum("igst"), total=Sum("total")),
                         "credit_notes": cns.aggregate(taxable=Sum("taxable"), cgst=Sum("cgst"), sgst=Sum("sgst"), igst=Sum("igst")),
                         "note": "Verify GST treatment and filing with your CA."})
    if name == "payments":
        pays = InvoicePayment.objects.filter(date__gte=f, date__lte=t, invoice__status__in=["final", "cancelled"])
        by_mode = list(pays.values("mode").annotate(total=Sum("amount"), n=Count("id")).order_by("mode"))
        from payments.models import Payment

        online = list(Payment.objects.filter(status="paid", paid_at__date__gte=f, paid_at__date__lte=t)
                      .values("method").annotate(total=Sum("amount"), n=Count("id")))
        if want_csv:
            return _csv(f"payments-{f}-{t}", ["Mode", "Count", "Total"], [[r["mode"], r["n"], r["total"]] for r in by_mode])
        return Response({"from": f, "to": t, "counter": by_mode, "online": online})
    if name == "dues":
        dues = Invoice.objects.filter(status="final", balance_due__gt=0).order_by("date")
        rows = [{"id": i.id, "number": i.number, "date": i.date, "customer": i.customer_name, "phone": i.customer_phone,
                 "total": i.total, "due": i.balance_due, "days": (timezone.localdate() - i.date).days} for i in dues[:500]]
        if want_csv:
            return _csv("dues", ["Invoice", "Date", "Customer", "Phone", "Total", "Due", "Days"],
                        [[r["number"], r["date"], r["customer"], r["phone"], r["total"], r["due"], r["days"]] for r in rows])
        return Response({"total_due": dues.aggregate(s=Sum("balance_due"))["s"] or 0, "rows": rows})
    if name == "daily_closing":
        day = request.query_params.get("date") or str(timezone.localdate())
        pays = InvoicePayment.objects.filter(date=day)
        by_mode = {r["mode"]: r["total"] for r in pays.values("mode").annotate(total=Sum("amount"))}
        di = Invoice.objects.filter(status__in=["final", "cancelled"], date=day)
        return Response({"date": day, "bills": di.count(), "sales": di.aggregate(s=Sum("total"))["s"] or 0,
                         "collected": by_mode, "collected_total": sum(by_mode.values()) if by_mode else 0,
                         "credit_given": di.aggregate(s=Sum("balance_due"))["s"] or 0,
                         "credit_notes": CreditNote.objects.filter(date=day).aggregate(s=Sum("total"))["s"] or 0})
    return Response({"detail": "Unknown report."}, status=404)


@api_view(["GET"])
@permission_classes([IsStaffUser])
def dashboard(request):
    """Role aware numbers – each block only if the user can view that module."""
    u = request.user
    today = timezone.localdate()
    month_start = today.replace(day=1)
    out = {"blocks": []}
    if has_perm(u, "billing", "view") or has_perm(u, "reports", "view"):
        inv = Invoice.objects.filter(status__in=["final", "cancelled"])
        out["sales"] = {
            "today": inv.filter(date=today).aggregate(s=Sum("total"))["s"] or 0,
            "month": inv.filter(date__gte=month_start).aggregate(s=Sum("total"))["s"] or 0,
            "bills_today": inv.filter(date=today).count(),
            "dues": Invoice.objects.filter(status="final", balance_due__gt=0).aggregate(s=Sum("balance_due"))["s"] or 0,
            "trend": [{"date": str(r["d"]), "total": r["t"]} for r in inv.filter(date__gte=today - timedelta(days=29))
                      .annotate(d=TruncDate("created_at")).values("d").annotate(t=Sum("total")).order_by("d")],
            "collection_today": {r["mode"]: r["t"] for r in InvoicePayment.objects.filter(date=today).values("mode").annotate(t=Sum("amount"))},
        }
    if has_perm(u, "orders", "view"):
        from cart_orders.models import Order

        out["orders"] = {"pending": Order.objects.filter(status__in=["placed", "confirmed", "packed"]).count(),
                         "today": Order.objects.filter(created_at__date=today).count(),
                         "payment_verification": Order.objects.filter(payment_status="submitted").count()}
    if has_perm(u, "repairs", "view"):
        from repairs.models import RepairJob

        rj = RepairJob.objects.all()
        if not has_perm(u, "repairs", "approve"):
            rj = rj.filter(Q(assigned_to=u) | Q(received_by=u))
        out["repairs"] = {"by_status": list(rj.exclude(status="delivered").values("status").annotate(n=Count("id"))),
                          "active": rj.exclude(status__in=["delivered", "cancelled"]).count(),
                          "completed_month": rj.filter(completed_at__date__gte=month_start).count()}
    if has_perm(u, "returns", "view"):
        from returns_mgmt.models import ReturnRequest

        out["returns"] = {"open": ReturnRequest.objects.exclude(status__in=["completed", "rejected"]).count()}
    approvals = {}
    for mod, label, model_path in (("exchanges", "Exchange requests", "upgrades.ExchangeRequest"),
                                   ("buyback", "Sell-to-us requests", "buyback.SellRequest"),
                                   ("returns", "Return requests", "returns_mgmt.ReturnRequest")):
        if has_perm(u, mod, "approve"):
            from django.apps import apps

            m = apps.get_model(model_path)
            approvals[label] = m.objects.filter(status__in=["requested", "submitted"]).count()
    if has_perm(u, "leave", "approve"):
        from hrm.models import LeaveRequest

        approvals["Leave requests"] = LeaveRequest.objects.filter(status="pending").count()
    if has_perm(u, "attendance", "approve"):
        from attendance.models import AttendanceCorrection

        approvals["Attendance corrections"] = AttendanceCorrection.objects.filter(status="pending").count()
    out["approvals"] = approvals
    if has_perm(u, "inventory", "view") or has_perm(u, "catalog", "view"):
        from django.db.models import F

        from catalog.models import Product

        low = Product.objects.filter(is_active=True, stock_qty__lte=F("low_stock_threshold"))
        out["low_stock"] = {"count": low.count(), "items": list(low.values("id", "name", "sku", "stock_qty")[:8])}
    if has_perm(u, "customers", "view"):
        from customers.models import Customer

        out["customers"] = {"total": Customer.objects.count(), "pending_profiles": Customer.objects.filter(status="profile_pending").count(),
                            "new_month": Customer.objects.filter(created_at__date__gte=month_start).count()}
    if has_perm(u, "attendance", "view"):
        from attendance.models import AttendanceDay
        from hrm.models import Employee

        days = AttendanceDay.objects.filter(date=today)
        out["attendance_today"] = {"present": days.filter(status__in=["present", "half_day"]).count(),
                                   "late": days.filter(is_late=True).count(),
                                   "on_leave": days.filter(status="leave").count(),
                                   "staff": Employee.objects.filter(is_active=True).count()}
    return Response(out)
