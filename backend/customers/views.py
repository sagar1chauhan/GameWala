from django.db import transaction
from django.db.models import Count, Max, Sum
from django.utils import timezone
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from audit.service import audit_log, pii_access
from core.india import normalize_phone, state_code_for
from core.permissions import has_perm
from core.throttles import OnboardingThrottle
from core.viewsets import GWModelViewSet, get_history

from .models import Customer, CustomerNote
from .onboarding import create_link, resolve
from .serializers import CustomerNoteSerializer, CustomerSerializer, OnboardingSubmitSerializer


class CustomerViewSet(GWModelViewSet):
    module = "customers"
    queryset = Customer.objects.prefetch_related("tags").all()
    serializer_class = CustomerSerializer
    search_fields = ["name", "phone", "email", "business_name", "gstin", "city", "alt_phone"]
    filterset_fields = ["status", "customer_type", "city", "source", "tags", "whatsapp_opt_in"]
    date_filter_field = "created_at"
    scope_fields = ()
    action_permissions = {"quick_create": "add", "resend_link": "edit", "merge": "manage", "c360": "view",
                          "notes": "view", "search": "view", "restore_deleted": "restore"}

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action == "list":
            qs = qs.annotate(bill_count=Count("invoices", distinct=True))
        return qs

    @action(detail=False, methods=["post"], url_path="quick-create")
    def quick_create(self, request):
        """Counter flow: only mobile + email. Returns existing profile if the number is known."""
        phone = normalize_phone(request.data.get("phone", ""))
        email = (request.data.get("email") or "").strip()
        if not phone:
            return Response({"detail": "Enter a valid 10 digit mobile number."}, status=400)
        existing = Customer.all_objects.filter(phone=phone).first()
        if existing:
            if existing.is_deleted:
                return Response({"exists": True, "deleted": True, "customer": CustomerSerializer(existing).data,
                                 "detail": "This number belongs to a customer in Trash. Restore it?"}, status=200)
            return Response({"exists": True, "customer": CustomerSerializer(existing).data})
        with transaction.atomic():
            c = Customer.objects.create(phone=phone, email=email, created_by=request.user, source="walk_in")
            audit_log(request, "create", c, module="customers")
        link_sent = True
        try:
            create_link(c, request.user, send=request.data.get("send_link", True) is not False)
        except Exception:
            link_sent = False
        return Response({"exists": False, "link_sent": link_sent, "customer": CustomerSerializer(c).data}, status=201)

    @action(detail=True, methods=["post"], url_path="resend-link")
    def resend_link(self, request, pk=None):
        c = self.get_object()
        link = create_link(c, request.user)
        audit_log(request, "onboarding_link", c, module="customers")
        data = {"ok": True}
        from django.conf import settings

        if settings.DEBUG:
            data["dev_link"] = link
        return Response(data)

    @action(detail=False, methods=["post"], url_path="restore-deleted")
    def restore_deleted(self, request):
        c = Customer.all_objects.filter(pk=request.data.get("id"), deleted_at__isnull=False).first()
        if not c:
            return Response({"detail": "Not found."}, status=404)
        c.restore()
        audit_log(request, "restore", c, module="customers")
        return Response(CustomerSerializer(c).data)

    @action(detail=False, methods=["get"])
    def search(self, request):
        """Fast lookup for billing / repair intake."""
        q = (request.query_params.get("q") or "").strip()
        if len(q) < 2:
            return Response([])
        from django.db.models import Q

        qs = Customer.objects.filter(Q(phone__startswith=normalize_phone(q) or q) | Q(name__icontains=q) |
                                     Q(business_name__icontains=q) | Q(email__iexact=q))[:10]
        return Response(CustomerSerializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def merge(self, request, pk=None):
        """Merge `source_id` into this customer: every linked record is moved, source goes to Trash."""
        target = self.get_object()
        source = Customer.objects.filter(pk=request.data.get("source_id")).exclude(pk=target.pk).first()
        if not source:
            return Response({"detail": "Choose another customer to merge."}, status=400)
        moved = {}
        with transaction.atomic():
            for rel in Customer._meta.related_objects:
                if rel.one_to_many and rel.field.model is not Customer:
                    model = rel.related_model
                    mgr = getattr(model, "all_objects", model._base_manager)
                    n = mgr.filter(**{rel.field.name: source}).update(**{rel.field.name: target})
                    if n:
                        moved[model._meta.label] = n
            for f in ("email", "name", "address_line1", "area", "city", "state", "state_code", "pincode", "gstin",
                      "business_name", "alt_phone", "dob"):
                if not getattr(target, f) and getattr(source, f):
                    setattr(target, f, getattr(source, f))
            target.tags.add(*source.tags.all())
            target.save()
            source.merged_into = target
            source.save(update_fields=["merged_into"])
            source.soft_delete(request.user, f"Merged into #{target.pk}")
            audit_log(request, "merge", target, module="customers", extra=f"merged #{source.pk}: {moved}")
        return Response({"ok": True, "moved": moved, "customer": CustomerSerializer(target).data})

    @action(detail=True, methods=["get", "post"])
    def notes(self, request, pk=None):
        c = self.get_object()
        if request.method == "POST":
            if not has_perm(request.user, "customers", "edit"):
                return Response({"detail": "Not allowed."}, status=403)
            CustomerNote.objects.create(customer=c, text=(request.data.get("text") or "")[:5000], created_by=request.user)
        return Response(CustomerNoteSerializer(c.customer_notes.all()[:100], many=True).data)

    @action(detail=True, methods=["get"])
    def c360(self, request, pk=None):
        c = self.get_object()
        pii_access(request, "customer 360", c)
        from billing.models import Invoice
        from buyback.models import SellRequest
        from cart_orders.models import Order
        from crm.models import FollowUp
        from repairs.models import RepairJob
        from returns_mgmt.models import ReturnRequest
        from upgrades.models import ExchangeRequest
        from whatsapp.models import Conversation

        inv = Invoice.objects.filter(customer=c, status="final")
        agg = inv.aggregate(total=Sum("total"), due=Sum("balance_due"), last=Max("date"))
        orders = Order.objects.filter(customer=c)
        ord_total = orders.filter(payment_status="paid").aggregate(t=Sum("total"))["t"] or 0

        def rows(qs, fields):
            return list(qs.values(*fields)[:50])

        timeline = []
        for label, qs, ref in (("Repair", RepairJob.objects.filter(customer=c), "job_no"),
                               ("Return", ReturnRequest.objects.filter(customer=c), "rma_no"),
                               ("Exchange", ExchangeRequest.objects.filter(customer=c), "ex_no"),
                               ("Sell-to-us", SellRequest.objects.filter(customer=c), "sr_no")):
            for obj in qs[:20]:
                for h in get_history(obj)[:20]:
                    timeline.append({"at": h.created_at, "type": label, "ref": getattr(obj, ref), "status": h.status,
                                     "note": h.public_message or h.note})
        for i in inv[:30]:
            timeline.append({"at": i.created_at, "type": "Bill", "ref": i.number, "status": "billed", "note": f"₹{i.total}"})
        for o in orders[:30]:
            timeline.append({"at": o.created_at, "type": "Order", "ref": o.number, "status": o.status, "note": f"₹{o.total}"})
        timeline.sort(key=lambda x: x["at"], reverse=True)
        conv = Conversation.objects.filter(customer=c).first()
        return Response({
            "customer": CustomerSerializer(c).data,
            "stats": {"lifetime_value": str((agg["total"] or 0) + ord_total), "bills_total": str(agg["total"] or 0),
                      "due": str(agg["due"] or 0), "last_bill": agg["last"], "orders_total": str(ord_total),
                      "bill_count": inv.count(), "order_count": orders.count()},
            "invoices": rows(Invoice.objects.filter(customer=c), ["id", "number", "date", "kind", "total", "balance_due", "status"]),
            "orders": rows(orders, ["id", "number", "created_at", "total", "status", "payment_status"]),
            "repairs": rows(RepairJob.objects.filter(customer=c), ["id", "job_no", "product_name", "status", "created_at", "expected_completion_date"]),
            "returns": rows(ReturnRequest.objects.filter(customer=c), ["id", "rma_no", "product_name", "status", "created_at"]),
            "exchanges": rows(ExchangeRequest.objects.filter(customer=c), ["id", "ex_no", "old_device", "status", "offered_value"]),
            "sell_requests": rows(SellRequest.objects.filter(customer=c), ["id", "sr_no", "item_name", "status", "offer_price"]),
            "follow_ups": rows(FollowUp.objects.filter(customer=c), ["id", "title", "due_at", "status"]),
            "notes": CustomerNoteSerializer(c.customer_notes.all()[:30], many=True).data,
            "whatsapp": {"conversation_id": conv.id if conv else None, "messages": list(
                conv.messages.order_by("-id").values("direction", "body", "created_at", "status")[:30]) if conv else []},
            "onboarding": list(c.onboarding_tokens.values("created_at", "expires_at", "used_at", "revoked", "open_count")[:5]),
            "timeline": timeline[:100],
        })


# ---------------------------------------------------------------- public onboarding form
@api_view(["GET", "POST"])
@permission_classes([AllowAny])
@throttle_classes([OnboardingThrottle])
def onboarding(request, token):
    tok = resolve(token)
    c = tok.customer
    if request.method == "GET":
        tok.open_count += 1
        tok.save(update_fields=["open_count"])
        from site_settings.service import public_settings

        return Response({"phone_masked": f"******{c.phone[-4:]}", "email": c.email, "name": c.name,
                         "expires_at": tok.expires_at, "shop": public_settings()["business"]})
    ser = OnboardingSubmitSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    d = ser.validated_data
    with transaction.atomic():
        for k, v in d.items():
            if k == "email" and not v:
                continue
            setattr(c, k, v if v is not None else getattr(c, k))
        c.state_code = d["gstin"][:2] if d.get("gstin") else state_code_for(d["state"])
        c.status = Customer.Status.COMPLETED
        c.profile_completed_at = timezone.now()
        c.save()
        tok.used_at = timezone.now()
        tok.save(update_fields=["used_at"])
    audit_log(request, "onboarding_completed", c, module="customers")
    from notifications.service import notify

    if tok.created_by:
        notify("profile_completed", user=tok.created_by, channels=["inapp"],
               context={"customer_name": c.name, "customer_phone": c.phone, "title": "Customer profile completed",
                        "panel_link": f"/admin/customers/{c.pk}"})
    return Response({"ok": True})
