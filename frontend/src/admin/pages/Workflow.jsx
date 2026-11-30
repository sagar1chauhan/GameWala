// Repairs, returns, exchanges, sell-to-us: lists, intake forms and a shared detail screen with status workflow.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { FkSelect } from "../../components/FormFields";
import ResourcePage from "../../components/ResourcePage";
import { Badge, Button, Empty, Input, Loading, Modal, PageHead, Select, Textarea, Timeline, useToast } from "../../components/ui";
import { get, patch, post, rows } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { date, dateTime, label, money } from "../../lib/format";

export const KINDS = {
  repairs: { title: "Repairs", module: "repairs", endpoint: "/repairs/", ref: "job_no", item: "product_name", icon: "wrench", target: "repair",
    statuses: ["requested", "received", "inspection_pending", "estimate_sent", "estimate_approved", "in_repair", "waiting_parts", "repair_completed", "quality_check", "ready_for_pickup", "ready_for_delivery", "out_for_delivery", "delivered", "rejected", "cancelled"] },
  returns: { title: "Returns", module: "returns", endpoint: "/returns/", ref: "rma_no", item: "product_name", icon: "undo", target: "return",
    statuses: ["requested", "approved", "rejected", "pickup_scheduled", "product_received", "inspection", "refund_processing", "completed"] },
  exchanges: { title: "Exchange / Upgrade", module: "exchanges", endpoint: "/exchanges/", ref: "ex_no", item: "old_device", icon: "swap", target: "exchange",
    statuses: ["requested", "under_evaluation", "offer_sent", "accepted", "old_device_received", "completed", "rejected"] },
  "sell-requests": { title: "Sell-to-Us", module: "buyback", endpoint: "/sell-requests/", ref: "sr_no", item: "item_name", icon: "cash", target: "sell",
    statuses: ["submitted", "under_review", "offer_sent", "accepted", "rejected", "item_received", "paid", "completed"] },
};

export function WorkflowList({ kind }) {
  const k = KINDS[kind];
  const [sp] = useSearchParams();
  const cols = [
    { key: k.ref, label: "ID", sort: true, render: (r) => <b>{r[k.ref]}</b> },
    { key: k.item, label: kind === "exchanges" ? "Old → new" : "Item", render: (r) => <div>{r[k.item]}{kind === "exchanges" && r.target_name && <div className="small muted">→ {r.target_name}</div>}{kind === "repairs" && <div className="small muted">{r.problem}</div>}</div> },
    { key: "customer_name", label: "Customer", render: (r) => <div>{r.customer_name}<div className="small muted">{r.customer_phone}</div></div> },
    { key: "status", label: "Status", badge: true, sort: true },
  ];
  if (kind === "repairs") cols.push({ key: "received_by_name", label: "Received by" }, { key: "assigned_to_name", label: "Technician" },
    { key: "expected_completion_date", label: "Expected", date: true, sort: true }, { key: "warranty_status", label: "Warranty", badge: true, hidden: true });
  if (kind === "exchanges") cols.push({ key: "offered_value", label: "Offer", money: true });
  if (kind === "sell-requests") cols.push({ key: "expected_price", label: "Expected", money: true }, { key: "offer_price", label: "Offer", money: true });
  if (kind === "returns") cols.push({ key: "amount", label: "Amount", money: true }, { key: "reason", label: "Reason", render: (r) => label(r.reason) });
  cols.push({ key: "created_at", label: "Created", date: true, sort: true });
  return (
    <ResourcePage cfg={{
      title: k.title, module: k.module, endpoint: k.endpoint, icon: k.icon, columns: cols, noEdit: true,
      createLink: `/admin/${kind}/new`, createLabel: kind === "repairs" ? "Repair intake" : "New", fields: [{ name: "_" }],
      rowLink: (r) => `/admin/${kind}/${r.id}`, params: sp.get("status") ? { status: sp.get("status") } : undefined,
      filters: [{ name: "status", label: "Status", options: k.statuses.map((s) => [s, label(s)]) },
        ...(kind === "repairs" ? [{ name: "assigned_to", label: "Technician", fk: { url: "/staff-directory/", label: "name" } }] : [])],
    }} />
  );
}

