from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from audit.service import audit_log, pii_access
from core.permissions import IsStaffUser, has_perm
from core.viewsets import GWModelViewSet

from .models import (Department, Employee, Holiday, LeaveBalance, LeaveRequest, LeaveType, PayrollRun, Payslip,
                     SalaryAdjustment, Shift)
from .pdf import payslip_pdf_bytes
from .services import balance_for, decide_leave, generate_run, leave_days, totals


def simple(model_cls, read_only=()):
    meta = type("Meta", (), {"model": model_cls, "fields": "__all__", "read_only_fields": list(read_only)})
    return type(f"{model_cls.__name__}Serializer", (serializers.ModelSerializer,), {"Meta": meta})


class _Config(GWModelViewSet):
    module = "hrm"
    scope_fields = ()
    pagination_class = None

    def get_required_action(self, request):
        if request.method == "GET":
            return "view" if has_perm(request.user, "hrm", "view") else "view_self"
        return super().get_required_action(request)

    def check_permissions(self, request):
        # everyone on staff can read masters (shifts, holidays, leave types) for their own panel
        if request.method == "GET" and request.user.is_authenticated and not request.user.is_customer:
            return
        super().check_permissions(request)

    def destroy(self, request, *args, **kwargs):
        obj = self.get_object()
        try:
            obj.delete()
        except Exception:
            return Response({"detail": "In use – cannot delete."}, status=409)
        return Response(status=204)


class DepartmentViewSet(_Config):
    queryset = Department.objects.all()
    serializer_class = simple(Department)


class ShiftViewSet(_Config):
    queryset = Shift.objects.all()
    serializer_class = simple(Shift)


class HolidayViewSet(_Config):
    queryset = Holiday.objects.all()
    serializer_class = simple(Holiday)
    ordering = ["date"]


class LeaveTypeViewSet(_Config):
    queryset = LeaveType.objects.all()
    serializer_class = simple(LeaveType)


class EmployeeSerializer(serializers.ModelSerializer):
    name = serializers.SerializerMethodField()
    email = serializers.EmailField(source="user.email", read_only=True)
    phone = serializers.CharField(source="user.phone", read_only=True)
    role = serializers.CharField(source="user.role.name", read_only=True, default="")
    department_name = serializers.CharField(source="department.name", read_only=True, default="")
    shift_name = serializers.SerializerMethodField()

    class Meta:
        model = Employee
        exclude = ["deleted_at", "deleted_by", "delete_reason"]

    def get_name(self, o):
        return o.user.get_full_name() or o.user.username

    def get_shift_name(self, o):
        return str(o.shift) if o.shift_id else ""

    def to_representation(self, o):
        data = super().to_representation(o)
        req = self.context.get("request")
        if not (req and has_perm(req.user, "payroll", "view") and has_perm(req.user, "hrm", "edit")) and not (req and req.user.id == o.user_id):
            for f in ("base_salary", "allowances", "bank_account", "pan"):
                data[f] = None  # salary / bank data only for HR
        return data


class EmployeeViewSet(GWModelViewSet):
    module = "hrm"
    queryset = Employee.objects.select_related("user__role", "department", "shift")
    serializer_class = EmployeeSerializer
    search_fields = ["employee_code", "user__first_name", "user__last_name", "designation", "device_user_id"]
    filterset_fields = ["department", "shift", "is_active"]
    scope_fields = ("user",)

    def retrieve(self, request, *args, **kwargs):
        resp = super().retrieve(request, *args, **kwargs)
        pii_access(request, "employee salary/bank", self.get_object())
        return resp


class LeaveSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    leave_type_name = serializers.CharField(source="leave_type.name", read_only=True)
    decided_by_name = serializers.SerializerMethodField()

    class Meta:
        model = LeaveRequest
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        read_only_fields = ["status", "decided_by", "decided_at", "remarks", "days"]
        extra_kwargs = {"employee": {"required": False}}

    def get_employee_name(self, o):
        return str(o.employee)

    def get_decided_by_name(self, o):
        return str(o.decided_by) if o.decided_by_id else ""


