import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { Badge, Button, Empty, Input, Modal, PageHead, Select, Stat, Tabs, Textarea, useToast } from "../../components/ui";
import { get, openPdf, post, rows } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { date, dateTime, money, thisMonth, time } from "../../lib/format";

export function ApplyLeave({ open, onClose }) {
  const toast = useToast();
  const qc = useQueryClient();
  const { data: types } = useQuery({ queryKey: ["leave-types"], queryFn: () => get("/hr/leave-types/") });
  const [f, setF] = useState({ leave_type: "", start_date: "", end_date: "", half_day: false, reason: "" });
  const [busy, setBusy] = useState(false);
  const submit = async () => {
    if (!f.leave_type || !f.start_date || !f.reason) return toast("Fill type, dates and reason", "bad");
    setBusy(true);
    try {
      await post("/hr/leaves/", { ...f, end_date: f.half_day ? f.start_date : f.end_date || f.start_date });
      toast("Leave request sent to your manager");
      qc.invalidateQueries({ queryKey: ["/hr/leaves/"] });
      qc.invalidateQueries({ queryKey: ["my-leaves"] });
      onClose();
    } catch (e) {
      toast(e.message, "bad");
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal open={open} onClose={onClose} title="Apply for leave" footer={<><Button onClick={onClose}>Cancel</Button><Button variant="primary" loading={busy} onClick={submit}>Send request</Button></>}>
      <div className="stack">
        <Select label="Leave type" value={f.leave_type} placeholder="— Select —" options={rows(types).filter((t) => t.is_active).map((t) => [t.id, `${t.name}${t.is_paid ? "" : " (unpaid)"}`])} onChange={(e) => setF({ ...f, leave_type: e.target.value })} />
        <label className="check"><input type="checkbox" checked={f.half_day} onChange={(e) => setF({ ...f, half_day: e.target.checked })} /><span>Half day</span></label>
        <div className="grid g2">
          <Input label="From" type="date" value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} />
          {!f.half_day && <Input label="To" type="date" value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} />}
        </div>
        <Textarea label="Reason" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} />
      </div>
    </Modal>
  );
}

