import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { FkSelect } from "../../components/FormFields";
import { Badge, Button, Check, Empty, Input, Loading, Modal, Select, Tabs, Textarea, Timeline, useToast } from "../../components/ui";
import { get, openPdf, patch, post } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { INDIAN_STATES, date, money, validGstin, validPhone } from "../../lib/format";
import { useT } from "../../lib/i18n";
import { Grid } from "../ProductCard";

export function OtpLogin() {
  const { user, setUser } = useAuth();
  const { t } = useT();
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const toast = useToast();
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(null);
  const [busy, setBusy] = useState(false);
  if (user?.is_customer) return <Navigate to={sp.get("next") || "/account"} replace />;
  const send = async () => {
    if (!validPhone(phone)) return toast("Enter a valid 10 digit mobile number", "bad");
    setBusy(true);
    try { setSent(await post("/auth/otp/request/", { phone, purpose: "login" })); toast("OTP sent by SMS"); } catch (e) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  const verify = async () => {
    setBusy(true);
    try { const r = await post("/auth/otp/verify/", { phone, otp: code, purpose: "login" }); setUser(r.user); nav(sp.get("next") || "/account"); } catch (e) { toast(e.message, "bad"); } finally { setBusy(false); }
  };
  return (
    <div style={{ maxWidth: 420, margin: "30px auto" }} className="card stack">
      <h2>{t("login")}</h2>
      <p className="muted small">Log in with your mobile number – no password needed.</p>
      <Input label={t("mobile")} inputMode="numeric" maxLength={14} value={phone} onChange={(e) => setPhone(e.target.value)} disabled={!!sent} autoFocus />
      {sent && <><Input label={t("otp")} inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value)} autoFocus />
        {sent.dev_otp && <div className="small muted">Local test OTP: <b>{sent.dev_otp}</b></div>}</>}
      {!sent ? <Button variant="primary" loading={busy} onClick={send}>{t("sendOtp")}</Button>
        : <div className="row"><Button variant="primary" loading={busy} onClick={verify}>{t("verify")}</Button><Button variant="ghost" onClick={() => setSent(null)}>Change number</Button></div>}
    </div>
  );
}

function Requests({ items, kind, title }) {
  const [open, setOpen] = useState(null);
  const { data: tl } = useQuery({ queryKey: ["tl", kind, open], enabled: !!open, queryFn: () => get(`/portal/timeline/${kind}/${open}/`) });
  if (!items.length) return <Empty title={`No ${title.toLowerCase()} yet`} />;
  return (
    <div className="stack">
      {items.map((r) => (
        <div key={r.id} className="card stack tight">
          <div className="row between"><b>{r.ref || r.job_no} · {r.product || r.old || r.item}</b><Badge status={r.status}>{r.status_label}</Badge></div>
          {r.message && <div>{r.message}</div>}
          {r.expected && <div className="small">Expected by <b>{date(r.expected)}</b></div>}
          {r.offered_value && <div className="small">Offer: <b>{money(r.offered_value)}</b></div>}{r.offer_price && <div className="small">Offer: <b>{money(r.offer_price)}</b></div>}
          {r.offer_link && <div className="row" style={{ gap: 8 }}><Link to={r.offer_link} className="btn primary sm">Accept or reject offer</Link><span className="small muted">Respond within 10 days</span></div>}
          <Button size="sm" variant="ghost" onClick={() => setOpen(open === r.id ? null : r.id)}>{open === r.id ? "Hide" : "Show"} timeline</Button>
          {open === r.id && <Timeline items={tl || []} />}
        </div>
      ))}
    </div>
  );
}

