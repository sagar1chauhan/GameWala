import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { FormGrid } from "../../components/FormFields";
import ResourcePage from "../../components/ResourcePage";
import { Badge, Button, Drawer, Empty, Input, Loading, PageHead, Stat, Tabs, Textarea, useConfirm, useToast } from "../../components/ui";
import { fieldErrors, get, patch, post } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { date, dateTime, INDIAN_STATES, money, validGstin, validPhone } from "../../lib/format";

export const CUSTOMER_FIELDS = [
  { name: "name", label: "Full name" },
  { name: "phone", label: "Mobile", required: true, type: "tel", validate: (v) => (validPhone(v) ? "" : "Enter a valid 10 digit mobile") },
  { name: "email", label: "Email", type: "email" },
  { name: "alt_phone", label: "Alternate phone", type: "tel" },
  { name: "dob", label: "Date of birth", type: "date" },
  { name: "customer_type", label: "Type", type: "select", options: [["individual", "Individual"], ["business", "Business"]], default: "individual" },
  { name: "business_name", label: "Business name", showIf: (v) => v.customer_type === "business" },
  { name: "gstin", label: "GSTIN", validate: (v) => (v && !validGstin(v) ? "GSTIN format / checksum is wrong" : "") },
  { name: "address_line1", label: "House / street", full: true },
  { name: "area", label: "Area" }, { name: "city", label: "City" },
  { name: "state", label: "State", type: "select", options: INDIAN_STATES },
  { name: "pincode", label: "PIN code" },
  { name: "tags", label: "Tags", type: "multi", fk: { url: "/crm/tags/" } },
  { name: "whatsapp_opt_in", label: "WhatsApp opt-in", type: "checkbox" }, { name: "sms_opt_in", label: "SMS opt-in", type: "checkbox" },
  { name: "notes", label: "Notes", type: "textarea" },
];

export function CustomerList() {
  return (
    <ResourcePage cfg={{
      title: "Customers", module: "customers", endpoint: "/customers/", icon: "users", singular: "customer", createLink: "/admin/customers/new",
      createLabel: "New customer", searchPlaceholder: "Name, mobile, email, GSTIN…", rowLink: (r) => `/admin/customers/${r.id}`, fields: CUSTOMER_FIELDS,
      columns: [
        { key: "name", label: "Name", sort: true, render: (r) => <div><b>{r.name || "—"}</b>{r.business_name && <div className="small muted">{r.business_name}</div>}</div> },
        { key: "phone", label: "Mobile" }, { key: "email", label: "Email", hidden: true }, { key: "city", label: "City", sort: true },
        { key: "status", label: "Profile", render: (r) => <Badge status={r.status}>{r.status === "profile_pending" ? "Pending" : "Completed"}</Badge> },
        { key: "gstin", label: "GSTIN", hidden: true }, { key: "created_at", label: "Since", date: true, sort: true },
      ],
      filters: [
        { name: "status", label: "Profile status", options: [["profile_pending", "Pending"], ["profile_completed", "Completed"]] },
        { name: "customer_type", label: "Type", options: [["individual", "Individual"], ["business", "Business"]] },
        { name: "tags", label: "Tag", fk: { url: "/crm/tags/" } },
      ],
    }} />
  );
}

