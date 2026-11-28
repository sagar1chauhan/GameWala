import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { Badge, Button, Check, Empty, Input, Loading, Select, Textarea, useToast } from "../../components/ui";
import { get, post } from "../../lib/api";
import { INDIAN_STATES, date, money, validGstin, validPhone, validPin } from "../../lib/format";
import { useT } from "../../lib/i18n";
import { useSite, waLink } from "../../lib/site";
import { WhatsAppFab } from "../StoreLayout";

export function Track() {
  const { t } = useT();
  const [sp] = useSearchParams();
  const toast = useToast();
  const [ref, setRef] = useState(sp.get("ref") || "");
  const [phone, setPhone] = useState("");
  const [otp, setOtp] = useState({ need: false, code: "", dev: "" });
  const [res, setRes] = useState(null);
  const [busy, setBusy] = useState(false);
  const lookup = async () => {
    if (!ref || !validPhone(phone)) return toast("Enter the ID and your 10 digit mobile", "bad");
    setBusy(true);
    try {
      setRes(await post("/public/track/", { ref, phone }));
      setOtp({ need: false, code: "", dev: "" });
    } catch (e) {
      if (e.data?.needs_otp) {
        const r = await post("/auth/otp/request/", { phone, purpose: "track" }).catch((x) => toast(x.message, "bad"));
        setOtp({ need: true, code: "", dev: r?.dev_otp || "" });
      } else toast(e.message, "bad");
    } finally {
      setBusy(false);
    }
  };
  const verify = async () => {
    try { await post("/auth/otp/verify/", { phone, otp: otp.code, purpose: "track" }); await lookup(); } catch (e) { toast(e.message, "bad"); }
  };
  return (
    <div style={{ maxWidth: 760, margin: "0 auto" }}>
      <h1>{t("trackTitle")}</h1>
      <div className="card stack">
        <div className="grid g2"><Input label={t("refId")} placeholder="GWO-000012 / RJ-000034 / RT-…" value={ref} onChange={(e) => setRef(e.target.value.toUpperCase())} />
          <Input label={t("mobile")} inputMode="numeric" value={phone} onChange={(e) => setPhone(e.target.value)} /></div>
        {otp.need && <div className="row"><Input placeholder="OTP" inputMode="numeric" value={otp.code} onChange={(e) => setOtp({ ...otp, code: e.target.value })} /><Button variant="primary" onClick={verify}>{t("verify")}</Button>{otp.dev && <span className="small muted">Dev OTP {otp.dev}</span>}</div>}
        {!otp.need && <div><Button variant="primary" loading={busy} onClick={lookup}>Track</Button></div>}
      </div>
      {res && <div className="card stack mt">
        <div className="row between"><h2>{res.ref} · {res.item}</h2><Badge status={res.status}>{res.status_label}</Badge></div>
        {res.message && <div className="alert info" style={{ fontSize: 15 }}>{res.message}{res.expected_date && <> Expected by <b>{date(res.expected_date)}</b>.</>}</div>}
        {res.pickup_note && <div className="alert ok">{res.pickup_note}</div>}
        <div className="timeline">{res.timeline.map((e, i) => <div key={i} className={`ev ${i === res.timeline.length - 1 ? "last" : ""}`}><div>{e.message}</div><div className="small dim">{new Date(e.at).toLocaleString("en-IN")}</div></div>)}</div>
        {res.shipments.map((s, i) => <div key={i} className="card"><b>{s.direction === "reverse" ? "Pickup" : "Delivery"}</b> · {s.courier} · AWB {s.awb} <Badge status={s.status} />
          {s.events.map((e, k) => <div key={k} className="small muted">{new Date(e.at).toLocaleString("en-IN")} – {e.description} {e.location}</div>)}</div>)}
      </div>}
      <WhatsAppFab text={`Hi, I want to know the status of ${ref || "my order"}`} />
    </div>
  );
}

