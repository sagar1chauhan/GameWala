from django.db import transaction
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from audit.service import audit_log
from core.numbering import next_code
from core.viewsets import GWModelViewSet, add_history
from core.workflow import WorkflowMixin

from .models import ReturnRequest


class ReturnSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    customer_phone = serializers.CharField(source="customer.phone", read_only=True)
    invoice_number = serializers.CharField(source="invoice.number", read_only=True, default="")
    order_number = serializers.CharField(source="order.number", read_only=True, default="")
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    received_by_name = serializers.SerializerMethodField()

    class Meta:
        model = ReturnRequest
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        read_only_fields = ["rma_no", "status", "credit_note", "received_by", "source"]
        extra_kwargs = {"product_name": {"required": False}, "customer": {"required": False}}

    def get_received_by_name(self, o):
        return str(o.received_by) if o.received_by_id else ""


def fill_from_source(data):
    """Auto-fetch customer, product, sku, purchase date and amount from the invoice / order line."""
    from billing.models import InvoiceItem
    from cart_orders.models import OrderItem

    ii = data.get("invoice_item")
    oi = data.get("order_item")
    if isinstance(ii, InvoiceItem):
        inv = ii.invoice
        data.setdefault("invoice", inv)
        if inv.customer_id and not data.get("customer"):
            data["customer"] = inv.customer
        data.setdefault("product", ii.product)
        data["product_name"] = data.get("product_name") or ii.description
        data["sku"] = data.get("sku") or (ii.product.sku if ii.product_id else "")
        data["serial"] = data.get("serial") or ii.serial
        data["purchase_date"] = data.get("purchase_date") or inv.date
        qty = data.get("qty") or 1
        if qty > ii.qty - ii.returned_qty:
            raise ValidationError({"qty": "More than the quantity left on this bill."})
        data["amount"] = data.get("amount") or round(ii.total / ii.qty * qty, 2)
    elif isinstance(oi, OrderItem):
        o = oi.order
        data.setdefault("order", o)
        if o.customer_id and not data.get("customer"):
            data["customer"] = o.customer
        data.setdefault("product", oi.product)
        data["product_name"] = data.get("product_name") or oi.name
        data["sku"] = data.get("sku") or oi.sku
        data["purchase_date"] = data.get("purchase_date") or o.created_at.date()
        data["amount"] = data.get("amount") or oi.price * (data.get("qty") or 1)
    if not data.get("customer"):
        raise ValidationError({"customer": "Customer is required."})
    if not data.get("product_name"):
        raise ValidationError({"product_name": "Product is required."})
    return data


class ReturnViewSet(WorkflowMixin, GWModelViewSet):
    module = "returns"
    queryset = ReturnRequest.objects.select_related("customer", "invoice", "order", "received_by")
    serializer_class = ReturnSerializer
    search_fields = ["rma_no", "product_name", "sku", "serial", "customer__name", "customer__phone", "invoice__number"]
    filterset_fields = ["status", "reason", "customer", "source"]
    date_filter_field = "created_at"
    scope_fields = ("created_by", "received_by", "assigned_to")
    notify_event = "return_status"
    action_permissions = {"ship": "edit"}

    def perform_create(self, serializer):
        data = fill_from_source(dict(serializer.validated_data))
        serializer.validated_data.update(data)
        obj = serializer.save(rma_no=next_code("RT", 6), created_by=self.request.user, received_by=self.request.user,
                              source="staff")
        add_history(obj, obj.status, self.request.user, public_message=obj.public_message_for(obj.status))
        audit_log(self.request, "create", obj, module="returns")
        return obj

    def on_status_change(self, obj, old, new, data):
        from catalog.stock import adjust_stock

        if new == "pickup_scheduled" and data.get("create_pickup"):
            from shipping.services import draft_shipment

            draft_shipment(obj, direction="reverse", user=self.request.user)
        if new == "completed":
            with transaction.atomic():
                if obj.invoice_item_id and not obj.credit_note_id:
                    from billing.services import create_credit_note

                    cn = create_credit_note(obj.invoice, [{"item_id": obj.invoice_item_id, "qty": obj.qty}],
                                            f"Return {obj.rma_no}: {obj.get_reason_display()}", self.request.user,
                                            restock=obj.restock_action == "restock", refund_mode=obj.refund_method,
                                            refund_reference=obj.refund_reference)
                    obj.credit_note = cn
                    if obj.restock_action == "damaged" and obj.product_id:
                        adjust_stock(obj.product_id, obj.qty, "return", obj.rma_no, user=self.request.user)
                        adjust_stock(obj.product_id, -obj.qty, "damaged", obj.rma_no, user=self.request.user, damaged_delta=obj.qty)
                elif obj.product_id and obj.restock_action != "none":
                    adjust_stock(obj.product_id, obj.qty, "return", obj.rma_no, user=self.request.user)
                    if obj.restock_action == "damaged":
                        adjust_stock(obj.product_id, -obj.qty, "damaged", obj.rma_no, user=self.request.user, damaged_delta=obj.qty)
                if obj.order_id and obj.refund_method == "original":
                    pay = obj.order.payments.filter(status__in=["paid", "partially_refunded"], method="razorpay").first()
                    if pay and not obj.refund_reference:
                        from payments import razorpay

                        amt = obj.refund_amount or obj.amount
                        res = razorpay.refund(pay.razorpay_payment_id, int(amt * 100))
                        obj.refund_reference = res.get("id", "")[:80]
                        pay.refund_amount += amt
                        pay.status = "refunded" if pay.refund_amount >= pay.amount else "partially_refunded"
                        pay.save()

    @action(detail=False, methods=["get"], url_path="source-lookup")
    def source_lookup(self, request):
        """Find bill lines / order lines for a customer to start a return."""
        from billing.models import InvoiceItem
        from cart_orders.models import OrderItem

        cid = request.query_params.get("customer")
        q = request.query_params.get("q", "")
        inv_items = InvoiceItem.objects.filter(invoice__status="final").select_related("invoice")
        ord_items = OrderItem.objects.filter(order__status__in=["delivered", "shipped", "placed", "confirmed"]).select_related("order")
        if cid:
            inv_items = inv_items.filter(invoice__customer_id=cid)
            ord_items = ord_items.filter(order__customer_id=cid)
        if q:
            inv_items = inv_items.filter(invoice__number__icontains=q) | inv_items.filter(serial__iexact=q)
            ord_items = ord_items.filter(order__number__icontains=q)
        return Response({
            "invoice_items": [{"id": i.id, "invoice": i.invoice.number, "date": i.invoice.date, "description": i.description,
                               "qty": str(i.qty - i.returned_qty), "total": str(i.total), "serial": i.serial}
                              for i in inv_items.order_by("-id")[:30]],
            "order_items": [{"id": i.id, "order": i.order.number, "date": i.order.created_at.date(), "description": i.name,
                             "qty": i.qty, "total": str(i.total)} for i in ord_items.order_by("-id")[:30]],
        })
