import calendar
import csv
import secrets
from datetime import date, datetime, timedelta

from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers
from rest_framework.decorators import action, api_view, parser_classes, permission_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from audit.service import audit_log
from core.crypto import sha256
from core.middleware import client_ip
from core.permissions import IsStaffUser, has_perm
from core.throttles import BridgeThrottle
from core.uploads import SHEET_EXT, validate_upload
from core.viewsets import GWModelViewSet

from .models import AttendanceCorrection, AttendanceDay, BridgeAgent, Device, RawPunch
from .services import compute_for, compute_range, device_users, store_punches, sync_device, test_connection


class DeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Device
        exclude = ["deleted_at", "deleted_by", "delete_reason"]
        read_only_fields = ["last_sync_at", "last_sync_status", "last_error", "last_record_count"]


class DeviceViewSet(GWModelViewSet):
    module = "attendance"
    queryset = Device.objects.all()
    serializer_class = DeviceSerializer
    search_fields = ["name", "ip", "location", "serial_number"]
    scope_fields = ()
    action_permissions = {"test": "manage", "sync": "manage", "users": "manage"}

    @action(detail=True, methods=["post"])
    def test(self, request, pk=None):
        return Response(test_connection(self.get_object()))

    @action(detail=True, methods=["post"])
    def sync(self, request, pk=None):
        d = self.get_object()
        n = sync_device(d)
        audit_log(request, "attendance_sync", d, module="attendance", extra=f"{n} new punches")
        return Response({"new_punches": n, "device": DeviceSerializer(d).data})

    @action(detail=True, methods=["get"])
    def users(self, request, pk=None):
        from hrm.models import Employee

        try:
            users = device_users(self.get_object())
        except Exception as e:
            return Response({"detail": f"Could not read users: {e}"}, status=502)
        mapped = {e.device_user_id: str(e) for e in Employee.objects.exclude(device_user_id="")}
        return Response([{**u, "mapped_to": mapped.get(str(u["user_id"]), "")} for u in users])


class PunchSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    device_name = serializers.CharField(source="device.name", read_only=True, default="")

    class Meta:
        model = RawPunch
        fields = "__all__"

    def get_employee_name(self, o):
        return str(o.employee) if o.employee_id else ""


class PunchViewSet(GWModelViewSet):
    module = "attendance"
    queryset = RawPunch.objects.select_related("employee__user", "device")
    serializer_class = PunchSerializer
    search_fields = ["device_user_id", "employee__user__first_name", "employee__employee_code"]
    filterset_fields = ["employee", "device", "source"]
    date_filter_field = "punched_at"
    scope_fields = ("employee__user",)
    http_method_names = ["get"]


class DaySerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()
    employee_code = serializers.CharField(source="employee.employee_code", read_only=True)

    class Meta:
        model = AttendanceDay
        fields = "__all__"

    def get_employee_name(self, o):
        return o.employee.user.get_full_name() or o.employee.user.username


