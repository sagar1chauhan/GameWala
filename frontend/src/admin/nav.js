// Sidebar definition. Items are shown only when the user has `view` (or the given action) on the module.
export const NAV = [
  { group: "", items: [
    { to: "/admin", label: "Dashboard", icon: "dashboard", module: "dashboard", end: true },
    { to: "/admin/my", label: "My Panel", icon: "user", always: true },
  ] },
  { group: "Sales", items: [
    { to: "/admin/billing/new", label: "New Bill", icon: "plus", module: "billing", action: "add" },
    { to: "/admin/billing", label: "Bills / Invoices", icon: "bill", module: "billing", end: true },
    { to: "/admin/billing/credit-notes", label: "Credit Notes", icon: "undo", module: "billing" },
    { to: "/admin/reports", label: "Reports", icon: "chart", module: "reports" },
  ] },
  { group: "Customers", items: [
    { to: "/admin/customers", label: "Customers", icon: "users", module: "customers" },
    { to: "/admin/crm", label: "CRM & Follow-ups", icon: "phone", module: "crm" },
    { to: "/admin/whatsapp", label: "WhatsApp", icon: "chat", module: "whatsapp" },
  ] },
  { group: "Service", items: [
    { to: "/admin/repairs", label: "Repairs", icon: "wrench", module: "repairs" },
    { to: "/admin/returns", label: "Returns", icon: "undo", module: "returns" },
    { to: "/admin/exchanges", label: "Exchange / Upgrade", icon: "swap", module: "exchanges" },
    { to: "/admin/sell-requests", label: "Sell-to-Us", icon: "cash", module: "buyback" },
  ] },
  { group: "Online store", items: [
    { to: "/admin/orders", label: "Orders", icon: "cart", module: "orders" },
    { to: "/admin/payments", label: "Payments", icon: "wallet", module: "payments" },
    { to: "/admin/shipments", label: "Shipments", icon: "truck", module: "shipping" },
    { to: "/admin/products", label: "Products", icon: "gamepad", module: "catalog" },
    { to: "/admin/catalog", label: "Categories & Brands", icon: "tag", module: "catalog" },
    { to: "/admin/inventory", label: "Inventory", icon: "box", module: "inventory" },
    { to: "/admin/coupons", label: "Coupons & Offers", icon: "tag", module: "coupons" },
    { to: "/admin/website", label: "Website Content", icon: "globe", module: "cms" },
    { to: "/admin/reviews", label: "Reviews", icon: "star", module: "reviews" },
  ] },
  { group: "HR", items: [
    { to: "/admin/hr/attendance", label: "Attendance", icon: "fingerprint", module: "attendance" },
    { to: "/admin/hr/leaves", label: "Leave", icon: "calendar", module: "leave" },
    { to: "/admin/hr/payroll", label: "Payroll", icon: "wallet", module: "payroll", action: "manage" },
    { to: "/admin/hr/employees", label: "Employees & Shifts", icon: "users", module: "hrm" },
  ] },
  { group: "Administration", items: [
    { to: "/admin/staff", label: "Staff", icon: "user", module: "staff" },
    { to: "/admin/roles", label: "Roles & Permissions", icon: "shield", module: "roles" },
    { to: "/admin/notifications", label: "SMS / Email", icon: "mail", module: "notifications" },
    { to: "/admin/settings", label: "Settings", icon: "settings", module: "settings" },
    { to: "/admin/audit", label: "Audit Log", icon: "log", module: "audit" },
    { to: "/admin/trash", label: "Trash", icon: "trash", module: "trash" },
  ] },
];