function Profile() {
  const toast = useToast();
  const { t } = useT();
  const { data, refetch } = useQuery({ queryKey: ["profile"], queryFn: () => get("/portal/profile/") });
  const [p, setP] = useState(null);
  useEffect(() => { setP(data); }, [data]);
  if (!p) return <Loading />;
  const set = (k) => (e) => setP({ ...p, [k]: e.target.value });
  return (
    <div className="card stack">
      <div className="grid g2"><Input label={t("fullName")} value={p.name} onChange={set("name")} /><Input label={t("email")} value={p.email} onChange={set("email")} />
        <Input label={t("house")} value={p.address_line1} onChange={set("address_line1")} /><Input label={t("area")} value={p.area} onChange={set("area")} />
        <Input label={t("city")} value={p.city} onChange={set("city")} /><Select label={t("state")} value={p.state} placeholder="—" options={INDIAN_STATES} onChange={set("state")} />
        <Input label={t("pin")} value={p.pincode} onChange={set("pincode")} /><Select label={t("custType")} value={p.customer_type} options={[["individual", t("individual")], ["business", t("business")]]} onChange={set("customer_type")} />
        {p.customer_type === "business" && <Input label={t("businessName")} value={p.business_name} onChange={set("business_name")} />}
        <Input label={t("gstin")} value={p.gstin} error={p.gstin && !validGstin(p.gstin) ? "Invalid GSTIN" : ""} onChange={(e) => setP({ ...p, gstin: e.target.value.toUpperCase() })} /></div>
      <Check label={t("optWa")} checked={p.whatsapp_opt_in} onChange={(v) => setP({ ...p, whatsapp_opt_in: v })} />
      <Check label={t("optSms")} checked={p.sms_opt_in} onChange={(v) => setP({ ...p, sms_opt_in: v })} />
      <div><Button variant="primary" onClick={async () => { try { await patch("/portal/profile/", p); toast("Saved"); refetch(); } catch (e) { toast(e.message, "bad"); } }}>Save</Button></div>
    </div>
  );
}

export function Account() {
  const { user, loading, logout } = useAuth();
  const [sp] = useSearchParams();
  const [tab, setTab] = useState(sp.get("tab") || "orders");
  const nav = useNavigate();
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ["portal"], enabled: !!user?.is_customer, queryFn: () => get("/portal/overview/") });
  const { data: wish } = useQuery({ queryKey: ["wishlist"], enabled: tab === "wishlist", queryFn: () => get("/portal/wishlist/") });
  if (loading) return <Loading />;
  if (!user?.is_customer) return <Navigate to="/login?next=/account" replace />;
  return (
    <div>
      <div className="section-head"><div><h1>My account</h1><div className="muted">{user.phone}</div></div>
        <div className="row"><Link to="/repair" className="btn">Book repair</Link><Link to="/account/return" className="btn">Return an item</Link><Link to="/sell" className="btn">Sell to us</Link>
          <Button variant="ghost" icon="logout" onClick={async () => { await logout(); qc.clear(); nav("/"); }}>Log out</Button></div></div>
      <Tabs value={tab} onChange={setTab} tabs={[["orders", "Orders"], ["invoices", "Invoices"], ["repairs", "Repairs"], ["returns", "Returns"], ["exchanges", "Exchanges"], ["sell", "Sell-to-us"], ["warranty", "Warranty"], ["wishlist", "Wishlist"], ["profile", "Profile & GST"]]} />
      {isLoading ? <Loading /> : <>
        {tab === "orders" && (data.orders.length ? <div className="stack">{data.orders.map((o) => <Link key={o.id} to={`/order/${o.number}`} className="card row between"><span><b>{o.number}</b> · {date(o.created_at)}</span><span className="row"><b>{money(o.total)}</b><Badge status={o.status} /></span></Link>)}</div> : <Empty icon="cart" title="No orders yet" />)}
        {tab === "invoices" && (data.invoices.length ? <div className="stack">{data.invoices.map((i) => <div key={i.id} className="card row between"><span><b>{i.number}</b> · {date(i.date)}</span><span className="row"><b>{money(i.total)}</b>{Number(i.balance_due) > 0 && <Badge status="warn">Due {money(i.balance_due)}</Badge>}<Button size="sm" onClick={() => openPdf(`/portal/invoices/${i.id}/pdf/`)}>PDF</Button></span></div>)}</div> : <Empty icon="bill" title="No invoices yet" />)}
        {tab === "repairs" && <Requests items={data.repairs} kind="repair" title="Repairs" />}
        {tab === "returns" && <Requests items={data.returns} kind="return" title="Returns" />}
        {tab === "exchanges" && <Requests items={data.exchanges} kind="exchange" title="Exchanges" />}
        {tab === "sell" && <Requests items={data.sell_requests} kind="sell" title="Sell requests" />}
        {tab === "warranty" && (data.warranties.length ? <div className="stack">{data.warranties.map((w, i) => <div key={i} className="card row between"><span><b>{w.product_name}</b> {w.serial && <span className="dim">S/N {w.serial}</span>}</span><Badge status={new Date(w.end_date) > new Date() ? "ok" : "expired"}>Until {date(w.end_date)}</Badge></div>)}</div> : <Empty icon="shield" title="No warranty records" />)}
        {tab === "wishlist" && ((wish || []).length ? <Grid items={wish} /> : <Empty icon="heart" title="Wishlist is empty" />)}
        {tab === "profile" && <Profile />}
      </>}
    </div>
  );
}

