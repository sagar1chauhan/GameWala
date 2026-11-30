// Home page (Stitch design). Every visible text comes from Admin → Website:
//  - Homepage sections: order, on/off, title, subtitle and the "config" JSON (labels, cards, stats, Hindi text)
//  - Banners: hero slides (title, subtitle, button, link, desktop + mobile image) and offer strips
//  - Settings → Business (phone, address, hours, map) and Settings → Store (trust badges)
// Hindi: put the same keys inside config.hi, e.g. {"label": "…", "hi": {"label": "…", "title": "…"}}
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../../components/Icon";
import { Skeleton } from "../../components/ui";
import { get } from "../../lib/api";
import { useT } from "../../lib/i18n";
import { useSite } from "../../lib/site";
import { Grid, Row } from "../ProductCard";

/** Text for a section: Hindi override (config.hi) → config → model field → fallback. */
function useText(s) {
  const { lang } = useT();
  const cfg = s.config || {};
  return (key, fallback = "") => {
    const hi = lang === "hi" ? (cfg.hi || {})[key] : undefined;
    if (hi !== undefined && hi !== "") return hi;
    if (cfg[key] !== undefined && cfg[key] !== "") return cfg[key];
    if ((key === "title" || key === "subtitle") && s[key]) return s[key];
    return fallback;
  };
}

const list = (v) => (Array.isArray(v) ? v : []);
const isExternal = (href) => /^https?:\/\//.test(href || "");
function Go({ to, className, children }) {
  if (!to) return null;
  return isExternal(to) ? <a href={to} className={className} target="_blank" rel="noreferrer">{children}</a> : <Link to={to} className={className}>{children}</Link>;
}

function SectionHead({ label, title, side }) {
  if (!label && !title && !side) return null;
  return (
    <div className="section-head">
      <div>
        {label && <span className="stitch-badge-label">{label}</span>}
        {title && <h2 className="stitch-sec-title">{title}</h2>}
      </div>
      {side}
    </div>
  );
}