class DayViewSet(GWModelViewSet):
    module = "attendance"
    queryset = AttendanceDay.objects.select_related("employee__user")
    serializer_class = DaySerializer
    search_fields = ["employee__user__first_name", "employee__user__last_name", "employee__employee_code"]
    filterset_fields = ["employee", "status", "date", "is_late", "missing_punch"]
    scope_fields = ("employee__user",)
    http_method_names = ["get", "post"]
    ordering = ["-date", "employee__employee_code"]
    action_permissions = {"recompute": "manage", "monthly": "view", "today": "view"}

    def get_queryset(self):
        qs = super().get_queryset()
        p = self.request.query_params
        if p.get("from"):
            qs = qs.filter(date__gte=p["from"])
        if p.get("to"):
            qs = qs.filter(date__lte=p["to"])
        return qs

    def create(self, request, *args, **kwargs):
        return Response({"detail": "Use a correction request."}, status=405)

    @action(detail=False, methods=["post"])
    def recompute(self, request):
        start = date.fromisoformat(request.data.get("from") or str(timezone.localdate() - timedelta(days=7)))
        end = date.fromisoformat(request.data.get("to") or str(timezone.localdate()))
        n = compute_range(start, end)
        return Response({"computed": n})

    @action(detail=False, methods=["get"])
    def today(self, request):
        from hrm.models import Employee

        d = date.fromisoformat(request.query_params.get("date") or str(timezone.localdate()))
        emps = self.apply_scope_emps(Employee.objects.filter(is_active=True).select_related("user", "department"))
        days = {a.employee_id: a for a in AttendanceDay.objects.filter(date=d, employee__in=emps)}
        rows = []
        for e in emps:
            a = days.get(e.id)
            rows.append({"employee": e.id, "name": str(e.user), "code": e.employee_code,
                         "department": e.department.name if e.department_id else "",
                         "status": a.status if a else "not_marked", "first_in": a.first_in if a else None,
                         "last_out": a.last_out if a else None, "is_late": a.is_late if a else False,
                         "late_minutes": a.late_minutes if a else 0, "missing_punch": a.missing_punch if a else False})
        return Response({"date": d, "rows": rows})

    def apply_scope_emps(self, emps):
        from core.permissions import get_scope, team_user_ids

        scope = get_scope(self.request.user, "attendance")
        if scope == "own":
            return emps.filter(user=self.request.user)
        if scope == "team":
            return emps.filter(user_id__in=team_user_ids(self.request.user))
        return emps

    @action(detail=False, methods=["get"])
    def monthly(self, request):
        """Matrix: employees × days with P/A/H/L/WO/HO + totals. ?month=2026-11&format=csv"""
        from hrm.models import Employee

        month = request.query_params.get("month") or timezone.localdate().strftime("%Y-%m")
        y, m = map(int, month.split("-"))
        n_days = calendar.monthrange(y, m)[1]
        emps = self.apply_scope_emps(Employee.objects.filter(is_active=True).select_related("user"))
        days = AttendanceDay.objects.filter(employee__in=emps, date__year=y, date__month=m)
        grid = {}
        for a in days:
            grid.setdefault(a.employee_id, {})[a.date.day] = a
        code = {"present": "P", "absent": "A", "half_day": "H", "leave": "L", "weekly_off": "WO", "holiday": "HO"}
        rows = []
        for e in emps:
            cells, tot = [], {"P": 0, "A": 0, "H": 0, "L": 0, "WO": 0, "HO": 0, "late": 0}
            for d in range(1, n_days + 1):
                a = grid.get(e.id, {}).get(d)
                c = code.get(a.status, "") if a else ""
                if a and a.is_late and c in ("P", "H"):
                    tot["late"] += 1
                if c:
                    tot[c] += 1
                cells.append(c + ("*" if a and a.is_late else ""))
            rows.append({"employee": e.id, "name": str(e.user), "code": e.employee_code, "cells": cells, "totals": tot})
        if request.query_params.get("format") == "csv":
            if not has_perm(request.user, "attendance", "export"):
                return Response({"detail": "Export not allowed."}, status=403)
            resp = HttpResponse(content_type="text/csv; charset=utf-8")
            resp["Content-Disposition"] = f'attachment; filename="attendance-{month}.csv"'
            resp.write("﻿")
            w = csv.writer(resp)
            w.writerow(["Code", "Name"] + [str(d) for d in range(1, n_days + 1)] + ["P", "H", "A", "L", "WO", "HO", "Late"])
            for r in rows:
                t = r["totals"]
                w.writerow([r["code"], r["name"]] + r["cells"] + [t["P"], t["H"], t["A"], t["L"], t["WO"], t["HO"], t["late"]])
            return resp
        return Response({"month": month, "days": n_days, "rows": rows})


class CorrectionSerializer(serializers.ModelSerializer):
    employee_name = serializers.SerializerMethodField()

    class Meta:
        model = AttendanceCorrection
        fields = "__all__"
        read_only_fields = ["status", "requested_by", "decided_by", "decided_at"]

    def get_employee_name(self, o):
        return str(o.employee)


