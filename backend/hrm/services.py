import calendar
from datetime import date, timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from site_settings.service import get_setting

from .models import Employee, Holiday, LeaveBalance, LeaveRequest, PayrollRun, Payslip, SalaryAdjustment
from .payroll_calc import compute_payslip


def leave_days(start, end, half_day, emp):
    """Working days between start and end (weekly offs & holidays not counted)."""
    if end < start:
        raise ValidationError({"end_date": "End date must be after start date."})
    if half_day:
        return Decimal("0.5")
    offs = (emp.shift.weekly_offs if emp.shift_id else None) or [6]
    hol = set(Holiday.objects.filter(date__gte=start, date__lte=end).values_list("date", flat=True))
    n, d = 0, start
    while d <= end:
        if d.weekday() not in offs and d not in hol:
            n += 1
        d += timedelta(days=1)
    return Decimal(n)


def balance_for(emp, leave_type, year):
    bal, _ = LeaveBalance.objects.get_or_create(employee=emp, leave_type=leave_type, year=year,
                                                defaults={"allocated": leave_type.annual_quota})
    return bal


def decide_leave(lr, approve, user, remarks=""):
    from attendance.services import compute_for
    from notifications.service import notify

    if lr.status != "pending":
        raise ValidationError({"detail": "This leave was already decided."})
    with transaction.atomic():
        lr.status = "approved" if approve else "rejected"
        lr.decided_by, lr.decided_at, lr.remarks = user, timezone.now(), remarks[:255]
        lr.save()
        if approve and lr.leave_type.is_paid and lr.leave_type.annual_quota:
            bal = balance_for(lr.employee, lr.leave_type, lr.start_date.year)
            bal.used += lr.days
            bal.save()
        if approve:
            d = lr.start_date
            while d <= lr.end_date and d <= timezone.localdate():
                compute_for(lr.employee, d)
                d += timedelta(days=1)
    u = lr.employee.user
    ctx = {"staff_name": u.get_full_name() or u.username, "leave_type": lr.leave_type.name,
           "start": lr.start_date.strftime("%d %b %Y"), "end": lr.end_date.strftime("%d %b %Y"), "days": lr.days,
           "decision": lr.status, "decided_by": user.get_full_name() or user.username, "remarks": remarks or "-",
           "title": f"Leave {lr.status}", "panel_link": "/admin/my"}
    notify("leave_decision", email=u.email, phone=u.phone, user=u, context=ctx)
    return lr


def month_bounds(month):
    y, m = map(int, month.split("-"))
    return date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])


def build_payslip(run, emp, rules):
    from attendance.models import AttendanceDay

    start, end = month_bounds(run.month)
    days = list(AttendanceDay.objects.filter(employee=emp, date__gte=start, date__lte=end))
    month_days = (end - start).days + 1
    # days before joining / after leaving are not paid
    eff_start = max(start, emp.joining_date) if emp.joining_date else start
    eff_end = min(end, emp.leaving_date) if emp.leaving_date else end
    not_employed = month_days - max(0, (eff_end - eff_start).days + 1)
    count = {k: 0 for k in ("present", "absent", "half_day", "leave", "holiday", "weekly_off")}
    late = 0
    for a in days:
        count[a.status] = count.get(a.status, 0) + 1
        if a.is_late and a.status in ("present", "half_day"):
            late += 1
    leaves = LeaveRequest.objects.filter(employee=emp, status="approved", start_date__lte=end, end_date__gte=start).select_related("leave_type")
    paid_leave = unpaid_leave = Decimal("0")
    for lr in leaves:
        dd = Decimal("0.5") if lr.half_day else Decimal(sum(1 for a in days if a.status == "leave" and lr.start_date <= a.date <= lr.end_date))
        if lr.leave_type.is_paid:
            paid_leave += dd
        else:
            unpaid_leave += dd
    # days with no attendance row (not computed / future) inside employment are treated as absent only if in the past
    recorded = {a.date for a in days}
    missing = 0
    d = eff_start
    today = timezone.localdate()
    while d <= eff_end and d <= today:
        if d not in recorded:
            missing += 1
        d += timedelta(days=1)
    absent = count["absent"] + missing + not_employed
    adj = SalaryAdjustment.objects.filter(employee=emp, month=run.month)
    res = compute_payslip(
        base=emp.base_salary, allowances=emp.allowances, month_days=month_days, weekly_offs=count["weekly_off"],
        holidays=count["holiday"], present=count["present"], half_days=count["half_day"], absent=absent,
        paid_leave=float(paid_leave), unpaid_leave=float(unpaid_leave), late_marks=late,
        incentives=[{"reason": a.reason, "amount": a.amount} for a in adj if a.kind == "incentive"],
        deductions=[{"reason": a.reason, "amount": a.amount} for a in adj if a.kind == "deduction"],
        advances=[{"reason": a.reason, "amount": a.amount} for a in adj if a.kind == "advance"], rules=rules)
    if not_employed:
        res["note"] = f"{not_employed} day(s) outside employment period counted as absent."
    if missing:
        res["missing_days"] = missing

    def js(v):
        if isinstance(v, Decimal):
            return str(v)
        if isinstance(v, dict):
            return {k: js(x) for k, x in v.items()}
        if isinstance(v, list):
            return [js(x) for x in v]
        return v

    ps, _ = Payslip.objects.update_or_create(run=run, employee=emp, defaults={
        "data": js(res), "gross": res["gross"], "deductions": res["total_deductions"], "incentives": res["total_incentives"],
        "net": res["net"]})
    return ps


def generate_run(month, user):
    from attendance.services import compute_range

    run, _ = PayrollRun.objects.get_or_create(month=month, defaults={"created_by": user})
    if run.status in ("locked", "paid"):
        raise ValidationError({"detail": "This payroll is locked. Unlock is not allowed; add adjustments next month."})
    start, end = month_bounds(month)
    compute_range(start, min(end, timezone.localdate()))
    rules = get_setting("hr")
    run.rules_snapshot = rules
    emps = Employee.objects.filter(is_active=True).filter(joining_date__lte=end) | Employee.objects.filter(is_active=True, joining_date__isnull=True)
    with transaction.atomic():
        for e in emps.distinct().select_related("user", "shift"):
            build_payslip(run, e, rules)
        totals(run)
    return run


def totals(run):
    ps = list(run.payslips.all())
    run.total_gross = sum((p.gross for p in ps), Decimal("0"))
    run.total_deductions = sum((p.deductions for p in ps), Decimal("0"))
    run.total_net = sum((p.net for p in ps), Decimal("0"))
    run.save()
