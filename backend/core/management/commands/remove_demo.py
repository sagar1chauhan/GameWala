"""Delete everything created by seed_demo (run before going live)."""
from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import transaction

# delete children before parents
ORDER = [
    "whatsapp.QuickReply", "whatsapp.Campaign", "whatsapp.WATemplate", "hrm.PayrollRun", "hrm.SalaryAdjustment", "hrm.LeaveRequest",
    "attendance.RawPunch", "attendance.Device", "hrm.Holiday", "buyback.SellRequest", "upgrades.ExchangeRequest",
    "returns_mgmt.ReturnRequest", "repairs.RepairJob", "cart_orders.Order", "billing.Invoice", "crm.FollowUp", "crm.Lead", "crm.Tag",
    "customers.Customer", "cms.Testimonial", "cart_orders.Coupon", "cms.Banner", "catalog.GameTitle", "catalog.Product",
    "catalog.Brand", "catalog.Category", "hrm.Employee", "hrm.Department", "accounts.User",
]


class Command(BaseCommand):
    help = "Remove demo data created by seed_demo."

    def add_arguments(self, parser):
        parser.add_argument("--yes", action="store_true")

    def handle(self, *args, **opts):
        from site_settings.models import Setting

        row = Setting.objects.filter(key="demo_seed").first()
        if not row:
            self.stdout.write("No demo data recorded.")
            return
        if not opts["yes"] and input("Delete ALL demo data? type yes: ").strip() != "yes":
            return
        created = row.value
        with transaction.atomic():
            from attendance.models import AttendanceDay
            from billing.models import CreditNote, InvoicePayment, WarrantyRecord
            from catalog.models import StockMovement
            from core.models import StatusHistory
            from notifications.models import MessageLog, Notification
            from payments.models import Payment
            from shipping.models import Shipment
            from whatsapp.models import Conversation

            AttendanceDay.objects.filter(employee_id__in=created.get("hrm.Employee", [])).delete()
            inv_ids = created.get("billing.Invoice", [])
            CreditNote.objects.filter(invoice_id__in=inv_ids).delete()
            InvoicePayment.objects.filter(invoice_id__in=inv_ids).delete()
            WarrantyRecord.objects.filter(invoice_item__invoice_id__in=inv_ids).delete()
            Payment.objects.filter(order_id__in=created.get("cart_orders.Order", [])).delete()
            StockMovement.objects.filter(product_id__in=created.get("catalog.Product", [])).delete()
            Conversation.objects.filter(customer_id__in=created.get("customers.Customer", [])).delete()
            from django.contrib.contenttypes.models import ContentType

            from cart_orders.models import Order

            Shipment.objects.filter(content_type=ContentType.objects.get_for_model(Order),
                                    object_id__in=created.get("cart_orders.Order", [])).delete()
            for label in ORDER:
                ids = created.get(label, [])
                if not ids:
                    continue
                model = apps.get_model(label)
                mgr = getattr(model, "all_objects", model._base_manager)
                StatusHistory.objects.filter(content_type=ContentType.objects.get_for_model(model), object_id__in=ids).delete()
                qs = mgr.filter(pk__in=ids)
                if label == "accounts.User":
                    qs = qs.filter(is_superuser=False)
                if hasattr(qs, "hard_delete"):
                    qs.hard_delete()  # soft-delete querysets: really delete demo rows
                else:
                    qs.delete()
            MessageLog.objects.filter(mode="MOCK").delete()
            Notification.objects.all().delete()
            row.delete()
        self.stdout.write(self.style.SUCCESS("Demo data removed. Create your owner login with: "
                                             "python manage.py setup_gamewala --owner-username <name> --owner-password <strong password>"))
