"""Server side RBAC. Every staff API declares `module`; the action is derived from the HTTP verb / viewset action."""
from rest_framework.permissions import BasePermission

ACTIONS = ["view", "add", "edit", "delete", "restore", "approve", "reject", "export", "manage"]
SCOPES = ["own", "team", "all"]

# (code, label, group) – group is only used to organise the UI matrix and sidebar
MODULES = [
    ("dashboard", "Dashboard", "General"),
    ("staff", "Staff", "Administration"),
    ("roles", "Roles & Permissions", "Administration"),
    ("audit", "Audit Log", "Administration"),
    ("trash", "Trash / Recycle Bin", "Administration"),
    ("settings", "Settings", "Administration"),
    ("integrations", "Integrations", "Administration"),
    ("catalog", "Products & Categories", "Commerce"),
    ("inventory", "Inventory", "Commerce"),
    ("cms", "Website Content", "Commerce"),
    ("coupons", "Coupons & Offers", "Commerce"),
    ("reviews", "Reviews", "Commerce"),
    ("orders", "Orders", "Commerce"),
    ("payments", "Payments", "Commerce"),
    ("shipping", "Shipping", "Commerce"),
    ("customers", "Customers", "Customers"),
    ("crm", "CRM (Leads & Follow-ups)", "Customers"),
    ("whatsapp", "WhatsApp", "Customers"),
    ("notifications", "SMS / Email Templates & Logs", "Customers"),
    ("billing", "Billing / Invoices", "Sales"),
    ("reports", "Reports", "Sales"),
    ("repairs", "Repairs", "Service"),
    ("returns", "Returns", "Service"),
    ("exchanges", "Exchange / Upgrade", "Service"),
    ("buyback", "Sell-to-Us", "Service"),
    ("hrm", "HR Masters & Employees", "HR"),
    ("attendance", "Attendance", "HR"),
    ("leave", "Leave", "HR"),
    ("payroll", "Payroll", "HR"),
]
MODULE_CODES = [m[0] for m in MODULES]

VIEWSET_ACTION_MAP = {
    "list": "view", "retrieve": "view", "create": "add", "update": "edit", "partial_update": "edit",
    "destroy": "delete", "restore": "restore", "export": "export", "bulk_delete": "delete",
}
METHOD_MAP = {"GET": "view", "HEAD": "view", "OPTIONS": "view", "POST": "add", "PUT": "edit",
              "PATCH": "edit", "DELETE": "delete"}


def is_super_admin(user):
    return bool(user and user.is_authenticated and (user.is_superuser or (user.role_id and user.role.code == "super_admin")))


def _load(user):
    if hasattr(user, "_gw_perms"):
        return user._gw_perms
    perms, scopes = {}, {}
    if user.role_id:
        for rp in user.role.permissions.all():
            perms[rp.module] = set(rp.actions or [])
            scopes[rp.module] = rp.scope or "all"
    user._gw_perms = (perms, scopes)
    return user._gw_perms


def has_perm(user, module, action):
    if not user or not user.is_authenticated or getattr(user, "is_customer", False) or not user.is_active:
        return False
    if is_super_admin(user):
        return True
    perms, _ = _load(user)
    acts = perms.get(module, set())
    return action in acts or "manage" in acts


def get_scope(user, module):
    if is_super_admin(user):
        return "all"
    _, scopes = _load(user)
    return scopes.get(module, "own")


def permissions_payload(user):
    """Used by /api/auth/me so the React app can mirror the server rules."""
    if is_super_admin(user):
        return {m: ACTIONS[:] for m in MODULE_CODES}, {m: "all" for m in MODULE_CODES}
    perms, scopes = _load(user)
    return {k: sorted(v) for k, v in perms.items()}, scopes


def team_user_ids(user):
    """Users visible under 'team' scope: self, direct reports, and users whose role sits below mine."""
    from accounts.models import User

    ids = {user.id}
    ids.update(User.objects.filter(manager=user).values_list("id", flat=True))
    if user.role_id:
        child_roles = user.role.descendant_ids()
        if child_roles:
            ids.update(User.objects.filter(role_id__in=child_roles).values_list("id", flat=True))
    return ids


class ModulePermission(BasePermission):
    message = "You do not have permission for this action."

    def has_permission(self, request, view):
        module = getattr(view, "module", None)
        if module is None:
            return False
        action = None
        if hasattr(view, "get_required_action"):
            action = view.get_required_action(request)
        if not action:
            action = METHOD_MAP.get(request.method, "manage")
        return has_perm(request.user, module, action)


class IsStaffUser(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.is_active and not u.is_customer)


class IsCustomerUser(BasePermission):
    def has_permission(self, request, view):
        u = request.user
        return bool(u and u.is_authenticated and u.is_active and u.is_customer)


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return is_super_admin(request.user)