export function NewCustomer() {
  const toast = useToast();
  const nav = useNavigate();
  const confirm = useConfirm();
  const [f, setF] = useState({ phone: "", email: "" });
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    if (!validPhone(f.phone)) return toast("Enter a valid 10 digit mobile number", "bad");
    setBusy(true);
    try {
      const r = await post("/customers/quick-create/", f);
      if (r.deleted && (await confirm({ title: "Customer is in Trash", message: r.detail, okText: "Restore" }))) {
        await post("/customers/restore-deleted/", { id: r.customer.id });
        return nav(`/admin/customers/${r.customer.id}`);
      }
      setRes(r);
      if (!r.exists) toast(r.link_sent ? "Customer created – SMS link sent" : "Customer created");
    } catch (ex) {
      toast(ex.message, "bad");
    } finally {
      setBusy(false);
    }
  };
  return (
    <div style={{ maxWidth: 640 }}>
      <PageHead title="New customer" crumbs={["Customers"]} sub="Enter mobile + email. The customer gets an SMS/email link to fill in their own details." />
      <form className="card stack" onSubmit={submit}>
        <div className="grid g2">
          <Input label="Mobile number" required inputMode="numeric" maxLength={14} value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} autoFocus />
          <Input label="Email" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
        </div>
        <div className="row"><Button variant="primary" type="submit" loading={busy}>Create & send link</Button></div>
      </form>
      {res && (
        <div className={`alert ${res.exists ? "warn" : "ok"} mt`}>
          {res.exists ? "This mobile number already exists – showing the existing profile." : "Profile pending. The customer will complete it from the SMS link (valid 48 hours)."}
          <div className="row mt">
            <b>{res.customer.name || res.customer.phone}</b><Badge status={res.customer.status} />
            <Link className="btn sm" to={`/admin/customers/${res.customer.id}`}>Open profile</Link>
            <Link className="btn sm primary" to={`/admin/billing/new?customer=${res.customer.id}`}>Bill this customer</Link>
          </div>
        </div>
      )}
    </div>
  );
}