export function CustomerPicker({ value, onChange }) {
  const [q, setQ] = useState("");
  const { data } = useQuery({ queryKey: ["cpick", q], enabled: q.length >= 2, queryFn: () => get("/customers/search/", { q }) });
  if (value) {
    return (
      <div className="card row between" style={{ padding: 12 }}>
        <div><b>{value.name || "—"}</b> · {value.phone}<div className="small muted">{[value.address_line1, value.city].filter(Boolean).join(", ")}</div></div>
        <Button size="sm" variant="ghost" onClick={() => onChange(null)}>Change</Button>
      </div>
    );
  }
  return (
    <div style={{ position: "relative" }}>
      <Input label="Customer (search mobile / name)" value={q} onChange={(e) => setQ(e.target.value)} />
      {data?.length > 0 && <div className="menu" style={{ left: 0, right: 0, top: 66 }}>{data.map((c) => <button key={c.id} onClick={() => { onChange(c); setQ(""); }}>{c.name || "—"} · {c.phone}</button>)}</div>}
      {q.length >= 2 && data && !data.length && <div className="small muted mt">No customer. <Link to="/admin/customers/new">Create one</Link></div>}
    </div>
  );
}

export function RepairIntake() {
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const toast = useToast();
  const { user } = useAuth();
  const [cust, setCust] = useState(null);
  const [f, setF] = useState({ product_name: "", brand: "", model: "", serial: "", purchase_date: "", problem: "", complaint: "", accessories: "", condition_notes: "", intake_mode: "drop", delivery_mode: "pickup", priority: "normal" });
  const [w, setW] = useState(null);
  const [photos, setPhotos] = useState([]);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (sp.get("customer")) get(`/customers/${sp.get("customer")}/`).then(setCust).catch(() => {});
  }, [sp]);
  useEffect(() => {
    if (!cust || (!f.serial && !f.product_name)) return undefined;
    const t = setTimeout(() => get("/repairs/warranty-lookup/", { customer: cust.id, serial: f.serial, product_name: f.product_name }).then(setW).catch(() => {}), 500);
    return () => clearTimeout(t);
  }, [cust, f.serial, f.product_name]);
  const submit = async () => {
    if (!cust) return toast("Choose the customer", "bad");
    if (!f.product_name || !f.problem) return toast("Product and problem are required", "bad");
    setBusy(true);
    try {
      const job = await post("/repairs/", { ...f, customer: cust.id, purchase_date: f.purchase_date || null, create_pickup: f.intake_mode === "pickup" });
      for (const p of photos) {
        const fd = new FormData();
        fd.append("file", p);
        fd.append("stage", "intake");
        await post(`/repairs/${job.id}/attachments/`, fd);
      }
      toast(`Repair ${job.job_no} created`);
      nav(`/admin/repairs/${job.id}`);
    } catch (e) {
      toast(e.message, "bad");
    } finally {
      setBusy(false);
    }
  };
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <div style={{ maxWidth: 900 }}>
      <PageHead title="Repair intake" crumbs={["Repairs"]} sub={`Received by: ${user.name} (automatic)`} />
      <div className="card stack">
        <CustomerPicker value={cust} onChange={setCust} />
        <div className="grid g3">
          <Input label="Product" required placeholder="PS4 Slim / PS5 / Switch…" value={f.product_name} onChange={set("product_name")} />
          <Input label="Brand" value={f.brand} onChange={set("brand")} /><Input label="Model" value={f.model} onChange={set("model")} />
          <Input label="Serial number" value={f.serial} onChange={set("serial")} /><Input label="Purchase date" type="date" value={f.purchase_date} onChange={set("purchase_date")} />
          <Select label="Priority" value={f.priority} onChange={set("priority")} options={["low", "normal", "high"]} />
        </div>
        {w && <div className={`alert ${w.status === "in_warranty" ? "ok" : w.status === "expired" ? "warn" : "info"} small`}>
          {w.status === "in_warranty" ? `In warranty until ${date(w.until)} (bill ${w.invoice_number})` : w.status === "expired" ? `Warranty expired on ${date(w.until)} (bill ${w.invoice_number})` : "No GameWala bill found for this device – warranty unknown."}
        </div>}
        <Input label="Problem (short)" required value={f.problem} onChange={set("problem")} />
        <Textarea label="Customer complaint (details)" value={f.complaint} onChange={set("complaint")} />
        <div className="grid g2"><Input label="Accessories received" value={f.accessories} onChange={set("accessories")} placeholder="Power cable, controller…" /><Input label="Condition notes" value={f.condition_notes} onChange={set("condition_notes")} /></div>
        <div className="grid g2">
          <Select label="Intake" value={f.intake_mode} onChange={set("intake_mode")} options={[["drop", "Customer drops at shop"], ["pickup", "Shiprocket pickup from customer"]]} />
          <Select label="Return" value={f.delivery_mode} onChange={set("delivery_mode")} options={[["pickup", "Customer collects"], ["ship", "Ship back"]]} />
        </div>
        <div className="field"><label>Condition photos</label><input type="file" accept="image/*" multiple capture="environment" onChange={(e) => setPhotos([...e.target.files])} />{photos.length > 0 && <span className="small muted">{photos.length} photo(s)</span>}</div>
        <div className="row"><Button variant="primary" size="lg" loading={busy} onClick={submit}>Create repair job</Button></div>
      </div>
    </div>
  );
}

