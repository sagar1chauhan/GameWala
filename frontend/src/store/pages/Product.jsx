import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import Icon from "../../components/Icon";
import { Badge, Button, Empty, Input, Skeleton, Textarea, useToast } from "../../components/ui";
import { get, post } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { pushRecent, recentIds, useCart } from "../../lib/cart";
import { date, money, validPin, warrantyText, weightText } from "../../lib/format";
import { useT } from "../../lib/i18n";
import { useSite, waLink } from "../../lib/site";
import { ProductImage, Row } from "../ProductCard";

function Gallery({ images, name, platform }) {
  const [i, setI] = useState(0);
  const [zoom, setZoom] = useState(null);
  const img = images[i];
  return (
    <div className="gallery">
      <div className="main-img" onMouseMove={(e) => { const r = e.currentTarget.getBoundingClientRect(); setZoom(`${((e.clientX - r.left) / r.width) * 100}% ${((e.clientY - r.top) / r.height) * 100}%`); }} onMouseLeave={() => setZoom(null)}>
        {img ? <img src={img.url} alt={img.alt || name} style={zoom ? { transform: "scale(1.8)", transformOrigin: zoom } : undefined} /> : <ProductImage name={name} platform={platform} />}
      </div>
      {images.length > 1 && <div className="thumbs">{images.map((im, k) => <button key={im.id} className={k === i ? "on" : ""} onClick={() => setI(k)} aria-label={`Image ${k + 1}`}><img src={im.thumb_url} alt="" /></button>)}</div>}
    </div>
  );
}

function PinCheck() {
  const { t } = useT();
  const [pin, setPin] = useState(() => { try { return localStorage.getItem("gw_pin") || ""; } catch { return ""; } });
  const [res, setRes] = useState(null);
  const check = async () => {
    if (!validPin(pin)) return setRes({ message: "Enter a valid 6 digit PIN code", serviceable: false });
    try { localStorage.setItem("gw_pin", pin); } catch { /* ignore */ }
    setRes(await get("/store/pin-check/", { pincode: pin }).catch(() => ({ message: "Could not check right now" })));
  };
  return (
    <div className="stack tight">
      <div className="row nowrap"><Input placeholder="PIN code" inputMode="numeric" maxLength={6} value={pin} onChange={(e) => setPin(e.target.value)} /><Button onClick={check}>{t("checkPin")}</Button></div>
      {res && <span className={`small ${res.serviceable ? "" : "muted"}`} style={{ color: res.serviceable ? "var(--ok)" : undefined }}>{res.message}</span>}
    </div>
  );
}

function Reviews({ p }) {
  const toast = useToast();
  const { user } = useAuth();
  const [f, setF] = useState({ rating: 5, title: "", body: "", name: user?.name || "" });
  const [open, setOpen] = useState(false);
  return (
    <section className="section">
      <div className="section-head"><h2>Reviews {p.review_count > 0 && <span className="muted small">★ {Number(p.avg_rating).toFixed(1)} · {p.review_count}</span>}</h2><Button size="sm" onClick={() => setOpen((o) => !o)}>Write a review</Button></div>
      {open && <div className="card stack mb">
        <div className="row">{[1, 2, 3, 4, 5].map((n) => <button key={n} className="btn ghost sm" style={{ color: n <= f.rating ? "#fbbf24" : "var(--dim)", fontSize: 20 }} onClick={() => setF({ ...f, rating: n })} aria-label={`${n} stars`}>★</button>)}</div>
        <div className="grid g2"><Input label="Your name" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} /><Input label="Title" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></div>
        <Textarea label="Review" value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} />
        <div><Button variant="primary" onClick={async () => { try { const r = await post(`/store/products/${p.slug}/reviews/`, f); toast(r.message); setOpen(false); } catch (e) { toast(e.message, "bad"); } }}>Submit</Button></div>
      </div>}
      {p.reviews.length ? <div className="grid g2">{p.reviews.map((r, i) => <div key={i} className="card"><div style={{ color: "#fbbf24" }}>{"★".repeat(r.rating)}</div><b>{r.title}</b><p className="small">{r.body}</p><div className="tiny dim">{r.name} · {date(r.created_at)} {r.verified_purchase && <Badge status="ok">Verified buyer</Badge>}</div></div>)}</div>
        : <div className="muted small">No reviews yet.</div>}
    </section>
  );
}

