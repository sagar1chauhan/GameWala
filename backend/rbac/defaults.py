"""Default role tree and permission matrix. Editable later from Admin → Roles & Permissions."""
from core.permissions import ACTIONS, MODULE_CODES

ALL = ACTIONS
VIEW = ["view"]
WORK = ["view", "add", "edit"]
MANAGE = ["view", "add", "edit", "delete", "restore", "approve", "reject", "export"]
SELF = ["view", "add"]  # staff self-service (own leave, own attendance)

# code, name, parent code, panel
ROLE_TREE = [
    ("super_admin", "Super Admin", None, "manager"),
    ("admin", "Admin", "super_admin", "manager"),
    ("store_manager", "Store Manager", "admin", "manager"),
    ("sales_manager", "Sales Manager", "store_manager", "sales"),
    ("inventory_manager", "Inventory Manager", "store_manager", "inventory"),
    ("repair_manager", "Repair Manager", "store_manager", "repair"),
    ("hr_manager", "HR / Accounts Manager", "store_manager", "hr"),
    ("sales_staff", "Sales Staff", "sales_manager", "sales"),
    ("repair_technician", "Repair Technician", "repair_manager", "repair"),
    ("customer_support", "Customer Support", "sales_manager", "support"),
    ("inventory_staff", "Inventory Staff", "inventory_manager", "inventory"),
]

_self_hr = {"attendance": (SELF, "own"), "leave": (SELF, "own"), "payroll": (VIEW, "own"), "dashboard": (VIEW, "own")}

DEFAULT_MATRIX = {
    "admin": {m: (MANAGE + ["manage"], "all") for m in MODULE_CODES if m not in ("roles", "integrations")},
    "store_manager": {
        **{m: (MANAGE, "all") for m in ["catalog", "inventory", "cms", "coupons", "reviews", "orders", "payments",
                                         "shipping", "customers", "crm", "billing", "repairs", "returns",
                                         "exchanges", "buyback", "whatsapp"]},
        "reports": (["view", "export"], "all"), "dashboard": (VIEW, "all"), "staff": (VIEW, "team"),
        "notifications": (WORK, "all"), "attendance": (["view", "approve", "reject", "export"], "team"),
        "leave": (["view", "approve", "reject"], "team"), "trash": (["view", "restore"], "all"),
        "audit": (VIEW, "all"), "hrm": (VIEW, "all"), "payroll": (VIEW, "own"),
    },
    "sales_manager": {
        **_self_hr,
        "dashboard": (VIEW, "team"), "billing": (MANAGE, "team"), "customers": (MANAGE, "all"), "crm": (MANAGE, "team"),
        "orders": (MANAGE, "all"), "payments": (["view", "add", "edit", "approve", "reject"], "all"),
        "coupons": (WORK, "all"), "reports": (["view", "export"], "team"), "returns": (MANAGE, "all"),
        "exchanges": (MANAGE, "all"), "buyback": (MANAGE, "all"), "whatsapp": (WORK + ["export"], "all"),
        "catalog": (VIEW, "all"), "shipping": (WORK + ["approve"], "all"), "leave": (["view", "add", "approve", "reject"], "team"),
    },
    "inventory_manager": {
        **_self_hr,
        "catalog": (MANAGE, "all"), "inventory": (MANAGE, "all"), "cms": (WORK, "all"), "reviews": (MANAGE, "all"),
        "coupons": (VIEW, "all"), "reports": (VIEW, "all"), "dashboard": (VIEW, "all"), "buyback": (WORK, "all"),
        "leave": (["view", "add", "approve", "reject"], "team"),
    },
    "repair_manager": {
        **_self_hr,
        "repairs": (MANAGE, "all"), "customers": (WORK, "all"), "shipping": (WORK, "all"),
        "returns": (WORK + ["approve", "reject"], "all"), "exchanges": (WORK + ["approve", "reject"], "all"),
        "buyback": (WORK + ["approve", "reject"], "all"), "catalog": (VIEW, "all"), "dashboard": (VIEW, "team"),
        "leave": (["view", "add", "approve", "reject"], "team"),
    },
    "hr_manager": {
        "dashboard": (VIEW, "all"), "staff": (MANAGE, "all"), "hrm": (MANAGE, "all"), "attendance": (MANAGE + ["manage"], "all"),
        "leave": (MANAGE, "all"), "payroll": (MANAGE + ["manage"], "all"), "reports": (VIEW, "all"),
        "billing": (["view", "export"], "all"),
    },
    "sales_staff": {
        **_self_hr,
        "billing": (WORK, "own"), "customers": (WORK, "all"), "crm": (WORK, "own"), "orders": (VIEW, "all"),
        "catalog": (VIEW, "all"), "returns": (["view", "add"], "own"), "exchanges": (["view", "add"], "own"),
        "buyback": (["view", "add"], "own"), "repairs": (["view", "add"], "own"),
    },
    "repair_technician": {
        **_self_hr,
        "repairs": (["view", "edit"], "own"), "customers": (VIEW, "all"), "catalog": (VIEW, "all"),
    },
    "customer_support": {
        **_self_hr,
        "customers": (WORK, "all"), "crm": (WORK, "own"), "whatsapp": (WORK, "all"), "orders": (VIEW, "all"),
        "repairs": (["view", "add"], "all"), "returns": (["view", "add"], "all"), "notifications": (VIEW, "all"),
    },
    "inventory_staff": {
        **_self_hr,
        "catalog": (WORK, "all"), "inventory": (WORK, "all"), "buyback": (VIEW, "all"),
    },
}


def ensure_default_roles():
    from .models import Role, RolePermission

    by_code = {}
    for code, name, parent, panel in ROLE_TREE:
        role, created = Role.objects.get_or_create(code=code, defaults={"name": name, "is_system": True, "panel": panel})
        if parent:
            role.parent = by_code[parent]
            role.save(update_fields=["parent"])
        by_code[code] = role
        if created and code in DEFAULT_MATRIX:
            for module, (acts, scope) in DEFAULT_MATRIX[code].items():
                RolePermission.objects.update_or_create(role=role, module=module,
                                                        defaults={"actions": list(dict.fromkeys(acts)), "scope": scope})
    return by_code
