import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Badge, Button, Empty, Input, Loading, Select, Textarea, Timeline, useToast } from "../../components/ui";
import { fieldErrors, get, post } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { useCart } from "../../lib/cart";
import { INDIAN_STATES, cleanPhone, money, validGstin, validPhone, validPin } from "../../lib/format";
import { useSite } from "../../lib/site";
import { ProductImage } from "../ProductCard";

function useQuote(items, coupon, payment_method, delivery_mode) {
  return useQuery({
    queryKey: ["quote", items, coupon, payment_method, delivery_mode],
    enabled: items.length > 0,
    queryFn: () => post("/store/cart/quote/", { items: items.map(({ product, variant, qty }) => ({ product, variant, qty })), coupon, payment_method, delivery_mode }),
  });
}

function Summary({ q, coupon, setCoupon }) {
  const [c, setC] = useState(coupon || "");
  return (
    <div className="card stack" style={{ position: "sticky", top: 130 }}>
      <h3>Order summary</h3>
      <div className="kv"><div>Subtotal</div><div className="right">{money(q?.subtotal)}</div>
        <div>Discount</div><div className="right">− {money(q?.discount)}</div>
        <div>Shipping</div><div className="right">{Number(q?.shipping) ? money(q.shipping) : "Free"}</div>
        {Number(q?.cod_fee) > 0 && <><div>COD fee</div><div className="right">{money(q.cod_fee)}</div></>}</div>
      <div className="row between" style={{ fontSize: 22, fontWeight: 800 }}><span>Total</span><span>{money(q?.total)}</span></div>
      {setCoupon && <div className="row nowrap"><Input placeholder="Coupon code" value={c} onChange={(e) => setC(e.target.value.toUpperCase())} /><Button onClick={() => setCoupon(c)}>Apply</Button></div>}
      {q?.coupon && <Badge status="ok">Coupon {q.coupon} applied</Badge>}
      {q?.errors?.map((e, i) => <div key={i} className="alert warn small">{e}</div>)}
    </div>
  );
}

export function Cart() {
  const { items, setQty, remove } = useCart();
  const [coupon, setCoupon] = useState(() => sessionStorage.getItem("gw_coupon") || "");
  const { data: q } = useQuote(items, coupon);
  useEffect(() => { try { sessionStorage.setItem("gw_coupon", coupon); } catch { /* ignore */ } }, [coupon]);
  if (!items.length) return <Empty icon="cart" title="Your cart is empty"><Link className="btn primary mt" to="/">Start shopping</Link></Empty>;
  return (
    <div>
      <h1>Cart</h1>
      <div className="listing" style={{ gridTemplateColumns: "1fr 340px" }}>
        <div className="stack">
          {items.map((it) => (
            <div key={`${it.product}-${it.variant}`} className="card row nowrap">
              <Link to={`/product/${it.slug}`} style={{ width: 80, height: 80, flex: "none", borderRadius: 12, overflow: "hidden" }}><ProductImage src={it.image} name={it.name} /></Link>
              <div className="grow"><Link to={`/product/${it.slug}`}><b>{it.name}</b></Link><div className="price">{money(it.price)}</div></div>
              <div className="qty"><button onClick={() => setQty(it.product, it.variant, it.qty - 1)} aria-label="Less">−</button><span>{it.qty}</span><button onClick={() => setQty(it.product, it.variant, it.qty + 1)} aria-label="More">+</button></div>
              <Button variant="ghost" className="icon" icon="trash" aria-label="Remove" onClick={() => remove(it.product, it.variant)} />
            </div>
          ))}
        </div>
        <div className="stack"><Summary q={q} coupon={coupon} setCoupon={setCoupon} /><Link className="btn primary lg" to="/checkout">Checkout</Link></div>
      </div>
    </div>
  );
}

function loadRazorpay() {
  return new Promise((res, rej) => {
    if (window.Razorpay) return res();
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.onload = res;
    s.onerror = () => rej(new Error("Could not load Razorpay"));
    document.body.appendChild(s);
  });
}

