import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Icon, { WhatsAppIcon } from "../../components/Icon";
import { Skeleton } from "../../components/ui";
import { get } from "../../lib/api";
import { useSite, waLink } from "../../lib/site";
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
    <section className="stitch-hero" aria-roledescription="carousel">
      <div className="stitch-hero-card">
        <div className="stitch-hero-copy">
          <div className="row nowrap stitch-pills" style={{ gap: 8, marginBottom: 12 }}>
            <span className="badge ok-pill">● 24H INDORE EXPRESS</span>
            <span className="badge soft-pill">0-COST EXCHANGE & DEMO / STORE</span>
          </div>
          <h1 className="stitch-hero-title">
            NEXT-GEN GAMING<br />
            <span className="stitch-hero-accent">HAS ARRIVED</span>
          </h1>
          <p className="stitch-hero-sub">
            {b.subtitle || "PS5 Slim in stock · Certified Pre-Owned Consoles starting ₹14,999 · Doorstep Delivery & Test-and-Pay across Indore."}
          </p>

          <div className="stitch-hero-bullets">
            <div><span className="bullet-dot" /> 48-Hour Return Warranty</div>
            <div><span className="bullet-dot" /> 100-Point Device Health Check</div>
            <div><span className="bullet-dot" /> Liquid Metal Repasting Lab</div>
          </div>

          <div className="stitch-hero-actions">
            {b.link ? (
              <Link to={b.link} className="btn primary lg stitch-btn-glow">
                {b.button_text || "SHOP CONSOLES"} <Icon name="chevron" />
              </Link>
            ) : (
              <Link to="/category/ps5" className="btn primary lg stitch-btn-glow">
                SHOP CONSOLES <Icon name="chevron" />
              </Link>
            )}
            <Link to="/exchange" className="btn outline lg stitch-btn-outline">
              🔄 UPGRADE YOUR CONSOLE (EXCHANGE)
            </Link>
          </div>

          <div className="stitch-hero-footer-note">
            ★ ★ ★ ★ ★ <span className="dim">Trusted by 3,400+ Indore Gamers · Experience Store open till 10 PM</span>
          </div>
        </div>

        <div className="stitch-hero-visual">
          <div className="stitch-visual-glow" />
          <div className="stitch-visual-imgbox">
            <img src={b.image_url || "/media/banners/banner0.webp"} alt={b.title} onError={(e) => { e.currentTarget.src = "https://images.unsplash.com/photo-1606813907291-d86efa9b94db?w=800&q=80"; }} />
          </div>
          <div className="stitch-visual-floating-card">
            <div className="row between">
              <div>
                <div className="small bold">Indore Express Delivery</div>
                <div className="tiny dim">Order in next 3 hrs for same-day delivery</div>
              </div>
              <span className="badge ok">Ready to dispatch</span>
            </div>
          </div>
        </div>
      </div>
      {banners.length > 1 && (
        <div className="dots" style={{ justifyContent: "center", marginTop: 14 }}>
          {banners.map((_, k) => (
            <button key={k} className={k === i ? "on" : ""} aria-label={`Slide ${k + 1}`} onClick={() => setI(k)} />
          ))}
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
  const d = Math.floor(ms / 864e5), h = Math.floor((ms % 864e5) / 36e5), m = Math.floor((ms % 36e5) / 6e4), s = Math.floor((ms % 6e4) / 1e3);
  return (
    <div className="stitch-countdown-box">
      <div className="stitch-cd-col"><span className="stitch-cd-num">{String(d).padStart(2, "0")}</span><span className="stitch-cd-lbl">DAYS</span></div>:
      <div className="stitch-cd-col"><span className="stitch-cd-num">{String(h).padStart(2, "0")}</span><span className="stitch-cd-lbl">HRS</span></div>:
      <div className="stitch-cd-col"><span className="stitch-cd-num">{String(m).padStart(2, "0")}</span><span className="stitch-cd-lbl">MIN</span></div>:
      <div className="stitch-cd-col"><span className="stitch-cd-num">{String(s).padStart(2, "0")}</span><span className="stitch-cd-lbl">SEC</span></div>
    </div>
  );
}

const CATEGORY_META = {
  "playstation": { tag: "94 in Stock", desc: "PS5 Slim, Pro, PS4 500GB / 1TB", bgGrad: "radial-gradient(circle at 100% 0%, rgba(59, 130, 246, 0.15), transparent 70%)", accent: "#3b82f6" },
  "xbox": { tag: "38 in Stock", desc: "Series X 1TB, Series S, Game Pass Keys", bgGrad: "radial-gradient(circle at 100% 0%, rgba(34, 197, 94, 0.15), transparent 70%)", accent: "#22c55e" },
  "nintendo": { tag: "19 in Stock", desc: "Switch OLED, Mario Red Edition, Joy-Cons", bgGrad: "radial-gradient(circle at 100% 0%, rgba(239, 68, 68, 0.15), transparent 70%)", accent: "#ef4444" },
  "retro-gaming": { tag: "Curated Retro", desc: "Sega Mega Drive, 8-Bit Consoles, Nostalgia", bgGrad: "radial-gradient(circle at 100% 0%, rgba(245, 158, 11, 0.15), transparent 70%)", accent: "#f59e0b" },
  "accessories": { tag: "Fast Shipping", desc: "DualSense V2, Pulse 3D, Charging Docks", bgGrad: "radial-gradient(circle at 100% 0%, rgba(168, 85, 247, 0.15), transparent 70%)", accent: "#a855f7" },
  "pre-owned": { tag: "Certified Lab Tested", desc: "Verified working warranty with 100-pt check", bgGrad: "radial-gradient(circle at 100% 0%, rgba(20, 184, 166, 0.15), transparent 70%)", accent: "#14b8a6" },
};

export default function Home() {
  const { store, business } = useSite();
  const { data, isLoading } = useQuery({ queryKey: ["home"], queryFn: () => get("/store/home/") });
  useEffect(() => { document.title = "GameWala – Consoles, Games & Repairs | MG Road, Indore"; }, []);

  if (isLoading) return <div className="stack"><Skeleton h={380} /><Skeleton h={140} /><Skeleton h={300} /></div>;

  return (
    <div className="stitch-home">
      {(data?.sections || []).map((s) => {
        switch (s.type) {
          case "hero":
            return <Hero key={s.id} banners={s.banners || []} />;

          case "category_tiles":
            return (
              <section key={s.id} className="stitch-section">
                <div className="section-head">
                  <div>
                    <span className="stitch-badge-label">CURATED HARDWARE HUBS</span>
                    <h2 className="stitch-sec-title">EXPLORE GEAR BY CATEGORY</h2>
                  </div>
                  <div className="small muted hide-sm">Authentic hardware · 100% checked & sealed in our Indore test facility</div>
                </div>

                <div className="stitch-cat-grid">
                  {(s.categories || []).map((c) => {
                    const meta = CATEGORY_META[c.slug] || { tag: "Available", desc: "Genuine consoles, games & original gear", bgGrad: "radial-gradient(circle at 100% 0%, rgba(139, 92, 246, 0.12), transparent 70%)", accent: "var(--acc)" };
                    return (
                      <Link key={c.slug} to={`/category/${c.slug}`} className="stitch-cat-card" style={{ background: meta.bgGrad }}>
                        <div className="stitch-cat-head">
                          <div className="stitch-cat-icon">
                            {c.image ? <img src={c.image} alt={c.name} /> : (c.icon || "🎮")}
                          </div>
                          <span className="stitch-cat-pill">{meta.tag}</span>
                        </div>
                        <h3 className="stitch-cat-name">{c.name}</h3>
                        <p className="stitch-cat-desc">{meta.desc}</p>
                      </Link>
                    );
                  })}
                </div>
              </section>
            );

          case "deals":
            return (s.products || []).length > 0 && (
              <section key={s.id} className="stitch-section stitch-deals-wrap">
                <div className="stitch-deals-header">
                  <div>
                    <span className="badge bad" style={{ marginBottom: 6 }}>● FLASH DROPS · LIMITED RUN DEALS</span>
                    <h2 className="stitch-sec-title">RAPID LIQUIDATION INVENTORY</h2>
                  </div>
                  {s.ends_at && (
                    <div className="stitch-countdown-holder">
                      <span className="tiny dim bold" style={{ letterSpacing: "0.08em" }}>OFFER WINDOW CLOSES IN:</span>
                      <Countdown to={s.ends_at} />
                    </div>
                  )}
                </div>

                {(s.offers || []).map((o) => (
                  <div key={o.id} className="stitch-offer-banner">
                    <div className="row nowrap" style={{ gap: 10 }}>
                      <span style={{ fontSize: 20 }}>⚡</span>
                      <div>
                        <b>{o.title}</b> — <span className="dim">{o.subtitle}</span>
                      </div>
                    </div>
                    <Link to={o.link || "/search?deals=true"} className="small bold grad-text">Claim Offer →</Link>
                  </div>
                ))}

                <Row items={s.products} />
              </section>
            );

          case "sell_cta":
            return (
              <section key={s.id} className="stitch-section">
                <div className="center mb" style={{ marginBottom: 28 }}>
                  <span className="stitch-badge-label">3-WAY PLATFORM ECOSYSTEM</span>
                  <h2 className="stitch-sec-title">UPGRADE, CASH OUT, OR RESTORE</h2>
                  <p className="muted small">Transparent diagnostic pricing & immediate payment processing at our MG Road store.</p>
                </div>

                <div className="stitch-cta-grid">
                  <div className="stitch-cta-card">
                    <div className="stitch-cta-top">
                      <div className="stitch-cta-icon violet">🔄</div>
                      <span className="stitch-cta-subbadge">Direct Console Exchange</span>
                    </div>
                    <h3>PS4 → PS5 Exchange</h3>
                    <p className="muted small">Exchange your old console with instant diagnostic valuation. Pay only the net difference for brand new or open-box PS5.</p>
                    <div className="stitch-cta-metric">
                      <div><span className="dim tiny">Avg. Old Value</span><br /><b>₹12,000 – ₹18,000</b></div>
                      <div className="right"><span className="dim tiny">Turnaround</span><br /><b>30 Mins In-Store</b></div>
                    </div>
                    <Link to="/exchange" className="btn outline block stitch-btn-sub">INTERACTIVE VALUE ESTIMATOR →</Link>
                  </div>

                  <div className="stitch-cta-card">
                    <div className="stitch-cta-top">
                      <div className="stitch-cta-icon cyan">💵</div>
                      <span className="stitch-cta-subbadge">Instant Cash Settlement</span>
                    </div>
                    <h3>Instant Cash for Old Gear</h3>
                    <p className="muted small">Selling your used PS5, Xbox, Switch or old disc library? Upload photos, receive a guaranteed quote, and get paid via UPI on the spot.</p>
                    <div className="stitch-cta-metric">
                      <div><span className="dim tiny">Instant Payout</span><br /><b>UPI / Bank / Cash</b></div>
                      <div className="right"><span className="dim tiny">Doorstep Pickup</span><br /><b>Free in Indore</b></div>
                    </div>
                    <Link to="/sell" className="btn outline block stitch-btn-sub">GET AN INSTANT CASH QUOTE →</Link>
                  </div>

                  <div className="stitch-cta-card">
                    <div className="stitch-cta-top">
                      <div className="stitch-cta-icon green">🔧</div>
                      <span className="stitch-cta-subbadge">Diagnostic Lab & Chip-Level</span>
                    </div>
                    <h3>Expert Console Repair Lab</h3>
                    <p className="muted small">HDMI IC replacement, BLOD, power supply fixes, noisy fan de-dusting & liquid metal refresh with warranty by senior micro-technicians.</p>
                    <div className="stitch-cta-metric">
                      <div><span className="dim tiny">Warranty Period</span><br /><b>90 Days Lab Coverage</b></div>
                      <div className="right"><span className="dim tiny">Job Status</span><br /><b>Live Web Tracking</b></div>
                    </div>
                    <Link to="/repair" className="btn outline block stitch-btn-sub">BOOK DIAGNOSIS & TRACK LAB →</Link>
                  </div>
                </div>
              </section>
            );

          case "featured":
          case "new":
          case "collection":
            return (s.products || []).length > 0 && (
              <section key={s.id} className="stitch-section">
                <div className="section-head">
                  <div>
                    <span className="stitch-badge-label">{s.type === "new" ? "FRESH ARRIVALS" : "COMMUNITY PICKS"}</span>
                    <h2 className="stitch-sec-title">{s.title || (s.type === "new" ? "TRENDING DISCS & SEALED EDITIONS" : "FEATURED CONSOLES & HARDWARE")}</h2>
                  </div>
                  <Link to="/category/games" className="small bold grad-text">View All ({s.products.length}) →</Link>
                </div>
                <Grid items={s.products} />
              </section>
            );

          case "trust":
            return (
              <section key={s.id} className="stitch-section">
                <div className="stitch-trust-grid">
                  <div className="stitch-trust-card">
                    <div className="stitch-trust-icon">🛡️</div>
                    <div>
                      <b>1-Year Store Warranty</b>
                      <div className="small muted">Hassle-free coverage on all certified pre-owned & new hardware</div>
                    </div>
                  </div>
                  <div className="stitch-trust-card">
                    <div className="stitch-trust-icon">🔍</div>
                    <div>
                      <b>Doorstep Inspection</b>
                      <div className="small muted">Open-box physical check & test before payment across Indore</div>
                    </div>
                  </div>
                  <div className="stitch-trust-card">
                    <div className="stitch-trust-icon">⚡</div>
                    <div>
                      <b>100% Genuine OEM</b>
                      <div className="small muted">Authentic Indian retail stock with genuine serial numbers & tax bills</div>
                    </div>
                  </div>
                  <div className="stitch-trust-card">
                    <div className="stitch-trust-icon">🚀</div>
                    <div>
                      <b>Indore 2-Hour Express</b>
                      <div className="small muted">Super-fast local bike delivery direct from Novelty Market store</div>
                    </div>
                  </div>
                </div>
              </section>
            );

          case "testimonials":
            return (s.testimonials || []).length > 0 && (
              <section key={s.id} className="stitch-section">
                <div className="section-head">
                  <div>
                    <span className="stitch-badge-label">INDORE GAMING COMMUNITY</span>
                    <h2 className="stitch-sec-title">VERIFIED LOCAL REVIEWS</h2>
                  </div>
                  <div className="row nowrap" style={{ gap: 6 }}>
                    <span style={{ color: "#fbbf24" }}>★ ★ ★ ★ ★</span>
                    <span className="small bold">4.9 / 5.0</span>
                    <span className="tiny dim">(1,400+ reviews)</span>
                  </div>
                </div>

                <div className="grid g3">
                  {s.testimonials.map((t, i) => (
                    <div key={i} className="stitch-review-card">
                      <div className="stitch-review-stars">{"★".repeat(t.rating)}</div>
                      <p className="stitch-review-text">“{t.text}”</p>
                      <div className="stitch-reviewer">
                        <div className="stitch-avatar">{t.name ? t.name[0] : "G"}</div>
                        <div>
                          <div className="bold small">{t.name}</div>
                          <div className="tiny dim">{t.location || "Indore"} · Verified Buyer</div>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            );

          case "brands":
            return (s.brands || []).length > 0 && (
              <section key={s.id} className="stitch-section">
                <div className="section-head">
                  <h3 className="muted small bold" style={{ letterSpacing: "0.08em" }}>OFFICIAL BRAND PARTNERS & SUPPORTED ECOSYSTEMS</h3>
                </div>
                <div className="row" style={{ gap: 10 }}>
                  {s.brands.map((b) => (
                    <Link key={b.slug} to={`/search?brand=${b.slug}`} className="stitch-brand-pill">
                      {b.name}
                    </Link>
                  ))}
                </div>
              </section>
            );

          default:
            return null;
        }
      })}

      {/* Experience Lounge Banner (From Stitch Design) */}
      <section className="stitch-section stitch-lounge-banner">
        <div className="stitch-lounge-content">
          <span className="badge ok-pill">● STORE IS LIVE NOW (OPEN TODAY TILL 10 PM)</span>
          <h2>VISIT GAMEWALA EXPERIENCE LOUNGE</h2>
          <p className="muted small">
            Walk into our flagship store on MG Road (Opposite Novelty Market), test any console before purchasing, grab fresh discs, or watch our technicians inspect your repair on high-definition microscopes.
          </p>

          <div className="row stitch-lounge-stats">
            <div><span className="v">6</span><span className="l">Console Demo Pods</span></div>
            <div><span className="v">500+</span><span className="l">Discs in Stock</span></div>
            <div><span className="v">2</span><span className="l">Master Techs</span></div>
          </div>

          <div className="row mt" style={{ gap: 12 }}>
            <a href="https://maps.google.com" target="_blank" rel="noreferrer" className="btn primary stitch-btn-glow">
              GET GOOGLE MAPS DIRECTION →
            </a>
            {business?.phone && (
              <a href={`tel:${business.phone}`} className="btn ghost stitch-btn-outline">
                📞 CALL STORE ({business.phone})
              </a>
            )}
          </div>
        </div>

        <div className="stitch-lounge-map">
          {business?.map_embed_url ? (
            <iframe title="Shop Location" src={business.map_embed_url} style={{ width: "100%", height: "100%", border: 0, borderRadius: 16 }} loading="lazy" />
          ) : (
            <div className="stitch-map-placeholder">
              <b>GameWala Experience Lounge</b>
              <span className="small muted">Shop No. 1, Opp. Novelty Market, MG Road, Indore</span>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