export function Customer360() {
  const { id } = useParams();
  const { can } = useAuth();
  const toast = useToast();
  const qc = useQueryClient();
  const [tab, setTab] = useState("timeline");
  const [edit, setEdit] = useState(null);
  const [errs, setErrs] = useState({});
  const [note, setNote] = useState("");
  const [merge, setMerge] = useState(false);
  const [mergeQ, setMergeQ] = useState("");
  const { data, isLoading, refetch } = useQuery({ queryKey: ["c360", id], queryFn: () => get(`/customers/${id}/c360/`) });
  const { data: found } = useQuery({ queryKey: ["mergeq", mergeQ], enabled: mergeQ.length > 2, queryFn: () => get("/customers/search/", { q: mergeQ }) });
  if (isLoading) return <Loading rows={10} />;
  if (!data) return <Empty title="Customer not found" />;
  const c = data.customer;
  const s = data.stats;
  const save = async () => {
    try {
      await patch(`/customers/${id}/`, edit);
      toast("Saved");
      setEdit(null);
      refetch();
    } catch (e) {
      setErrs(fieldErrors(e));
      toast(e.message, "bad");
    }
  };
  const list = (items, cols, link) => (items.length ? (
    <div className="card flat table-wrap"><table className="t cards"><thead><tr>{cols.map(([k, l]) => <th key={k}>{l}</th>)}</tr></thead>
      <tbody>{items.map((r) => <tr key={r.id} className="click" onClick={() => link && (window.location.href = link(r))}>{cols.map(([k, l, fn]) => <td key={k} data-l={l}>{fn ? fn(r[k], r) : r[k] ?? "—"}</td>)}</tr>)}</tbody></table></div>
  ) : <Empty title="Nothing yet" />);
  return (
    <div>
      <PageHead title={c.name || c.phone} crumbs={["Customers", "Customer 360"]} sub={<span>{c.phone} · {c.email || "no email"} {c.gstin && <>· GSTIN <b>{c.gstin}</b></>}</span>}>
        <Badge status={c.status}>{c.status === "profile_pending" ? "Profile pending" : "Profile completed"}</Badge>
        {c.status === "profile_pending" && can("customers", "edit") && <Button icon="mail" onClick={async () => { try { const r = await post(`/customers/${id}/resend-link/`); toast("Link sent again"); if (r.dev_link) console.info("Dev link:", r.dev_link); refetch(); } catch (e) { toast(e.message, "bad"); } }}>Resend link</Button>}
        {can("billing", "add") && <Link className="btn primary" to={`/admin/billing/new?customer=${id}`}>New bill</Link>}
        {can("repairs", "add") && <Link className="btn" to={`/admin/repairs/new?customer=${id}`}>Repair intake</Link>}
        {can("customers", "edit") && <Button icon="edit" onClick={() => { setErrs({}); setEdit({ ...c }); }}>Edit</Button>}
        {can("customers", "manage") && <Button onClick={() => setMerge(true)}>Merge duplicate</Button>}
      </PageHead>
      <div className="grid g4">
        <Stat label="Lifetime value" value={money(s.lifetime_value)} icon="wallet" />
        <Stat label="Bills" value={s.bill_count} sub={s.last_bill ? `Last ${date(s.last_bill)}` : ""} icon="bill" />
        <Stat label="Due" value={money(s.due)} icon="cash" />
        <Stat label="Online orders" value={s.order_count} sub={money(s.orders_total)} icon="cart" />
      </div>
      <div className="grid mt" style={{ gridTemplateColumns: "minmax(0,1fr) 320px" }}>
        <div>
          <Tabs value={tab} onChange={setTab} tabs={[["timeline", "Timeline"], ["bills", `Bills (${data.invoices.length})`], ["orders", `Orders (${data.orders.length})`], ["repairs", `Repairs (${data.repairs.length})`],
            ["returns", "Returns"], ["exchanges", "Exchanges"], ["sell", "Sell-to-us"], ["whatsapp", "WhatsApp"], ["notes", "Notes"]]} />
          {tab === "timeline" && (data.timeline.length ? <div className="card"><div className="timeline">{data.timeline.map((t, i) => (
            <div key={i} className="ev"><div className="row"><span className="badge acc">{t.type}</span><b>{t.ref}</b><Badge status={t.status} /><span className="small dim">{dateTime(t.at)}</span></div>{t.note && <div className="small muted">{t.note}</div>}</div>))}</div></div> : <Empty title="No activity yet" />)}
          {tab === "bills" && list(data.invoices, [["number", "Bill", (v) => v || "Draft"], ["date", "Date", date], ["kind", "Type", (v) => <Badge status={v}>{v === "gst" ? "GST" : "Non-GST"}</Badge>], ["total", "Total", money], ["balance_due", "Due", money], ["status", "Status", (v) => <Badge status={v} />]], (r) => `/admin/billing/${r.id}`)}
          {tab === "orders" && list(data.orders, [["number", "Order"], ["created_at", "Date", date], ["total", "Total", money], ["status", "Status", (v) => <Badge status={v} />], ["payment_status", "Payment", (v) => <Badge status={v} />]], (r) => `/admin/orders/${r.id}`)}
          {tab === "repairs" && list(data.repairs, [["job_no", "Job"], ["product_name", "Product"], ["status", "Status", (v) => <Badge status={v} />], ["expected_completion_date", "Expected", date]], (r) => `/admin/repairs/${r.id}`)}
          {tab === "returns" && list(data.returns, [["rma_no", "Return"], ["product_name", "Product"], ["status", "Status", (v) => <Badge status={v} />], ["created_at", "Date", date]], (r) => `/admin/returns/${r.id}`)}
          {tab === "exchanges" && list(data.exchanges, [["ex_no", "Exchange"], ["old_device", "Old device"], ["offered_value", "Offer", money], ["status", "Status", (v) => <Badge status={v} />]], (r) => `/admin/exchanges/${r.id}`)}
          {tab === "sell" && list(data.sell_requests, [["sr_no", "Request"], ["item_name", "Item"], ["offer_price", "Offer", money], ["status", "Status", (v) => <Badge status={v} />]], (r) => `/admin/sell-requests/${r.id}`)}
          {tab === "whatsapp" && (data.whatsapp.conversation_id ? <div className="card stack">
            {data.whatsapp.messages.slice().reverse().map((m, i) => <div key={i} className={`bubble ${m.direction === "out" ? "out" : ""}`}>{m.body}<div className="tiny dim">{dateTime(m.created_at)}</div></div>)}
            <Link className="btn sm" to={`/admin/whatsapp?c=${data.whatsapp.conversation_id}`}>Open in inbox</Link></div> : <Empty icon="chat" title="No WhatsApp chat yet" />)}
          {tab === "notes" && <div className="stack">
            {can("customers", "edit") && <div className="card stack"><Textarea label="Add a note" value={note} onChange={(e) => setNote(e.target.value)} />
              <div><Button variant="primary" onClick={async () => { await post(`/customers/${id}/notes/`, { text: note }); setNote(""); refetch(); }}>Save note</Button></div></div>}
            {data.notes.map((n) => <div key={n.id} className="card"><div>{n.text}</div><div className="small dim">{n.created_by_name} · {dateTime(n.created_at)}</div></div>)}
          </div>}
        </div>
        <div className="stack">
          <div className="card stack tight">
            <h3>Profile</h3>
            <div className="kv small">
              <div>Type</div><div>{c.customer_type}{c.business_name ? ` · ${c.business_name}` : ""}</div>
              <div>Address</div><div>{[c.address_line1, c.area, c.city, c.state, c.pincode].filter(Boolean).join(", ") || "—"}</div>
              <div>State code</div><div>{c.state_code || "—"}</div>
              <div>Alt. phone</div><div>{c.alt_phone || "—"}</div>
              <div>Birthday</div><div>{c.dob ? date(c.dob) : "—"}</div>
              <div>Opt-in</div><div>{c.whatsapp_opt_in ? "WhatsApp " : ""}{c.sms_opt_in ? "SMS" : ""}{!c.whatsapp_opt_in && !c.sms_opt_in ? "None" : ""}</div>
              <div>Tags</div><div>{(c.tag_names || []).map((t) => <span key={t} className="badge acc" style={{ marginRight: 4 }}>{t}</span>)}</div>
              <div>Source</div><div>{c.source}</div>
            </div>
          </div>
          {data.follow_ups.length > 0 && <div className="card"><h3>Follow-ups</h3>{data.follow_ups.map((f) => <div key={f.id} className="row between small"><span>{f.title}</span><Badge status={f.status} /></div>)}</div>}
          {data.onboarding.length > 0 && <div className="card small"><h3>Profile links</h3>{data.onboarding.map((o, i) => <div key={i} className="row between"><span>{dateTime(o.created_at)}</span><span>{o.used_at ? "Used" : o.revoked ? "Replaced" : `Opened ${o.open_count}×`}</span></div>)}</div>}
        </div>
      </div>
      <Drawer open={!!edit} onClose={() => setEdit(null)} title="Edit customer" footer={<><Button onClick={() => setEdit(null)}>Cancel</Button><Button variant="primary" onClick={save}>Save</Button></>}>
        {edit && <FormGrid fields={CUSTOMER_FIELDS} values={edit} setValues={setEdit} errors={errs} mode="edit" />}
      </Drawer>
      <Drawer open={merge} onClose={() => setMerge(false)} title="Merge a duplicate into this customer">
        <div className="stack">
          <p className="muted small">All bills, orders, repairs etc. of the selected customer move to <b>{c.name || c.phone}</b>. The duplicate goes to Trash.</p>
          <Input label="Search duplicate (name / mobile)" value={mergeQ} onChange={(e) => setMergeQ(e.target.value)} />
          {(found || []).filter((x) => String(x.id) !== String(id)).map((x) => (
            <div key={x.id} className="row between card"><span>{x.name || "—"} · {x.phone}</span>
              <Button size="sm" variant="danger" onClick={async () => { try { const r = await post(`/customers/${id}/merge/`, { source_id: x.id }); toast(`Merged. Moved: ${JSON.stringify(r.moved)}`); setMerge(false); qc.invalidateQueries(); refetch(); } catch (e) { toast(e.message, "bad"); } }}>Merge</Button></div>
          ))}
        </div>
      </Drawer>
    </div>
  );
}