export function Onboard() {
  const { token } = useParams();
  const { t, lang, toggle } = useT();
  const toast = useToast();
  const [step, setStep] = useState(1);
  const [done, setDone] = useState(false);
  const [errs, setErrs] = useState({});
  const [f, setF] = useState({ name: "", dob: "", alt_phone: "", email: "", address_line1: "", area: "", city: "Indore", state: "Madhya Pradesh", pincode: "", customer_type: "individual", business_name: "", gstin: "", consent_terms: false, whatsapp_opt_in: true, sms_opt_in: true });
  const { data, error, isLoading } = useQuery({ queryKey: ["onboard", token], queryFn: () => get(`/public/onboarding/${token}/`), retry: false });
  useEffect(() => { if (data) setF((x) => ({ ...x, name: data.name || "", email: data.email || "" })); }, [data]);
  useEffect(() => { document.documentElement.dataset.theme = "dark"; }, []);
  const shop = data?.shop || {};
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const check1 = () => {
    const e = {};
    if (!f.name.trim()) e.name = "Required";
    if (f.alt_phone && !validPhone(f.alt_phone)) e.alt_phone = "Invalid";
    setErrs(e);
    return !Object.keys(e).length;
  };
  const check2 = () => {
    const e = {};
    if (!f.address_line1) e.address_line1 = "Required";
    if (!f.city) e.city = "Required";
    if (!validPin(f.pincode)) e.pincode = "6 digit PIN";
    if (f.customer_type === "business" && !f.business_name) e.business_name = "Required";
    if (f.gstin && !validGstin(f.gstin)) e.gstin = "GSTIN is not valid";
    setErrs(e);
    return !Object.keys(e).length;
  };
  const submit = async () => {
    if (!f.consent_terms) return toast(t("terms"), "bad");
    try {
      await post(`/public/onboarding/${token}/`, { ...f, dob: f.dob || null, preferred_language: lang });
      setDone(true);
    } catch (e) {
      setErrs(e.data?.errors || {});
      toast(e.message, "bad");
    }
  };
  return (
    <div className="center-page">
      <div className="card auth-card stack" style={{ width: "min(560px, 100%)" }}>
        <div className="row between"><div className="logo"><span className="mark">G</span><span className="grad-text">{shop.shop_name || "GameWala"}</span></div><button className="btn sm ghost" onClick={toggle}>{t("lang")}</button></div>
        {isLoading ? <Loading /> : error ? <div className="alert bad">{error.message}</div> : done ? (
          <div className="stack" style={{ textAlign: "center" }}><div style={{ fontSize: 48 }}>🎮</div><h2>{t("saved")}</h2><p className="muted">{shop.address_line1}, {shop.city}</p><a className="btn primary" href="/">Visit our store</a></div>
        ) : (
          <>
            <div><h2>{t("completeProfile")}</h2><div className="small muted">{t("mobile")}: {data.phone_masked} · {t("step")} {step} {t("of")} 3</div></div>
            <div className="steps">{[1, 2, 3].map((n) => <div key={n} className={n <= step ? "on" : ""} />)}</div>
            {step === 1 && <div className="stack">
              <Input label={t("fullName")} required value={f.name} error={errs.name} onChange={set("name")} autoFocus />
              <Input label={t("email")} type="email" value={f.email} onChange={set("email")} />
              <div className="grid g2"><Input label={t("dob")} type="date" value={f.dob} onChange={set("dob")} /><Input label={t("altPhone")} inputMode="numeric" value={f.alt_phone} error={errs.alt_phone} onChange={set("alt_phone")} /></div>
              <Button variant="primary" size="lg" onClick={() => check1() && setStep(2)}>{t("next")}</Button>
            </div>}
            {step === 2 && <div className="stack">
              <Input label={t("house")} required value={f.address_line1} error={errs.address_line1} onChange={set("address_line1")} />
              <div className="grid g2"><Input label={t("area")} value={f.area} onChange={set("area")} /><Input label={t("city")} required value={f.city} error={errs.city} onChange={set("city")} />
                <Select label={t("state")} value={f.state} options={INDIAN_STATES} onChange={set("state")} /><Input label={t("pin")} required inputMode="numeric" maxLength={6} value={f.pincode} error={errs.pincode} onChange={set("pincode")} /></div>
              <Select label={t("custType")} value={f.customer_type} options={[["individual", t("individual")], ["business", t("business")]]} onChange={set("customer_type")} />
              {f.customer_type === "business" && <Input label={t("businessName")} value={f.business_name} error={errs.business_name} onChange={set("business_name")} />}
              <Input label={t("gstin")} value={f.gstin} error={errs.gstin} onChange={(e) => setF({ ...f, gstin: e.target.value.toUpperCase() })} hint="15 characters, e.g. 23ABCDE1234F1Z5" />
              <div className="row"><Button onClick={() => setStep(1)}>{t("back")}</Button><Button variant="primary" className="grow" onClick={() => check2() && setStep(3)}>{t("next")}</Button></div>
            </div>}
            {step === 3 && <div className="stack">
              <Check label={t("terms")} checked={f.consent_terms} onChange={(v) => setF({ ...f, consent_terms: v })} />
              <Check label={t("optWa")} checked={f.whatsapp_opt_in} onChange={(v) => setF({ ...f, whatsapp_opt_in: v })} />
              <Check label={t("optSms")} checked={f.sms_opt_in} onChange={(v) => setF({ ...f, sms_opt_in: v })} />
              <div className="row"><Button onClick={() => setStep(2)}>{t("back")}</Button><Button variant="primary" size="lg" className="grow" onClick={submit}>{t("submit")}</Button></div>
            </div>}
          </>
        )}
      </div>
      <WhatsAppFab text="Hi, I need help with my GameWala profile link" />
    </div>
  );
}

