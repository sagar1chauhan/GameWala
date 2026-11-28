import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import ResourcePage from "../../components/ResourcePage";
import { Badge, Button, Check, Empty, Input, Loading, Modal, PageHead, Select, Tabs, Textarea, useConfirm, useToast } from "../../components/ui";
import { get, post, put, rows } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { dateTime, INDIAN_STATES, label, validGstin } from "../../lib/format";

export function Staff() {
  const toast = useToast();
  const [reset, setReset] = useState(null);
  return (
    <>
      <ResourcePage cfg={{
        title: "Staff", module: "staff", endpoint: "/staff/", singular: "staff member", createLabel: "Add staff", icon: "user",
        sub: "Staff log in at /staff/login. Create the employee record (salary, machine ID) under HR → Employees.",
        columns: [{ key: "name", label: "Name", render: (r) => <div><b>{r.name}</b><div className="small muted">@{r.username}</div></div> }, { key: "role_name", label: "Role" },
          { key: "phone", label: "Mobile" }, { key: "email", label: "Email", hidden: true }, { key: "manager_name", label: "Reports to" },
          { key: "employee", label: "Employee", render: (r) => (r.employee ? `${r.employee.code} · ${r.employee.department}` : <span className="dim">—</span>) },
          { key: "last_login", label: "Last login", datetime: true }, { key: "is_active", label: "Active", bool: true }],
        filters: [{ name: "role", label: "Role", fk: { url: "/roles/" } }],
        rowActions: (r, { can }) => can("staff", "manage") && <Button size="sm" variant="ghost" icon="key" onClick={() => setReset({ id: r.id, name: r.name, password: "" })}>Reset</Button>,
        fields: [{ name: "first_name", label: "First name", required: true }, { name: "last_name", label: "Last name" }, { name: "username", label: "Username", required: true },
          { name: "email", label: "Email", type: "email" }, { name: "phone", label: "Mobile" }, { name: "role", label: "Role", type: "fk", required: true, fk: { url: "/roles/" } },
          { name: "manager", label: "Reports to", type: "fk", fk: { url: "/staff-directory/", label: "name" } },
          { name: "password", label: "Starting password", type: "password", hideOn: "edit", required: true, hint: "Staff must change it at first login" },
          { name: "is_active", label: "Active", type: "checkbox", default: true }],
      }} />
      <Modal open={!!reset} onClose={() => setReset(null)} title={`Reset password – ${reset?.name}`} footer={<Button variant="primary" onClick={async () => { try { await post(`/staff/${reset.id}/reset-password/`, { password: reset.password }); toast("Password reset. Staff must change it at next login."); setReset(null); } catch (e) { toast(e.message, "bad"); } }}>Reset</Button>}>
        {reset && <Input label="New temporary password" type="text" value={reset.password} onChange={(e) => setReset({ ...reset, password: e.target.value })} />}
      </Modal>
    </>
  );
}