export function Checkout() {
  const { items, clear } = useCart();
  const { user } = useAuth();
  const { store } = useSite();
  const toast = useToast();
  const nav = useNavigate();
  const [coupon] = useState(() => sessionStorage.getItem("gw_coupon") || "");
  const [pm, setPm] = useState("");
  const [mode, setMode] = useState("ship");
  const [addr, setAddr] = useState({ name: user?.name || "", phone: user?.phone || "", email: user?.email || "", line1: "", area: "", city: "Indore", state: "Madhya Pradesh", pincode: "" });
  const [gstin, setGstin] = useState("");
  const [notes, setNotes] = useState("");
  const [errs, setErrs] = useState({});
  const [otp, setOtp] = useState({ sent: false, code: "", verified: false, dev: "" });
  const [busy, setBusy] = useState(false);
  const { data: saved } = useQuery({ queryKey: ["addresses"], enabled: !!user?.is_customer, queryFn: () => get("/portal/addresses/") });
  const { data: profile } = useQuery({ queryKey: ["profile"], enabled: !!user?.is_customer, queryFn: () => get("/portal/profile/") });
  useEffect(() => {
    if (profile) setAddr((a) => ({ ...a, name: a.name || profile.name, phone: profile.phone, email: a.email || profile.email, line1: a.line1 || profile.address_line1, area: a.area || profile.area, city: profile.city || a.city, state: profile.state || a.state, pincode: a.pincode || profile.pincode }));
  }, [profile]);
  const methods = [["razorpay", "Pay online (UPI / card / netbanking)", store.razorpay_enabled], ["upi", "UPI to shop (scan QR, enter UTR)", store.manual_upi_enabled],
    ["bank", "Bank transfer", store.bank_transfer_enabled], ["cod", "Cash on delivery", store.cod_enabled]].filter((m) => m[2]);
  useEffect(() => { if (!pm && methods.length) setPm(methods[0][0]); }, [methods, pm]);
  const { data: q } = useQuote(items, coupon, pm, mode);
  if (!items.length) return <Empty icon="cart" title="Your cart is empty"><Link to="/">Continue shopping</Link></Empty>;
  const needOtp = !user?.is_customer;
  const sendOtp = async () => {
    if (!validPhone(addr.phone)) return setErrs({ phone: "Enter a valid 10 digit mobile" });
    try { const r = await post("/auth/otp/request/", { phone: addr.phone, purpose: "checkout" }); setOtp({ ...otp, sent: true, dev: r.dev_otp || "" }); toast("OTP sent"); } catch (e) { toast(e.message, "bad"); }
  };
  const verifyOtp = async () => {
    try { await post("/auth/otp/verify/", { phone: addr.phone, purpose: "checkout", otp: otp.code }); setOtp({ ...otp, verified: true }); toast("Mobile verified"); } catch (e) { toast(e.message, "bad"); }
  };
  const place = async () => {
    const e = {};
    ["name", "line1", "city", "state"].forEach((k) => { if (!addr[k]) e[k] = "Required"; });
    if (!validPhone(addr.phone)) e.phone = "Invalid mobile";
    if (!validPin(addr.pincode)) e.pincode = "Invalid PIN";
    if (gstin && !validGstin(gstin)) e.gstin = "Invalid GSTIN";
    setErrs(e);
    if (Object.keys(e).length) return toast("Please check the address", "bad");
    if (needOtp && !otp.verified) return toast("Verify your mobile number with OTP", "bad");
    setBusy(true);
    try {
      const o = await post("/store/checkout/", { items: items.map(({ product, variant, qty }) => ({ product, variant, qty })), address: { ...addr, phone: cleanPhone(addr.phone) },
        payment_method: pm, coupon, notes, delivery_mode: mode, gstin, save_address: true });
      clear();
      try { sessionStorage.removeItem("gw_coupon"); } catch { /* ignore */ }
      nav(`/order/${o.number}?pay=1`);
    } catch (ex) {
      setErrs(fieldErrors(ex));
      toast(ex.message, "bad");
    } finally {
      setBusy(false);
    }
  };
  const f = (k, l, extra = {}) => <Input label={l} value={addr[k] || ""} error={errs[k]} onChange={(e) => setAddr({ ...addr, [k]: e.target.value })} {...extra} />;
  return (
    <div>
      <h1>Checkout</h1>
      <div className="listing" style={{ gridTemplateColumns: "1fr 340px" }}>
        <div className="stack">
          <div className="card stack">
            <div className="row between"><h3 style={{ margin: 0 }}>Delivery</h3><div className="seg"><button className={mode === "ship" ? "on" : ""} onClick={() => setMode("ship")}>Ship to me</button><button className={mode === "pickup" ? "on" : ""} onClick={() => setMode("pickup")}>Pick up at shop</button></div></div>
            {(saved || []).length > 0 && <div className="row">{saved.map((a) => <button key={a.id} className="btn sm" onClick={() => setAddr({ ...addr, ...a })}>{a.label}: {a.line1.slice(0, 20)}…</button>)}</div>}
            <div className="grid g2">{f("name", "Full name", { required: true })}{f("phone", "Mobile", { required: true, inputMode: "numeric", disabled: !!user?.is_customer })}
              {f("email", "Email", { type: "email" })}{f("pincode", "PIN code", { required: true, inputMode: "numeric", maxLength: 6 })}</div>
            {f("line1", "House / street", { required: true })}
            <div className="grid g3">{f("area", "Area")}{f("city", "City", { required: true })}
              <Select label="State" value={addr.state} options={INDIAN_STATES} onChange={(e) => setAddr({ ...addr, state: e.target.value })} /></div>
            <Input label="GSTIN for business invoice (optional)" value={gstin} error={errs.gstin} onChange={(e) => setGstin(e.target.value.toUpperCase())} />
            <Textarea label="Order notes (optional)" value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} />
          </div>
          {needOtp && <div className="card stack">
            <h3>Verify mobile</h3>
            {otp.verified ? <Badge status="ok">Verified {addr.phone}</Badge> : <div className="row">
              {!otp.sent ? <Button onClick={sendOtp}>Send OTP to {addr.phone || "mobile"}</Button> : <>
                <Input placeholder="6-digit OTP" inputMode="numeric" value={otp.code} onChange={(e) => setOtp({ ...otp, code: e.target.value })} />
                <Button variant="primary" onClick={verifyOtp}>Verify</Button><Button variant="ghost" onClick={sendOtp}>Resend</Button></>}
              {otp.dev && <span className="small muted">Dev OTP: <b>{otp.dev}</b></span>}
            </div>}
            <div className="small muted">Or <Link to="/login?next=/checkout">log in</Link> to use saved addresses.</div>
          </div>}
          <div className="card stack">
            <h3>Payment</h3>
            {methods.map(([v, l]) => <label key={v} className="check card" style={{ padding: 12 }}><input type="radio" name="pm" checked={pm === v} onChange={() => setPm(v)} /><span>{l}</span></label>)}
            {pm === "cod" && Number(q?.total) > Number(store.cod_max_order) && <div className="alert warn small">COD available up to {money(store.cod_max_order)}.</div>}
          </div>
        </div>
        <div className="stack"><Summary q={q} /><Button variant="primary" size="lg" loading={busy} onClick={place}>Place order</Button></div>
      </div>
    </div>
  );
}