class CorrectionViewSet(GWModelViewSet):
    """Staff request corrections for their own days; managers approve (audit-logged)."""

    module = "attendance"
    queryset = AttendanceCorrection.objects.select_related("employee__user")
    serializer_class = CorrectionSerializer
    filterset_fields = ["status", "employee"]
    scope_fields = ("employee__user", "requested_by")
    action_permissions = {"decide": "approve"}

    def perform_create(self, serializer):
        emp = serializer.validated_data.get("employee")
        if emp.user_id != self.request.user.id and not has_perm(self.request.user, "attendance", "edit"):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("You can request corrections only for yourself.")
        obj = serializer.save(requested_by=self.request.user)
        audit_log(self.request, "create", obj, module="attendance")
        return obj

    def destroy(self, request, *args, **kwargs):
        c = self.get_object()
        if c.status != "pending":
            return Response({"detail": "Only pending requests can be withdrawn."}, status=400)
        c.delete()
        return Response(status=204)

    @action(detail=True, methods=["post"])
    def decide(self, request, pk=None):
        c = self.get_object()
        if c.status != "pending":
            return Response({"detail": "Already decided."}, status=400)
        approve = request.data.get("decision") == "approve"
        if not has_perm(request.user, "attendance", "approve" if approve else "reject"):
            return Response({"detail": "Not allowed."}, status=403)
        c.status = "approved" if approve else "rejected"
        c.decided_by, c.decided_at, c.remarks = request.user, timezone.now(), (request.data.get("remarks") or "")[:255]
        c.save()
        if approve:
            tz = timezone.get_current_timezone()
            rows = []
            if c.in_time:
                rows.append((c.employee.device_user_id or f"emp{c.employee_id}", datetime.combine(c.date, c.in_time, tz), "manual"))
            if c.out_time:
                rows.append((c.employee.device_user_id or f"emp{c.employee_id}", datetime.combine(c.date, c.out_time, tz), "manual"))
            if rows and c.employee.device_user_id:
                store_punches(rows, None, "manual")
            day = compute_for(c.employee, c.date)
            if c.requested_status:
                day.status = c.requested_status
            day.manual = True
            day.remarks = f"Corrected: {c.reason}"[:255]
            day.save()
        audit_log(request, "attendance_correction", c, module="attendance", after={"status": c.status, "date": str(c.date)})
        from notifications.service import notify_user

        notify_user(c.employee.user, f"Attendance correction {c.status}", f"{c.date}: {c.remarks}", link="/admin/my")
        return Response(CorrectionSerializer(c).data)


@api_view(["POST"])
@permission_classes([IsStaffUser])
@parser_classes([MultiPartParser])
def import_file(request):
    """Fallback when the machine cannot be reached: import its exported file.
    Accepts CSV/XLSX with columns user_id + datetime (or date + time), or ZKTeco attlog .dat/.txt (tab separated)."""
    if not has_perm(request.user, "attendance", "manage"):
        return Response({"detail": "Not allowed."}, status=403)
    f = request.FILES.get("file")
    validate_upload(f, SHEET_EXT, max_mb=10)
    name = f.name.lower()
    rows, errors = [], []
    if name.endswith((".dat", ".txt")):
        for i, line in enumerate(f.read().decode("utf-8", errors="replace").splitlines(), 1):
            parts = [p.strip() for p in line.split("\t") if p.strip()] or line.split()
            if len(parts) < 2:
                continue
            ts = parse_datetime(parts[1] if len(parts[1]) > 10 else f"{parts[1]} {parts[2] if len(parts) > 2 else '00:00:00'}")
            if ts:
                rows.append((parts[0], ts, parts[2] if len(parts) > 2 and len(parts[1]) > 10 else ""))
            else:
                errors.append(f"Line {i}: cannot read date")
    else:
        from catalog.views import read_table

        for i, r in enumerate(read_table(f), 2):
            uid = r.get("user_id") or r.get("userid") or r.get("enroll_no") or r.get("id")
            raw = r.get("datetime") or r.get("timestamp") or (f"{r.get('date', '')} {r.get('time', '')}".strip())
            ts = parse_datetime(raw.replace("/", "-")) if raw else None
            if not ts:
                for fmt in ("%d-%m-%Y %H:%M:%S", "%d-%m-%Y %H:%M", "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M"):
                    try:
                        ts = datetime.strptime(raw, fmt)
                        break
                    except (ValueError, TypeError):
                        continue
            if uid and ts:
                rows.append((uid, ts, r.get("type", "")))
            else:
                errors.append(f"Row {i}: user_id / datetime missing")
    new, _ = store_punches(rows, None, "import")
    audit_log(request, "attendance_import", None, module="attendance", extra=f"{new} new of {len(rows)}")
    return Response({"read": len(rows), "new": new, "duplicates": len(rows) - new, "errors": errors[:50]})


# ---------------------------------------------------------------- bridge agent (shop PC → server)
def _bridge_auth(request):
    key = request.headers.get("X-Bridge-Key") or ""
    agent = BridgeAgent.objects.filter(key_hash=sha256(key), is_active=True).first() if key else None
    if agent:
        agent.last_seen_at, agent.last_ip = timezone.now(), client_ip(request)
        agent.save(update_fields=["last_seen_at", "last_ip"])
    return agent