export function Roles() {
  const { user } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [sel, setSel] = useState(null);
  const [matrix, setMatrix] = useState(null);
  const [newRole, setNewRole] = useState(null);
  const { data: roles, refetch } = useQuery({ queryKey: ["roles"], queryFn: () => get("/roles/", { page_size: 100 }) });
  const { data } = useQuery({ queryKey: ["matrix", sel], enabled: !!sel, queryFn: () => get(`/roles/${sel}/matrix/`) });
  useEffect(() => {
    if (data) setMatrix(data.permissions);
  }, [data]);
  const sa = user?.is_super_admin;
  const toggle = (m, a) => setMatrix((cur) => {
    const row = cur[m] || { actions: [], scope: "all" };
    const acts = row.actions.includes(a) ? row.actions.filter((x) => x !== a) : [...row.actions, a];
    return { ...cur, [m]: { ...row, actions: acts } };
  });
  const groups = data ? [...new Set(data.modules.map((m) => m.group))] : [];
  return (
    <div>
      <PageHead title="Roles & permissions" sub="Hierarchy: Super Admin › Admin › Store Manager › managers › staff. Server enforces every rule.">
        {sa && <Button variant="primary" icon="plus" onClick={() => setNewRole({ name: "", code: "", parent: "", panel: "sales", description: "" })}>Custom role</Button>}
      </PageHead>
      <div className="grid" style={{ gridTemplateColumns: "260px minmax(0,1fr)" }}>
        <div className="card flat">
          {rows(roles).map((r) => (
            <button key={r.id} onClick={() => setSel(r.id)} className="row between" style={{ width: "100%", padding: "10px 14px", border: 0, borderBottom: "1px solid var(--line)", background: sel === r.id ? "var(--acc-soft)" : "transparent", cursor: "pointer", textAlign: "left" }}>
              <span><b>{r.name}</b><div className="tiny dim">{r.parent_name ? `under ${r.parent_name}` : "top"} · {r.user_count} staff</div></span>{r.is_system && <Badge status="acc">system</Badge>}
            </button>
          ))}
        </div>
        <div>
          {!sel ? <Empty icon="shield" title="Choose a role" /> : !data || !matrix ? <Loading /> : (
            <div className="card flat">
              <div className="card-head"><h3 style={{ margin: 0 }}>{data.role.name}</h3>
                {sa && data.role.code !== "super_admin" && <Button variant="primary" onClick={async () => { try { await put(`/roles/${sel}/matrix/`, { permissions: matrix }); toast("Permissions saved"); qc.invalidateQueries({ queryKey: ["matrix"] }); } catch (e) { toast(e.message, "bad"); } }}>Save permissions</Button>}</div>
              {data.role.code === "super_admin" && <div className="alert info" style={{ margin: 14 }}>Super Admin always has every permission.</div>}
              {!sa && <div className="alert warn" style={{ margin: 14 }}>Only Super Admin can change permissions.</div>}
              <div className="table-wrap">
                <table className="t matrix">
                  <thead><tr><th>Module</th>{data.actions.map((a) => <th key={a}>{a}</th>)}<th>Scope</th></tr></thead>
                  <tbody>
                    {groups.map((g) => [
                      <tr key={g}><td colSpan={data.actions.length + 2} className="small" style={{ background: "var(--bg2)", fontWeight: 700 }}>{g}</td></tr>,
                      ...data.modules.filter((m) => m.group === g).map((m) => (
                        <tr key={m.code}>
                          <td>{m.label}</td>
                          {data.actions.map((a) => <td key={a}><input type="checkbox" aria-label={`${m.label} ${a}`} disabled={!sa || data.role.code === "super_admin"} checked={data.role.code === "super_admin" || (matrix[m.code]?.actions || []).includes(a)} onChange={() => toggle(m.code, a)} /></td>)}
                          <td><select className="input" style={{ height: 30 }} disabled={!sa} value={matrix[m.code]?.scope || "all"} onChange={(e) => setMatrix({ ...matrix, [m.code]: { ...(matrix[m.code] || { actions: [] }), scope: e.target.value } })}>
                            {data.scopes.map((s) => <option key={s} value={s}>{s}</option>)}</select></td>
                        </tr>
                      )),
                    ])}
                  </tbody>
                </table>
              </div>
              <div className="small muted" style={{ padding: 14 }}>Scope: <b>own</b> = records they created / are assigned to, <b>team</b> = their reports & lower roles, <b>all</b> = everything.</div>
            </div>
          )}
        </div>
      </div>
      <Modal open={!!newRole} onClose={() => setNewRole(null)} title="Custom role" footer={<Button variant="primary" onClick={async () => { try { await post("/roles/", { ...newRole, parent: newRole.parent || null }); toast("Role created"); setNewRole(null); refetch(); } catch (e) { toast(e.message, "bad"); } }}>Create</Button>}>
        {newRole && <div className="stack">
          <Input label="Name" value={newRole.name} onChange={(e) => setNewRole({ ...newRole, name: e.target.value, code: e.target.value.toLowerCase().replace(/[^a-z0-9]+/g, "_") })} />
          <Input label="Code" value={newRole.code} onChange={(e) => setNewRole({ ...newRole, code: e.target.value })} />
          <Select label="Parent role" value={newRole.parent} placeholder="— none —" onChange={(e) => setNewRole({ ...newRole, parent: e.target.value })} options={rows(roles).map((r) => [r.id, r.name])} />
          <Select label="My Panel layout" value={newRole.panel} onChange={(e) => setNewRole({ ...newRole, panel: e.target.value })} options={["manager", "sales", "repair", "support", "inventory", "hr"]} />
        </div>}
      </Modal>
    </div>
  );
}