export default function Product() {
  const { slug } = useParams();
  const { t } = useT();
  const { add } = useCart();
  const { business } = useSite();
  const { user } = useAuth();
  const toast = useToast();
  const nav = useNavigate();
  const [qty, setQty] = useState(1);
  const [variant, setVariant] = useState(null);
  const { data: p, isLoading, error } = useQuery({ queryKey: ["product", slug], queryFn: () => get(`/store/products/${slug}/`) });
  const { data: rec } = useQuery({ queryKey: ["rec", slug], enabled: !!p, queryFn: () => get(`/store/products/${slug}/recommendations/`, { recent: recentIds().filter((x) => x !== p?.id).join(",") }) });
  useEffect(() => {
    if (p) {
      pushRecent(p.id);
      document.title = `${p.seo_title || p.name} | GameWala`;
      const m = document.querySelector('meta[name="description"]');
      if (m) m.setAttribute("content", p.seo_description || p.short_description || p.name);
    }
  }, [p]);
  if (isLoading) return <div className="pdp"><Skeleton h={480} /><div className="stack"><Skeleton h={40} /><Skeleton h={24} w="40%" /><Skeleton h={120} /></div></div>;
  if (error || !p) return <Empty title="Product not found"><Link to="/">Back to home</Link></Empty>;
  const v = p.variants.find((x) => x.id === variant);
  const price = v ? v.price : p.price;
  const mrp = v ? v.mrp : p.mrp;
  const stock = v ? v.stock_qty : p.stock_qty;
  // Specifications from admin; "Weight" is added from the product's weight field when the JSON has no weight row.
  const specs = Array.isArray(p.specifications) ? p.specifications.filter((r) => Array.isArray(r) && r.length >= 2) : [];
  if (weightText(p.weight_kg) && !specs.some((r) => /weight/i.test(String(r[0])))) specs.push(["Weight", weightText(p.weight_kg)]);
  const wishlist = async () => {
    if (!user?.is_customer) return nav(`/login?next=/product/${slug}`);
    await post("/portal/wishlist/", { product: p.id });
    toast("Added to wishlist");
  };
  const share = async () => {
    const url = window.location.href;
    if (navigator.share) navigator.share({ title: p.name, url }).catch(() => {});
    else { await navigator.clipboard?.writeText(url); toast("Link copied"); }
  };
  return (
    <div>
      <div className="crumbs mb"><Link to="/">Home</Link>{p.breadcrumbs.map((b) => <span key={b.slug}> / <Link to={`/category/${b.slug}`}>{b.name}</Link></span>)}</div>
      <div className="pdp">
        <Gallery images={p.images} name={p.name} platform={p.platform} />
        <div className="stack">
          <div className="row"><span className="badge acc">{p.platform || p.category}</span>{p.condition !== "new" && <Badge status="info">{p.condition === "preowned" ? "Pre-owned" : "Refurbished"}</Badge>}{p.brand && <span className="badge">{p.brand}</span>}</div>
          <h1>{p.name}</h1>
          {Number(p.avg_rating) > 0 && <div className="small" style={{ color: "#fbbf24" }}>★ {Number(p.avg_rating).toFixed(1)} <span className="muted">({p.review_count} reviews)</span></div>}
          <div className="row" style={{ alignItems: "baseline" }}><span className="price" style={{ fontSize: 30 }}>{money(price)}</span>{Number(mrp) > Number(price) && <><span className="mrp" style={{ fontSize: 16 }}>MRP {money(mrp)}</span><span className="off">{Math.round(((mrp - price) / mrp) * 100)}% off</span></>}</div>
          <div className="small muted">Inclusive of all taxes</div>
          {p.short_description && <p>{p.short_description}</p>}
          {p.variants.length > 0 && <div className="row">{p.variants.map((x) => <button key={x.id} className={`btn sm ${variant === x.id ? "primary" : ""}`} onClick={() => setVariant(variant === x.id ? null : x.id)}>{x.name}</button>)}</div>}
          <div className="row">
            {stock > 0 ? <Badge status="ok">{t("inStock")}{stock <= 3 ? ` – only ${stock} left` : ""}</Badge> : <Badge status="bad">{t("outOfStock")}</Badge>}
            {p.warranty_months > 0 && <span className="badge"><Icon name="shield" size={13} /> {warrantyText(p.warranty_months, p.warranty_unit)} warranty</span>}
          </div>
          {stock > 0 && <div className="row">
            <div className="qty"><button onClick={() => setQty(Math.max(1, qty - 1))} aria-label="Less">−</button><span>{qty}</span><button onClick={() => setQty(Math.min(stock, qty + 1))} aria-label="More">+</button></div>
            <Button variant="primary" size="lg" icon="cart" onClick={() => { add({ ...p, price }, qty, variant); toast("Added to cart"); }}>{t("addToCart")}</Button>
            <Button size="lg" onClick={() => { add({ ...p, price }, qty, variant); nav("/checkout"); }}>{t("buyNow")}</Button>
          </div>}
          <div className="row"><Button variant="ghost" icon="heart" onClick={wishlist}>Wishlist</Button><Button variant="ghost" icon="share" onClick={share}>Share</Button>
            {waLink(business.whatsapp_number, `Hi, I want to know about ${p.name}`) && <a className="btn ghost" href={waLink(business.whatsapp_number, `Hi, I want to know about ${p.name} (${window.location.href})`)} target="_blank" rel="noreferrer">Ask on WhatsApp</a>}</div>
          <div className="card"><PinCheck /></div>
          {specs.length > 0 && <table className="spec"><tbody>{specs.map((s, i) => <tr key={i}><td>{s[0]}</td><td>{s[1]}</td></tr>)}</tbody></table>}
        </div>
      </div>
      {p.description && <section className="section card"><h2>Description</h2><div style={{ whiteSpace: "pre-line" }}>{p.description}</div></section>}
      {rec?.accessories?.length > 0 && <section className="section"><h2>{t("accessories")} {p.platform}</h2><Row items={rec.accessories} /></section>}
      {rec?.bought_together?.length > 0 && <section className="section"><h2>{t("together")}</h2><Row items={rec.bought_together} /></section>}
      {rec?.similar?.length > 0 && <section className="section"><h2>{t("similar")}</h2><Row items={rec.similar} /></section>}
      <Reviews p={p} />
      {rec?.recently_viewed?.length > 0 && <section className="section"><h2>{t("recent")}</h2><Row items={rec.recently_viewed} /></section>}
    </div>
  );
}