export function Estimate() {
  const { token } = useParams();
  const toast = useToast();
  const { data, error, isLoading, refetch } = useQuery({ queryKey: ["est", token], queryFn: () => get(`/public/estimate/${token}/`), retry: false });
  if (isLoading) return <Loading />;
  if (error) return <div className="alert bad">{error.message}</div>;
  const decide = async (decision) => { try { await post(`/public/estimate/${token}/`, { decision }); toast("Thank you – we have recorded your answer"); refetch(); } catch (e) { toast(e.message, "bad"); } };
  return (
    <div className="card stack" style={{ maxWidth: 560, margin: "20px auto" }}>
      <h1>Repair estimate</h1>
      <div className="kv"><div>Repair ID</div><div><b>{data.job_no}</b></div><div>Device</div><div>{data.product}</div><div>Problem</div><div>{data.problem}</div>
        <div>Findings</div><div>{data.inspection_notes || "—"}</div><div>Estimated charges</div><div><b style={{ fontSize: 20 }}>{money(data.estimated_charges)}</b></div>
        <div>Ready in</div><div>{data.estimated_days ? `${data.estimated_days} days (by ${date(data.expected_completion_date)})` : "—"}</div></div>
      {data.estimate_status === "sent" ? <div className="row"><Button variant="primary" size="lg" onClick={() => decide("approve")}>Approve repair</Button><Button variant="danger" onClick={() => decide("reject")}>Decline</Button></div>
        : <Badge status={data.estimate_status}>You have {data.estimate_status} this estimate</Badge>}
    </div>
  );
}

export function Offer() {
  const { kind, token } = useParams();
  const toast = useToast();
  const [payout, setPayout] = useState({ payout_method: "upi", payout_details: "" });
  const { data, error, isLoading, refetch } = useQuery({ queryKey: ["offer", token], queryFn: () => get(`/public/offer/${kind}/${token}/`), retry: false });
  if (isLoading) return <Loading />;
  if (error) return <div className="alert bad">{error.message}</div>;
  const decide = async (decision) => { try { await post(`/public/offer/${kind}/${token}/`, { decision, ...payout }); toast("Recorded – thank you"); refetch(); } catch (e) { toast(e.message, "bad"); } };
  return (
    <div className="card stack" style={{ maxWidth: 560, margin: "20px auto" }}>
      <h1>{kind === "exchange" ? "Your exchange offer" : "Our offer for your item"}</h1>
      <div className="kv"><div>Reference</div><div><b>{data.ref}</b></div><div>{kind === "exchange" ? "Your old device" : "Item"}</div><div>{data.item}</div>
        {kind === "exchange" && <><div>New product</div><div>{data.target} {data.target_price && `(${money(data.target_price)})`}</div></>}
        <div>{kind === "exchange" ? "Exchange value" : "Offer"}</div><div><b style={{ fontSize: 22 }} className="grad-text">{money(data.value)}</b></div>
        {kind === "exchange" && data.target_price && <><div>You pay</div><div><b>{money(Number(data.target_price) - Number(data.value))}</b></div></>}
        {data.notes && <><div>Notes</div><div>{data.notes}</div></>}</div>
      {data.status === "offer_sent" ? <>
        {kind === "sell" && <div className="grid g2"><Select label="Get paid by" value={payout.payout_method} onChange={(e) => setPayout({ ...payout, payout_method: e.target.value })} options={[["upi", "UPI"], ["bank", "Bank"], ["cash", "Cash at shop"]]} />
          <Input label="UPI ID / bank details" value={payout.payout_details} onChange={(e) => setPayout({ ...payout, payout_details: e.target.value })} /></div>}
        <div className="row"><Button variant="primary" size="lg" onClick={() => decide("accept")}>Accept offer</Button><Button variant="danger" onClick={() => decide("reject")}>Reject</Button></div></>
        : <Badge status={data.status} />}
    </div>
  );
}

