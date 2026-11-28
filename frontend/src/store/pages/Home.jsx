import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../../components/Icon";
import { Skeleton } from "../../components/ui";
import { get } from "../../lib/api";
import { useSite } from "../../lib/site";
import { Grid, Row } from "../ProductCard";

function Hero({ banners }) {
  const [i, setI] = useState(0);
  useEffect(() => {
    if (banners.length < 2) return undefined;
    const t = setInterval(() => setI((x) => (x + 1) % banners.length), 6000);
    return () => clearInterval(t);
  }, [banners.length]);
  if (!banners.length) return null;
  const b = banners[i];
  return (
    <section className="hero" aria-roledescription="carousel">
      {b.image_url && <picture><source media="(max-width: 640px)" srcSet={b.mobile_image_url || b.image_url} /><img className="bg" src={b.image_url} alt="" /></picture>}
      <div className="copy">
        <span className="badge acc">GameWala · Indore</span>
        <h1 className="mt">{b.title}</h1>
        {b.subtitle && <p className="muted" style={{ fontSize: 16 }}>{b.subtitle}</p>}
        {b.link && <Link to={b.link} className="btn primary lg">{b.button_text || "Shop now"} <Icon name="chevron" /></Link>}
      </div>
      {banners.length > 1 && <div className="dots">{banners.map((_, k) => <button key={k} className={k === i ? "on" : ""} aria-label={`Slide ${k + 1}`} onClick={() => setI(k)} />)}</div>}
    </section>
  );
}

function Countdown({ to }) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);
  const ms = Math.max(0, new Date(to).getTime() - now);
  const d = Math.floor(ms / 864e5), h = Math.floor((ms % 864e5) / 36e5), m = Math.floor((ms % 36e5) / 6e4), s = Math.floor((ms % 6e4) / 1e3);
  return <span className="countdown" aria-label="Offer ends in">{[[d, "d"], [h, "h"], [m, "m"], [s, "s"]].map(([v, u]) => <span key={u}>{String(v).padStart(2, "0")}{u}</span>)}</span>;
}

const TRUST_ICONS = { truck: "truck", cash: "cash", shield: "shield", check: "check" };

export default function Home() {
  const { store } = useSite();
  const { data, isLoading } = useQuery({ queryKey: ["home"], queryFn: () => get("/store/home/") });
  useEffect(() => { document.title = "GameWala – Consoles, Games & Repairs | MG Road, Indore"; }, []);
  if (isLoading) return <div className="stack"><Skeleton h={340} /><Skeleton h={120} /><Skeleton h={300} /></div>;
  return (
    <div>
      {(data?.sections || []).map((s) => {
        const head = s.title && <div className="section-head"><div><h2>{s.title}</h2>{s.subtitle && <div className="muted">{s.subtitle}</div>}</div></div>;
        switch (s.type) {
          case "hero": return <Hero key={s.id} banners={s.banners || []} />;
          case "category_tiles": return (
            <section key={s.id} className="section">{head}
              <div className="tiles">{(s.categories || []).map((c) => (
                <Link key={c.slug} to={`/category/${c.slug}`} className="tile">{c.image ? <img src={c.image} alt="" style={{ height: 60, margin: "0 auto 8px", objectFit: "contain" }} /> : <div className="ti">{c.icon || "🎮"}</div>}{c.name}</Link>
              ))}</div>
            </section>);
          case "deals": return (s.products || []).length > 0 && (
            <section key={s.id} className="section">
              <div className="section-head"><div><h2>{s.title || "Deals"}</h2>{s.ends_at && <div className="row small muted">Ends in <Countdown to={s.ends_at} /></div>}</div><Link to="/search?deals=true" className="small">See all →</Link></div>
              {(s.offers || []).map((o) => <Link key={o.id} to={o.link || "#"} className="alert info mb" style={{ display: "block" }}><b>{o.title}</b> {o.subtitle}</Link>)}
              <Row items={s.products} />
            </section>);
          case "featured": case "new": case "collection": return (s.products || []).length > 0 && (
            <section key={s.id} className="section">{head}<Grid items={s.products} /></section>);
          case "trust": return (
            <section key={s.id} className="section trust">
              {(store.trust_badges || []).map((b, i) => <div key={i} className="card"><div className="ic"><Icon name={TRUST_ICONS[b.icon] || "check"} /></div><div><b>{b.title}</b><div className="small muted">{b.text}</div></div></div>)}
            </section>);
          case "brands": return (s.brands || []).length > 0 && (
            <section key={s.id} className="section">{head}<div className="row">{s.brands.map((b) => <Link key={b.slug} to={`/search?brand=${b.slug}`} className="badge" style={{ padding: "8px 14px", fontSize: 13 }}>{b.name}</Link>)}</div></section>);
          case "testimonials": return (s.testimonials || []).length > 0 && (
            <section key={s.id} className="section">{head}<div className="grid g3">{s.testimonials.map((t, i) => <div key={i} className="card"><div style={{ color: "#fbbf24" }}>{"★".repeat(t.rating)}</div><p>“{t.text}”</p><div className="small muted">— {t.name}{t.location ? `, ${t.location}` : ""}</div></div>)}</div></section>);
          case "sell_cta": return (
            <section key={s.id} className="section grid g3">
              {[["/exchange", "swap", "Upgrade your console", "PS4 → PS5, Xbox One → Series. Get an exchange value and pay the difference."],
                ["/sell", "cash", "Sell your old games & consoles", "Add photos, get an offer, accept online, get paid."],
                ["/repair", "wrench", "Expert repairs", "HDMI, overheating, disc drive. Track every step online."]].map(([to, ic, t, d]) => (
                <Link key={to} to={to} className="card" style={{ background: "linear-gradient(135deg, rgba(139,92,246,.18), rgba(34,211,238,.08))" }}>
                  <div className="ic" style={{ width: 44, height: 44, borderRadius: 12, display: "grid", placeItems: "center", background: "var(--acc-soft)", marginBottom: 10 }}><Icon name={ic} /></div>
                  <h3>{t}</h3><p className="muted small">{d}</p><span className="small grad-text">Start →</span>
                </Link>))}
            </section>);
          default: return null;
        }
      })}
    </div>
  );
}
