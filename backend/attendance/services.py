"""Device sync (pyzk), punch storage, daily recompute, mock simulator."""
import logging
import random
from datetime import date, datetime, time, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from .compute import compute_day
from .models import AttendanceDay, Device, RawPunch

log = logging.getLogger("gamewala.attendance")


def _employee_map():
    from hrm.models import Employee

    return {e.device_user_id: e for e in Employee.objects.exclude(device_user_id="").filter(is_active=True)}


def store_punches(rows, device=None, source="pull"):
    """rows: iterable of (device_user_id, aware datetime, punch_type). De-duplicates. Returns (new_count, dates)."""
    emap = _employee_map()
    new, dates = 0, set()
    for uid, ts, ptype in rows:
        uid = str(uid).strip()
        if not uid or ts is None:
            continue
        if timezone.is_naive(ts):
            ts = timezone.make_aware(ts)
        try:
            with transaction.atomic():
                RawPunch.objects.create(device=device, device_user_id=uid, punched_at=ts, punch_type=str(ptype or "")[:10],
                                        source=source, employee=emap.get(uid))
            new += 1
            dates.add((uid, timezone.localtime(ts).date()))
        except IntegrityError:
            continue
    # recompute touched employee-days
    for uid, d in dates:
        emp = emap.get(uid)
        if emp:
            compute_for(emp, d)
    return new, dates


def pull_from_device(device):
    """Connect with pyzk (ZKTeco / eSSL protocol, TCP 4370) and fetch logs."""
    if device.mode == "mock" or device.ip in ("mock", ""):
        return simulate_punches(device)
    from zk import ZK  # pyzk

    zk = ZK(device.ip, port=device.port, timeout=15, password=device.comm_key, force_udp=False, ommit_ping=True)
    conn = zk.connect()
    try:
        conn.disable_device()
        logs = conn.get_attendance() or []
        rows = [(a.user_id, a.timestamp, getattr(a, "punch", "")) for a in logs]
    finally:
        try:
            conn.enable_device()
        finally:
            conn.disconnect()
    return store_punches(rows, device, "pull")[0]


def device_users(device):
    if device.mode == "mock" or device.ip in ("mock", ""):
        return [{"user_id": e, "name": f"Mock user {e}"} for e in _employee_map().keys()]
    from zk import ZK

    conn = ZK(device.ip, port=device.port, timeout=15, password=device.comm_key, ommit_ping=True).connect()
    try:
        return [{"user_id": u.user_id, "name": u.name} for u in conn.get_users()]
    finally:
        conn.disconnect()


def test_connection(device):
    if device.mode == "mock" or device.ip in ("mock", ""):
        return {"ok": True, "message": "Mock device responding", "firmware": "MOCK-1.0", "users": len(_employee_map())}
    from zk import ZK

    try:
        conn = ZK(device.ip, port=device.port, timeout=8, password=device.comm_key, ommit_ping=True).connect()
        info = {"ok": True, "message": "Connected", "firmware": conn.get_firmware_version(), "serial": conn.get_serialnumber(),
                "users": len(conn.get_users() or [])}
        conn.disconnect()
        return info
    except Exception as e:
        return {"ok": False, "message": str(e)}


def sync_device(device):
    try:
        n = pull_from_device(device)
        device.last_sync_status, device.last_error, device.last_record_count = "ok", "", n
    except Exception as e:  # network / protocol errors
        log.warning("attendance sync failed for %s: %s", device, e)
        device.last_sync_status, device.last_error, n = "error", str(e)[:2000], 0
    device.last_sync_at = timezone.now()
    device.save(update_fields=["last_sync_status", "last_error", "last_record_count", "last_sync_at"])
    return n


def simulate_punches(device, days=1):
    """MOCK: generate realistic in/out punches for every mapped employee for today (and `days` back)."""
    rows = []
    today = timezone.localdate()
    for uid, emp in _employee_map().items():
        shift_start = emp.shift.start_time if emp.shift_id else time(10, 30)
        shift_end = emp.shift.end_time if emp.shift_id else time(19, 30)
        offs = emp.shift.weekly_offs if emp.shift_id else [6]
        for back in range(days):
            d = today - timedelta(days=back)
            rnd = random.Random(f"{uid}{d}")
            if d.weekday() in offs or rnd.random() < 0.06:
                continue
            inn = datetime.combine(d, shift_start) + timedelta(minutes=rnd.randint(-15, 35))
            if d == today and timezone.localtime().time() < shift_end:
                out = None
            else:
                out = datetime.combine(d, shift_end) + timedelta(minutes=rnd.randint(-40, 45))
            rows.append((uid, timezone.make_aware(inn), "0"))
            if out:
                rows.append((uid, timezone.make_aware(out), "1"))
    return store_punches(rows, device, "mock")[0]


def compute_for(emp, d: date):
    from hrm.models import Holiday, LeaveRequest

    existing = AttendanceDay.objects.filter(employee=emp, date=d).first()
    if existing and existing.manual:
        return existing
    start = timezone.make_aware(datetime.combine(d, time.min))
    punches = [timezone.localtime(p) for p in RawPunch.objects.filter(employee=emp, punched_at__gte=start,
                                                                       punched_at__lt=start + timedelta(days=1)).values_list("punched_at", flat=True)]
    sh = emp.shift
    leave = LeaveRequest.objects.filter(employee=emp, status="approved", start_date__lte=d, end_date__gte=d).select_related("leave_type").first()
    res = compute_day(punches, shift_start=sh.start_time if sh else time(10, 30), shift_end=sh.end_time if sh else time(19, 30),
                      grace=sh.grace_minutes if sh else 10, early_grace=sh.early_out_grace_minutes if sh else 10,
                      half_day_minutes=sh.half_day_minutes if sh else 240, full_day_minutes=sh.full_day_minutes if sh else 420,
                      is_weekly_off=d.weekday() in ((sh.weekly_offs if sh else None) or [6]),
                      is_holiday=Holiday.objects.filter(date=d).exists(),
                      leave=("half" if leave.half_day else "full") if leave else None, day=d)
    obj, _ = AttendanceDay.objects.update_or_create(employee=emp, date=d, defaults={
        **res, "leave_type": leave.leave_type.code if leave else ""})
    return obj


def compute_range(start: date, end: date, employees=None):
    from hrm.models import Employee

    emps = employees or Employee.objects.filter(is_active=True).select_related("shift")
    n = 0
    d = start
    today = timezone.localdate()
    while d <= end and d <= today:
        for e in emps:
            if e.joining_date and d < e.joining_date:
                continue
            compute_for(e, d)
            n += 1
        d += timedelta(days=1)
    return n


__all__ = ["Device"]
