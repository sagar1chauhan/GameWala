import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import ResourcePage from "../../components/ResourcePage";
import { Badge, Button, Empty, Input, Loading, Modal, PageHead, Stat, Tabs, Textarea, useConfirm, useToast } from "../../components/ui";
import { download, get, openPdf, post } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { date, money, thisMonth, time, today } from "../../lib/format";
import { ApplyLeave } from "./MyPanel";

function Today() {
  const [d, setD] = useState(today());
  const { data, isLoading } = useQuery({ queryKey: ["att-today", d], queryFn: () => get("/attendance/days/today/", { date: d }) });
  const rows = data?.rows || [];
  const count = (s) => rows.filter((r) => r.status === s).length;
  return (
    <div className="stack">
      <div className="row"><Input type="date" value={d} onChange={(e) => setD(e.target.value)} /></div>
      <div className="grid g4"><Stat label="Present" value={count("present")} /><Stat label="Half day" value={count("half_day")} /><Stat label="Absent / not marked" value={count("absent") + count("not_marked")} /><Stat label="Late" value={rows.filter((r) => r.is_late).length} /></div>
      {isLoading ? <Loading /> : (
        <div className="card flat table-wrap"><table className="t cards"><thead><tr><th>Staff</th><th>Department</th><th>Status</th><th>In</th><th>Out</th><th>Late</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.employee}><td data-l="Staff"><b>{r.name}</b> <span className="dim small">{r.code}</span></td><td data-l="Dept">{r.department}</td>
            <td data-l="Status"><Badge status={r.status} />{r.missing_punch && <Badge status="warn" tone="warn">Missing punch</Badge>}</td><td data-l="In">{time(r.first_in)}</td><td data-l="Out">{time(r.last_out)}</td>
            <td data-l="Late">{r.is_late ? <Badge status="late">{r.late_minutes} min</Badge> : "—"}</td></tr>)}</tbody></table></div>
      )}
    </div>
  );
}

function Monthly() {
  const [m, setM] = useState(thisMonth());
  const { can } = useAuth();
  const { data, isLoading } = useQuery({ queryKey: ["att-month", m], queryFn: () => get("/attendance/days/monthly/", { month: m }) });
  return (
    <div className="stack">
      <div className="row"><Input type="month" value={m} onChange={(e) => setM(e.target.value)} />{can("attendance", "export") && <Button icon="download" onClick={() => download("/attendance/days/monthly/", `attendance-${m}.csv`, { month: m, format: "csv" })}>Export CSV</Button>}
        <span className="small muted">P present · H half · A absent · L leave · WO weekly off · HO holiday · * late</span></div>
      {isLoading ? <Loading /> : (
        <div className="card flat table-wrap"><table className="t sheet" style={{ minWidth: 1100 }}>
          <thead><tr><th>Staff</th>{Array.from({ length: data.days }).map((_, i) => <th key={i} style={{ padding: "6px 4px", textAlign: "center" }}>{i + 1}</th>)}<th>P</th><th>H</th><th>A</th><th>L</th><th>Late</th></tr></thead>
          <tbody>{data.rows.map((r) => <tr key={r.employee}><td style={{ textAlign: "left", whiteSpace: "nowrap" }}><b>{r.name}</b></td>{r.cells.map((c, i) => <td key={i} className={c.replace("*", "")}>{c}</td>)}
            <td>{r.totals.P}</td><td>{r.totals.H}</td><td>{r.totals.A}</td><td>{r.totals.L}</td><td>{r.totals.late}</td></tr>)}</tbody></table></div>
      )}
    </div>
  );
}