const SECTION_FIELDS = {
  business: [["shop_name", "Shop name"], ["legal_name", "Legal name"], ["tagline", "Tagline"], ["address_line1", "Address line 1"], ["address_line2", "Address line 2"], ["city", "City"],
    ["state", "State", INDIAN_STATES], ["state_code", "GST state code (e.g. 23 = MP)"], ["pincode", "PIN"], ["phone", "Phone"], ["alt_phone", "Alternate phone"], ["email", "Email"],
    ["whatsapp_number", "WhatsApp number (with 91)"], ["gstin", "Shop GSTIN"], ["pan", "PAN"], ["logo_url", "Logo URL (upload below)"], ["map_embed_url", "Google Map embed URL"],
    ["business_hours", "Business hours"], ["footer_note", "Footer note"]],
  invoice: [["gst_prefix", "GST bill prefix"], ["nongst_prefix", "Non-GST bill prefix"], ["credit_note_prefix", "Credit note prefix"], ["number_width", "Number digits"],
    ["default_gst_rate", "Default GST %"], ["default_hsn", "Default HSN"], ["terms", "Terms on bill", "textarea"], ["footer", "Footer text"], ["show_upi_qr", "Show UPI QR on bill", "bool"], ["prices_include_tax", "Prices include GST", "bool"]],
  bank: [["account_name", "Account name"], ["account_number", "Account number"], ["ifsc", "IFSC"], ["bank_name", "Bank"], ["branch", "Branch"], ["upi_id", "UPI ID"], ["upi_payee_name", "UPI payee name"]],
  store: [["razorpay_enabled", "Razorpay online payment", "bool"], ["manual_upi_enabled", "Manual UPI (QR + UTR)", "bool"], ["bank_transfer_enabled", "Bank transfer", "bool"], ["cod_enabled", "Cash on delivery", "bool"],
    ["cod_max_order", "COD max order ₹"], ["cod_fee", "COD fee ₹"], ["free_shipping_above", "Free shipping above ₹"], ["flat_shipping", "Flat shipping ₹"], ["pickup_pincode", "Pickup PIN (Shiprocket)"],
    ["announcement", "Top announcement bar"], ["abandoned_cart_hours", "Abandoned cart reminder after (hours)"], ["trust_badges", "Trust badges JSON", "json"]],
  hr: [["working_days_rule", "Per-day rate basis", [["month_days", "Calendar days in month"], ["fixed_26", "Fixed days"], ["exclude_offs", "Working days only"]]], ["fixed_days", "Fixed days"],
    ["late_marks_per_half_day", "Late marks = ½ day deduction"], ["late_deduction_mode", "Late rule", [["half_day", "Every N lates = half day"], ["per_late_amount", "Fixed ₹ per late"]]],
    ["late_deduction_amount", "₹ per late"], ["half_day_factor", "Half day pays (0.5 = half)"]],
};