class BridgePush(APIView):
    """POST {device: {name, ip, serial}, punches: [{user_id, timestamp(ISO), punch}]} with header X-Bridge-Key."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [BridgeThrottle]

    def post(self, request):
        if not _bridge_auth(request):
            return Response({"detail": "Invalid bridge key."}, status=401)
        dev_info = request.data.get("device") or {}
        device = None
        if dev_info.get("ip") or dev_info.get("serial"):
            device = Device.objects.filter(Q(ip=dev_info.get("ip", "-")) | Q(serial_number=dev_info.get("serial") or "-")).first()
            if not device:
                device = Device.objects.create(name=dev_info.get("name") or dev_info.get("ip") or "Bridge device",
                                               ip=dev_info.get("ip", ""), serial_number=dev_info.get("serial", ""), mode="bridge")
        rows = []
        for p in (request.data.get("punches") or [])[:5000]:
            ts = parse_datetime(str(p.get("timestamp", "")))
            if ts:
                rows.append((p.get("user_id"), ts, p.get("punch", "")))
        new, _ = store_punches(rows, device, "bridge")
        if device:
            device.last_sync_at, device.last_sync_status, device.last_record_count, device.last_error = timezone.now(), "ok", new, ""
            device.save(update_fields=["last_sync_at", "last_sync_status", "last_record_count", "last_error"])
        return Response({"received": len(rows), "new": new})


@api_view(["GET", "POST"])
@permission_classes([IsStaffUser])
def bridge_keys(request):
    if not has_perm(request.user, "attendance", "manage"):
        return Response({"detail": "Not allowed."}, status=403)
    if request.method == "POST":
        if request.data.get("revoke"):
            BridgeAgent.objects.filter(pk=request.data["revoke"]).update(is_active=False)
        else:
            raw = "gwb_" + secrets.token_urlsafe(32)
            BridgeAgent.objects.create(name=(request.data.get("name") or "Shop PC")[:80], key_hash=sha256(raw), key_hint=raw[-6:])
            audit_log(request, "bridge_key_created", None, module="attendance")
            return Response({"key": raw, "note": "Copy this key now – it will not be shown again."}, status=201)
    return Response(list(BridgeAgent.objects.values("id", "name", "key_hint", "is_active", "last_seen_at", "last_ip", "created_at")))


# ---------------------------------------------------------------- ADMS push protocol (device → server directly)
class ADMS(APIView):
    """ZKTeco/eSSL 'ADMS' / iclock push. Set server address on the device to https://yourdomain/iclock/ .
    Only devices registered in Admin → Attendance → Devices (by serial number) are accepted."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [BridgeThrottle]

    def get(self, request):
        sn = request.query_params.get("SN", "")
        if not Device.objects.filter(serial_number=sn, is_active=True).exists():
            return HttpResponse("ERROR: unknown device", content_type="text/plain", status=403)
        body = (f"GET OPTION FROM: {sn}\nATTLOGStamp=None\nOPERLOGStamp=9999\nErrorDelay=60\nDelay=30\nTransTimes=00:00;14:05\n"
                f"TransInterval=1\nTransFlag=1111000000\nRealtime=1\nEncrypt=0\nTimeZone=330\n")
        return HttpResponse(body, content_type="text/plain")

    def post(self, request):
        sn = request.query_params.get("SN", "")
        device = Device.objects.filter(serial_number=sn, is_active=True).first()
        if not device:
            return HttpResponse("ERROR", content_type="text/plain", status=403)
        if request.query_params.get("table") != "ATTLOG":
            return HttpResponse("OK", content_type="text/plain")
        rows = []
        for line in request.body.decode("utf-8", errors="replace").splitlines():
            parts = line.split("\t")
            if len(parts) >= 2:
                ts = parse_datetime(parts[1].strip())
                if ts:
                    rows.append((parts[0].strip(), ts, parts[2].strip() if len(parts) > 2 else ""))
        new, _ = store_punches(rows, device, "adms")
        device.last_sync_at, device.last_sync_status, device.last_record_count = timezone.now(), "ok", new
        device.save(update_fields=["last_sync_at", "last_sync_status", "last_record_count"])
        return HttpResponse(f"OK: {len(rows)}", content_type="text/plain")


@api_view(["GET"])
@permission_classes([IsStaffUser])
def my_attendance(request):
    from hrm.models import Employee

    emp = Employee.objects.filter(user=request.user).first()
    if not emp:
        return Response({"employee": None, "days": [], "summary": {}})
    month = request.query_params.get("month") or timezone.localdate().strftime("%Y-%m")
    y, m = map(int, month.split("-"))
    days = AttendanceDay.objects.filter(employee=emp, date__year=y, date__month=m).order_by("date")
    summary = dict(days.values_list("status").annotate(n=Count("id")))
    summary["late"] = days.filter(is_late=True).count()
    return Response({"employee": {"id": emp.id, "code": emp.employee_code, "shift": str(emp.shift) if emp.shift_id else ""},
                     "month": month, "summary": summary, "days": DaySerializer(days, many=True).data,
                     "corrections": CorrectionSerializer(emp.corrections.all()[:20], many=True).data})