function MyAttendance() {
  const [month, setMonth] = useState(thisMonth());
  const toast = useToast();
  const [corr, setCorr] = useState(null);
  const { data, refetch } = useQuery({ queryKey: ["my-att", month], queryFn: () => get("/attendance/me/", { month }) });
  if (!data?.employee) return <Empty icon="fingerprint" title="No employee profile">Ask HR to create your employee profile and map your attendance machine ID.</Empty>;
  const s = data.summary || {};
  return (
    <div className="stack">
      <div className="row between">
        <input type="month" className="input" style={{ maxWidth: 180 }} value={month} onChange={(e) => setMonth(e.target.value)} />
        <span className="small muted">Shift: {data.employee.shift || "—"}</span>
      </div>
      <div className="grid g4">
        <Stat label="Present" value={s.present || 0} /><Stat label="Half days" value={s.half_day || 0} /><Stat label="Absent" value={s.absent || 0} /><Stat label="Late marks" value={s.late || 0} />
      </div>
      <div className="card flat table-wrap">
        <table className="t cards">
          <thead><tr><th>Date</th><th>Status</th><th>In</th><th>Out</th><th>Worked</th><th /></tr></thead>
          <tbody>
            {data.days.map((d) => (
              <tr key={d.id}>
                <td data-l="Date">{date(d.date)}</td>
                <td data-l="Status"><Badge status={d.status} /> {d.is_late && <Badge status="late">Late {d.late_minutes}m</Badge>} {d.missing_punch && <Badge status="warn" tone="warn">Missing punch</Badge>}</td>
                <td data-l="In">{time(d.first_in)}</td><td data-l="Out">{time(d.last_out)}</td>
                <td data-l="Worked">{Math.floor(d.worked_minutes / 60)}h {d.worked_minutes % 60}m</td>
                <td data-l=""><Button size="sm" variant="ghost" onClick={() => setCorr({ employee: data.employee.id, date: d.date, in_time: "", out_time: "", reason: "" })}>Request correction</Button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data.corrections?.length > 0 && (
        <div className="card"><h3>My correction requests</h3>
          {data.corrections.map((c) => <div key={c.id} className="row between small" style={{ padding: "6px 0" }}><span>{date(c.date)} · {c.reason}</span><Badge status={c.status} /></div>)}
        </div>
      )}
      <Modal open={!!corr} onClose={() => setCorr(null)} title={`Correction for ${corr && date(corr.date)}`}
        footer={<Button variant="primary" onClick={async () => { try { await post("/attendance/corrections/", corr); toast("Request sent"); setCorr(null); refetch(); } catch (e) { toast(e.message, "bad"); } }}>Send</Button>}>
        {corr && <div className="stack">
          <div className="grid g2"><Input label="Actual in time" type="time" value={corr.in_time} onChange={(e) => setCorr({ ...corr, in_time: e.target.value })} />
            <Input label="Actual out time" type="time" value={corr.out_time} onChange={(e) => setCorr({ ...corr, out_time: e.target.value })} /></div>
          <Textarea label="Reason" value={corr.reason} onChange={(e) => setCorr({ ...corr, reason: e.target.value })} />
        </div>}
      </Modal>
    </div>
  );
}

function MyLeaves() {
  const [apply, setApply] = useState(false);
  const { data } = useQuery({ queryKey: ["my-leaves"], queryFn: () => get("/hr/leaves/", { page_size: 50, mine: "true" }) });
  const { data: bal } = useQuery({ queryKey: ["my-bal"], queryFn: () => get("/hr/leaves/balances/") });
  return (
    <div className="stack">
      <div className="row between"><div className="row">{(bal || []).map((b) => <span key={b.code} className="badge">{b.type}: {b.available}</span>)}</div><Button variant="primary" icon="plus" onClick={() => setApply(true)}>Apply leave</Button></div>
      {rows(data).map((l) => (
        <div key={l.id} className="card row between">
          <div><b>{l.leave_type_name}</b> · {date(l.start_date)} → {date(l.end_date)} ({l.days} day)<div className="small muted">{l.reason}</div>{l.remarks && <div className="small">Remarks: {l.remarks}</div>}</div>
          <Badge status={l.status} />
        </div>
      ))}
      {!rows(data).length && <Empty icon="calendar" title="No leave requests" />}
      <ApplyLeave open={apply} onClose={() => setApply(false)} />
    </div>
  );
}

function MyPayslips() {
  const { data } = useQuery({ queryKey: ["my-payslips"], queryFn: () => get("/hr/my-payslips/") });
  if (!data?.length) return <Empty icon="wallet" title="No payslips yet">Payslips appear here after HR approves the monthly payroll.</Empty>;
  return (
    <div className="stack">
      {data.map((p) => (
        <div key={p.id} className="card">
          <div className="row between"><h3>{p.month}</h3><div className="row"><b>{money(p.net)}</b><Button size="sm" icon="download" onClick={() => openPdf(`/hr/payslips/${p.id}/pdf/`)}>PDF</Button></div></div>
          <div className="grid g2 small">
            <div>{(p.data.deduction_lines || []).map((d, i) => <div key={i} className="row between"><span className="muted">{d.label}</span><span>− {money(d.amount)}</span></div>)}</div>
            <div>{(p.data.incentive_lines || []).map((d, i) => <div key={i} className="row between"><span className="muted">{d.label}</span><span>+ {money(d.amount)}</span></div>)}</div>
          </div>
        </div>
      ))}
    </div>
  );
}

function MyJobs() {
  const toast = useToast();
  const { data, refetch } = useQuery({ queryKey: ["my-jobs"], queryFn: () => get("/repairs/my-jobs/") });
  const next = { inspection_pending: ["in_repair", "Start repair"], estimate_approved: ["in_repair", "Start repair"], in_repair: ["repair_completed", "Mark completed"],
    waiting_parts: ["in_repair", "Parts arrived"], repair_completed: ["quality_check", "Send to QC"] };
  if (!data?.length) return <Empty icon="wrench" title="No jobs assigned to you" />;
  return (
    <div className="grid g2">
      {data.map((j) => (
        <div key={j.id} className="card stack tight">
          <div className="row between"><Link to={`/admin/repairs/${j.id}`}><b>{j.job_no}</b> · {j.product_name}</Link><Badge status={j.status} /></div>
          <div className="small">{j.problem}</div>
          <div className="small muted">Customer: {j.customer_name} · Received by <b>{j.received_by_name || "—"}</b> on {date(j.created_at)}</div>
          {j.expected_completion_date && <div className="small">Due: <b>{date(j.expected_completion_date)}</b></div>}
          <div className="row">
            {next[j.status] && <Button size="sm" variant="primary" onClick={async () => { try { await post(`/repairs/${j.id}/set-status/`, { status: next[j.status][0] }); toast("Updated"); refetch(); } catch (e) { toast(e.message, "bad"); } }}>{next[j.status][1]}</Button>}
            {j.status === "in_repair" && <Button size="sm" onClick={async () => { await post(`/repairs/${j.id}/set-status/`, { status: "waiting_parts" }).catch((e) => toast(e.message, "bad")); refetch(); }}>Waiting for parts</Button>}
            <Link className="btn sm ghost" to={`/admin/repairs/${j.id}`}>Open</Link>
          </div>
        </div>
      ))}
    </div>
  );
}

function SalesPanel() {
  const { data } = useQuery({ queryKey: ["my-bills"], queryFn: () => get("/billing/invoices/", { page_size: 8 }) });
  const { data: fu } = useQuery({ queryKey: ["my-fu"], queryFn: () => get("/crm/follow-ups/", { status: "open", page_size: 8 }) });
  return (
    <div className="grid g2">
      <div className="card"><div className="row between"><h3>My recent bills</h3><Link className="btn sm primary" to="/admin/billing/new">Quick bill</Link></div>
        {rows(data).map((b) => <Link key={b.id} to={`/admin/billing/${b.id}`} className="row between" style={{ padding: "6px 0", borderBottom: "1px solid var(--line)" }}><span>{b.number || "Draft"} · {b.customer_name}</span><b>{money(b.total)}</b></Link>)}
        {!rows(data).length && <div className="muted small">No bills yet.</div>}
      </div>
      <div className="card"><div className="row between"><h3>My follow-ups</h3><Link className="small" to="/admin/crm">All →</Link></div>
        {rows(fu).map((f) => <div key={f.id} className="row between small" style={{ padding: "6px 0" }}><span>{f.title}</span><span className="muted">{dateTime(f.due_at)}</span></div>)}
        {!rows(fu).length && <div className="muted small">No open follow-ups.</div>}
      </div>
    </div>
  );
}

export default function MyPanel() {
  const { user, can } = useAuth();
  const panel = user?.role?.panel;
  const tabs = [];
  if (panel === "repair" || can("repairs", "edit")) tabs.push(["jobs", "My jobs"]);
  if (panel === "sales" || panel === "support") tabs.push(["sales", panel === "support" ? "My work" : "Sales"]);
  tabs.push(["attendance", "My attendance"], ["leave", "My leave"], ["payslips", "My payslips"]);
  const [tab, setTab] = useState(tabs[0][0]);
  return (
    <div>
      <PageHead title="My Panel" sub={`${user.name} · ${user.role?.name || ""}`}>
        {can("billing", "add") && <Link className="btn primary" to="/admin/billing/new">New bill</Link>}
        {can("customers", "add") && <Link className="btn" to="/admin/customers/new">New customer</Link>}
      </PageHead>
      <Tabs tabs={tabs} value={tab} onChange={setTab} />
      {tab === "jobs" && <MyJobs />}
      {tab === "sales" && <SalesPanel />}
      {tab === "attendance" && <MyAttendance />}
      {tab === "leave" && <MyLeaves />}
      {tab === "payslips" && <MyPayslips />}
    </div>
  );
}
