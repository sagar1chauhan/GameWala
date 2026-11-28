"""Django tests:  cd backend && python manage.py test core.tests -v 2   (uses a temporary test database)"""
import hashlib
import hmac
import json
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from rbac.defaults import ensure_default_roles


def make_user(username, role_code, roles):
    u = User(username=username, first_name=username.title(), role=roles[role_code], email=f"{username}@t.local")
    u.set_password("Test@12345x")
    u.save()
    return u


@override_settings(CELERY_TASK_ALWAYS_EAGER=True)
class Base(TestCase):
    def setUp(self):
        self.roles = ensure_default_roles()
        self.owner = make_user("owner", "super_admin", self.roles)
        self.sales = make_user("sales", "sales_staff", self.roles)
        self.tech = make_user("tech", "repair_technician", self.roles)
        self.tech2 = make_user("tech2", "repair_technician", self.roles)
        self.hr = make_user("hr", "hr_manager", self.roles)
        self.c = APIClient()

    def as_(self, user):
        self.c.force_authenticate(user=None)
        self.c.force_login(user)
        return self.c


class RBACTests(Base):
    def test_sales_staff_cannot_see_payroll_or_roles(self):
        c = self.as_(self.sales)
        self.assertEqual(c.get("/api/hr/payroll/").status_code, 403)
        self.assertEqual(c.get("/api/roles/1/matrix/").status_code, 403)
        self.assertEqual(c.get("/api/customers/").status_code, 200)

    def test_super_admin_has_everything(self):
        c = self.as_(self.owner)
        for url in ("/api/hr/payroll/", "/api/audit/", "/api/trash/", "/api/roles/"):
            self.assertEqual(c.get(url).status_code, 200, url)

    def test_only_super_admin_edits_matrix(self):
        admin = make_user("adm", "admin", self.roles)
        role = self.roles["sales_staff"]
        r = self.as_(admin).put(f"/api/roles/{role.id}/matrix/", {"permissions": {}}, format="json")
        self.assertEqual(r.status_code, 403)
        r = self.as_(self.owner).put(f"/api/roles/{role.id}/matrix/",
                                     {"permissions": {"billing": {"actions": ["view"], "scope": "own"}}}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["permissions"]["billing"]["actions"], ["view"])

    def test_technician_sees_only_assigned_repairs(self):
        from customers.models import Customer
        from repairs.models import RepairJob

        cust = Customer.objects.create(phone="9876500001", name="A")
        RepairJob.objects.create(job_no="RJ-1", customer=cust, product_name="PS4", problem="x", assigned_to=self.tech)
        RepairJob.objects.create(job_no="RJ-2", customer=cust, product_name="PS5", problem="y", assigned_to=self.tech2)
        data = self.as_(self.tech).get("/api/repairs/").json()
        self.assertEqual([r["job_no"] for r in data["results"]], ["RJ-1"])

    def test_anonymous_blocked(self):
        self.assertIn(APIClient().get("/api/customers/").status_code, (401, 403))


class SoftDeleteTests(Base):
    def test_delete_goes_to_trash_and_restores(self):
        from customers.models import Customer

        cust = Customer.objects.create(phone="9876500002", name="Trash me")
        c = self.as_(self.owner)
        self.assertEqual(c.delete(f"/api/customers/{cust.id}/", {"reason": "duplicate"}, format="json").status_code, 204)
        self.assertFalse(Customer.objects.filter(pk=cust.pk).exists())
        self.assertTrue(Customer.all_objects.filter(pk=cust.pk).exists())
        trash = c.get("/api/trash/?type=customer").json()
        self.assertEqual(trash["results"][0]["reason"], "duplicate")
        self.assertEqual(c.post(f"/api/trash/customer/{cust.id}/restore/").status_code, 200)
        self.assertTrue(Customer.objects.filter(pk=cust.pk).exists())

    def test_purge_needs_super_admin_and_typed_confirm(self):
        from customers.models import Customer

        cust = Customer.objects.create(phone="9876500003", name="X")
        cust.soft_delete(self.owner, "test")
        self.assertEqual(self.as_(self.hr).post(f"/api/trash/customer/{cust.id}/purge/", {"confirm": "DELETE"}).status_code, 403)
        self.assertEqual(self.as_(self.owner).post(f"/api/trash/customer/{cust.id}/purge/", {"confirm": "no"}).status_code, 400)
        self.assertEqual(self.as_(self.owner).post(f"/api/trash/customer/{cust.id}/purge/", {"confirm": "DELETE"}).status_code, 200)
        self.assertFalse(Customer.all_objects.filter(pk=cust.pk).exists())

    def test_dependency_warning(self):
        from customers.models import Customer
        from repairs.models import RepairJob

        cust = Customer.objects.create(phone="9876500004", name="Has repair")
        RepairJob.objects.create(job_no="RJ-9", customer=cust, product_name="PS4", problem="x")
        r = self.as_(self.owner).delete(f"/api/customers/{cust.id}/")
        self.assertEqual(r.status_code, 409)
        self.assertTrue(r.json()["needs_confirm"])