class LeaveViewSet(GWModelViewSet):
    module = "leave"
    queryset = LeaveRequest.objects.select_related("employee__user", "leave_type", "decided_by")
    serializer_class = LeaveSerializer
    search_fields = ["employee__user__first_name", "reason"]
    filterset_fields = ["status", "employee", "leave_type"]
    scope_fields = ("employee__user",)
    action_permissions = {"decide": "approve", "cancel": "view", "calendar": "view", "balances": "view"}

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.query_params.get("mine") == "true":
            qs = qs.filter(employee__user=self.request.user)
        return qs

    def perform_create(self, serializer):
        me = Employee.objects.filter(user=self.request.user).first()
        emp = serializer.validated_data.get("employee") or me
        if not emp:
            raise PermissionDenied("Your employee profile is not set up. Ask HR.")
        if emp != me and not has_perm(self.request.user, "leave", "manage"):
            raise PermissionDenied("You can apply leave only for yourself.")
        d = serializer.validated_data
        days = leave_days(d["start_date"], d["end_date"], d.get("half_day", False), emp)
        if days <= 0:
            from rest_framework.exceptions import ValidationError

            raise ValidationError({"start_date": "Selected dates are weekly offs / holidays."})
        lt = d["leave_type"]
        if lt.is_paid and lt.annual_quota:
            bal = balance_for(emp, lt, d["start_date"].year)
            if bal.available < days:
                from rest_framework.exceptions import ValidationError

                raise ValidationError({"leave_type": f"Only {bal.available} {lt.name} left. Choose unpaid leave or fewer days."})
        overlap = LeaveRequest.objects.filter(employee=emp, status__in=["pending", "approved"], start_date__lte=d["end_date"],
                                              end_date__gte=d["start_date"]).exists()
        if overlap:
            from rest_framework.exceptions import ValidationError

            raise ValidationError({"start_date": "You already have leave on these dates."})
        obj = serializer.save(employee=emp, days=days, created_by=self.request.user)
        audit_log(self.request, "create", obj, module="leave")
        from notifications.service import notify_user

        if emp.user.manager:
            notify_user(emp.user.manager, f"Leave request from {emp}", f"{obj.start_date} – {obj.end_date}: {obj.reason[:100]}",
                        link="/admin/hr/leaves")
        return obj

    def update(self, request, *args, **kwargs):
        return Response({"detail": "Cancel and apply again to change a leave."}, status=405)

    @action(detail=True, methods=["post"])
    def decide(self, request, pk=None):
        lr = self.get_object()
        approve = request.data.get("decision") == "approve"
        if not has_perm(request.user, "leave", "approve" if approve else "reject"):
            return Response({"detail": "Not allowed."}, status=403)
        if lr.employee.user_id == request.user.id:
            return Response({"detail": "You cannot approve your own leave."}, status=400)
        decide_leave(lr, approve, request.user, request.data.get("remarks", ""))
        audit_log(request, "leave_" + lr.status, lr, module="leave", extra=lr.remarks)
        return Response(LeaveSerializer(lr).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        lr = self.get_object()
        if lr.employee.user_id != request.user.id and not has_perm(request.user, "leave", "manage"):
            return Response({"detail": "Not allowed."}, status=403)
        if lr.status != "pending":
            return Response({"detail": "Only pending leave can be cancelled."}, status=400)
        lr.status = "cancelled"
        lr.save(update_fields=["status"])
        return Response(LeaveSerializer(lr).data)

    @action(detail=False, methods=["get"])
    def calendar(self, request):
        month = request.query_params.get("month") or timezone.localdate().strftime("%Y-%m")
        from .services import month_bounds

        s, e = month_bounds(month)
        qs = self.get_queryset().filter(status="approved", start_date__lte=e, end_date__gte=s)
        hol = Holiday.objects.filter(date__gte=s, date__lte=e)
        return Response({"leaves": [{"name": str(l.employee), "type": l.leave_type.name, "start": l.start_date, "end": l.end_date,
                                     "half_day": l.half_day} for l in qs],
                         "holidays": [{"date": h.date, "name": h.name} for h in hol]})

    @action(detail=False, methods=["get"])
    def balances(self, request):
        emp_id = request.query_params.get("employee")
        emp = Employee.objects.filter(pk=emp_id).first() if emp_id and has_perm(request.user, "leave", "manage") else \
            Employee.objects.filter(user=request.user).first()
        if not emp:
            return Response([])
        year = int(request.query_params.get("year") or timezone.localdate().year)
        out = []
        for lt in LeaveType.objects.filter(is_active=True):
            b = balance_for(emp, lt, year) if lt.annual_quota else None
            out.append({"type": lt.name, "code": lt.code, "paid": lt.is_paid, "allocated": str(b.allocated) if b else "-",
                        "used": str(b.used) if b else "-", "available": str(b.available) if b else "-"})
        return Response(out)


class AdjustmentSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()

    class Meta:
        model = SalaryAdjustment
        fields = "__all__"

    def get_employee_name(self, o):
        return str(o.employee)

    def validate_amount(self, v):
        if v <= 0:
            raise serializers.ValidationError("Amount must be more than 0.")
        return v

    def validate(self, a):
        run = PayrollRun.objects.filter(month=a.get("month") or getattr(self.instance, "month", "")).first()
        if run and run.status in ("locked", "paid"):
            raise serializers.ValidationError({"month": "Payroll for this month is locked. Use the next month."})
        return a


class AdjustmentViewSet(GWModelViewSet):
    """Incentives, other deductions and advance recovery – each with reason and amount."""

    module = "payroll"
    queryset = SalaryAdjustment.objects.select_related("employee__user")
    serializer_class = AdjustmentSerializer
    filterset_fields = ["employee", "month", "kind"]
    search_fields = ["reason", "employee__user__first_name"]
    scope_fields = ("employee__user",)

    def destroy(self, request, *args, **kwargs):
        a = self.get_object()
        run = PayrollRun.objects.filter(month=a.month).first()
        if run and run.status in ("locked", "paid"):
            return Response({"detail": "Payroll is locked."}, status=400)
        audit_log(request, "delete", a, module="payroll", before={"amount": str(a.amount), "reason": a.reason})
        a.delete()
        return Response(status=204)


class PayrollRunSerializer(serializers.ModelSerializer):
    count = serializers.SerializerMethodField()

    class Meta:
        model = PayrollRun
        fields = "__all__"
        read_only_fields = ["status", "rules_snapshot", "total_gross", "total_deductions", "total_net", "locked_by",
                            "locked_at", "paid_at"]

    def get_count(self, o):
        return o.payslips.count()


class PayslipSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    employee_code = serializers.CharField(source="employee.employee_code", read_only=True)
    month = serializers.CharField(source="run.month", read_only=True)
    run_status = serializers.CharField(source="run.status", read_only=True)

    class Meta:
        model = Payslip
        fields = "__all__"

    def get_employee_name(self, o):
        return str(o.employee)


class PayrollRunViewSet(GWModelViewSet):
    module = "payroll"
    queryset = PayrollRun.objects.all()
    serializer_class = PayrollRunSerializer
    scope_fields = ()
    ordering = ["-month"]
    action_permissions = {"generate": "manage", "set_status": "approve", "payslips": "view", "mark_paid": "approve"}

    def get_queryset(self):
        from core.permissions import get_scope

        qs = super().get_queryset()
        return qs if get_scope(self.request.user, "payroll") == "all" else qs.none()  # staff use My payslips

    def create(self, request, *args, **kwargs):
        month = request.data.get("month") or timezone.localdate().strftime("%Y-%m")
        run = generate_run(month, request.user)
        audit_log(request, "payroll_generate", run, module="payroll")
        return Response(PayrollRunSerializer(run).data, status=201)

    def destroy(self, request, *args, **kwargs):
        run = self.get_object()
        if run.status != "draft":
            return Response({"detail": "Only draft payroll can be discarded."}, status=400)
        audit_log(request, "delete", run, module="payroll")
        run.delete()
        return Response(status=204)

    @action(detail=True, methods=["post"])
    def generate(self, request, pk=None):
        run = generate_run(self.get_object().month, request.user)
        return Response(PayrollRunSerializer(run).data)

    @action(detail=True, methods=["post"], url_path="set-status")
    def set_status(self, request, pk=None):
        run = self.get_object()
        new = request.data.get("status")
        flow = {"draft": ["review"], "review": ["draft", "locked"], "locked": ["paid"]}
        if new not in flow.get(run.status, []):
            return Response({"detail": f"Cannot move from {run.status} to {new}."}, status=400)
        run.status = new
        if new == "locked":
            run.locked_by, run.locked_at = request.user, timezone.now()
        if new == "paid":
            run.paid_at = timezone.now()
            run.payslips.update(paid=True)
        run.save()
        audit_log(request, "payroll_" + new, run, module="payroll")
        return Response(PayrollRunSerializer(run).data)

    @action(detail=True, methods=["get"])
    def payslips(self, request, pk=None):
        run = self.get_object()
        pii_access(request, f"payroll {run.month}", run)
        return Response(PayslipSerializer(run.payslips.select_related("employee__user", "run"), many=True).data)


class PayslipViewSet(GWModelViewSet):
    module = "payroll"
    queryset = Payslip.objects.select_related("employee__user", "run", "employee__department")
    serializer_class = PayslipSerializer
    filterset_fields = ["run", "employee"]
    scope_fields = ("employee__user",)
    http_method_names = ["get", "post"]
    action_permissions = {"pdf": "view", "send": "manage", "mark_paid": "approve"}

    def create(self, request, *args, **kwargs):
        return Response({"detail": "Generate payroll to create payslips."}, status=405)

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        ps = self.get_object()
        if ps.run.status == "draft" and ps.employee.user_id == request.user.id and not has_perm(request.user, "payroll", "manage"):
            return Response({"detail": "Payslip will be available after payroll is approved."}, status=400)
        resp = HttpResponse(payslip_pdf_bytes(ps), content_type="application/pdf")
        resp["Content-Disposition"] = f'inline; filename="payslip-{ps.run.month}-{ps.employee.employee_code}.pdf"'
        return resp

    @action(detail=True, methods=["post"], url_path="mark-paid")
    def mark_paid(self, request, pk=None):
        ps = self.get_object()
        ps.paid, ps.paid_reference = True, (request.data.get("reference") or "")[:80]
        ps.save()
        return Response(PayslipSerializer(ps).data)


@api_view(["GET"])
@permission_classes([IsStaffUser])
def my_payslips(request):
    emp = Employee.objects.filter(user=request.user).first()
    if not emp:
        return Response([])
    qs = Payslip.objects.filter(employee=emp, run__status__in=["locked", "paid"]).select_related("run", "employee__user")
    return Response(PayslipSerializer(qs, many=True).data)


@api_view(["GET"])
@permission_classes([IsStaffUser])
def my_profile(request):
    emp = Employee.objects.filter(user=request.user).select_related("department", "shift").first()
    if not emp:
        return Response(None)
    return Response(EmployeeSerializer(emp, context={"request": request}).data)


__all__ = ["LeaveBalance", "transaction", "totals"]
