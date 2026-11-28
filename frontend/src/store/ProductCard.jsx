import { useState } from "react";
import { Link } from "react-router-dom";
import { useCart } from "../lib/cart";
import { money } from "../lib/format";
import { useT } from "../lib/i18n";
import { Badge, useToast } from "../components/ui";
import Icon from "../components/Icon";

export function ProductImage({ src, name, platform }) {
  const [failed, setFailed] = useState(false);
  if (src && !failed) return <img src={src} alt={name} loading="lazy" decoding="async" onError={() => setFailed(true)} />;
  return <div className="cat-art">{platform || name?.split(" ")[0]}</div>;
}

export default function ProductCard({ p }) {
  const { add } = useCart();
  const { t } = useT();
  const toast = useToast();
  return (
    <div className="pcard">
      <Link to={`/product/${p.slug}`} className="img" aria-label={p.name}><ProductImage src={p.image} name={p.name} platform={p.platform} /></Link>
      <div className="tags">
        {p.discount_percent > 0 && <Badge status="ok">{p.discount_percent}% off</Badge>}
        {p.condition !== "new" && <Badge status="info">{p.condition === "preowned" ? "Pre-owned" : "Refurbished"}</Badge>}
      </div>
      <div className="info">
        <span className="tiny dim">{p.platform || p.category}</span>
        <Link to={`/product/${p.slug}`} className="name">{p.name}</Link>
        <div className="row" style={{ gap: 6, marginTop: "auto" }}>
          <span className="price">{money(p.price)}</span>
          {Number(p.mrp) > Number(p.price) && <span className="mrp">{money(p.mrp)}</span>}
        </div>
        {Number(p.avg_rating) > 0 && <span className="tiny muted"><Icon name="star" size={12} /> {Number(p.avg_rating).toFixed(1)} ({p.review_count})</span>}
        {p.in_stock ? (
          <button className="btn sm" onClick={() => { add(p); toast(`${p.name} added to cart`); }}><Icon name="cart" size={15} />{t("addToCart")}</button>
        ) : <span className="badge bad" style={{ justifyContent: "center" }}>{t("outOfStock")}</span>}
      </div>
    </div>
  );
}

export function Grid({ items }) {
  return <div className="pgrid">{items.map((p) => <ProductCard key={p.id} p={p} />)}</div>;
}

export function Row({ items }) {
  return <div className="hscroll">{items.map((p) => <ProductCard key={p.id} p={p} />)}</div>;
}