function RequireCustomer({ children, next }) {
  const { user, loading } = useAuth();
  if (loading) return <Loading />;
  if (!user?.is_customer) return <div className="card stack" style={{ maxWidth: 520, margin: "20px auto", textAlign: "center" }}><h2>Log in to continue</h2><p className="muted">We use your mobile number (OTP) so you can track this request.</p><Link className="btn primary" to={`/login?next=${next}`}>Log in with OTP</Link></div>;
  return children;
}

const PHOTO_SLOTS = [
  ["photo_1", "Photo 1 (Front view)"],
  ["photo_2", "Photo 2 (Top view)"],
  ["photo_3", "Photo 3 (Bottom view)"],
  ["photo_4", "Photo 4 (Left side)"],
  ["photo_5", "Photo 5 (Right side)"],
  ["photo_6", "Photo 6 (Inside / Ports)"]
];

function Photos({ files, setFiles, required }) {
  const pick = (idx) => (e) => {
    const file = e.target.files?.[0];
    if (file) {
      const next = [...files];
      next[idx] = file;
      setFiles(next);
    }
    e.target.value = "";
  };
  const remove = (idx) => {
    const next = [...files];
    delete next[idx];
    setFiles(next);
  };
  const count = files.filter(Boolean).length;

  return (
    <div className="field">
      <div className="row between" style={{ marginBottom: 6 }}>
        <label style={{ margin: 0, fontWeight: 700 }}>
          Product photos (0 to 6) {required && <span style={{ color: "var(--bad)" }}>*</span>}
        </label>
        <span className="small muted">{count}/6 selected</span>
      </div>
      <div className="grid g3">
        {PHOTO_SLOTS.map(([key, label], idx) => {
          const file = files[idx];
          const preview = file ? URL.createObjectURL(file) : null;
          return (
            <div key={key} className="field">
              <label style={{ fontSize: 12 }}>{label}</label>
              <label style={{ display: "flex", alignItems: "center", justifyContent: "center", height: 110, border: "1px dashed var(--line2)", borderRadius: 10, background: "var(--bg2)", cursor: "pointer", overflow: "hidden", position: "relative" }}>
                {preview ? (
                  <img src={preview} alt={label} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
                ) : (
                  <span className="small muted">+ Upload</span>
                )}
                <input type="file" accept="image/*" hidden onChange={pick(idx)} />
              </label>
              {file && (
                <button type="button" className="btn ghost sm" style={{ marginTop: 4, height: 26, fontSize: 11 }} onClick={() => remove(idx)}>
                  Remove
                </button>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

async function submitForm(url, data, files) {
  const fd = new FormData();
  Object.entries(data).forEach(([k, v]) => v !== undefined && v !== null && fd.append(k, v));
  const validFiles = Array.isArray(files) ? files.filter(Boolean) : [];
  validFiles.forEach((f) => fd.append("photos", f));
  return post(url, fd);
}

function Done({ res, what }) {
  return <div className="card stack" style={{ textAlign: "center", maxWidth: 560, margin: "20px auto" }}><div style={{ fontSize: 40 }}>✅</div><h2>{what} submitted</h2><p>Your reference: <b className="mono">{res.ref}</b>. We will update you by SMS / WhatsApp.</p><Link className="btn primary" to="/account">View in my account</Link></div>;
}

export function RepairRequest() {
  const toast = useToast();
  const [f, setF] = useState({ product_name: "", brand: "", model: "", serial: "", problem: "", complaint: "", intake_mode: "drop" });
  const [files, setFiles] = useState([]);
  const [res, setRes] = useState(null);
  if (res) return <Done res={res} what="Repair request" />;
  return (
    <RequireCustomer next="/repair">
      <div style={{ maxWidth: 720, margin: "0 auto" }} className="card stack">
        <h1>Book a repair</h1><p className="muted">PS5 / PS4 / Xbox / Switch / controllers. We check your warranty automatically from your GameWala bill.</p>
        <div className="grid g2"><Input label="Device" required value={f.product_name} onChange={(e) => setF({ ...f, product_name: e.target.value })} placeholder="PS4 Slim" />
          <Input label="Serial number (optional)" value={f.serial} onChange={(e) => setF({ ...f, serial: e.target.value })} /></div>
        <Input label="Problem" required value={f.problem} onChange={(e) => setF({ ...f, problem: e.target.value })} placeholder="No display / HDMI" />
        <Textarea label="More details" value={f.complaint} onChange={(e) => setF({ ...f, complaint: e.target.value })} />
        <Select label="How will we get the device?" value={f.intake_mode} onChange={(e) => setF({ ...f, intake_mode: e.target.value })} options={[["drop", "I will drop it at the shop"], ["pickup", "Arrange courier pickup"]]} />
        <Photos files={files} setFiles={setFiles} />
        <div><Button variant="primary" size="lg" onClick={async () => { if (!f.product_name || !f.problem) return toast("Device and problem are required", "bad"); try { setRes(await submitForm("/portal/repairs/", f, files)); } catch (e) { toast(e.message, "bad"); } }}>Submit</Button></div>
      </div>
    </RequireCustomer>
  );
}

export function ReturnRequest() {
  const toast = useToast();
  const { data } = useQuery({ queryKey: ["purchases"], queryFn: () => get("/portal/purchases/") });
  const [src, setSrc] = useState(null);
  const [f, setF] = useState({ reason: "defective", qty: 1, description: "", refund_method: "original", upi_or_bank_details: "" });
  const [files, setFiles] = useState([]);
  const [res, setRes] = useState(null);
  if (res) return <Done res={res} what="Return request" />;
  const all = [...(data?.invoice_items || []).map((i) => ({ ...i, key: "invoice_item" })), ...(data?.order_items || []).map((i) => ({ ...i, key: "order_item" }))];
  return (
    <RequireCustomer next="/account/return">
      <div style={{ maxWidth: 760, margin: "0 auto" }} className="card stack">
        <h1>Return an item</h1>
        <b className="small">Choose the item</b>
        {all.map((i) => <label key={i.key + i.id} className="check card" style={{ padding: 10 }}><input type="radio" checked={src?.id === i.id && src?.key === i.key} onChange={() => setSrc(i)} /><span className="grow">{i.name} <span className="dim small">· {i.ref} · {date(i.date)}</span></span><b>{money(i.amount)}</b></label>)}
        {data && !all.length && <Empty title="No purchases found" />}
        <div className="grid g2"><Select label="Reason" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} options={[["defective", "Defective / not working"], ["wrong_item", "Wrong item"], ["damaged", "Damaged in transit"], ["not_as_described", "Not as described"], ["changed_mind", "Changed mind"], ["other", "Other"]]} />
          <Select label="Refund to" value={f.refund_method} onChange={(e) => setF({ ...f, refund_method: e.target.value })} options={[["original", "Original payment"], ["upi", "UPI"], ["bank", "Bank account"], ["store_credit", "Store credit"], ["replacement", "Replacement"]]} /></div>
        {["upi", "bank"].includes(f.refund_method) && <Input label="UPI ID / bank details" value={f.upi_or_bank_details} onChange={(e) => setF({ ...f, upi_or_bank_details: e.target.value })} />}
        <Textarea label="Describe the issue" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />
        <Photos files={files} setFiles={setFiles} />
        <div><Button variant="primary" onClick={async () => { if (!src) return toast("Choose the item", "bad"); try { setRes(await submitForm("/portal/returns/", { ...f, [src.key]: src.id }, files)); } catch (e) { toast(e.message, "bad"); } }}>Submit return request</Button></div>
      </div>
    </RequireCustomer>
  );
}

export function ExchangeRequest() {
  const toast = useToast();
  const [f, setF] = useState({ old_device: "", old_serial: "", old_condition: "", old_accessories: "", old_purchase_year: "", target_product: "", customer_expectation: "", pickup_needed: false });
  const [files, setFiles] = useState([]);
  const [res, setRes] = useState(null);
  if (res) return <Done res={res} what="Upgrade request" />;
  return (
    <div style={{ maxWidth: 760, margin: "0 auto" }}>
      <div className="card stack mb" style={{ background: "linear-gradient(135deg, rgba(139,92,246,.2), rgba(34,211,238,.08))" }}><h1>Upgrade your console</h1><p className="muted">Tell us what you have and what you want (e.g. PS4 → PS5). We inspect, send you an exchange value, and you pay only the difference.</p></div>
      <RequireCustomer next="/exchange">
        <div className="card stack">
          <div className="grid g2"><Input label="Your current device" required value={f.old_device} onChange={(e) => setF({ ...f, old_device: e.target.value })} placeholder="PS4 Slim 1TB" />
            <Input label="Serial (optional)" value={f.old_serial} onChange={(e) => setF({ ...f, old_serial: e.target.value })} />
            <Input label="Condition" value={f.old_condition} onChange={(e) => setF({ ...f, old_condition: e.target.value })} placeholder="Working, minor scratches" />
            <Input label="Accessories included" value={f.old_accessories} onChange={(e) => setF({ ...f, old_accessories: e.target.value })} />
            <Input label="Year of purchase" value={f.old_purchase_year} onChange={(e) => setF({ ...f, old_purchase_year: e.target.value })} />
            <Input label="Value you expect (₹)" type="number" value={f.customer_expectation} onChange={(e) => setF({ ...f, customer_expectation: e.target.value })} /></div>
          <FkSelect label="Upgrade to" fk={{ url: "/store/products/", params: { platform: "PS5,Xbox Series,Switch", page_size: 100 }, label: (p) => `${p.name} – ₹${p.price}` }} value={f.target_product} onChange={(v) => setF({ ...f, target_product: v })} />
          <Check label="I need courier pickup" checked={f.pickup_needed} onChange={(v) => setF({ ...f, pickup_needed: v })} />
          <Photos files={files} setFiles={setFiles} />
          <div><Button variant="primary" onClick={async () => { if (!f.old_device) return toast("Tell us your device", "bad"); try { setRes(await submitForm("/portal/exchanges/", f, files)); } catch (e) { toast(e.message, "bad"); } }}>Get exchange value</Button></div>
        </div>
      </RequireCustomer>
    </div>
  );
}

export function SellRequest() {
  const toast = useToast();
  const [f, setF] = useState({ item_name: "", brand: "", model: "", serial: "", condition: "good", accessories: "", has_bill: false, description: "", expected_price: "", pickup_needed: false });
  const [files, setFiles] = useState([]);
  const [res, setRes] = useState(null);
  if (res) return <Done res={res} what="Sell request" />;
  return (
    <div style={{ maxWidth: 760, margin: "0 auto" }}>
      <div className="card stack mb" style={{ background: "linear-gradient(135deg, rgba(34,197,94,.15), rgba(34,211,238,.08))" }}><h1>Sell to GameWala</h1><p className="muted">Consoles, games, controllers. Add photos and your expected price – we send an offer you can accept online.</p></div>
      <RequireCustomer next="/sell">
        <div className="card stack">
          <div className="grid g2"><Input label="Item" required value={f.item_name} onChange={(e) => setF({ ...f, item_name: e.target.value })} placeholder="Xbox One X 1TB" />
            <Input label="Brand" value={f.brand} onChange={(e) => setF({ ...f, brand: e.target.value })} /><Input label="Model" value={f.model} onChange={(e) => setF({ ...f, model: e.target.value })} />
            <Select label="Condition" value={f.condition} onChange={(e) => setF({ ...f, condition: e.target.value })} options={[["like_new", "Like new"], ["good", "Good"], ["fair", "Fair"], ["faulty", "Faulty"]]} />
            <Input label="Accessories" value={f.accessories} onChange={(e) => setF({ ...f, accessories: e.target.value })} /><Input label="Expected price (₹)" type="number" value={f.expected_price} onChange={(e) => setF({ ...f, expected_price: e.target.value })} /></div>
          <Textarea label="Description" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} />
          <Check label="I have the original bill" checked={f.has_bill} onChange={(v) => setF({ ...f, has_bill: v })} />
          <Check label="I need courier pickup" checked={f.pickup_needed} onChange={(v) => setF({ ...f, pickup_needed: v })} />
          <Photos files={files} setFiles={setFiles} required />
          <div><Button variant="primary" onClick={async () => { const validCount = files.filter(Boolean).length; if (!f.item_name || !validCount) return toast("Item name and at least one photo are required", "bad"); try { setRes(await submitForm("/portal/sell/", f, files)); } catch (e) { toast(e.message, "bad"); } }}>Get an offer</Button></div>
        </div>
      </RequireCustomer>
    </div>
  );
}

export const __unused = Modal;