function Hero({ s }) {
  const tx = useText(s);
  const banners = s.banners || [];
  const [i, setI] = useState(0);
  useEffect(() => {
    if (banners.length < 2) return undefined;
    const t = setInterval(() => setI((x) => (x + 1) % banners.length), 6000);
    return () => clearInterval(t);
  }, [banners.length]);
  if (!banners.length) return null;
  const b = banners[i] || banners[0];
  // Banner title "NEXT-GEN GAMING|HAS ARRIVED" → the part after | is shown in the accent colour.
  const [line1, line2] = (b.title || "").split("|");
  const pills = list(tx("pills"));
  const bullets = list(tx("bullets"));
  const second = tx("secondary_button", null);
  const card = tx("card", null);
  const note = tx("footer_note");

  return (
    <section className="stitch-hero" aria-roledescription="carousel">
      <div className="stitch-hero-card">
        <div className="stitch-hero-copy">
          {pills.length > 0 && (
            <div className="row nowrap stitch-pills" style={{ gap: 8, marginBottom: 12 }}>
              {pills.map((p, k) => <span key={k} className={`badge ${k === 0 ? "ok-pill" : "soft-pill"}`}>{k === 0 ? "● " : ""}{p}</span>)}
            </div>
          )}
          <h1 className="stitch-hero-title">
            {line1}
            {line2 && <><br /><span className="stitch-hero-accent">{line2}</span></>}
          </h1>
          {b.subtitle && <p className="stitch-hero-sub">{b.subtitle}</p>}
          {bullets.length > 0 && (
            <div className="stitch-hero-bullets">
              {bullets.map((t, k) => <div key={k}><span className="bullet-dot" /> {t}</div>)}
            </div>
          )}
          <div className="stitch-hero-actions">
            <Go to={b.link || "/search"} className="btn primary lg stitch-btn-glow">{b.button_text || "Shop now"} <Icon name="chevron" /></Go>
            {second?.text && <Go to={second.link || "/"} className="btn outline lg stitch-btn-outline">{second.text}</Go>}
          </div>
          {note && <div className="stitch-hero-footer-note"><span className="dim">{note}</span></div>}
        </div>

        <div className="stitch-hero-visual">
          <div className="stitch-visual-glow" />
          <div className="stitch-visual-imgbox">
            {b.image_url ? (
              <picture>
                {b.mobile_image_url && <source media="(max-width: 720px)" srcSet={b.mobile_image_url} />}
                <img src={b.image_url} alt={(b.title || "").replace("|", " ")} />
              </picture>
            ) : (
              <div className="stitch-map-placeholder" style={{ fontSize: 64 }}>🎮</div>
            )}
          </div>
          {card?.title && (
            <div className="stitch-visual-floating-card">
              <div className="row between">
                <div>
                  <div className="small bold">{card.title}</div>
                  {card.text && <div className="tiny dim">{card.text}</div>}
                </div>
                {card.badge && <span className="badge ok">{card.badge}</span>}
              </div>
            </div>
          )}
        </div>
      </div>
      {banners.length > 1 && (
        <div className="dots" style={{ justifyContent: "center", marginTop: 14 }}>
          {banners.map((_, k) => <button key={k} className={k === i ? "on" : ""} aria-label={`Slide ${k + 1}`} onClick={() => setI(k)} />)}
        </div>
      )}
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
  const parts = [[Math.floor(ms / 864e5), "DAYS"], [Math.floor((ms % 864e5) / 36e5), "HRS"], [Math.floor((ms % 36e5) / 6e4), "MIN"], [Math.floor((ms % 6e4) / 1e3), "SEC"]];
  return (
    <div className="stitch-countdown-box">
      {parts.map(([v, l], k) => (
        <span key={l} style={{ display: "contents" }}>
          {k > 0 && ":"}
          <div className="stitch-cd-col"><span className="stitch-cd-num">{String(v).padStart(2, "0")}</span><span className="stitch-cd-lbl">{l}</span></div>
        </span>
      ))}
    </div>
  );
}

// Colours only (design). Text comes from each category's description in Admin → Catalog → Categories.
const CAT_ACCENT = { playstation: "59, 130, 246", xbox: "34, 197, 94", nintendo: "239, 68, 68", "retro-gaming": "245, 158, 11", accessories: "168, 85, 247", "pre-owned": "20, 184, 166" };

function CategoryTiles({ s }) {
  const tx = useText(s);
  const showStock = tx("show_stock", true) !== false;
  return (
    <section className="stitch-section">
      <SectionHead label={tx("label")} title={tx("title", "Shop by category")} side={tx("subtitle") && <div className="small muted hide-sm">{tx("subtitle")}</div>} />
      <div className="stitch-cat-grid">
        {(s.categories || []).map((c) => {
          const rgb = CAT_ACCENT[c.slug] || "139, 92, 246";
          return (
            <Link key={c.slug} to={`/category/${c.slug}`} className="stitch-cat-card" style={{ background: `radial-gradient(circle at 100% 0%, rgba(${rgb}, 0.15), transparent 70%)` }}>
              <div className="stitch-cat-head">
                <div className="stitch-cat-icon">{c.image ? <img src={c.image} alt={c.name} /> : (c.icon || "🎮")}</div>
                {showStock && c.in_stock > 0 && <span className="stitch-cat-pill">{c.in_stock} in stock</span>}
              </div>
              <h3 className="stitch-cat-name">{c.name}</h3>
              {c.description && <p className="stitch-cat-desc">{c.description}</p>}
            </Link>
          );
        })}
      </div>
    </section>
  );
}

function Deals({ s }) {
  const tx = useText(s);
  if (!(s.products || []).length) return null;
  return (
    <section className="stitch-section stitch-deals-wrap">
      <div className="stitch-deals-header">
        <div>
          {tx("label") && <span className="badge bad" style={{ marginBottom: 6 }}>● {tx("label")}</span>}
          <h2 className="stitch-sec-title">{tx("title", "Deals of the week")}</h2>
        </div>
        {s.ends_at && (
          <div className="stitch-countdown-holder">
            <span className="tiny dim bold" style={{ letterSpacing: "0.08em" }}>{tx("countdown_label", "OFFER ENDS IN")}</span>
            <Countdown to={s.ends_at} />
          </div>
        )}
      </div>
      {(s.offers || []).map((o) => (
        <div key={o.id} className="stitch-offer-banner">
          <div className="row nowrap" style={{ gap: 10 }}>
            <span style={{ fontSize: 20 }}>⚡</span>
            <div><b>{o.title}</b>{o.subtitle && <> — <span className="dim">{o.subtitle}</span></>}</div>
          </div>
          {o.link && <Go to={o.link} className="small bold grad-text">{o.button_text || "View offer"} →</Go>}
        </div>
      ))}
      <Row items={s.products} />
    </section>
  );
}

function Products({ s }) {
  const tx = useText(s);
  if (!(s.products || []).length) return null;
  const fallback = { new: "New arrivals", featured: "Featured", collection: "Collection" }[s.type];
  const more = tx("view_all_link");
  return (
    <section className="stitch-section">
      <SectionHead label={tx("label")} title={tx("title", fallback)} side={more && <Go to={more} className="small bold grad-text">{tx("view_all_text", "View all")} →</Go>} />
      <Grid items={s.products} />
    </section>
  );
}

function Trust({ s }) {
  const tx = useText(s);
  const { store } = useSite();
  const own = list(tx("items"));
  const items = own.length ? own : list(store.trust_badges);
  if (!items.length) return null;
  return (
    <section className="stitch-section">
      <SectionHead label={tx("label")} title={tx("title")} />
      <div className="stitch-trust-grid">
        {items.map((b, k) => (
          <div key={k} className="stitch-trust-card">
            <div className="stitch-trust-icon">{b.emoji || <Icon name={b.icon || "shield"} size={22} />}</div>
            <div><b>{b.title}</b>{b.text && <div className="small muted">{b.text}</div>}</div>
          </div>
        ))}
      </div>
    </section>
  );
}

function Testimonials({ s }) {
  const tx = useText(s);
  if (!(s.testimonials || []).length) return null;
  const summary = tx("show_summary", true) !== false && s.rating_avg ? (
    <div className="row nowrap" style={{ gap: 6 }}>
      <span style={{ color: "#fbbf24" }}>★</span>
      <span className="small bold">{s.rating_avg} / 5</span>
      <span className="tiny dim">({s.rating_count} reviews)</span>
    </div>
  ) : null;
  return (
    <section className="stitch-section">
      <SectionHead label={tx("label")} title={tx("title", "What gamers say")} side={summary} />
      <div className="grid g3">
        {s.testimonials.map((t, k) => (
          <div key={k} className="stitch-review-card">
            <div className="stitch-review-stars">{"★".repeat(t.rating || 0)}</div>
            <p className="stitch-review-text">“{t.text}”</p>
            <div className="stitch-reviewer">
              <div className="stitch-avatar">{t.name ? t.name[0] : "G"}</div>
              <div>
                <div className="bold small">{t.name}</div>
                {t.location && <div className="tiny dim">{t.location}</div>}
              </div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

function Brands({ s }) {
  const tx = useText(s);
  if (!(s.brands || []).length) return null;
  return (
    <section className="stitch-section">
      <div className="section-head"><h3 className="muted small bold" style={{ letterSpacing: "0.08em" }}>{tx("title", "Top brands")}</h3></div>
      <div className="row" style={{ gap: 10 }}>
        {s.brands.map((b) => <Link key={b.slug} to={`/search?brand=${b.slug}`} className="stitch-brand-pill">{b.name}</Link>)}
      </div>
    </section>
  );
}

const DEFAULT_CTA = [
  { icon: "🔄", color: "violet", title: "Upgrade your console", text: "Exchange your old console. We inspect it, send an offer, and you pay only the difference.", button: "Get exchange value", link: "/exchange" },
  { icon: "💵", color: "cyan", title: "Sell your old gear", text: "Upload photos of your console, games or accessories and get an offer you can accept online.", button: "Get an offer", link: "/sell" },
  { icon: "🔧", color: "green", title: "Console repairs", text: "PlayStation, Xbox and Nintendo repairs. Book online and track the repair live.", button: "Book a repair", link: "/repair" },
];

function SellCta({ s }) {
  const tx = useText(s);
  const own = list(tx("cards"));
  const cards = own.length ? own : DEFAULT_CTA;
  return (
    <section className="stitch-section">
      <div className="center mb" style={{ marginBottom: 28 }}>
        {tx("label") && <span className="stitch-badge-label">{tx("label")}</span>}
        <h2 className="stitch-sec-title">{tx("title", "Upgrade, sell or repair")}</h2>
        {tx("subtitle") && <p className="muted small">{tx("subtitle")}</p>}
      </div>
      <div className="stitch-cta-grid">
        {cards.map((c, k) => (
          <div key={k} className="stitch-cta-card">
            <div className="stitch-cta-top">
              <div className={`stitch-cta-icon ${c.color || "violet"}`}>{c.icon || "🎮"}</div>
              {c.badge && <span className="stitch-cta-subbadge">{c.badge}</span>}
            </div>
            <h3>{c.title}</h3>
            {c.text && <p className="muted small">{c.text}</p>}
            {list(c.stats).length > 0 && (
              <div className="stitch-cta-metric">
                {list(c.stats).slice(0, 2).map((m, j) => (
                  <div key={j} className={j === 1 ? "right" : ""}><span className="dim tiny">{m.label}</span><br /><b>{m.value}</b></div>
                ))}
              </div>
            )}
            <Go to={c.link || "/"} className="btn outline block stitch-btn-sub">{c.button || "Start"} →</Go>
          </div>
        ))}
      </div>
    </section>
  );
}

function StoreVisit({ s }) {
  const tx = useText(s);
  const { business } = useSite();
  const address = [business.address_line1, business.address_line2, business.city].filter(Boolean).join(", ");
  // Directions: config.maps_link, else built from the map embed set in Admin → Settings → Business.
  const maps = tx("maps_link", business.map_embed_url ? business.map_embed_url.replace(/&output=embed/, "") : "");
  const stats = list(tx("stats"));
  const badge = tx("badge", business.business_hours || "");
  return (
    <section className="stitch-section stitch-lounge-banner">
      <div className="stitch-lounge-content">
        {badge && <span className="badge ok-pill">● {badge}</span>}
        <h2>{tx("title", "Visit our store")}</h2>
        <p className="muted small">{tx("text", address)}</p>
        {stats.length > 0 && (
          <div className="row stitch-lounge-stats">
            {stats.map((m, k) => <div key={k}><span className="v">{m.value}</span><span className="l">{m.label}</span></div>)}
          </div>
        )}
        <div className="row mt" style={{ gap: 12 }}>
          {maps && <a href={maps} target="_blank" rel="noreferrer" className="btn primary stitch-btn-glow">{tx("maps_button", "Get directions")} →</a>}
          {business.phone && <a href={`tel:${business.phone}`} className="btn ghost stitch-btn-outline">📞 {tx("call_button", "Call store")} ({business.phone})</a>}
        </div>
      </div>
      <div className="stitch-lounge-map">
        {business.map_embed_url ? (
          <iframe title="Shop location" src={business.map_embed_url} style={{ width: "100%", height: "100%", border: 0, borderRadius: 16 }} loading="lazy" referrerPolicy="no-referrer-when-downgrade" />
        ) : (
          <div className="stitch-map-placeholder"><b>{business.shop_name || "GameWala"}</b><span className="small muted">{address}</span></div>
        )}
      </div>
    </section>
  );
}

const SECTIONS = { hero: Hero, category_tiles: CategoryTiles, deals: Deals, featured: Products, new: Products, collection: Products,
  trust: Trust, testimonials: Testimonials, brands: Brands, sell_cta: SellCta, store_visit: StoreVisit };

export default function Home() {
  const { business } = useSite();
  const { data, isLoading } = useQuery({ queryKey: ["home"], queryFn: () => get("/store/home/") });
  useEffect(() => { document.title = `${business.shop_name || "GameWala"} – Consoles, Games & Repairs`; }, [business.shop_name]);

  if (isLoading) return <div className="stack"><Skeleton h={380} /><Skeleton h={140} /><Skeleton h={300} /></div>;

  return (
    <div className="stitch-home">
      {(data?.sections || []).map((s) => {
        const C = SECTIONS[s.type];
        return C ? <C key={s.id} s={s} /> : null;
      })}
    </div>
  );
}