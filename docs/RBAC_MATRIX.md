# RBAC matrix (defaults – editable by Super Admin in Admin → Roles & Permissions)

Actions: view, add, edit, delete (soft), restore, approve, reject, export, manage (= all). Scope: own / team / all.
Hierarchy: Super Admin › Admin › Store Manager › (Sales Manager, Inventory Manager, Repair Manager, HR/Accounts Manager) ›
(Sales Staff, Customer Support → Sales Manager; Repair Technician → Repair Manager; Inventory Staff → Inventory Manager).

| Module | Admin | Store Mgr | Sales Mgr | Inventory Mgr | Repair Mgr | HR/Accounts | Sales Staff | Technician | Support | Inventory Staff |
|---|---|---|---|---|---|---|---|---|---|---|
| dashboard | all | all | team | all | team | all | own | own | own | own |
| staff | manage | view/team | – | – | – | manage | – | – | – | – |
| roles, integrations | – (Super Admin) | – | – | – | – | – | – | – | – | – |
| customers | manage | manage | manage | – | add/edit | – | add/edit | view | add/edit | – |
| crm | manage | manage | manage/team | – | – | – | add/edit/own | – | add/edit/own | – |
| billing | manage | manage | manage/team | – | – | view, export | add/edit/own | – | – | – |
| reports | manage | view, export | view, export/team | view | – | view | – | – | – | – |
| repairs | manage | manage | – | – | manage | – | view, add/own | view, edit/own | view, add | – |
| returns / exchanges / buyback | manage | manage | manage | – / – / add,edit | add,edit,approve,reject | – | view, add/own | – | view, add (returns) | buyback view |
| catalog / inventory | manage | manage | catalog view | manage | catalog view | – | catalog view | catalog view | – | add/edit |
| orders / payments / shipping | manage | manage | manage / approve / add,edit,approve | – | shipping add,edit | – | orders view | – | orders view | – |
| whatsapp | manage | manage | add,edit,export | – | – | – | – | – | add/edit | – |
| attendance | manage | approve/team | own (self) | own | own | manage | own | own | own | own |
| leave | manage | approve/team | approve/team | approve/team | approve/team | manage | own | own | own | own |
| payroll | manage | own payslips | own | own | own | manage | own | own | own | own |
| settings, audit, trash | manage | trash restore, audit view | – | – | – | – | – | – | – | – |

Notes
* Enforced on the server by `core.permissions.ModulePermission` + `GWModelViewSet.apply_scope`; the React UI hides menus/buttons using the same data from `/api/auth/me/`.
* Technicians can only edit work fields (inspection notes, parts, estimate, charges) on jobs assigned to them.
* Salary / bank / PAN fields are hidden unless the user has payroll view + HR edit (or it is their own record); reads are PII-logged.
