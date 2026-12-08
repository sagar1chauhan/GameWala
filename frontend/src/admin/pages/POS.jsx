import { useQuery } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import Icon from "../../components/Icon";
import { Badge, Button, Check, Input, PageHead, Select, Seg, useToast } from "../../components/ui";
import { get, post, put } from "../../lib/api";
import { money, validGstin, WARRANTY_UNITS } from "../../lib/format";
import { useSite } from "../../lib/site";

const r2 = (x) => Math.round((x + Number.EPSILON) * 100) / 100;

// Preview maths – mirrors backend billing/calc.py (server is the source of truth)
function line(it, gst, inclusive, inter) {
  const qty = Number(it.qty || 0), price = Number(it.unit_price || 0), rate = gst ? Number(it.gst_rate || 0) : 0;
  const gross = r2(qty * price);
  let disc = it.discount_type === "percent" ? r2((gross * Number(it.discount_value || 0)) / 100) : r2(Number(it.discount_value || 0));
  disc = Math.max(0, Math.min(disc, gross));
  const net = gross - disc;
  let taxable, tax;
  if (!rate) [taxable, tax] = [net, 0];
  else if (inclusive) { taxable = r2((net * 100) / (100 + rate)); tax = r2(net - taxable); }
  else { taxable = net; tax = r2((net * rate) / 100); }
  return { gross, disc, taxable, tax, total: r2(taxable + tax), igst: inter ? tax : 0, cgst: inter ? 0 : r2(tax / 2), sgst: inter ? 0 : r2(tax - r2(tax / 2)) };
}