function SectionForm({ k }) {
  const toast = useToast();
  const { can } = useAuth();
  const { data, refetch } = useQuery({ queryKey: ["setting", k], queryFn: () => get(`/settings/${k}/`) });
  const [v, setV] = useState(null);
  useEffect(() => { setV(data); }, [data]);
  if (!v) return <Loading />;
  const save = async () => {
    if (k === "business" && v.gstin && !validGstin(v.gstin)) return toast("Shop GSTIN is not valid", "bad");
    try {
      await put(`/settings/${k}/`, v);
      toast("Settings saved");
      refetch();
    } catch (e) {
      toast(e.message, "bad");
    }
  };
  return (
    <div className="card stack">
      <div className="grid g2">
        {SECTION_FIELDS[k].map(([f, l, t]) => (
          <div key={f} style={{ gridColumn: t === "textarea" || t === "json" ? "1/-1" : undefined }}>
            {t === "bool" ? <div style={{ paddingTop: 20 }}><Check label={l} checked={v[f]} onChange={(x) => setV({ ...v, [f]: x })} /></div>
              : Array.isArray(t) ? <Select label={l} value={v[f] ?? ""} options={t} onChange={(e) => setV({ ...v, [f]: e.target.value })} />
                : t === "textarea" ? <Textarea label={l} value={v[f] ?? ""} onChange={(e) => setV({ ...v, [f]: e.target.value })} />
                  : t === "json" ? <Textarea label={l} rows={6} value={typeof v[f] === "string" ? v[f] : JSON.stringify(v[f], null, 1)} onChange={(e) => { try { setV({ ...v, [f]: JSON.parse(e.target.value) }); } catch { setV({ ...v, [f]: e.target.value }); } }} />
                    : <Input label={l} value={v[f] ?? ""} onChange={(e) => setV({ ...v, [f]: e.target.value })} />}
          </div>
        ))}
      </div>
      {k === "business" && <div className="field"><label>Upload logo</label><input type="file" accept="image/*" onChange={async (e) => { const fd = new FormData(); fd.append("file", e.target.files[0]); fd.append("kind", "logo"); try { const r = await post("/upload/", fd); setV({ ...v, logo_url: r.url }); toast("Logo uploaded – click Save"); } catch (er) { toast(er.message, "bad"); } }} /></div>}
      {can("settings", "edit") && <div><Button variant="primary" onClick={save}>Save</Button></div>}
    </div>
  );
}