class OnboardingTests(Base):
    def test_link_flow_and_expiry(self):
        from customers.models import Customer, OnboardingToken
        from customers.onboarding import create_link

        r = self.as_(self.sales).post("/api/customers/quick-create/", {"phone": "9876512345", "email": "a@b.com"}, format="json")
        self.assertEqual(r.status_code, 201)
        cust = Customer.objects.get(phone="9876512345")
        self.assertEqual(cust.status, "profile_pending")
        OnboardingToken.objects.all().delete()
        link = create_link(cust, self.sales, send=False)
        token = link.rsplit("/", 1)[1]
        anon = APIClient()
        self.assertEqual(anon.get(f"/api/public/onboarding/{token}/").status_code, 200)
        body = {"name": "Ravi", "address_line1": "1 MG Road", "city": "Indore", "state": "Madhya Pradesh", "pincode": "452001",
                "consent_terms": True, "customer_type": "individual"}
        self.assertEqual(anon.post(f"/api/public/onboarding/{token}/", body, format="json").status_code, 200)
        cust.refresh_from_db()
        self.assertEqual(cust.status, "profile_completed")
        self.assertEqual(cust.state_code, "23")
        # single use
        self.assertEqual(anon.post(f"/api/public/onboarding/{token}/", body, format="json").status_code, 400)
        # expired
        OnboardingToken.objects.all().delete()
        token2 = create_link(cust, self.sales, send=False).rsplit("/", 1)[1]
        OnboardingToken.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(anon.get(f"/api/public/onboarding/{token2}/").status_code, 400)

    def test_invalid_gstin_rejected(self):
        from customers.models import Customer
        from customers.onboarding import create_link

        cust = Customer.objects.create(phone="9876500009")
        token = create_link(cust, None, send=False).rsplit("/", 1)[1]
        r = APIClient().post(f"/api/public/onboarding/{token}/", {
            "name": "B", "address_line1": "x", "city": "Indore", "state": "MP", "pincode": "452001", "consent_terms": True,
            "customer_type": "business", "business_name": "B Co", "gstin": "23ABCDE1234F1Z0"}, format="json")
        self.assertEqual(r.status_code, 400)