export function GameLists() {
  const { t } = useT();
  const [platform, setPlatform] = useState("");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const { data } = useQuery({ queryKey: ["games", platform, q, page], queryFn: () => get("/store/game-lists/", { platform, q, page, page_size: 50 }), placeholderData: keepPreviousData });
  return (
    <div>
      <h1>{t("gameLists")}</h1>
      <p className="muted">Available game titles at our shop. Ask on WhatsApp for price & availability.</p>
      <div className="row mb">{(data?.platforms || []).map((p) => <button key={p.platform} className={`btn sm ${platform === p.platform ? "primary" : ""}`} onClick={() => { setPlatform(platform === p.platform ? "" : p.platform); setPage(1); }}>{p.platform} ({p.n})</button>)}
        <Input placeholder="Search title" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} /></div>
      <div className="card flat table-wrap"><table className="t cards"><thead><tr><th>Title</th><th>Platform</th><th>Genre</th><th>Note</th><th>Available</th></tr></thead>
        <tbody>{(data?.results || []).map((g) => <tr key={g.id}><td data-l="Title">{g.product_slug ? <Link to={`/product/${g.product_slug}`}><b>{g.title}</b></Link> : <b>{g.title}</b>}</td><td data-l="Platform">{g.platform}</td><td data-l="Genre">{g.genre}</td><td data-l="Note">{g.price_note}</td><td data-l="Available">{g.available ? <Badge status="ok">Yes</Badge> : <Badge status="bad">Ask us</Badge>}</td></tr>)}</tbody></table></div>
      {data?.pages > 1 && <div className="row mt" style={{ justifyContent: "center" }}><Button disabled={page <= 1} onClick={() => setPage(page - 1)}>Prev</Button><span className="small">{page}/{data.pages}</span><Button disabled={page >= data.pages} onClick={() => setPage(page + 1)}>Next</Button></div>}
    </div>
  );
}

// Very small safe text renderer: "# " headings, "- " bullets, blank line = paragraph (no raw HTML)
export function Prose({ text }) {
  const blocks = (text || "").split(/\n\s*\n/);
  return (
    <div className="prose">
      {blocks.map((b, i) => {
        const lines = b.split("\n");
        if (lines.every((l) => l.startsWith("- "))) return <ul key={i}>{lines.map((l, k) => <li key={k}>{l.slice(2)}</li>)}</ul>;
        return lines.map((l, k) => (l.startsWith("# ") ? <h2 key={`${i}-${k}`}>{l.slice(2)}</h2> : l.startsWith("## ") ? <h3 key={`${i}-${k}`}>{l.slice(3)}</h3> : <p key={`${i}-${k}`}>{l}</p>));
      })}
    </div>
  );
}

export function CmsPage() {
  const { slug } = useParams();
  const { data, isLoading, error } = useQuery({ queryKey: ["page", slug], queryFn: () => get(`/store/pages/${slug}/`) });
  useEffect(() => { if (data) document.title = `${data.title} | GameWala`; }, [data]);
  if (isLoading) return <Loading />;
  if (error) return <Empty title="Page not found" />;
  return <div className="card" style={{ maxWidth: 860, margin: "0 auto" }}><h1>{data.title}</h1><Prose text={data.body} /></div>;
}

export function FAQ() {
  const { data } = useQuery({ queryKey: ["faqs"], queryFn: () => get("/store/faqs/") });
  return (
    <div style={{ maxWidth: 820, margin: "0 auto" }}>
      <h1>Frequently asked questions</h1>
      <div className="stack">{(data || []).map((f, i) => <details key={i} className="card"><summary style={{ cursor: "pointer", fontWeight: 700 }}>{f.question}</summary><p className="mt" style={{ whiteSpace: "pre-line" }}>{f.answer}</p></details>)}</div>
    </div>
  );
}

export function Contact() {
  const { business } = useSite();
  const toast = useToast();
  const [f, setF] = useState({ name: "", phone: "", email: "", subject: "", message: "" });
  const [sent, setSent] = useState(false);
  const wa = waLink(business.whatsapp_number, "Hi GameWala");
  return (
    <div className="grid g2">
      <div className="card stack">
        <h1>Contact us</h1>
        <p>{business.address_line1}, {business.address_line2}, {business.city}, {business.state} {business.pincode}</p>
        <p>📞 <a href={`tel:${business.phone}`}>{business.phone}</a> · ✉️ <a href={`mailto:${business.email}`}>{business.email}</a></p>
        <p className="muted">{business.business_hours}</p>
        {wa && <a className="btn ok" href={wa} target="_blank" rel="noreferrer">Chat on WhatsApp</a>}
        {business.map_embed_url && <iframe title="Map" src={business.map_embed_url} style={{ width: "100%", height: 260, border: 0, borderRadius: 14 }} loading="lazy" />}
      </div>
      <div className="card stack">
        {sent ? <div className="alert ok">Thanks! We will get back to you soon.</div> : <>
          <h2>Send a message</h2>
          <div className="grid g2"><Input label="Name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /><Input label="Mobile" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></div>
          <Input label="Email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /><Input label="Subject" value={f.subject} onChange={(e) => setF({ ...f, subject: e.target.value })} />
          <Textarea label="Message" value={f.message} onChange={(e) => setF({ ...f, message: e.target.value })} />
          <div><Button variant="primary" onClick={async () => { try { await post("/store/contact/", f); setSent(true); } catch (e) { toast(e.message, "bad"); } }}>Send</Button></div></>}
      </div>
    </div>
  );
}

export function NotFound() {
  return <Empty icon="search" title="Page not found"><Link className="btn primary mt" to="/">Go home</Link></Empty>;
}