function Machines() {
  const toast = useToast();
  const qc = useQueryClient();
  const [users, setUsers] = useState(null);
  const [key, setKey] = useState(null);
  const { data: keys, refetch } = useQuery({ queryKey: ["bridge-keys"], queryFn: () => get("/attendance/bridge-keys/") });
  const act = async (fn, ok) => { try { const r = await fn(); toast(typeof ok === "function" ? ok(r) : ok); qc.invalidateQueries({ queryKey: ["/attendance/devices/"] }); return r; } catch (e) { toast(e.message, "bad"); return null; } };
  return (
    <div className="stack">
      <ResourcePage cfg={{ title: "Attendance machines", module: "attendance", endpoint: "/attendance/devices/", singular: "device", icon: "fingerprint", export: false,
        sub: "eSSL / ZKTeco over LAN (port 4370). On a cloud server use the bridge agent on a shop PC, or ADMS push.",
        columns: [{ key: "name", label: "Name" }, { key: "ip", label: "IP:port", render: (r) => `${r.ip}:${r.port}` }, { key: "mode", label: "Mode", badge: true }, { key: "location", label: "Location" },
          { key: "last_sync_at", label: "Last sync", datetime: true }, { key: "last_sync_status", label: "Status", render: (r) => r.last_sync_status ? <Badge status={r.last_sync_status}>{r.last_sync_status} ({r.last_record_count})</Badge> : "—" }],
        rowActions: (r, { can }) => can("attendance", "manage") && <>
          <Button size="sm" onClick={() => act(() => post(`/attendance/devices/${r.id}/test/`), (x) => `${x.ok ? "OK" : "Failed"}: ${x.message}`)}>Test</Button>
          <Button size="sm" variant="primary" onClick={() => act(() => post(`/attendance/devices/${r.id}/sync/`), (x) => `${x.new_punches} new punches`)}>Sync now</Button>
          <Button size="sm" onClick={async () => setUsers(await get(`/attendance/devices/${r.id}/users/`).catch((e) => { toast(e.message, "bad"); return null; }))}>Users</Button></>,
        fields: [{ name: "name", label: "Name", required: true }, { name: "ip", label: "IP address (or 'mock')", required: true, default: "mock" }, { name: "port", label: "Port", type: "number", default: 4370 },
          { name: "comm_key", label: "Comm key / password", type: "number", default: 0 }, { name: "serial_number", label: "Serial no (for ADMS)" }, { name: "location", label: "Location" },
          { name: "mode", label: "Mode", type: "select", options: [["pull", "Pull over LAN"], ["bridge", "Bridge agent"], ["adms", "ADMS push"], ["mock", "Mock simulator"]], default: "mock" },
          { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />
      <div className="card stack">
        <div className="row between"><h3 style={{ margin: 0 }}>Bridge agent keys (shop PC → server)</h3><Button size="sm" onClick={async () => { const r = await post("/attendance/bridge-keys/", { name: "Shop PC" }).catch((e) => toast(e.message, "bad")); if (r) { setKey(r.key); refetch(); } }}>New key</Button></div>
        {key && <div className="alert warn">Copy now (shown once): <span className="mono" style={{ wordBreak: "break-all" }}>{key}</span></div>}
        {(keys || []).map((k) => <div key={k.id} className="row between small"><span>{k.name} · …{k.key_hint} · last seen {k.last_seen_at ? new Date(k.last_seen_at).toLocaleString("en-IN") : "never"}</span>{k.is_active ? <Button size="sm" variant="danger" onClick={async () => { await post("/attendance/bridge-keys/", { revoke: k.id }); refetch(); }}>Revoke</Button> : <Badge status="cancelled">revoked</Badge>}</div>)}
        <div className="small muted">See attendance-bridge/README.md for installing the agent on the shop PC.</div>
      </div>
      <ImportBox />
      <Modal open={!!users} onClose={() => setUsers(null)} title="Users on the machine">
        {(users || []).map((u) => <div key={u.user_id} className="row between small"><span>ID {u.user_id} · {u.name}</span><span>{u.mapped_to ? <Badge status="ok">{u.mapped_to}</Badge> : <Badge status="warn">Not mapped – set Device user ID in Employees</Badge>}</span></div>)}
      </Modal>
    </div>
  );
}

function ImportBox() {
  const toast = useToast();
  const [res, setRes] = useState(null);
  return (
    <div className="card stack">
      <h3>Import machine export file</h3>
      <p className="small muted">Fallback if the machine cannot connect: export the attendance log (USB / software) and upload. Supports attlog .dat/.txt and CSV/Excel with columns <span className="mono">user_id, datetime</span> (or date + time).</p>
      <input type="file" accept=".dat,.txt,.csv,.xlsx" onChange={async (e) => { const fd = new FormData(); fd.append("file", e.target.files[0]); try { setRes(await post("/attendance/import/", fd)); } catch (er) { toast(er.message, "bad"); } }} />
      {res && <div className="alert ok small">Read {res.read}, new {res.new}, duplicates {res.duplicates}. {res.errors.join(" · ")}</div>}
    </div>
  );
}

export function Attendance() {
  const [sp] = useSearchParams();
  const [tab, setTab] = useState(sp.get("tab") || "today");
  const { can } = useAuth();
  const toast = useToast();
  return (
    <div>
      <PageHead title="Attendance" sub="Fingerprint / face machine punches → daily status → payroll">
        {can("attendance", "manage") && <Button icon="refresh" onClick={async () => { const r = await post("/attendance/days/recompute/", {}).catch((e) => toast(e.message, "bad")); if (r) toast(`Recomputed ${r.computed} staff-days`); }}>Recompute last 7 days</Button>}
      </PageHead>
      <Tabs value={tab} onChange={setTab} tabs={[["today", "Daily view"], ["monthly", "Monthly sheet"], ["corrections", "Corrections"], ["punches", "Raw punches"], ...(can("attendance", "manage") ? [["machines", "Machines & import"]] : [])]} />
      {tab === "today" && <Today />}
      {tab === "monthly" && <Monthly />}
      {tab === "corrections" && <ResourcePage cfg={{ title: "Correction requests", module: "attendance", endpoint: "/attendance/corrections/", noCreate: true, noEdit: true,
        sub: "Approved corrections override the machine data for that day (audit-logged).",
        columns: [{ key: "employee_name", label: "Staff" }, { key: "date", label: "Date", date: true }, { key: "in_time", label: "In" }, { key: "out_time", label: "Out" }, { key: "requested_status", label: "Mark as" }, { key: "reason", label: "Reason" }, { key: "status", label: "Status", badge: true }],
        filters: [{ name: "status", label: "Status", options: ["pending", "approved", "rejected"] }],
        rowActions: (r, { qc, toast: t, can: c }) => r.status === "pending" && <>
          {c("attendance", "approve") && <Button size="sm" variant="ok" onClick={async () => { try { await post(`/attendance/corrections/${r.id}/decide/`, { decision: "approve" }); t("Approved"); qc.invalidateQueries({ queryKey: ["/attendance/corrections/"] }); } catch (e) { t(e.message, "bad"); } }}>Approve</Button>}
          {c("attendance", "reject") && <Button size="sm" variant="danger" onClick={async () => { await post(`/attendance/corrections/${r.id}/decide/`, { decision: "reject" }); qc.invalidateQueries({ queryKey: ["/attendance/corrections/"] }); }}>Reject</Button>}</> }} />}
      {tab === "punches" && <ResourcePage cfg={{ title: "Raw punches", module: "attendance", endpoint: "/attendance/punches/", noCreate: true, noEdit: true, noDelete: true,
        columns: [{ key: "punched_at", label: "Time", datetime: true }, { key: "device_user_id", label: "Machine ID" }, { key: "employee_name", label: "Staff" }, { key: "device_name", label: "Device" }, { key: "source", label: "Source", badge: true }],
        filters: [{ name: "source", label: "Source", options: ["pull", "bridge", "adms", "import", "manual", "mock"] }, { name: "date_from", label: "From", type: "date" }, { name: "date_to", label: "To", type: "date" }] }} />}
      {tab === "machines" && <Machines />}
    </div>
  );
}

export function Leaves() {
  const [sp] = useSearchParams();
  const [apply, setApply] = useState(!!sp.get("apply"));
  const [tab, setTab] = useState("requests");
  const [m, setM] = useState(thisMonth());
  const confirm = useConfirm();
  const { data: cal } = useQuery({ queryKey: ["leave-cal", m], enabled: tab === "calendar", queryFn: () => get("/hr/leaves/calendar/", { month: m }) });
  return (
    <div>
      <PageHead title="Leave"><Button variant="primary" icon="plus" onClick={() => setApply(true)}>Apply leave</Button></PageHead>
      <Tabs value={tab} onChange={setTab} tabs={[["requests", "Requests"], ["calendar", "Leave calendar"]]} />
      {tab === "requests" && <ResourcePage cfg={{ title: "Leave requests", module: "leave", endpoint: "/hr/leaves/", noCreate: true, noEdit: true, icon: "calendar",
        sub: "On approve / reject the staff member gets an email (and in-app message) with your remarks.",
        columns: [{ key: "employee_name", label: "Staff" }, { key: "leave_type_name", label: "Type" }, { key: "start_date", label: "From", date: true }, { key: "end_date", label: "To", date: true },
          { key: "days", label: "Days" }, { key: "reason", label: "Reason" }, { key: "status", label: "Status", badge: true }, { key: "decided_by_name", label: "Decided by" }, { key: "remarks", label: "Remarks" }],
        filters: [{ name: "status", label: "Status", options: ["pending", "approved", "rejected", "cancelled"] }],
        rowActions: (r, { qc, toast, can }) => r.status === "pending" && <>
          {can("leave", "approve") && <Button size="sm" variant="ok" onClick={async () => { const rem = await confirm({ title: "Approve leave", reason: true, reasonLabel: "Remarks (optional)", okText: "Approve" }); if (rem === false) return; try { await post(`/hr/leaves/${r.id}/decide/`, { decision: "approve", remarks: typeof rem === "string" ? rem : "" }); toast("Approved – email sent"); qc.invalidateQueries({ queryKey: ["/hr/leaves/"] }); } catch (e) { toast(e.message, "bad"); } }}>Approve</Button>}
          {can("leave", "reject") && <Button size="sm" variant="danger" onClick={async () => { const rem = await confirm({ title: "Reject leave", reason: true, reasonRequired: true, danger: true, okText: "Reject" }); if (!rem) return; try { await post(`/hr/leaves/${r.id}/decide/`, { decision: "reject", remarks: rem }); toast("Rejected – email sent"); qc.invalidateQueries({ queryKey: ["/hr/leaves/"] }); } catch (e) { toast(e.message, "bad"); } }}>Reject</Button>}</> }} />}
      {tab === "calendar" && <div className="card stack"><Input type="month" value={m} onChange={(e) => setM(e.target.value)} />
        {(cal?.holidays || []).map((h) => <div key={h.date} className="row"><Badge status="holiday">Holiday</Badge>{date(h.date)} – {h.name}</div>)}
        {(cal?.leaves || []).map((l, i) => <div key={i} className="row"><Badge status="leave">{l.type}</Badge><b>{l.name}</b> {date(l.start)} → {date(l.end)} {l.half_day && "(half day)"}</div>)}
        {cal && !cal.leaves.length && !cal.holidays.length && <Empty icon="calendar" title="No leave this month" />}</div>}
      <ApplyLeave open={apply} onClose={() => setApply(false)} />
    </div>
  );
}

export function Payroll() {
  const [tab, setTab] = useState("runs");
  const [run, setRun] = useState(null);
  const [month, setMonth] = useState(() => { const d = new Date(); d.setDate(0); return d.toISOString().slice(0, 7); });
  const toast = useToast();
  const qc = useQueryClient();
  const { can } = useAuth();
  const { data: runs } = useQuery({ queryKey: ["payroll-runs"], queryFn: () => get("/hr/payroll/") });
  const { data: slips } = useQuery({ queryKey: ["payslips", run?.id], enabled: !!run, queryFn: () => get(`/hr/payroll/${run.id}/payslips/`) });
  const [detail, setDetail] = useState(null);
  const refresh = () => qc.invalidateQueries({ queryKey: ["payroll-runs"] });
  const setStatus = async (status) => {
    try { const r = await post(`/hr/payroll/${run.id}/set-status/`, { status }); setRun(r); refresh(); toast(`Payroll ${status}`); } catch (e) { toast(e.message, "bad"); }
  };
  return (
    <div>
      <PageHead title="Payroll" sub="Basic salary calculation from attendance & leave (not a PF / ESI / TDS system)." />
      <Tabs value={tab} onChange={setTab} tabs={[["runs", "Monthly payroll"], ["adjustments", "Incentives & deductions"]]} />
      {tab === "runs" && <div className="grid" style={{ gridTemplateColumns: "300px minmax(0,1fr)" }}>
        <div className="stack">
          {can("payroll", "manage") && <div className="card stack tight"><b>Generate / refresh</b><Input type="month" value={month} onChange={(e) => setMonth(e.target.value)} />
            <Button variant="primary" onClick={async () => { try { const r = await post("/hr/payroll/", { month }); setRun(r); refresh(); qc.invalidateQueries({ queryKey: ["payslips"] }); toast("Payroll calculated"); } catch (e) { toast(e.message, "bad"); } }}>Calculate {month}</Button></div>}
          {(runs?.results || runs || []).map((r) => <button key={r.id} className="card row between" style={{ cursor: "pointer", borderColor: run?.id === r.id ? "var(--acc)" : undefined }} onClick={() => setRun(r)}><b>{r.month}</b><span className="row"><span>{money(r.total_net)}</span><Badge status={r.status} /></span></button>)}
        </div>
        <div>
          {!run ? <Empty icon="wallet" title="Choose or calculate a month" /> : (
            <div className="stack">
              <div className="row between"><h2>{run.month} <Badge status={run.status} /></h2>
                <div className="row">
                  {run.status === "draft" && can("payroll", "manage") && <Button onClick={async () => { await post(`/hr/payroll/${run.id}/generate/`); qc.invalidateQueries({ queryKey: ["payslips"] }); toast("Recalculated"); }}>Recalculate</Button>}
                  {run.status === "draft" && <Button onClick={() => setStatus("review")}>Send for review</Button>}
                  {run.status === "review" && <Button onClick={() => setStatus("draft")}>Back to draft</Button>}
                  {run.status === "review" && can("payroll", "approve") && <Button variant="primary" onClick={() => setStatus("locked")}>Approve & lock</Button>}
                  {run.status === "locked" && can("payroll", "approve") && <Button variant="ok" onClick={() => setStatus("paid")}>Mark paid</Button>}
                </div></div>
              <div className="grid g3"><Stat label="Gross" value={money(run.total_gross)} /><Stat label="Deductions" value={money(run.total_deductions)} /><Stat label="Net payable" value={money(run.total_net)} /></div>
              <div className="card flat table-wrap"><table className="t cards"><thead><tr><th>Staff</th><th>Present</th><th>Absent</th><th>Late</th><th className="right">Gross</th><th className="right">Deductions</th><th className="right">Incentives</th><th className="right">Net</th><th /></tr></thead>
                <tbody>{(slips || []).map((p) => <tr key={p.id}><td data-l="Staff"><b>{p.employee_name}</b></td><td data-l="Present">{p.data.attendance.present}</td><td data-l="Absent">{p.data.attendance.absent}</td><td data-l="Late">{p.data.attendance.late_marks}</td>
                  <td data-l="Gross" className="right">{money(p.gross)}</td><td data-l="Deductions" className="right">{money(p.deductions)}</td><td data-l="Incentives" className="right">{money(p.incentives)}</td><td data-l="Net" className="right"><b>{money(p.net)}</b></td>
                  <td data-l=""><div className="row nowrap"><Button size="sm" variant="ghost" onClick={() => setDetail(p)}>Breakdown</Button><Button size="sm" onClick={() => openPdf(`/hr/payslips/${p.id}/pdf/`)}>PDF</Button></div></td></tr>)}</tbody></table></div>
            </div>
          )}
        </div>
      </div>}
      {tab === "adjustments" && <ResourcePage cfg={{ title: "Incentives & deductions", module: "payroll", endpoint: "/hr/adjustments/", singular: "adjustment", createLabel: "Add",
        sub: "Add any incentive, other deduction or advance recovery for a month – it shows on the payslip with the reason.",
        columns: [{ key: "month", label: "Month" }, { key: "employee_name", label: "Staff" }, { key: "kind", label: "Type", badge: true }, { key: "amount", label: "Amount", money: true }, { key: "reason", label: "Reason" }],
        filters: [{ name: "kind", label: "Type", options: [["incentive", "Incentive"], ["deduction", "Deduction"], ["advance", "Advance recovery"]] }],
        fields: [{ name: "employee", label: "Staff", type: "fk", required: true, fk: { url: "/hr/employees/", label: "name" } }, { name: "month", label: "Month (YYYY-MM)", required: true, default: month },
          { name: "kind", label: "Type", type: "select", required: true, options: [["incentive", "Incentive / bonus"], ["deduction", "Other deduction"], ["advance", "Advance recovery"]], default: "incentive" },
          { name: "amount", label: "Amount ₹", type: "number", required: true }, { name: "reason", label: "Reason", required: true, full: true }] }} />}
      <Modal open={!!detail} onClose={() => setDetail(null)} title={`${detail?.employee_name} – ${detail?.month}`} wide>
        {detail && <div className="grid g2">
          <div className="stack tight"><b>Calculation</b><div className="kv small"><div>Base + allowances</div><div>{money(detail.data.gross)}</div><div>Days basis</div><div>{detail.data.divisor}</div><div>Per-day rate</div><div>{money(detail.data.per_day_rate, true)}</div>
            {Object.entries(detail.data.attendance).flatMap(([k, v]) => [<div key={k}>{k.replace(/_/g, " ")}</div>, <div key={k + "v"}>{v}</div>])}</div>{detail.data.note && <div className="small muted">{detail.data.note}</div>}</div>
          <div className="stack tight"><b>Deducted for</b>{detail.data.deduction_lines.map((d, i) => <div key={i} className="row between small"><span>{d.label}</span><span>− {money(d.amount, true)}</span></div>)}
            {!detail.data.deduction_lines.length && <span className="small muted">No deductions</span>}
            <b className="mt">Incentives</b>{detail.data.incentive_lines.map((d, i) => <div key={i} className="row between small"><span>{d.label}</span><span>+ {money(d.amount, true)}</span></div>)}
            <div className="row between" style={{ fontWeight: 800, fontSize: 18 }}><span>Net pay</span><span>{money(detail.data.net, true)}</span></div></div>
        </div>}
      </Modal>
    </div>
  );
}

export function Employees() {
  const [tab, setTab] = useState("employees");
  return (
    <div>
      <Tabs value={tab} onChange={setTab} tabs={[["employees", "Employees"], ["shifts", "Shifts"], ["holidays", "Holidays"], ["types", "Leave types"], ["depts", "Departments"]]} />
      {tab === "employees" && <ResourcePage cfg={{ title: "Employees", module: "hrm", endpoint: "/hr/employees/", singular: "employee", createLabel: "Add employee",
        sub: "Link each staff login to an employee record, salary and attendance-machine user ID.",
        columns: [{ key: "employee_code", label: "Code" }, { key: "name", label: "Name" }, { key: "role", label: "Role" }, { key: "department_name", label: "Department" }, { key: "shift_name", label: "Shift" },
          { key: "device_user_id", label: "Machine ID" }, { key: "base_salary", label: "Salary", money: true }, { key: "is_active", label: "Active", bool: true }],
        fields: [{ name: "user", label: "Staff login", type: "fk", required: true, hideOn: "edit", fk: { url: "/staff-directory/", label: "name" } }, { name: "employee_code", label: "Employee code", required: true },
          { name: "department", label: "Department", type: "fk", fk: { url: "/hr/departments/" } }, { name: "designation", label: "Designation" }, { name: "shift", label: "Shift", type: "fk", fk: { url: "/hr/shifts/", label: "name" } },
          { name: "joining_date", label: "Joining date", type: "date" }, { name: "leaving_date", label: "Leaving date", type: "date" }, { name: "device_user_id", label: "Attendance machine user ID" },
          { name: "base_salary", label: "Monthly fixed salary ₹", type: "number", default: 0 }, { name: "allowances", label: "Allowances ₹", type: "number", default: 0 },
          { name: "bank_account", label: "Bank account (encrypted)" }, { name: "ifsc", label: "IFSC" }, { name: "pan", label: "PAN (encrypted)" }, { name: "emergency_contact", label: "Emergency contact" },
          { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />}
      {tab === "shifts" && <ResourcePage cfg={{ title: "Shifts", module: "hrm", endpoint: "/hr/shifts/", singular: "shift", export: false,
        columns: [{ key: "name", label: "Name" }, { key: "start_time", label: "Start" }, { key: "end_time", label: "End" }, { key: "grace_minutes", label: "Grace (min)" }, { key: "weekly_offs", label: "Weekly off", render: (r) => (r.weekly_offs || []).map((d) => ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][d]).join(", ") }],
        fields: [{ name: "name", label: "Name", required: true }, { name: "start_time", label: "Start", type: "time", required: true }, { name: "end_time", label: "End", type: "time", required: true },
          { name: "grace_minutes", label: "Late grace (min)", type: "number", default: 10 }, { name: "early_out_grace_minutes", label: "Early-out grace (min)", type: "number", default: 10 },
          { name: "half_day_minutes", label: "Below this many worked minutes = absent", type: "number", default: 240 }, { name: "full_day_minutes", label: "Below this = half day", type: "number", default: 420 },
          { name: "weekly_offs", label: "Weekly offs JSON (0=Mon … 6=Sun) e.g. [1]", type: "json", default: [6] }] }} />}
      {tab === "holidays" && <ResourcePage cfg={{ title: "Holidays", module: "hrm", endpoint: "/hr/holidays/", singular: "holiday", export: false,
        columns: [{ key: "date", label: "Date", date: true }, { key: "name", label: "Name" }, { key: "is_paid", label: "Paid", bool: true }],
        fields: [{ name: "date", label: "Date", type: "date", required: true }, { name: "name", label: "Name", required: true }, { name: "is_paid", label: "Paid", type: "checkbox", default: true }] }} />}
      {tab === "types" && <ResourcePage cfg={{ title: "Leave types", module: "hrm", endpoint: "/hr/leave-types/", singular: "leave type", export: false,
        columns: [{ key: "name", label: "Name" }, { key: "code", label: "Code" }, { key: "is_paid", label: "Paid", bool: true }, { key: "annual_quota", label: "Days / year" }],
        fields: [{ name: "name", label: "Name", required: true }, { name: "code", label: "Code", required: true }, { name: "is_paid", label: "Paid", type: "checkbox", default: true },
          { name: "annual_quota", label: "Days per year", type: "number", default: 0 }, { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />}
      {tab === "depts" && <ResourcePage cfg={{ title: "Departments", module: "hrm", endpoint: "/hr/departments/", singular: "department", export: false,
        columns: [{ key: "name", label: "Name" }], fields: [{ name: "name", label: "Name", required: true }] }} />}
    </div>
  );
}

export const __unused = Textarea;