export default function POS() {
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const toast = useToast();
  const { business } = useSite();
  const shopState = business.state_code || "23";
  const [kind, setKind] = useState("gst");
  const [customer, setCustomer] = useState(null);
  const [cq, setCq] = useState("");
  const [walkin, setWalkin] = useState({ name: "", phone: "" });
  const [gstin, setGstin] = useState("");
  const [saveGstin, setSaveGstin] = useState(true);
  const [items, setItems] = useState([]);
  const [pq, setPq] = useState("");
  const [pays, setPays] = useState([{ mode: "cash", amount: "" }]);
  const [notes, setNotes] = useState("");
  const [exchange, setExchange] = useState({ id: sp.get("exchange") || null, value: 0 });
  const [draftId, setDraftId] = useState(sp.get("draft") || null);
  const [busy, setBusy] = useState(false);
  const pRef = useRef(null), cRef = useRef(null);
  const inclusive = true;

  const { data: cres } = useQuery({ queryKey: ["cust-search", cq], enabled: cq.length >= 2 && !customer, queryFn: () => get("/customers/search/", { q: cq }) });
  const { data: pres } = useQuery({ queryKey: ["prod-lookup", pq], enabled: pq.length >= 2, queryFn: () => get("/catalog/products/lookup/", { q: pq }) });

  useEffect(() => {
    const id = sp.get("customer");
    if (id) get(`/customers/${id}/`).then((c) => { setCustomer(c); setGstin(c.gstin || ""); }).catch(() => {});
    if (sp.get("draft")) {
      get(`/billing/invoices/${sp.get("draft")}/`).then((inv) => {
        setKind(inv.kind);
        if (inv.customer) get(`/customers/${inv.customer}/`).then(setCustomer);
        else setWalkin({ name: inv.customer_name, phone: inv.customer_phone });
        setGstin(inv.customer_gstin || "");
        setNotes(inv.notes || "");
        setExchange({ id: inv.exchange, value: Number(inv.exchange_adjustment || 0) });
        setItems(inv.items.map((i) => ({ key: Math.random(), product: i.product, description: i.description, hsn_code: i.hsn_code, serial: i.serial,
          warranty_months: i.warranty_months, warranty_unit: i.warranty_unit || "month", qty: Number(i.qty), unit_price: Number(i.unit_price), discount_type: i.discount_type,
          discount_value: Number(i.discount_value), gst_rate: Number(i.gst_rate), stock: null })));
      });
    }
    if (sp.get("exchange")) get(`/exchanges/${sp.get("exchange")}/`).then((ex) => setExchange({ id: ex.id, value: Number(ex.offered_value || 0) })).catch(() => {});
  }, [sp]);

  useEffect(() => {
    const h = (e) => {
      if (e.key === "F2") { e.preventDefault(); pRef.current?.focus(); }
      if (e.key === "F4") { e.preventDefault(); cRef.current?.focus(); }
      if (e.ctrlKey && e.key === "Enter") { e.preventDefault(); document.getElementById("finalize-btn")?.click(); }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  });

  const custState = gstin && validGstin(gstin) ? gstin.slice(0, 2) : customer?.state_code || "";
  const inter = kind === "gst" && custState && custState !== shopState;
  const calc = useMemo(() => {
    const lines = items.map((it) => line(it, kind === "gst", inclusive, inter));
    const sum = (k) => r2(lines.reduce((s, l) => s + l[k], 0));
    const t = { gross: sum("gross"), disc: sum("disc"), taxable: sum("taxable"), cgst: sum("cgst"), sgst: sum("sgst"), igst: sum("igst"), total: sum("total") };
    const payable = t.total - Number(exchange.value || 0);
    const grand = Math.round(payable);
    return { lines, ...t, roundOff: r2(grand - payable), grand };
  }, [items, kind, inter, exchange.value]);
  const paid = pays.reduce((s, p) => s + Number(p.amount || 0), 0);

  const addProduct = (p) => {
    setItems((s) => {
      const i = s.findIndex((x) => x.product === p.id && !p.track_serial);
      if (i >= 0) return s.map((x, j) => (j === i ? { ...x, qty: x.qty + 1 } : x));
      return [...s, { key: Math.random(), product: p.id, description: p.name, hsn_code: p.hsn, serial: p.serial || "", warranty_months: p.warranty_months, warranty_unit: p.warranty_unit || "month",
        qty: 1, unit_price: Number(p.price), discount_type: "amount", discount_value: 0, gst_rate: Number(p.gst_rate), stock: p.stock, track_serial: p.track_serial }];
    });
    setPq("");
    pRef.current?.focus();
  };
  const upd = (key, patch) => setItems((s) => s.map((x) => (x.key === key ? { ...x, ...patch } : x)));

  const payload = (finalize) => ({
    kind, customer: customer?.id || null, customer_name: customer ? undefined : walkin.name, customer_phone: customer ? undefined : walkin.phone,
    customer_gstin: kind === "gst" ? gstin.trim().toUpperCase() : "", save_gstin_to_profile: saveGstin && !!customer && gstin && gstin !== customer.gstin,
    exchange: exchange.id || null, exchange_adjustment: exchange.value || 0, notes,
    items: items.map(({ product, description, hsn_code, serial, warranty_months, warranty_unit, qty, unit_price, discount_type, discount_value, gst_rate }) =>
      ({ product, description, hsn_code, serial, warranty_months, warranty_unit, qty, unit_price, discount_type, discount_value, gst_rate })),
    finalize, payments: finalize ? pays.filter((p) => Number(p.amount) > 0) : [],
  });

  const save = async (finalize) => {
    if (!items.length) return toast("Add at least one item (F2 to search)", "bad");
    if (kind === "gst" && gstin && !validGstin(gstin)) return toast("GSTIN is not valid", "bad");
    if (finalize && paid > calc.grand + 0.01) return toast("Payment is more than the bill total", "bad");
    const missingSerial = items.find((i) => i.track_serial && !i.serial);
    if (finalize && missingSerial) return toast(`Enter serial number for ${missingSerial.description}`, "bad");
    setBusy(true);
    try {
      let inv;
      if (draftId) {
        inv = await put(`/billing/invoices/${draftId}/`, payload(false));
        if (finalize) inv = await post(`/billing/invoices/${draftId}/finalize/`, { payments: payload(true).payments });
      } else {
        inv = await post("/billing/invoices/", payload(finalize));
        setDraftId(inv.id);
      }
      toast(finalize ? `Bill ${inv.number} saved` : "Draft saved");
      if (finalize) nav(`/admin/billing/${inv.id}`);
    } catch (e) {
      toast(e.message, "bad");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <PageHead title={draftId ? "Edit draft bill" : "New bill"} crumbs={["Sales", "Billing"]} sub="F2 product search · F4 customer · Ctrl+Enter save & finalize">
        <Seg value={kind} onChange={setKind} options={[["gst", "GST bill"], ["non_gst", "Non-GST bill"]]} />
      </PageHead>
      <div className="pos">
        <div className="stack">
          <div className="card stack">
            <div className="row between"><h3 style={{ margin: 0 }}>Customer</h3>{customer && <Button size="sm" variant="ghost" onClick={() => { setCustomer(null); setGstin(""); }}>Change</Button>}</div>
            {customer ? (
              <div className="grid g2 small">
                <div><b style={{ fontSize: 15 }}>{customer.name || "—"}</b> {customer.status === "profile_pending" && <Badge status="profile_pending">Profile pending</Badge>}<div className="muted">{customer.phone} · {customer.email}</div></div>
                <div className="muted">{[customer.address_line1, customer.area, customer.city, customer.state].filter(Boolean).join(", ") || "No address"}<div>State code: {customer.state_code || "—"}</div></div>
              </div>
            ) : (
              <div style={{ position: "relative" }}>
                <Input ref={cRef} placeholder="Search customer by mobile or name (F4)" value={cq} onChange={(e) => setCq(e.target.value)} />
                {cres?.length > 0 && cq.length >= 2 && (
                  <div className="menu" style={{ left: 0, right: 0, top: 44 }}>
                    {cres.map((c) => <button key={c.id} onClick={() => { setCustomer(c); setGstin(c.gstin || ""); setCq(""); }}><b>{c.name || "—"}</b>&nbsp;{c.phone}{c.gstin && <span className="badge acc">GST</span>}</button>)}
                  </div>
                )}
                <div className="grid g2 mt">
                  <Input label="Walk-in name (optional)" value={walkin.name} onChange={(e) => setWalkin({ ...walkin, name: e.target.value })} />
                  <Input label="Walk-in mobile (optional)" value={walkin.phone} onChange={(e) => setWalkin({ ...walkin, phone: e.target.value })} />
                </div>
              </div>
            )}
            {kind === "gst" && (
              <div className="grid g2">
                <Input label="Customer GSTIN (B2B)" value={gstin} onChange={(e) => setGstin(e.target.value.toUpperCase())} error={gstin && !validGstin(gstin) ? "Invalid GSTIN" : ""}
                  hint={inter ? "Other state → IGST" : "Same state → CGST + SGST"} />
                {customer && gstin && gstin !== customer.gstin && <div style={{ paddingTop: 26 }}><Check label="Save GSTIN to customer profile" checked={saveGstin} onChange={setSaveGstin} /></div>}
              </div>
            )}
          </div>

          <div className="card flat">
            <div className="toolbar" style={{ position: "relative" }}>
              <Icon name="search" />
              <input ref={pRef} className="input grow" placeholder="Scan barcode / serial or type product name (F2)" value={pq} onChange={(e) => setPq(e.target.value)}
                onKeyDown={(e) => { if (e.key === "Enter" && pres?.length) { e.preventDefault(); addProduct(pres[0]); } }} autoFocus />
              <Button size="sm" onClick={() => setItems((s) => [...s, { key: Math.random(), product: null, description: "Service / misc item", hsn_code: "", qty: 1, unit_price: 0, discount_type: "amount", discount_value: 0, gst_rate: 18, warranty_months: 0, warranty_unit: "month", serial: "" }])}>+ Custom line</Button>
              {pres?.length > 0 && pq.length >= 2 && (
                <div className="menu" style={{ left: 14, right: 14, top: 54 }}>
                  {pres.map((p) => <button key={p.id} onClick={() => addProduct(p)}><span className="grow">{p.name} <span className="dim small">{p.sku}</span></span><b>{money(p.price)}</b><Badge status={p.stock > 0 ? "ok" : "bad"} tone={p.stock > 0 ? "ok" : "bad"}>{p.stock} in stock</Badge></button>)}
                </div>
              )}
            </div>
            <div className="table-wrap">
              <table className="t pos-lines">
                <thead><tr><th>Item</th><th style={{ width: 200 }}>Serial / warranty</th><th style={{ width: 84 }}>Qty</th><th style={{ width: 120 }}>Price</th><th style={{ width: 160 }}>Discount</th>{kind === "gst" && <th style={{ width: 76 }}>GST %</th>}<th className="right" style={{ width: 120 }}>Amount</th><th style={{ width: 44 }} /></tr></thead>
                <tbody>
                  {items.map((it, i) => (
                    <tr key={it.key}>
                      <td><input className="input" value={it.description} onChange={(e) => upd(it.key, { description: e.target.value })} />
                        <input className="input mt" style={{ height: 30, marginTop: 4 }} placeholder="HSN" value={it.hsn_code || ""} onChange={(e) => upd(it.key, { hsn_code: e.target.value })} />
                        {it.stock != null && it.stock < it.qty && <div className="small" style={{ color: "var(--warn)" }}>Only {it.stock} in stock</div>}</td>
                      <td><input className="input" placeholder={it.track_serial ? "Serial (required)" : "Serial"} value={it.serial || ""} onChange={(e) => upd(it.key, { serial: e.target.value })} />
                        <div className="row nowrap" style={{ marginTop: 4, gap: 4 }}><input className="input" style={{ height: 30, width: 60 }} type="number" min="0" value={it.warranty_months} onChange={(e) => upd(it.key, { warranty_months: e.target.value })} /><select className="input" style={{ height: 30, width: 86, padding: "0 6px" }} aria-label="Warranty unit" value={it.warranty_unit || "month"} onChange={(e) => upd(it.key, { warranty_unit: e.target.value })}>{WARRANTY_UNITS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div></td>
                      <td className="pl-num"><input className="input" type="number" min="1" inputMode="numeric" aria-label="Quantity" value={it.qty} onChange={(e) => upd(it.key, { qty: Number(e.target.value) })} /></td>
                      <td><input className="input" type="number" min="0" inputMode="decimal" aria-label="Price" value={it.unit_price} onChange={(e) => upd(it.key, { unit_price: e.target.value })} /></td>
                      <td><div className="row nowrap" style={{ gap: 4 }}><input className="input" type="number" min="0" inputMode="decimal" aria-label="Discount" value={it.discount_value} onChange={(e) => upd(it.key, { discount_value: e.target.value })} />
                        <select className="input" style={{ width: 56, padding: "0 4px" }} value={it.discount_type} onChange={(e) => upd(it.key, { discount_type: e.target.value })}><option value="amount">₹</option><option value="percent">%</option></select></div></td>
                      {kind === "gst" && <td className="pl-num"><input className="input" type="number" min="0" max="40" inputMode="decimal" aria-label="GST %" value={it.gst_rate} onChange={(e) => upd(it.key, { gst_rate: e.target.value })} /></td>}
                      <td className="right amt"><b>{money(calc.lines[i]?.total, true)}</b>{kind === "gst" && <div className="tiny dim">tax {money(calc.lines[i]?.tax, true)}</div>}</td>
                      <td><Button size="sm" variant="ghost" className="icon" icon="x" aria-label="Remove" onClick={() => setItems((s) => s.filter((x) => x.key !== it.key))} /></td>
                    </tr>
                  ))}
                  {!items.length && <tr><td colSpan={8} className="center muted" style={{ padding: 30 }}>Scan or search a product to start the bill.</td></tr>}
                </tbody>
              </table>
            </div>
          </div>
          <Input label="Notes on bill" value={notes} onChange={(e) => setNotes(e.target.value)} />
        </div>

        <div className="card stack" style={{ position: "sticky", top: 80 }}>
          <h3>Summary</h3>
          <div className="kv">
            <div>Gross</div><div className="right">{money(calc.gross, true)}</div>
            <div>Discount</div><div className="right">− {money(calc.disc, true)}</div>
            {kind === "gst" && <><div>Taxable</div><div className="right">{money(calc.taxable, true)}</div></>}
            {kind === "gst" && (inter ? <><div>IGST</div><div className="right">{money(calc.igst, true)}</div></> :
              <><div>CGST</div><div className="right">{money(calc.cgst, true)}</div><div>SGST</div><div className="right">{money(calc.sgst, true)}</div></>)}
            {exchange.id && <><div>Exchange value</div><div className="right">− {money(exchange.value, true)}</div></>}
            <div>Round off</div><div className="right">{money(calc.roundOff, true)}</div>
          </div>
          <div className="row between" style={{ fontSize: 22, fontWeight: 800 }}><span>Total</span><span className="grad-text">{money(calc.grand)}</span></div>
          <div className="divider" />
          <div className="row between"><b>Payments</b><Button size="sm" variant="ghost" onClick={() => setPays((p) => [...p, { mode: "upi", amount: "" }])}>+ Split</Button></div>
          {pays.map((p, i) => (
            <div key={i} className="row nowrap" style={{ gap: 6 }}>
              <Select value={p.mode} onChange={(e) => setPays((s) => s.map((x, j) => (j === i ? { ...x, mode: e.target.value } : x)))} options={[["cash", "Cash"], ["upi", "UPI"], ["card", "Card"], ["bank", "Bank"], ["cheque", "Cheque"]]} />
              <input className="input" type="number" placeholder="Amount" value={p.amount} onChange={(e) => setPays((s) => s.map((x, j) => (j === i ? { ...x, amount: e.target.value } : x)))} />
              {i === 0 && <Button size="sm" onClick={() => setPays((s) => s.map((x, j) => (j === 0 ? { ...x, amount: Math.max(0, calc.grand - s.slice(1).reduce((a, b) => a + Number(b.amount || 0), 0)) } : x)))}>Full</Button>}
              {i > 0 && <Button size="sm" variant="ghost" className="icon" icon="x" aria-label="Remove payment" onClick={() => setPays((s) => s.filter((_, j) => j !== i))} />}
            </div>
          ))}
          <div className="row between small"><span className="muted">Paid</span><span>{money(paid, true)}</span></div>
          <div className="row between small"><span className="muted">{paid < calc.grand ? "Balance (credit / due)" : "Balance"}</span><b style={{ color: paid < calc.grand ? "var(--warn)" : "var(--ok)" }}>{money(Math.max(0, calc.grand - paid), true)}</b></div>
          {pays.some((p) => p.mode === "upi") && calc.grand > 0 && <img alt="UPI QR" src={`/api/upi-qr/?amount=${calc.grand}&note=Bill`} style={{ width: 150, margin: "0 auto", background: "#fff", borderRadius: 10, padding: 6 }} />}
          <Button id="finalize-btn" variant="primary" size="lg" loading={busy} onClick={() => save(true)}>Save & finalize</Button>
          <Button loading={busy} onClick={() => save(false)}>Save as draft</Button>
          <div className="tiny dim">Tax shown is a preview; the server recalculates using product/category GST rates. Verify GST rules with your CA.</div>
        </div>
      </div>
    </div>
  );
}