class BillingTests(Base):
    def setUp(self):
        super().setUp()
        from catalog.models import Product
        from catalog.stock import adjust_stock
        from customers.models import Customer

        self.p = Product.objects.create(name="PS5", sku="PS5-1", price=Decimal("11800"), gst_rate=Decimal("18"), warranty_months=12)
        adjust_stock(self.p.id, 5, "in")
        self.cust = Customer.objects.create(phone="9876500010", name="Buyer", state="Maharashtra", state_code="27")

    def test_gst_bill_interstate_numbering_stock_warranty(self):
        c = self.as_(self.sales)
        r = c.post("/api/billing/invoices/", {"kind": "gst", "customer": self.cust.id, "finalize": True, "send": False,
                                              "items": [{"product": self.p.id, "qty": 1, "serial": "SN1"}],
                                              "payments": [{"mode": "cash", "amount": 5000}, {"mode": "upi", "amount": 6800}]},
                   format="json")
        self.assertEqual(r.status_code, 201, r.content)
        inv = r.json()
        self.assertTrue(inv["number"].startswith("GW/"))
        self.assertEqual(Decimal(inv["igst"]), Decimal("1800.00"))
        self.assertEqual(Decimal(inv["balance_due"]), 0)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock_qty, 4)
        from billing.models import WarrantyRecord

        self.assertTrue(WarrantyRecord.objects.filter(serial="SN1").exists())
        # cancel → credit note + stock back
        r = c.post(f"/api/billing/invoices/{inv['id']}/cancel/", {"reason": "test"}, format="json")
        self.assertEqual(r.status_code, 403)  # sales staff cannot approve cancellation
        r = self.as_(self.owner).post(f"/api/billing/invoices/{inv['id']}/cancel/", {"reason": "test"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.p.refresh_from_db()
        self.assertEqual(self.p.stock_qty, 5)

    def test_non_gst_series(self):
        r = self.as_(self.sales).post("/api/billing/invoices/", {"kind": "non_gst", "customer": self.cust.id, "finalize": True,
                                                                 "send": False, "items": [{"product": self.p.id, "qty": 1}]}, format="json")
        self.assertTrue(r.json()["number"].startswith("GWN/"))
        self.assertEqual(Decimal(r.json()["cgst"]) + Decimal(r.json()["igst"]), 0)


class PaymentTests(Base):
    def test_signature_helpers(self):
        from payments.razorpay import verify_payment_signature, verify_webhook_signature

        sig = hmac.new(b"secret", b"order_1|pay_1", hashlib.sha256).hexdigest()
        self.assertTrue(verify_payment_signature("order_1", "pay_1", sig, "secret"))
        self.assertFalse(verify_payment_signature("order_1", "pay_2", sig, "secret"))
        body = b'{"event":"payment.captured"}'
        wsig = hmac.new(b"wh", body, hashlib.sha256).hexdigest()
        self.assertTrue(verify_webhook_signature(body, wsig, "wh"))
        self.assertFalse(verify_webhook_signature(body, wsig, ""))

    def test_webhook_rejects_bad_signature_and_marks_paid(self):
        from cart_orders.models import Order
        from payments.models import Payment
        from payments.razorpay import mock_secret

        o = Order.objects.create(number="GWO-000001", payment_method="razorpay", name="A", phone="9876500011", line1="x",
                                 city="Indore", state="MP", pincode="452001", total=100)
        Payment.objects.create(order=o, method="razorpay", amount=100, razorpay_order_id="order_X")
        body = json.dumps({"event": "payment.captured", "created_at": 1,
                           "payload": {"payment": {"entity": {"id": "pay_X", "order_id": "order_X"}}}}).encode()
        anon = APIClient()
        r = anon.post("/api/webhooks/razorpay/", body, content_type="application/json", HTTP_X_RAZORPAY_SIGNATURE="bad")
        self.assertEqual(r.status_code, 400)
        sig = hmac.new(mock_secret().encode(), body, hashlib.sha256).hexdigest()
        r = anon.post("/api/webhooks/razorpay/", body, content_type="application/json", HTTP_X_RAZORPAY_SIGNATURE=sig)
        self.assertEqual(r.status_code, 200)
        o.refresh_from_db()
        self.assertEqual(o.payment_status, "paid")
        # idempotent
        r = anon.post("/api/webhooks/razorpay/", body, content_type="application/json", HTTP_X_RAZORPAY_SIGNATURE=sig)
        self.assertTrue(r.json().get("duplicate"))

    def test_whatsapp_webhook_verify_handshake(self):
        from site_settings.models import IntegrationConfig

        IntegrationConfig.objects.create(name="whatsapp", secrets={"verify_token": "abc"})
        r = APIClient().get("/api/webhooks/whatsapp/", {"hub.mode": "subscribe", "hub.verify_token": "abc", "hub.challenge": "42"})
        self.assertEqual(r.content, b"42")
        r = APIClient().get("/api/webhooks/whatsapp/", {"hub.mode": "subscribe", "hub.verify_token": "no", "hub.challenge": "42"})
        self.assertEqual(r.status_code, 403)


class HRTests(Base):
    def test_leave_decision_sends_email_and_payroll_runs(self):
        from datetime import date, time

        from hrm.models import Employee, LeaveRequest, LeaveType, Shift
        from notifications.models import MessageLog

        shift = Shift.objects.create(name="S", start_time=time(10, 30), end_time=time(19, 30), weekly_offs=[6])
        emp = Employee.objects.create(user=self.sales, employee_code="E1", shift=shift, base_salary=30000, joining_date=date(2025, 1, 1))
        lt = LeaveType.objects.create(name="Unpaid", code="unpaid", is_paid=False)
        lr = LeaveRequest.objects.create(employee=emp, leave_type=lt, start_date=date(2026, 1, 5), end_date=date(2026, 1, 5), days=1, reason="x")
        r = self.as_(self.hr).post(f"/api/hr/leaves/{lr.id}/decide/", {"decision": "approve", "remarks": "ok"}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(MessageLog.objects.filter(event="leave_decision", channel="email", to="sales@t.local").exists())
        r = self.as_(self.hr).post("/api/hr/payroll/", {"month": "2026-01"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(self.as_(self.sales).get("/api/hr/payroll/").status_code, 200)  # own scope view
        mine = self.as_(self.sales).get("/api/hr/my-payslips/").json()
        self.assertEqual(mine, [])  # draft payroll not visible to staff