export function ReturnNew() {
  const nav = useNavigate();
  const toast = useToast();
  const [cust, setCust] = useState(null);
  const [src, setSrc] = useState(null);
  const [f, setF] = useState({ reason: "defective", qty: 1, description: "", condition: "", refund_method: "original", restock_action: "restock" });
  const { data } = useQuery({ queryKey: ["ret-src", cust?.id], enabled: !!cust, queryFn: () => get("/returns/source-lookup/", { customer: cust.id }) });
  const submit = async () => {
    if (!src) return toast("Pick the bill / order item being returned", "bad");
    try {
      const r = await post("/returns/", { ...f, customer: cust.id, [src.type]: src.id });
      toast(`Return ${r.rma_no} created`);
      nav(`/admin/returns/${r.id}`);
    } catch (e) {
      toast(e.message, "bad");
    }
  };
  return (
    <div style={{ maxWidth: 860 }}>
      <PageHead title="New return" crumbs={["Returns"]} sub="Customer, product, amount and purchase date are fetched from the bill / order." />
      <div className="card stack">
        <CustomerPicker value={cust} onChange={(c) => { setCust(c); setSrc(null); }} />
        {cust && <div className="stack tight">
          <b className="small">Pick item</b>
          {[...(data?.invoice_items || []).map((i) => ({ ...i, type: "invoice_item", ref: i.invoice })), ...(data?.order_items || []).map((i) => ({ ...i, type: "order_item", ref: i.order }))].map((i) => (
            <label key={i.type + i.id} className="check card" style={{ padding: 10 }}>
              <input type="radio" name="src" checked={src?.id === i.id && src?.type === i.type} onChange={() => setSrc(i)} />
              <span className="grow">{i.description} <span className="dim small">· {i.ref} · {date(i.date)} · qty {i.qty}{i.serial ? ` · S/N ${i.serial}` : ""}</span></span><b>{money(i.total)}</b>
            </label>
          ))}
          {data && !data.invoice_items.length && !data.order_items.length && <div className="muted small">No bills or orders for this customer.</div>}
        </div>}
        <div className="grid g3">
          <Select label="Reason" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} options={[["defective", "Defective"], ["wrong_item", "Wrong item"], ["damaged", "Damaged in transit"], ["not_as_described", "Not as described"], ["changed_mind", "Changed mind"], ["other", "Other"]]} />
          <Input label="Quantity" type="number" min="1" value={f.qty} onChange={(e) => setF({ ...f, qty: e.target.value })} />
          <Select label="Refund method" value={f.refund_method} onChange={(e) => setF({ ...f, refund_method: e.target.value })} options={[["original", "Original payment"], ["upi", "UPI"], ["bank", "Bank"], ["cash", "Cash"], ["store_credit", "Store credit"], ["replacement", "Replacement"]]} />
        </div>
        <Textarea label="Description" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />
        <div className="grid g2"><Input label="Condition" value={f.condition} onChange={(e) => setF({ ...f, condition: e.target.value })} />
          <Select label="After inspection" value={f.restock_action} onChange={(e) => setF({ ...f, restock_action: e.target.value })} options={[["restock", "Back to stock"], ["damaged", "Damaged stock"], ["none", "No stock change"]]} /></div>
        <div><Button variant="primary" onClick={submit}>Create return</Button></div>
      </div>
    </div>
  );
}

