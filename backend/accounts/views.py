from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, password_validation
from django.db.models import Q
from django.middleware.csrf import get_token
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import action, api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from audit.service import audit_log
from core.india import normalize_phone
from core.throttles import LoginThrottle, OTPThrottle
from core.permissions import IsSuperAdmin, is_super_admin, permissions_payload
from core.viewsets import GWModelViewSet

from . import totp
from .models import User
from .otp import OTPError, issue_otp, mark_verified, verify_otp


def sms_is_mock():
    from site_settings.integrations import get_mode

    return get_mode("sms") == "MOCK"


def user_payload(user):
    perms, scopes = permissions_payload(user) if not user.is_customer else ({}, {})
    data = {
        "id": user.id, "username": user.username, "name": user.get_full_name() or user.username,
        "first_name": user.first_name, "last_name": user.last_name, "email": user.email, "phone": user.phone,
        "is_customer": user.is_customer, "is_super_admin": is_super_admin(user),
        "role": {"id": user.role_id, "name": user.role.name, "code": user.role.code, "panel": user.role.panel} if user.role_id else None,
        "permissions": perms, "scopes": scopes, "must_change_password": user.must_change_password,
        "totp_enabled": user.totp_enabled, "preferred_language": user.preferred_language,
    }
    if user.is_customer:
        cust = getattr(user, "customer_profile", None)
        data["customer"] = {"id": cust.id, "status": cust.status, "name": cust.name} if cust else None
    return data


@api_view(["GET"])
@permission_classes([AllowAny])
def csrf(request):
    return Response({"csrfToken": get_token(request)})


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([LoginThrottle])
def staff_login(request):
    ident = (request.data.get("username") or "").strip()
    password = request.data.get("password") or ""
    code = request.data.get("otp") or ""
    phone = normalize_phone(ident)
    user = User.objects.filter(Q(username__iexact=ident) | Q(email__iexact=ident) | (Q(phone=phone) if phone else Q(pk=-1)),
                               is_customer=False).first()
    generic = Response({"detail": "Wrong username or password."}, status=400)
    if not user:
        return generic
    if user.is_locked:
        return Response({"detail": "Account locked after many wrong attempts. Try again in a few minutes."}, status=423)
    auth = authenticate(request, username=user.username, password=password)
    if not auth:
        user.failed_logins += 1
        if user.failed_logins >= settings.LOGIN_MAX_FAILURES:
            user.locked_until = timezone.now() + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
            user.failed_logins = 0
        user.save(update_fields=["failed_logins", "locked_until"])
        audit_log(request, "login_failed", user, module="staff")
        return generic
    if user.totp_enabled:
        if not code:
            return Response({"detail": "Enter the 6 digit code from your authenticator app.", "needs_2fa": True}, status=401)
        if not totp.verify(user.totp_secret, code):
            return Response({"detail": "Wrong 2FA code.", "needs_2fa": True}, status=401)
    user.failed_logins = 0
    user.locked_until = None
    user.save(update_fields=["failed_logins", "locked_until"])
    login(request, auth)
    request.session.cycle_key()
    audit_log(request, "login", user, module="staff")
    return Response(user_payload(user))


@api_view(["POST"])
@permission_classes([AllowAny])
def do_logout(request):
    if request.user.is_authenticated:
        audit_log(request, "logout", request.user, module="staff")
    logout(request)
    return Response({"ok": True})