function NotifMatrix() {
  const toast = useToast();
  const { data, refetch } = useQuery({ queryKey: ["setting", "notifications"], queryFn: () => get("/settings/notifications/") });
  const [ev, setEv] = useState(null);
  useEffect(() => { setEv(data?.events); }, [data]);
  if (!ev) return <Loading />;
  const chans = ["sms", "email", "whatsapp", "inapp"];
  return (
    <div className="card flat">
      <div className="card-head"><h3 style={{ margin: 0 }}>Which channel for which event</h3><Button variant="primary" onClick={async () => { await put("/settings/notifications/", { events: ev }); toast("Saved"); refetch(); }}>Save</Button></div>
      <div className="table-wrap"><table className="t matrix"><thead><tr><th>Event</th>{chans.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{Object.keys(ev).map((e) => <tr key={e}><td>{label(e)}</td>{chans.map((c) => <td key={c}><input type="checkbox" checked={ev[e].includes(c)} onChange={() => setEv({ ...ev, [e]: ev[e].includes(c) ? ev[e].filter((x) => x !== c) : [...ev[e], c] })} /></td>)}</tr>)}</tbody></table></div>
    </div>
  );
}

function Integrations() {
  const toast = useToast();
  const { can } = useAuth();
  const { data, refetch } = useQuery({ queryKey: ["integrations"], queryFn: () => get("/settings/integrations/") });
  const [edit, setEdit] = useState(null);
  return (
    <div className="grid g2">
      {(data || []).map((i) => (
        <div key={i.name} className="card stack tight">
          <div className="row between"><h3 style={{ margin: 0, textTransform: "capitalize" }}>{i.name}</h3><Badge status={i.mode === "LIVE" ? "ok" : "warn"} tone={i.mode === "LIVE" ? "ok" : "warn"}>{i.mode}</Badge></div>
          <div className="small muted">Mode from {i.mode_source === "admin" ? "this screen" : ".env file"} · provider {i.provider || "default"}</div>
          <div className="small">{i.secret_keys.map((s) => <span key={s} className={`badge ${i.secrets_set[s] ? "ok" : ""}`} style={{ marginRight: 4 }}>{s} {i.secrets_set[s] ? "✓" : "–"}</span>)}</div>
          {can("integrations", "manage") && <div><Button size="sm" onClick={() => setEdit({ ...i, secrets: {} })}>Configure</Button></div>}
        </div>
      ))}
      <Modal open={!!edit} onClose={() => setEdit(null)} title={`Configure ${edit?.name}`} footer={<Button variant="primary" onClick={async () => { try { await put(`/settings/integrations/${edit.name}/`, { mode: edit.mode, provider: edit.provider, config: edit.config, secrets: edit.secrets }); toast("Saved"); setEdit(null); refetch(); } catch (e) { toast(e.message, "bad"); } }}>Save</Button>}>
        {edit && <div className="stack">
          <Select label="Mode" value={edit.mode} onChange={(e) => setEdit({ ...edit, mode: e.target.value })} options={[["MOCK", "MOCK / sandbox (nothing really sent)"], ["LIVE", "LIVE"]]} />
          <Select label="Provider" value={edit.provider} placeholder="Default" onChange={(e) => setEdit({ ...edit, provider: e.target.value })} options={edit.providers} />
          {edit.config_keys.map((c) => <Input key={c} label={label(c)} value={edit.config[c] || ""} onChange={(e) => setEdit({ ...edit, config: { ...edit.config, [c]: e.target.value } })} />)}
          {edit.secret_keys.map((c) => <Input key={c} type="password" autoComplete="new-password" label={`${label(c)} ${edit.secrets_set[c] ? "(saved – leave blank to keep)" : ""}`} value={edit.secrets[c] || ""} onChange={(e) => setEdit({ ...edit, secrets: { ...edit.secrets, [c]: e.target.value } })} />)}
          <div className="small muted">Secrets are stored encrypted. See docs/INTEGRATIONS.md for where to get each value.</div>
        </div>}
      </Modal>
    </div>
  );
}

export function Settings() {
  const [tab, setTab] = useState("business");
  return (
    <div>
      <PageHead title="Settings" />
      <Tabs value={tab} onChange={setTab} tabs={[["business", "Business details"], ["invoice", "Invoice"], ["bank", "Bank & UPI"], ["store", "Store & payments"], ["notif", "Notifications"], ["hr", "HR rules"], ["tax", "GST rates"], ["integrations", "Integrations"]]} />
      {SECTION_FIELDS[tab] && <SectionForm key={tab} k={tab} />}
      {tab === "notif" && <NotifMatrix />}
      {tab === "integrations" && <Integrations />}
      {tab === "tax" && <ResourcePage cfg={{ title: "GST rates", module: "settings", endpoint: "/billing/tax-rates/", singular: "rate", export: false, sub: "Rates are applied per product / category. Verify with your CA.",
        columns: [{ key: "name", label: "Name" }, { key: "rate", label: "Rate %" }, { key: "hsn_code", label: "HSN" }, { key: "is_active", label: "Active", bool: true }],
        fields: [{ name: "name", label: "Name", required: true }, { name: "rate", label: "Rate %", type: "number", required: true }, { name: "hsn_code", label: "HSN" }, { name: "description", label: "Description" }, { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />}
    </div>
  );
}

export function Notifications() {
  const [tab, setTab] = useState("outbox");
  return (
    <div>
      <Tabs value={tab} onChange={setTab} tabs={[["outbox", "Dev Outbox (MOCK)"], ["logs", "Delivery log"], ["templates", "Templates"]]} />
      {tab === "outbox" && <ResourcePage key="o" cfg={{ title: "Dev Outbox", module: "notifications", endpoint: "/notifications/logs/", params: { mode: "MOCK" }, noCreate: true, noDelete: true, noEdit: true, icon: "mail",
        sub: "Messages that WOULD have been sent in LIVE mode. Use this to test OTPs, profile links, repair updates, leave emails.",
        columns: [{ key: "created_at", label: "When", datetime: true }, { key: "channel", label: "Channel", badge: true }, { key: "event", label: "Event" }, { key: "to", label: "To" },
          { key: "body", label: "Message", render: (r) => <div style={{ maxWidth: 520, whiteSpace: "pre-wrap" }} className="small">{r.subject && <b>{r.subject}<br /></b>}{r.body}</div> }],
        filters: [{ name: "channel", label: "Channel", options: ["sms", "email", "whatsapp"] }] }} />}
      {tab === "logs" && <ResourcePage key="l" cfg={{ title: "Delivery log", module: "notifications", endpoint: "/notifications/logs/", noCreate: true, noDelete: true, noEdit: true,
        columns: [{ key: "created_at", label: "When", datetime: true }, { key: "channel", label: "Channel", badge: true }, { key: "event", label: "Event" }, { key: "to", label: "To" }, { key: "status", label: "Status", badge: true },
          { key: "mode", label: "Mode", badge: true }, { key: "attempts", label: "Tries" }, { key: "error", label: "Error", render: (r) => <span className="small" style={{ color: "var(--bad)" }}>{r.error}</span> }],
        filters: [{ name: "channel", label: "Channel", options: ["sms", "email", "whatsapp"] }, { name: "status", label: "Status", options: ["queued", "sent", "failed", "mock"] }, { name: "mode", label: "Mode", options: ["MOCK", "LIVE"] }],
        rowActions: (r, { toast, qc }) => r.status === "failed" && <Button size="sm" onClick={async () => { const x = await post(`/notifications/logs/${r.id}/retry/`).catch((e) => ({ status: e.message })); toast(`Retry: ${x.status}`); qc.invalidateQueries({ queryKey: ["/notifications/logs/"] }); }}>Retry</Button> }} />}
      {tab === "templates" && <ResourcePage key="t" cfg={{ title: "Message templates", module: "notifications", endpoint: "/notifications/templates/", singular: "template",
        sub: "Override the built-in texts. For SMS the text must match your DLT-approved template exactly. Variables: {{customer_name}}, {{link}}, {{job_no}} …",
        columns: [{ key: "event", label: "Event" }, { key: "channel", label: "Channel", badge: true }, { key: "subject", label: "Subject" }, { key: "dlt_template_id", label: "DLT ID" }, { key: "is_active", label: "Active", bool: true }],
        fields: [{ name: "event", label: "Event", type: "select", required: true, options: ["otp", "onboarding_link", "order_placed", "order_shipped", "order_delivered", "invoice_created", "repair_status", "repair_estimate", "repair_completed", "return_status", "exchange_status", "buyback_status", "leave_decision", "payment_received", "abandoned_cart", "follow_up_due", "profile_completed", "password_reset"] },
          { name: "channel", label: "Channel", type: "select", required: true, options: ["sms", "email", "whatsapp", "inapp"] }, { name: "name", label: "Name" }, { name: "subject", label: "Email subject", full: true },
          { name: "body", label: "Text", type: "textarea", required: true, rows: 8 }, { name: "dlt_template_id", label: "DLT template ID (SMS)" }, { name: "variables", label: "Variable order (comma separated)" },
          { name: "wa_template_name", label: "Approved WhatsApp template name" }, { name: "wa_language", label: "WhatsApp language", default: "en" }, { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />}
    </div>
  );
}

export function Trash() {
  const { user } = useAuth();
  const toast = useToast();
  const confirm = useConfirm();
  const [type, setType] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const { data, refetch, isLoading } = useQuery({ queryKey: ["trash", type, q, page], queryFn: () => get("/trash/", { type, q, page }) });
  return (
    <div>
      <PageHead title="Trash / Recycle Bin" sub="Deleted records stay here. Restore any time. Permanent delete is Super Admin only." />
      <div className="card flat">
        <div className="toolbar"><Input placeholder="Search" value={q} onChange={(e) => setQ(e.target.value)} />
          <Select value={type} placeholder="All types" onChange={(e) => setType(e.target.value)} options={(data?.types || []).map((t) => [t.key, label(t.key)])} /></div>
        {isLoading ? <Loading /> : !data?.results.length ? <Empty icon="trash" title="Trash is empty" /> : (
          <div className="table-wrap"><table className="t cards"><thead><tr><th>Type</th><th>Record</th><th>Deleted</th><th>By</th><th>Reason</th><th /></tr></thead>
            <tbody>{data.results.map((r) => (
              <tr key={r.type + r.id}><td data-l="Type"><Badge status="acc">{label(r.type)}</Badge></td><td data-l="Record">{r.label}</td><td data-l="Deleted">{dateTime(r.deleted_at)}</td><td data-l="By">{r.deleted_by}</td><td data-l="Reason">{r.reason}</td>
                <td data-l=""><div className="row nowrap">
                  <Button size="sm" variant="ok" onClick={async () => { try { await post(`/trash/${r.type}/${r.id}/restore/`); toast("Restored"); refetch(); } catch (e) { toast(e.message, "bad"); } }}>Restore</Button>
                  {user?.is_super_admin && <Button size="sm" variant="danger" onClick={async () => { const t = await confirm({ title: "Delete permanently?", danger: true, typed: "DELETE", message: "This cannot be undone and is audit-logged." }); if (!t) return; try { await post(`/trash/${r.type}/${r.id}/purge/`, { confirm: "DELETE" }); toast("Deleted permanently"); refetch(); } catch (e) { toast(e.message, "bad"); } }}>Delete forever</Button>}
                </div></td></tr>))}</tbody></table></div>
        )}
        {data?.pages > 1 && <div className="pager"><span /><div className="row"><Button size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Prev</Button><span className="small">{page}/{data.pages}</span><Button size="sm" disabled={page >= data.pages} onClick={() => setPage(page + 1)}>Next</Button></div></div>}
      </div>
    </div>
  );
}

export function Audit() {
  const [row, setRow] = useState(null);
  return (
    <>
      <ResourcePage cfg={{ title: "Audit log", module: "audit", endpoint: "/audit/", noCreate: true, noDelete: true, noEdit: true, icon: "log",
        columns: [{ key: "created_at", label: "When", datetime: true, sort: true }, { key: "user_label", label: "Who" }, { key: "action", label: "Action", badge: true }, { key: "module", label: "Module" },
          { key: "object_repr", label: "Record" }, { key: "ip", label: "IP" }, { key: "extra", label: "Note", render: (r) => <span className="small">{(r.extra || "").slice(0, 80)}</span> }],
        filters: [{ name: "action", label: "Action", options: ["create", "update", "delete", "restore", "purge", "login", "login_failed", "export", "status", "permissions", "settings", "pii_view", "finalize", "cancel"] },
          { name: "module", label: "Module", options: ["customers", "billing", "repairs", "staff", "roles", "settings", "payroll", "attendance", "catalog", "inventory", "orders", "payments"] },
          { name: "date_from", label: "From", type: "date" }, { name: "date_to", label: "To", type: "date" }],
        rowActions: (r) => (r.before || r.after) && <Button size="sm" variant="ghost" onClick={() => setRow(r)}>Changes</Button> }} />
      <Modal open={!!row} onClose={() => setRow(null)} title="Before / after" wide>
        {row && <div className="grid g2"><div><b>Before</b><pre className="small mono" style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify(row.before, null, 2)}</pre></div><div><b>After</b><pre className="small mono" style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify(row.after, null, 2)}</pre></div></div>}
      </Modal>
    </>
  );
}