export function OrderPage() {
  const { number } = useParams();
  const toast = useToast();
  const { business } = useSite();
  const [utr, setUtr] = useState("");
  const [proof, setProof] = useState(null);
  const [rz, setRz] = useState(null);
  const { data: o, isLoading, refetch } = useQuery({ queryKey: ["order", number], queryFn: () => get(`/store/orders/${number}/`) });
  const { data: upi } = useQuery({ queryKey: ["upi", number], enabled: !!o && ["upi", "bank"].includes(o.payment_method) && o.payment_status !== "paid", queryFn: () => get(`/store/orders/${number}/upi/`) });
  if (isLoading) return <Loading />;
  if (!o) return <Empty title="Order not found" />;
  const payOnline = async () => {
    try {
      const s = await post(`/store/orders/${number}/razorpay/`);
      if (s.mode === "MOCK") return setRz(s);
      await loadRazorpay();
      const r = new window.Razorpay({
        key: s.key_id, amount: s.amount, currency: "INR", name: s.name, description: s.description, order_id: s.razorpay_order_id, prefill: s.prefill,
        theme: { color: "#8b5cf6" },
        handler: async (resp) => { try { await post(`/store/orders/${number}/razorpay/verify/`, resp); toast("Payment successful"); refetch(); } catch (e) { toast(e.message, "bad"); } },
      });
      r.open();
    } catch (e) {
      toast(e.message, "bad");
    }
  };
  const mockPay = async () => {
    const sig = await post(`/store/orders/${number}/razorpay/mock-pay/`);
    await post(`/store/orders/${number}/razorpay/verify/`, sig);
    setRz(null);
    toast("Mock payment successful");
    refetch();
  };
  const submitUtr = async () => {
    const fd = new FormData();
    fd.append("utr", utr);
    if (proof) fd.append("proof", proof);
    try { await post(`/store/orders/${number}/manual-payment/`, fd); toast("Payment details sent – we will verify shortly"); refetch(); } catch (e) { toast(e.message, "bad"); }
  };
  const unpaid = o.payment_status === "pending" || o.payment_status === "failed";
  return (
    <div style={{ maxWidth: 900, margin: "0 auto" }}>
      <div className="card stack" style={{ textAlign: "center" }}>
        <div style={{ fontSize: 40 }}>{o.payment_status === "paid" || o.payment_method === "cod" ? "🎉" : "🧾"}</div>
        <h1>Order {o.number}</h1>
        <div className="row" style={{ justifyContent: "center" }}><Badge status={o.status}>{o.status_label}</Badge><Badge status={o.payment_status} /></div>
        <div className="muted">Total {money(o.total)} · {o.payment_method.toUpperCase()}</div>
      </div>
      {o.payment_method === "razorpay" && unpaid && <div className="card stack mt"><h3>Complete payment</h3><Button variant="primary" size="lg" onClick={payOnline}>Pay {money(o.total)} now</Button>
        {rz && <div className="alert info">Razorpay is in MOCK mode (local testing). <Button size="sm" variant="primary" onClick={mockPay}>Simulate successful payment</Button></div>}</div>}
      {["upi", "bank"].includes(o.payment_method) && unpaid && upi && <div className="card stack mt">
        <h3>Pay {money(o.total)} to {business.shop_name}</h3>
        <div className="grid g2">
          <div className="stack tight" style={{ alignItems: "center" }}>
            {upi.qr_svg ? <div style={{ background: "#fff", padding: 10, borderRadius: 12, width: 220 }} dangerouslySetInnerHTML={{ __html: upi.qr_svg }} /> : <div className="muted">UPI not configured</div>}
            {upi.upi_id && <div className="mono">{upi.upi_id}</div>}{upi.upi_uri && <a className="btn sm show-sm" href={upi.upi_uri}>Open UPI app</a>}
          </div>
          <div className="stack tight small">{upi.bank?.account_number && <><b>Bank transfer</b><div>{upi.bank.account_name}</div><div>A/c {upi.bank.account_number}</div><div>IFSC {upi.bank.ifsc} · {upi.bank.bank_name}</div></>}</div>
        </div>
        <Input label="UTR / transaction reference" value={utr} onChange={(e) => setUtr(e.target.value)} />
        <div className="field"><label>Payment screenshot (optional)</label><input type="file" accept="image/*,application/pdf" onChange={(e) => setProof(e.target.files[0])} /></div>
        <div><Button variant="primary" onClick={submitUtr}>Submit payment details</Button></div>
      </div>}
      {o.payment_status === "submitted" && <div className="alert info mt">We received your payment details and will confirm soon.</div>}
      <div className="grid g2 mt">
        <div className="card"><h3>Items</h3>{o.items.map((i, k) => <div key={k} className="row between small"><span>{i.qty} × {i.name}</span><b>{money(i.total)}</b></div>)}
          <div className="divider" /><div className="small muted">{o.delivery_mode === "pickup" ? "Pick up at shop" : `Deliver to: ${o.address}`}</div></div>
        <div className="card"><h3>Status</h3><Timeline items={o.timeline.filter((t) => t.public_message)} />
          {o.shipments.map((s, k) => <div key={k} className="small">Courier {s.courier} · AWB {s.awb} <Badge status={s.status} /> {s.tracking_url && <a href={s.tracking_url} target="_blank" rel="noreferrer">Track</a>}</div>)}</div>
      </div>
      <div className="row mt" style={{ justifyContent: "center" }}><Link to="/track" className="btn">Track later</Link><Link to="/" className="btn primary">Continue shopping</Link></div>
    </div>
  );
}