const SELL_VIEWS = [
  ["photo_1", "Photo 1 (Front view)"],
  ["photo_2", "Photo 2 (Top view)"],
  ["photo_3", "Photo 3 (Bottom view)"],
  ["photo_4", "Photo 4 (Left side)"],
  ["photo_5", "Photo 5 (Right side)"],
  ["photo_6", "Photo 6 (Inside / Ports)"]
];

function PhotoSlots({ photos, setPhotos }) {
  const pick = (key) => (e) => {
    const file = e.target.files?.[0];
    if (file) setPhotos({ ...photos, [key]: { file, url: URL.createObjectURL(file) } });
    e.target.value = "";
  };
  const count = Object.values(photos).filter(Boolean).length;
  return (
    <div>
      <div className="small bold" style={{ marginBottom: 8 }}>
        Product photos (0 to 6) — <span className="muted">{count}/6 uploaded</span>
      </div>
      <div className="grid g3">
        {SELL_VIEWS.map(([key, label]) => (
          <div key={key} className="field">
            <label style={{ fontSize: 12 }}>{label}</label>
            <label style={{ display: "flex", alignItems: "center", justifyContent: "center", height: 110, border: "1px dashed var(--line2)", borderRadius: 10, background: "var(--bg2)", cursor: "pointer", overflow: "hidden", position: "relative" }}>
              {photos[key] ? (
                <img src={photos[key].url} alt={label} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
              ) : (
                <span className="small muted">+ Upload</span>
              )}
              <input type="file" accept="image/*" hidden onChange={pick(key)} />
            </label>
            {photos[key] && (
              <button type="button" className="btn ghost sm" style={{ marginTop: 4, height: 26, fontSize: 11 }} onClick={() => setPhotos({ ...photos, [key]: null })}>
                Remove
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

export function SimpleNew({ kind }) {
  const nav = useNavigate();
  const toast = useToast();
  const [cust, setCust] = useState(null);
  const [f, setF] = useState(kind === "exchanges" ? { old_device: "", old_serial: "", old_condition: "", old_accessories: "", target_product: null, target_description: "", customer_expectation: "" }
    : { item_name: "", brand: "", model: "", serial: "", condition: "good", accessories: "", description: "", expected_price: "" });
  const [photos, setPhotos] = useState({});
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async () => {
    if (!cust) return toast("Choose the customer", "bad");
    try {
      const body = { ...f, customer: cust.id };
      Object.keys(body).forEach((k) => body[k] === "" && ["customer_expectation", "expected_price"].includes(k) && (body[k] = null));
      const r = await post(KINDS[kind].endpoint, body);
      if (kind === "sell-requests") {
        for (const [key, label] of SELL_VIEWS) {
          if (!photos[key]) continue;
          const fd = new FormData();
          fd.append("file", photos[key].file);
          fd.append("caption", label);
          try { await post(`${KINDS[kind].endpoint}${r.id}/attachments/`, fd); } catch (er) { toast(`${label}: ${er.message}`, "bad"); }
        }
      }
      toast("Created");
      nav(`/admin/${kind}/${r.id}`);
    } catch (e) {
      toast(e.message, "bad");
    }
  };
  return (
    <div style={{ maxWidth: 800 }}>
      <PageHead title={kind === "exchanges" ? "New exchange / upgrade" : "New sell-to-us request"} crumbs={[KINDS[kind].title]} />
      <div className="card stack">
        <CustomerPicker value={cust} onChange={setCust} />
        {kind === "exchanges" ? (
          <div className="grid g2">
            <Input label="Old device" required value={f.old_device} onChange={set("old_device")} placeholder="PS4 Slim 500GB" />
            <Input label="Old device serial" value={f.old_serial} onChange={set("old_serial")} />
            <Input label="Condition" value={f.old_condition} onChange={set("old_condition")} /><Input label="Accessories" value={f.old_accessories} onChange={set("old_accessories")} />
            <FkSelect label="New product wanted" fk={{ url: "/catalog/products/", label: (p) => `${p.name} – ₹${p.price}` }} value={f.target_product} onChange={(v) => setF({ ...f, target_product: v })} />
            <Input label="Customer expects (₹)" type="number" value={f.customer_expectation} onChange={set("customer_expectation")} />
          </div>
        ) : (
          <div className="grid g2">
            <Input label="Item" required value={f.item_name} onChange={set("item_name")} /><Input label="Brand" value={f.brand} onChange={set("brand")} />
            <Input label="Model" value={f.model} onChange={set("model")} /><Input label="Serial" value={f.serial} onChange={set("serial")} />
            <Select label="Condition" value={f.condition} onChange={set("condition")} options={[["like_new", "Like new"], ["good", "Good"], ["fair", "Fair"], ["faulty", "Faulty"]]} />
            <Input label="Expected price (₹)" type="number" value={f.expected_price} onChange={set("expected_price")} />
            <div style={{ gridColumn: "1/-1" }}><Textarea label="Description" value={f.description} onChange={set("description")} /></div>
            <div style={{ gridColumn: "1/-1" }}><PhotoSlots photos={photos} setPhotos={setPhotos} /></div>
          </div>
        )}
        <div><Button variant="primary" onClick={submit}>Create</Button></div>
      </div>
    </div>
  );
}

function Attachments({ endpoint, id, can }) {
  const toast = useToast();
  const ref = useRef(null);
  const { data, refetch } = useQuery({ queryKey: ["att", endpoint, id], queryFn: () => get(`${endpoint}${id}/attachments/`) });
  return (
    <div className="card">
      <div className="row between"><h3>Photos</h3>{can && <><Button size="sm" icon="upload" onClick={() => ref.current?.click()}>Add photo</Button>
        <input ref={ref} type="file" accept="image/*,application/pdf" hidden onChange={async (e) => { const fd = new FormData(); fd.append("file", e.target.files[0]); try { await post(`${endpoint}${id}/attachments/`, fd); refetch(); } catch (er) { toast(er.message, "bad"); } }} /></>}</div>
      <div className="row">{(data || []).map((a) => <a key={a.id} href={a.url} target="_blank" rel="noreferrer"><img src={a.thumb} alt={a.caption || "photo"} style={{ width: 90, height: 90, objectFit: "cover", borderRadius: 10 }} /></a>)}</div>
      {!data?.length && <div className="small muted">No photos yet.</div>}
    </div>
  );
}

export function WorkflowDetail({ kind }) {
  const k = KINDS[kind];
  const { id } = useParams();
  const { can } = useAuth();
  const toast = useToast();
  const nav = useNavigate();
  const [st, setSt] = useState(null);
  const [modal, setModal] = useState(null);
  const { data: o, isLoading, refetch } = useQuery({ queryKey: [k.endpoint, id], queryFn: () => get(`${k.endpoint}${id}/`) });
  const { data: hist, refetch: rh } = useQuery({ queryKey: ["hist", k.endpoint, id], queryFn: () => get(`${k.endpoint}${id}/history/`) });
  const { data: techs } = useQuery({ queryKey: ["techs"], enabled: kind === "repairs", queryFn: () => get("/staff-directory/") });
  if (isLoading) return <Loading rows={8} />;
  if (!o) return <Empty title="Not found" />;
  const reload = () => { refetch(); rh(); };
  const act = async (fn, msg = "Updated") => {
    try {
      const r = await fn();
      toast(msg);
      reload();
      return r;
    } catch (e) {
      toast(e.message, "bad");
      return null;
    }
  };
  const setStatus = (status, extra = {}) => act(() => post(`${k.endpoint}${id}/set-status/`, { status, ...extra }), `Status: ${label(status)}`);
  const canEdit = can(k.module, "edit");
  return (
    <div>
      <PageHead title={`${o[k.ref]} · ${o[k.item]}`} crumbs={[k.title]} sub={<span>{o.customer_name} · {o.customer_phone} · <Link to={`/admin/customers/${o.customer}`}>Customer 360</Link></span>}>
        <Badge status={o.status}>{o.status_label}</Badge>
        {canEdit && <Select value={st || ""} placeholder="Change status…" onChange={(e) => setSt(e.target.value)} options={k.statuses.filter((s) => s !== o.status).map((s) => [s, label(s)])} />}
        {st && <Button variant="primary" onClick={async () => { await setStatus(st, { note: "", add_to_inventory: true }); setSt(null); }}>Apply</Button>}
        {can("shipping", "add") && <Button icon="truck" onClick={() => act(() => post("/shipments/", { target: k.target, id: o.id, direction: kind === "repairs" && ["ready_for_delivery", "repair_completed", "quality_check"].includes(o.status) ? "forward" : "reverse" }).then((s) => nav(`/admin/shipments?ref=${s.ref}`)), "Shipment draft created")}>Shipment</Button>}
      </PageHead>
      <div className="grid" style={{ gridTemplateColumns: "minmax(0,1fr) 340px" }}>
        <div className="stack">
          <div className="card">
            <div className="kv">
              {kind === "repairs" && <>
                <div>Product</div><div>{o.product_name} {o.brand} {o.model}</div><div>Serial</div><div>{o.serial || "—"}</div>
                <div>Problem</div><div><b>{o.problem}</b><div className="small muted">{o.complaint}</div></div>
                <div>Accessories</div><div>{o.accessories || "—"}</div><div>Condition</div><div>{o.condition_notes || "—"}</div>
                <div>Warranty</div><div><Badge status={o.warranty_status} />{o.warranty_until && ` until ${date(o.warranty_until)}`} {o.invoice_number && `· bill ${o.invoice_number}`}</div>
                <div>Received by</div><div><b>{o.received_by_name || "Online request"}</b> on {dateTime(o.created_at)}</div>
                <div>Technician</div><div>{o.assigned_to_name || <span className="dim">Not assigned</span>}</div>
                <div>Estimate</div><div>{o.estimated_charges ? money(o.estimated_charges) : "—"} · {o.estimated_days ? `${o.estimated_days} days` : ""} <Badge status={o.estimate_status} /></div>
                <div>Expected</div><div><b>{date(o.expected_completion_date)}</b></div>
                <div>Final charges</div><div>{o.final_charges ? money(o.final_charges) : "—"}</div>
                <div>Intake / return</div><div>{label(o.intake_mode)} / {label(o.delivery_mode)}</div>
              </>}
              {kind === "returns" && <>
                <div>Product</div><div>{o.product_name} {o.sku && <span className="dim">({o.sku})</span>}</div><div>Bill / order</div><div>{o.invoice_number || o.order_number || "—"}</div>
                <div>Purchased</div><div>{date(o.purchase_date)}</div><div>Qty / amount</div><div>{o.qty} · {money(o.amount)}</div>
                <div>Reason</div><div>{label(o.reason)} – {o.description}</div><div>Condition</div><div>{o.condition || "—"}</div>
                <div>Refund</div><div>{label(o.refund_method)} {o.refund_amount ? money(o.refund_amount) : ""} {o.refund_reference}</div>
                <div>Stock action</div><div>{label(o.restock_action)}</div><div>Credit note</div><div>{o.credit_note ? `#${o.credit_note}` : "Created on completion"}</div>
              </>}
              {kind === "exchanges" && <>
                <div>Old device</div><div>{o.old_device} {o.old_serial && `· ${o.old_serial}`}</div><div>Condition</div><div>{o.old_condition || "—"}</div>
                <div>Wants</div><div>{o.target_name || o.target_description} {o.target_price && `(${money(o.target_price)})`}</div>
                <div>Customer expects</div><div>{o.customer_expectation ? money(o.customer_expectation) : "—"}</div>
                <div>Exchange value</div><div><b>{o.offered_value ? money(o.offered_value) : "Not set"}</b></div><div>Notes</div><div>{o.evaluation_notes || "—"}</div>
              </>}
              {kind === "sell-requests" && <>
                <div>Item</div><div>{o.item_name} {o.brand} {o.model}</div><div>Condition</div><div>{label(o.condition)} · bill: {o.has_bill ? "yes" : "no"}</div>
                <div>Description</div><div>{o.description || "—"}</div><div>Expected</div><div>{o.expected_price ? money(o.expected_price) : "—"}</div>
                <div>Our offer</div><div><b>{o.offer_price ? money(o.offer_price) : "Not set"}</b></div>
                <div>Payout</div><div>{o.payout_method ? `${o.payout_method} ${o.payout_details} ${o.payout_reference}` : "—"}</div>
              </>}
            </div>
          </div>
          <Attachments endpoint={k.endpoint} id={id} can={canEdit || can(k.module, "add")} />
          <div className="card"><h3>Status history</h3><Timeline items={hist || []} /></div>
        </div>
        <div className="stack">
          <div className="card stack tight"><h3>Actions</h3>
            {kind === "repairs" && <>
              {can("repairs", "approve") && <div className="row nowrap"><select className="input" defaultValue="" id="tech"><option value="">Assign technician…</option>{rows(techs).map((t) => <option key={t.id} value={t.id}>{t.name} ({t.role_name})</option>)}</select>
                <Button onClick={() => act(() => post(`/repairs/${id}/assign/`, { assigned_to: document.getElementById("tech").value }), "Assigned")}>Assign</Button></div>}
              {canEdit && <Button onClick={() => setModal({ type: "estimate", estimated_charges: o.estimated_charges || "", estimated_days: o.estimated_days || "", inspection_notes: o.inspection_notes, parts_needed: o.parts_needed })}>Send estimate to customer</Button>}
              {canEdit && <Button onClick={() => setModal({ type: "final", final_charges: o.final_charges || o.estimated_charges || "", internal_notes: o.internal_notes || "" })}>Set final charges / notes</Button>}
              {canEdit && o.status === "quality_check" && <Button variant="ok" onClick={() => setStatus(o.delivery_mode === "ship" ? "ready_for_delivery" : "ready_for_pickup")}>QC passed → Ready</Button>}
              {can("billing", "add") && ["repair_completed", "quality_check", "ready_for_pickup", "ready_for_delivery", "delivered"].includes(o.status) && <Button onClick={() => act(() => post(`/repairs/${id}/make-invoice/`).then((r) => nav(`/admin/billing/new?draft=${r.id}`)), "Draft bill created")}>Create repair bill</Button>}
            </>}
            {kind === "returns" && <>
              {can("returns", "approve") && o.status === "requested" && <Button variant="ok" onClick={() => setStatus("approved")}>Approve</Button>}
              {can("returns", "reject") && o.status === "requested" && <Button variant="danger" onClick={() => setModal({ type: "reject" })}>Reject</Button>}
              {canEdit && o.status === "refund_processing" && <Button variant="primary" onClick={() => setStatus("completed")}>Complete (credit note + stock)</Button>}
            </>}
            {(kind === "exchanges" || kind === "sell-requests") && <>
              {can(k.module, "approve") && ["requested", "under_evaluation", "submitted", "under_review", "offer_sent"].includes(o.status) && <Button variant="primary" onClick={() => setModal({ type: "offer", value: (kind === "exchanges" ? o.offered_value : o.offer_price) || "", notes: (kind === "exchanges" ? o.evaluation_notes : o.review_notes) || "" })}>Send offer</Button>}
              {can(k.module, "reject") && !["rejected", "completed", "paid"].includes(o.status) && <Button variant="danger" onClick={() => setModal({ type: "reject" })}>Reject</Button>}
              {kind === "exchanges" && can("billing", "add") && ["accepted", "old_device_received"].includes(o.status) && (o.invoice_id
                ? <Link className="btn primary" to={`/admin/billing/new?draft=${o.invoice_id}`}>Open exchange bill</Link>
                : <Button variant="primary" onClick={() => act(() => post(`/exchanges/${id}/make-invoice/`).then((r) => nav(`/admin/billing/new?draft=${r.id}`)), "Bill created")}>Create bill with exchange value</Button>)}
              {kind === "sell-requests" && can("buyback", "approve") && ["item_received", "accepted"].includes(o.status) && <Button variant="primary" onClick={() => setModal({ type: "pay", payout_method: o.payout_method || "cash", payout_reference: "" })}>Pay customer</Button>}
            </>}
            <div className="small muted">Customer gets SMS / WhatsApp / email updates automatically (see Settings → Notifications).</div>
          </div>
        </div>
      </div>
      <Modal open={!!modal} onClose={() => setModal(null)} title={{ estimate: "Send estimate", final: "Final charges", reject: "Reject request", offer: "Send offer", pay: "Pay customer" }[modal?.type]}
        footer={<Button variant="primary" onClick={async () => {
          const m = modal;
          let ok = null;
          if (m.type === "estimate") ok = await act(() => post(`/repairs/${id}/send-estimate/`, m), "Estimate sent");
          if (m.type === "final") ok = await act(() => patch(`/repairs/${id}/`, { final_charges: m.final_charges || null, internal_notes: m.internal_notes }), "Saved");
          if (m.type === "reject") ok = await setStatus("rejected", { note: m.note || "" });
          if (m.type === "offer") ok = await act(() => post(`${k.endpoint}${id}/send-offer/`, kind === "exchanges" ? { offered_value: m.value, evaluation_notes: m.notes } : { offer_price: m.value, review_notes: m.notes }), "Offer sent to customer");
          if (m.type === "pay") ok = await act(() => post(`/sell-requests/${id}/pay/`, m), "Payment recorded");
          if (ok !== null) setModal(null);
        }}>Save</Button>}>
        {modal?.type === "estimate" && <div className="stack"><div className="grid g2"><Input label="Estimated charges (₹)" type="number" value={modal.estimated_charges} onChange={(e) => setModal({ ...modal, estimated_charges: e.target.value })} />
          <Input label="Estimated days" type="number" value={modal.estimated_days} onChange={(e) => setModal({ ...modal, estimated_days: e.target.value })} /></div>
          <Textarea label="Inspection notes (customer sees summary)" value={modal.inspection_notes} onChange={(e) => setModal({ ...modal, inspection_notes: e.target.value })} />
          <Input label="Parts needed" value={modal.parts_needed} onChange={(e) => setModal({ ...modal, parts_needed: e.target.value })} /></div>}
        {modal?.type === "final" && <div className="stack"><Input label="Final charges (₹)" type="number" value={modal.final_charges} onChange={(e) => setModal({ ...modal, final_charges: e.target.value })} />
          <Textarea label="Internal notes" value={modal.internal_notes} onChange={(e) => setModal({ ...modal, internal_notes: e.target.value })} /></div>}
        {modal?.type === "reject" && <Textarea label="Reason (sent to customer)" value={modal.note || ""} onChange={(e) => setModal({ ...modal, note: e.target.value })} />}
        {modal?.type === "offer" && <div className="stack"><Input label="Offer amount (₹)" type="number" value={modal.value} onChange={(e) => setModal({ ...modal, value: e.target.value })} />
          <Textarea label="Evaluation notes" value={modal.notes} onChange={(e) => setModal({ ...modal, notes: e.target.value })} /><div className="small muted">Customer receives a link to accept or reject.</div></div>}
        {modal?.type === "pay" && <div className="grid g2"><Select label="Method" value={modal.payout_method} onChange={(e) => setModal({ ...modal, payout_method: e.target.value })} options={[["cash", "Cash"], ["upi", "UPI"], ["bank", "Bank"], ["credit", "Store credit"]]} />
          <Input label="Reference / UTR" value={modal.payout_reference} onChange={(e) => setModal({ ...modal, payout_reference: e.target.value })} /></div>}
      </Modal>
    </div>
  );
}