@api_view(["GET", "PATCH"])
@permission_classes([AllowAny])
def me(request):
    if not request.user.is_authenticated:
        return Response({"authenticated": False})
    if request.method == "PATCH":
        u = request.user
        for f in ("first_name", "last_name", "preferred_language"):
            if f in request.data:
                setattr(u, f, str(request.data[f])[:150])
        u.save()
    return Response({"authenticated": True, "user": user_payload(request.user)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def change_password(request):
    u = request.user
    if not u.check_password(request.data.get("old_password") or ""):
        return Response({"detail": "Current password is wrong."}, status=400)
    new = request.data.get("new_password") or ""
    try:
        password_validation.validate_password(new, u)
    except Exception as e:  # ValidationError
        return Response({"detail": " ".join(getattr(e, "messages", [str(e)]))}, status=400)
    u.set_password(new)
    u.must_change_password = False
    u.save()
    login(request, u)
    audit_log(request, "password_change", u, module="staff")
    return Response({"ok": True})


# ---------------------------------------------------------------- customer OTP login
@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([OTPThrottle])
def otp_request(request):
    phone = normalize_phone(request.data.get("phone", ""))
    purpose = request.data.get("purpose", "login")
    if purpose not in ("login", "track", "checkout"):
        purpose = "login"
    if not phone:
        return Response({"detail": "Enter a valid 10 digit mobile number."}, status=400)
    try:
        code = issue_otp(phone, purpose)
    except OTPError as e:
        return Response({"detail": str(e)}, status=429)
    data = {"sent": True, "phone": f"******{phone[-4:]}"}
    if settings.DEBUG and sms_is_mock():
        data["dev_otp"] = code  # visible only in local MOCK mode
    return Response(data)


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([OTPThrottle])
def otp_verify(request):
    from customers.models import Customer

    phone = normalize_phone(request.data.get("phone", ""))
    purpose = request.data.get("purpose", "login")
    try:
        verify_otp(phone, purpose, request.data.get("otp"))
    except OTPError as e:
        return Response({"detail": str(e)}, status=400)
    mark_verified(request, purpose, phone)
    if purpose != "login":
        return Response({"verified": True})
    customer = Customer.objects.filter(phone=phone).first()
    if not customer:
        customer = Customer.objects.create(phone=phone, source="website", status=Customer.Status.PENDING)
    user = customer.user
    if not user:
        user = User.objects.filter(username=f"c{phone}").first() or User(username=f"c{phone}", is_customer=True, phone=phone)
        user.set_unusable_password()
        user.email = user.email or customer.email or ""
        user.first_name = user.first_name or (customer.name or "")[:150]
        user.save()
        customer.user = user
        customer.save(update_fields=["user"])
    if not user.is_active:
        return Response({"detail": "This account is disabled. Please contact the shop."}, status=403)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    request.session.cycle_key()
    mark_verified(request, "checkout", phone)
    customer.last_visit = timezone.now()
    customer.save(update_fields=["last_visit"])
    return Response({"authenticated": True, "user": user_payload(user)})


# ---------------------------------------------------------------- 2FA
@api_view(["POST"])
@permission_classes([IsSuperAdmin])
def twofa_setup(request):
    u = request.user
    secret = totp.new_secret()
    request.session["pending_totp"] = secret
    return Response({"secret": secret, "uri": totp.provisioning_uri(secret, u.username)})


@api_view(["POST"])
@permission_classes([IsSuperAdmin])
def twofa_enable(request):
    secret = request.session.get("pending_totp")
    if not secret or not totp.verify(secret, request.data.get("code")):
        return Response({"detail": "Code did not match. Try again."}, status=400)
    u = request.user
    u.totp_secret, u.totp_enabled = secret, True
    u.save(update_fields=["totp_secret", "totp_enabled"])
    audit_log(request, "2fa_enabled", u, module="staff")
    return Response({"ok": True})


@api_view(["POST"])
@permission_classes([IsSuperAdmin])
def twofa_disable(request):
    u = request.user
    if not u.check_password(request.data.get("password") or ""):
        return Response({"detail": "Password is wrong."}, status=400)
    u.totp_secret, u.totp_enabled = "", False
    u.save(update_fields=["totp_secret", "totp_enabled"])
    audit_log(request, "2fa_disabled", u, module="staff")
    return Response({"ok": True})


# ---------------------------------------------------------------- staff management
class StaffSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    role_name = serializers.CharField(source="role.name", read_only=True, default="")
    manager_name = serializers.SerializerMethodField()
    name = serializers.SerializerMethodField()
    employee = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "username", "first_name", "last_name", "name", "email", "phone", "role", "role_name",
                  "manager", "manager_name", "is_active", "last_login", "date_joined", "password",
                  "must_change_password", "totp_enabled", "employee", "deleted_at"]
        read_only_fields = ["last_login", "date_joined", "totp_enabled", "deleted_at"]

    def get_name(self, o):
        return o.get_full_name() or o.username

    def get_manager_name(self, o):
        return str(o.manager) if o.manager_id else ""

    def get_employee(self, o):
        e = getattr(o, "employee", None)
        if not e:
            return None
        return {"id": e.id, "code": e.employee_code, "department": e.department.name if e.department_id else "",
                "designation": e.designation, "device_user_id": e.device_user_id}

    def validate_phone(self, v):
        if v and not normalize_phone(v):
            raise serializers.ValidationError("Enter a valid 10 digit mobile number.")
        return normalize_phone(v) if v else ""

    def validate_role(self, role):
        req = self.context["request"]
        if role and role.code == "super_admin" and not is_super_admin(req.user):
            raise serializers.ValidationError("Only Super Admin can assign Super Admin.")
        return role

    def create(self, data):
        pwd = data.pop("password", "")
        if not pwd:
            raise serializers.ValidationError({"password": "Set a starting password for the staff member."})
        try:
            password_validation.validate_password(pwd)
        except Exception as e:
            raise serializers.ValidationError({"password": list(getattr(e, "messages", [str(e)]))})
        user = User(**data)
        user.set_password(pwd)
        user.must_change_password = True
        user.is_customer = False
        user.save()
        return user

    def update(self, inst, data):
        pwd = data.pop("password", "")
        for k, v in data.items():
            setattr(inst, k, v)
        if pwd:
            try:
                password_validation.validate_password(pwd, inst)
            except Exception as e:
                raise serializers.ValidationError({"password": list(getattr(e, "messages", [str(e)]))})
            inst.set_password(pwd)
        inst.save()
        return inst


class StaffViewSet(GWModelViewSet):
    module = "staff"
    serializer_class = StaffSerializer
    search_fields = ["username", "first_name", "last_name", "email", "phone"]
    filterset_fields = ["role", "is_active"]
    scope_fields = ("id", "manager")
    action_permissions = {"reset_password": "manage", "unlock": "manage"}

    queryset = User.objects.filter(is_customer=False).select_related("role", "manager")

    def get_queryset(self):
        qs = super().get_queryset()
        if self.action in ("list", "export") and self.request.query_params.get("include_inactive") != "true":
            qs = qs.filter(deleted_at__isnull=True)
        return qs

    def perform_create(self, serializer):
        obj = serializer.save()
        audit_log(self.request, "create", obj, module="staff")

    def destroy(self, request, *args, **kwargs):
        user = self.get_object()
        if user.id == request.user.id:
            return Response({"detail": "You cannot deactivate yourself."}, status=400)
        if is_super_admin(user) and not is_super_admin(request.user):
            return Response({"detail": "Only Super Admin can deactivate a Super Admin."}, status=403)
        user.soft_delete(request.user, request.data.get("reason", ""))
        audit_log(request, "delete", user, module="staff", extra=request.data.get("reason", ""))
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="reset-password")
    def reset_password(self, request, pk=None):
        user = self.get_object()
        pwd = request.data.get("password") or ""
        try:
            password_validation.validate_password(pwd, user)
        except Exception as e:
            return Response({"detail": " ".join(getattr(e, "messages", [str(e)]))}, status=400)
        user.set_password(pwd)
        user.must_change_password = True
        user.failed_logins = 0
        user.locked_until = None
        user.save()
        audit_log(request, "password_reset", user, module="staff")
        return Response({"ok": True})

    @action(detail=True, methods=["post"])
    def unlock(self, request, pk=None):
        user = self.get_object()
        user.failed_logins, user.locked_until = 0, None
        user.save(update_fields=["failed_logins", "locked_until"])
        return Response({"ok": True})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def staff_directory(request):
    """Minimal list of active staff (id, name, role) for pickers – available to every staff user."""
    if request.user.is_customer:
        return Response({"detail": "Not allowed."}, status=403)
    qs = User.objects.filter(is_customer=False, is_active=True, deleted_at__isnull=True).select_related("role")
    role = request.query_params.get("role")
    if role:
        qs = qs.filter(role__code__in=role.split(","))
    q = request.query_params.get("search")
    if q:
        qs = qs.filter(Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(username__icontains=q))
    return Response([{"id": u.id, "name": u.get_full_name() or u.username, "role_name": u.role.name if u.role_id else "",
                      "role_code": u.role.code if u.role_id else ""} for u in qs[:200]])
