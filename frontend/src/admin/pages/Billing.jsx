import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import ResourcePage from "../../components/ResourcePage";
import { Badge, Button, Empty, Input, Loading, Modal, PageHead, Select, Stat, Tabs, useConfirm, useToast } from "../../components/ui";
import { download, get, openPdf, post } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { date, money, today, warrantyText } from "../../lib/format";

export function InvoiceList() {
  return (
    <ResourcePage cfg={{
      title: "Bills / Invoices", module: "billing", endpoint: "/billing/invoices/", icon: "bill", createLink: "/admin/billing/new", createLabel: "New bill",
      fields: [{ name: "_", label: "" }], noEdit: true, searchPlaceholder: "Bill no, customer, mobile, GSTIN, serial…",
      rowLink: (r) => (r.status === "draft" ? `/admin/billing/new?draft=${r.id}` : `/admin/billing/${r.id}`),
      columns: [
        { key: "number", label: "Bill no", sort: true, render: (r) => <b>{r.number || "Draft"}</b> },
        { key: "date", label: "Date", date: true, sort: true },
        { key: "customer_name", label: "Customer", render: (r) => <div>{r.customer_name}<div className="small muted">{r.customer_phone}</div></div> },
        { key: "kind", label: "Type", render: (r) => <Badge status={r.kind} tone={r.kind === "gst" ? "acc" : ""}>{r.kind === "gst" ? "GST" : "Non-GST"}</Badge> },
        { key: "total", label: "Total", money: true, sort: true }, { key: "balance_due", label: "Due", money: true },
        { key: "payment_status", label: "Payment", badge: true }, { key: "status", label: "Status", badge: true },
        { key: "salesperson_name", label: "By", hidden: true },
      ],
      filters: [
        { name: "kind", label: "Type", options: [["gst", "GST"], ["non_gst", "Non-GST"]] },
        { name: "payment_status", label: "Payment", options: ["paid", "partial", "unpaid"] },
        { name: "status", label: "Status", options: ["draft", "final", "cancelled"] },
        { name: "from", label: "From", type: "date" }, { name: "to", label: "To", type: "date" },
      ],
    }} />
  );
}

