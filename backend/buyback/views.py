from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action
from rest_framework.response import Response

from audit.service import audit_log
from core.numbering import next_code
from core.viewsets import GWModelViewSet, add_history
from core.workflow import WorkflowMixin

from .models import SellRequest


class SellSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    customer_phone = serializers.CharField(source="customer.phone", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = SellRequest
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        read_only_fields = ["sr_no", "status", "reviewed_by", "customer_response_at", "paid_at", "paid_by",
                            "inventory_product", "source"]


class SellViewSet(WorkflowMixin, GWModelViewSet):
    module = "buyback"
    queryset = SellRequest.objects.select_related("customer", "category")
    serializer_class = SellSerializer
    search_fields = ["sr_no", "item_name", "brand", "model", "serial", "customer__name", "customer__phone"]
    filterset_fields = ["status", "condition", "customer", "source"]
    date_filter_field = "created_at"
    scope_fields = ("created_by", "reviewed_by")
    notify_event = "buyback_status"
    action_permissions = {"send_offer": "approve", "pay": "approve"}

    def perform_create(self, serializer):
        obj = serializer.save(sr_no=next_code("SL", 6), created_by=self.request.user, source="staff")
        add_history(obj, obj.status, self.request.user, public_message=obj.public_message_for(obj.status))
        audit_log(self.request, "create", obj, module="buyback")
        return obj

    def on_status_change(self, obj, old, new, data):
        if new == "item_received" and data.get("add_to_inventory", True) and not obj.inventory_product_id:
            from upgrades.views import add_preowned_product

            obj.inventory_product = add_preowned_product(obj.item_name, obj.offer_price, obj.serial,
                                                         f"Sell-to-us {obj.sr_no}", self.request.user)

    @action(detail=True, methods=["post"], url_path="send-offer")
    def send_offer(self, request, pk=None):
        s = self.get_object()
        try:
            s.offer_price = Decimal(str(request.data.get("offer_price")))
        except Exception:
            return Response({"detail": "Enter the offer price."}, status=400)
        s.review_notes = request.data.get("review_notes", s.review_notes)
        s.reviewed_by = request.user
        s.status = "offer_sent"
        s.save()
        add_history(s, "offer_sent", request.user, public_message=s.public_message_for("offer_sent"))
        from notifications.service import notify_customer_status

        notify_customer_status("buyback_status", s, "offer_sent")
        audit_log(request, "offer", s, module="buyback", after={"offer_price": str(s.offer_price)})
        return Response(SellSerializer(s).data)

    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None):
        s = self.get_object()
        if s.status not in ("item_received", "accepted"):
            return Response({"detail": "Receive and check the item before paying."}, status=400)
        s.payout_method = request.data.get("payout_method") or s.payout_method or "cash"
        s.payout_reference = (request.data.get("payout_reference") or "")[:80]
        s.paid_at, s.paid_by, s.status = timezone.now(), request.user, "paid"
        s.save()
        add_history(s, "paid", request.user, note=f"{s.payout_method} {s.payout_reference}",
                    public_message=s.public_message_for("paid"))
        from notifications.service import notify_customer_status

        notify_customer_status("buyback_status", s, "paid")
        audit_log(request, "pay", s, module="buyback", after={"amount": str(s.offer_price), "method": s.payout_method})
        return Response(SellSerializer(s).data)