export function InvoiceDetail() {
  const { id } = useParams();
  const { can } = useAuth();
  const toast = useToast();
  const confirm = useConfirm();
  const nav = useNavigate();
  const [pay, setPay] = useState(null);
  const [cn, setCn] = useState(null);
  const { data: inv, isLoading, refetch } = useQuery({ queryKey: ["invoice", id], queryFn: () => get(`/billing/invoices/${id}/`) });
  if (isLoading) return <Loading rows={10} />;
  if (!inv) return <Empty title="Bill not found" />;
  const share = async (channels) => {
    try {
      const r = await post(`/billing/invoices/${id}/share/`, { channels });
      toast(`Queued ${r.queued} message(s)`);
    } catch (e) {
      toast(e.message, "bad");
    }
  };
  const cancel = async () => {
    const reason = await confirm({ title: "Cancel this bill?", danger: true, reason: true, reasonRequired: true, okText: "Cancel bill & create credit note",
      message: "A credit note for the full amount will be created and stock will be added back. The bill is never deleted." });
    if (!reason) return;
    try {
      await post(`/billing/invoices/${id}/cancel/`, { reason });
      toast("Bill cancelled – credit note created");
      refetch();
    } catch (e) {
      toast(e.message, "bad");
    }
  };
  return (
    <div>
      <PageHead title={inv.number || "Draft bill"} crumbs={["Billing", "Bill"]} sub={`${date(inv.date)} · ${inv.kind === "gst" ? "GST bill" : "Non-GST bill"} · by ${inv.salesperson_name}`}>
        <Badge status={inv.status} /><Badge status={inv.payment_status} />
        <Button icon="print" onClick={() => openPdf(`/billing/invoices/${id}/pdf/`)}>Print / PDF</Button>
        <Button icon="download" onClick={() => download(`/billing/invoices/${id}/pdf/`, `${(inv.number || "draft").replace(/\//g, "-")}.pdf`, { download: 1 })}>Download</Button>
        <Button icon="chat" onClick={() => share(["whatsapp"])}>WhatsApp</Button>
        <Button icon="mail" onClick={() => share(["email"])}>Email</Button>
        <Button onClick={() => share(["sms"])}>SMS</Button>
      </PageHead>
      <div className="grid" style={{ gridTemplateColumns: "minmax(0,1fr) 320px" }}>
        <div className="stack">
          <div className="card grid g2">
            <div><div className="small muted">Bill to</div><b>{inv.business_name || inv.customer_name}</b><div className="small">{inv.customer_address}</div><div className="small">{inv.customer_phone} {inv.customer_email}</div>
              {inv.customer_gstin && <div className="small">GSTIN <b>{inv.customer_gstin}</b></div>}
              {inv.customer && <Link className="small" to={`/admin/customers/${inv.customer}`}>Open customer →</Link>}</div>
            <div className="small"><div>Place of supply: <b>{inv.place_of_supply}</b> {inv.is_interstate ? "(IGST)" : "(CGST+SGST)"}</div>{inv.order && <div>From online order #{inv.order}</div>}{inv.notes && <div>Notes: {inv.notes}</div>}</div>
          </div>
          <div className="card flat table-wrap">
            <table className="t cards"><thead><tr><th>Item</th><th>HSN</th><th>Qty</th><th>Rate</th><th>Disc</th><th>Taxable</th><th>GST</th><th className="right">Total</th></tr></thead>
              <tbody>{inv.items.map((i) => (
                <tr key={i.id}><td data-l="Item">{i.description}{i.serial && <div className="small muted">S/N {i.serial}</div>}{i.warranty_months > 0 && <div className="small muted">{warrantyText(i.warranty_months, i.warranty_unit)} warranty</div>}{Number(i.returned_qty) > 0 && <Badge status="warn" tone="warn">{i.returned_qty} returned</Badge>}</td>
                  <td data-l="HSN">{i.hsn_code}</td><td data-l="Qty">{Number(i.qty)}</td><td data-l="Rate">{money(i.unit_price, true)}</td><td data-l="Disc">{money(i.discount, true)}</td>
                  <td data-l="Taxable">{money(i.taxable, true)}</td><td data-l="GST">{Number(i.gst_rate)}%</td><td data-l="Total" className="right"><b>{money(i.total, true)}</b></td></tr>
              ))}</tbody></table>
          </div>
          {inv.credit_notes.length > 0 && <div className="card"><h3>Credit notes</h3>{inv.credit_notes.map((c) => <div key={c.id} className="row between"><span>{c.number} · {date(c.date)}</span><span className="row"><b>{money(c.total)}</b><Button size="sm" onClick={() => openPdf(`/billing/credit-notes/${c.id}/pdf/`)}>PDF</Button></span></div>)}</div>}
        </div>
        <div className="stack">
          <div className="card stack tight">
            <div className="kv small">
              <div>Taxable</div><div className="right">{money(inv.taxable_total, true)}</div>
              {Number(inv.igst) > 0 ? <><div>IGST</div><div className="right">{money(inv.igst, true)}</div></> : <><div>CGST</div><div className="right">{money(inv.cgst, true)}</div><div>SGST</div><div className="right">{money(inv.sgst, true)}</div></>}
              {Number(inv.exchange_adjustment) > 0 && <><div>Exchange</div><div className="right">− {money(inv.exchange_adjustment, true)}</div></>}
              <div>Round off</div><div className="right">{money(inv.round_off, true)}</div>
            </div>
            <div className="row between" style={{ fontSize: 20, fontWeight: 800 }}><span>Total</span><span>{money(inv.total, true)}</span></div>
            <div className="row between"><span className="muted">Paid</span><span>{money(inv.amount_paid, true)}</span></div>
            <div className="row between"><span className="muted">Due</span><b style={{ color: Number(inv.balance_due) > 0 ? "var(--warn)" : "var(--ok)" }}>{money(inv.balance_due, true)}</b></div>
          </div>
          <div className="card stack tight"><h3>Payments</h3>
            {inv.payments.map((p) => <div key={p.id} className="row between small"><span>{date(p.date)} · {p.mode.toUpperCase()} {p.reference}</span><b>{money(p.amount, true)}</b></div>)}
            {!inv.payments.length && <div className="small muted">No payment yet.</div>}
            {inv.status === "final" && Number(inv.balance_due) > 0 && can("billing", "edit") && <Button size="sm" variant="primary" onClick={() => setPay({ mode: "cash", amount: inv.balance_due, reference: "", date: today() })}>Record payment</Button>}
          </div>
          {inv.status === "final" && can("billing", "approve") && (
            <div className="card stack tight"><h3>Corrections</h3>
              <p className="small muted">Final bills cannot be edited. Use a credit note for returns or cancel the bill.</p>
              <Button size="sm" onClick={() => setCn({ reason: "", restock: true, items: inv.items.map((i) => ({ item_id: i.id, qty: 0, max: Number(i.qty) - Number(i.returned_qty), name: i.description })) })}>Partial credit note</Button>
              <Button size="sm" variant="danger" onClick={cancel}>Cancel bill</Button>
            </div>
          )}
          {inv.status === "draft" && <Button variant="primary" onClick={() => nav(`/admin/billing/new?draft=${inv.id}`)}>Continue editing draft</Button>}
        </div>
      </div>
      <Modal open={!!pay} onClose={() => setPay(null)} title="Record payment" footer={<Button variant="primary" onClick={async () => { try { await post(`/billing/invoices/${id}/payments/`, { payments: [pay] }); toast("Payment saved"); setPay(null); refetch(); } catch (e) { toast(e.message, "bad"); } }}>Save</Button>}>
        {pay && <div className="grid g2">
          <Select label="Mode" value={pay.mode} onChange={(e) => setPay({ ...pay, mode: e.target.value })} options={[["cash", "Cash"], ["upi", "UPI"], ["card", "Card"], ["bank", "Bank"], ["cheque", "Cheque"]]} />
          <Input label="Amount" type="number" value={pay.amount} onChange={(e) => setPay({ ...pay, amount: e.target.value })} />
          <Input label="Reference / UTR" value={pay.reference} onChange={(e) => setPay({ ...pay, reference: e.target.value })} />
          <Input label="Date" type="date" value={pay.date} onChange={(e) => setPay({ ...pay, date: e.target.value })} />
        </div>}
      </Modal>
      <Modal open={!!cn} onClose={() => setCn(null)} title="Partial credit note" footer={<Button variant="primary" onClick={async () => {
        const items = cn.items.filter((i) => Number(i.qty) > 0).map(({ item_id, qty }) => ({ item_id, qty }));
        if (!items.length || !cn.reason) return toast("Enter quantity and reason", "bad");
        try { const r = await post(`/billing/invoices/${id}/credit-note/`, { items, reason: cn.reason, restock: cn.restock }); toast(`Credit note ${r.number} created`); setCn(null); refetch(); } catch (e) { toast(e.message, "bad"); }
      }}>Create credit note</Button>}>
        {cn && <div className="stack">
          {cn.items.map((i, k) => <div key={i.item_id} className="row between"><span className="grow">{i.name} <span className="dim small">(max {i.max})</span></span>
            <input className="input" style={{ width: 90 }} type="number" min="0" max={i.max} value={i.qty} onChange={(e) => setCn({ ...cn, items: cn.items.map((x, j) => (j === k ? { ...x, qty: e.target.value } : x)) })} /></div>)}
          <Input label="Reason" value={cn.reason} onChange={(e) => setCn({ ...cn, reason: e.target.value })} />
          <label className="check"><input type="checkbox" checked={cn.restock} onChange={(e) => setCn({ ...cn, restock: e.target.checked })} /><span>Add items back to stock</span></label>
        </div>}
      </Modal>
    </div>
  );
}

export function CreditNotes() {
  return (
    <ResourcePage cfg={{
      title: "Credit notes", module: "billing", endpoint: "/billing/credit-notes/", icon: "undo", noCreate: true, noDelete: true,
      columns: [
        { key: "number", label: "Credit note" }, { key: "date", label: "Date", date: true }, { key: "invoice_number", label: "Against bill" },
        { key: "customer_name", label: "Customer" }, { key: "reason", label: "Reason" }, { key: "total", label: "Amount", money: true },
      ],
      rowActions: (r) => <Button size="sm" onClick={() => openPdf(`/billing/credit-notes/${r.id}/pdf/`)}>PDF</Button>,
    }} />
  );
}

function Range({ v, set }) {
  return (
    <div className="row">
      <Input type="date" value={v.from} onChange={(e) => set({ ...v, from: e.target.value })} aria-label="From" />
      <Input type="date" value={v.to} onChange={(e) => set({ ...v, to: e.target.value })} aria-label="To" />
    </div>
  );
}

export function Reports() {
  const { can } = useAuth();
  const [tab, setTab] = useState("sales");
  const t = today();
  const [r, setR] = useState({ from: t.slice(0, 8) + "01", to: t });
  const [day, setDay] = useState(t);
  const params = tab === "daily_closing" ? { date: day } : r;
  const { data, isLoading } = useQuery({ queryKey: ["report", tab, params], queryFn: () => get(`/reports/${tab}/`, params) });
  const csv = (part) => download(`/reports/${tab}/`, `${tab}${part ? "-" + part : ""}-${r.from}-${r.to}.csv`, { ...params, format: "csv", part });
  return (
    <div>
      <PageHead title="Reports" crumbs={["Sales"]}>
        {tab === "daily_closing" ? <Input type="date" value={day} onChange={(e) => setDay(e.target.value)} /> : <Range v={r} set={setR} />}
        {can("reports", "export") && tab !== "daily_closing" && <Button icon="download" onClick={() => csv("")}>CSV</Button>}
      </PageHead>
      <Tabs value={tab} onChange={setTab} tabs={[["sales", "Sales"], ["gst", "GST summary"], ["payments", "Payments"], ["dues", "Dues"], ["daily_closing", "Daily closing"]]} />
      {isLoading || !data ? <Loading /> : (
        <>
          {tab === "sales" && <div className="stack">
            <div className="grid g4"><Stat label="Bills" value={data.summary.bills} /><Stat label="Sales" value={money(data.summary.total)} /><Stat label="Credit notes" value={money(data.summary.credit_notes)} /><Stat label="Net" value={money(data.summary.net)} /></div>
            <div className="grid g2">
              <div className="card"><h3>By salesperson</h3>{data.by_staff.map((s, i) => <div key={i} className="row between"><span>{s.salesperson__first_name || s.salesperson__username || "—"}</span><span>{s.bills} · <b>{money(s.total)}</b></span></div>)}</div>
              <div className="card"><h3>Top items</h3>{data.top_items.map((s, i) => <div key={i} className="row between small"><span className="ellipsis grow">{s.description}</span><span>{Number(s.qty)} · <b>{money(s.total)}</b></span></div>)}</div>
            </div>
            <div className="card flat table-wrap"><table className="t"><thead><tr><th>Date</th><th>Bills</th><th className="right">Tax</th><th className="right">Total</th></tr></thead>
              <tbody>{data.by_day.map((d) => <tr key={d.date}><td>{date(d.date)}</td><td>{d.bills}</td><td className="right">{money(d.tax)}</td><td className="right">{money(d.total)}</td></tr>)}</tbody></table></div>
          </div>}
          {tab === "gst" && <div className="stack">
            <div className="alert warn small">{data.note}</div>
            <div className="grid g4"><Stat label="B2B bills" value={data.b2b.count} sub={money(data.b2b.total)} /><Stat label="B2C bills" value={data.b2c.count} sub={money(data.b2c.total)} />
              <Stat label="Inter-state IGST" value={money(data.interstate.igst)} /><Stat label="Credit note tax" value={money(Number(data.credit_notes.cgst || 0) + Number(data.credit_notes.sgst || 0) + Number(data.credit_notes.igst || 0))} /></div>
            {can("reports", "export") && <div className="row"><Button onClick={() => csv("b2b")}>Export B2B (GSTR-1 style)</Button><Button onClick={() => csv("hsn")}>Export HSN summary</Button></div>}
            <div className="card flat table-wrap"><table className="t"><thead><tr><th>GST rate</th><th className="right">Taxable</th><th className="right">CGST</th><th className="right">SGST</th><th className="right">IGST</th><th className="right">Total</th></tr></thead>
              <tbody>{data.by_rate.map((x) => <tr key={x.gst_rate}><td>{Number(x.gst_rate)}%</td><td className="right">{money(x.taxable, true)}</td><td className="right">{money(x.cgst, true)}</td><td className="right">{money(x.sgst, true)}</td><td className="right">{money(x.igst, true)}</td><td className="right">{money(x.total, true)}</td></tr>)}</tbody></table></div>
          </div>}
          {tab === "payments" && <div className="grid g2">
            <div className="card"><h3>Counter (bills)</h3>{data.counter.map((p) => <div key={p.mode} className="row between"><span>{p.mode.toUpperCase()} ({p.n})</span><b>{money(p.total)}</b></div>)}</div>
            <div className="card"><h3>Online orders</h3>{data.online.map((p) => <div key={p.method} className="row between"><span>{p.method} ({p.n})</span><b>{money(p.total)}</b></div>)}{!data.online.length && <div className="muted small">None</div>}</div>
          </div>}
          {tab === "dues" && <div className="stack"><Stat label="Total due" value={money(data.total_due)} />
            <div className="card flat table-wrap"><table className="t cards"><thead><tr><th>Bill</th><th>Date</th><th>Customer</th><th>Phone</th><th className="right">Due</th><th>Days</th></tr></thead>
              <tbody>{data.rows.map((d) => <tr key={d.id} className="click" onClick={() => (window.location.href = `/admin/billing/${d.id}`)}><td data-l="Bill">{d.number}</td><td data-l="Date">{date(d.date)}</td><td data-l="Customer">{d.customer}</td><td data-l="Phone">{d.phone}</td><td data-l="Due" className="right"><b>{money(d.due)}</b></td><td data-l="Days"><Badge status={d.days > 30 ? "bad" : "warn"} tone={d.days > 30 ? "bad" : "warn"}>{d.days}</Badge></td></tr>)}</tbody></table></div></div>}
          {tab === "daily_closing" && <div className="grid g4">
            <Stat label="Bills" value={data.bills} /><Stat label="Sales" value={money(data.sales)} /><Stat label="Collected" value={money(data.collected_total)} /><Stat label="Credit given" value={money(data.credit_given)} />
            {Object.entries(data.collected).map(([k, v]) => <Stat key={k} label={`${k} collected`} value={money(v)} />)}
            <Stat label="Credit notes" value={money(data.credit_notes)} />
          </div>}
        </>
      )}
    </div>
  );
}