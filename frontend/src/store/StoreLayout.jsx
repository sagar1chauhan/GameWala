import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Suspense, useEffect, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import Icon, { WhatsAppIcon } from "../components/Icon";
import { Loading } from "../components/ui";
import { get, post, rows } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useCart } from "../lib/cart";
import { dateTime, money } from "../lib/format";
import { useT } from "../lib/i18n";
import { useSite, waLink } from "../lib/site";
import { ThemePicker, useStoreThemes } from "../lib/theme";

/** Customer bell: order, repair, return, exchange and sell-to-us updates (copies of SMS / email / WhatsApp). */
function CustomerBell() {
  const { t } = useT();
  const nav = useNavigate();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const { data } = useQuery({ queryKey: ["my-notifs"], queryFn: () => get("/notifications/mine/"), refetchInterval: 60e3 });
  useEffect(() => {
    if (!open) return undefined;
    const close = (e) => { if (!e.target.closest?.(".cbell")) setOpen(false); };
    document.addEventListener("click", close);
    return () => document.removeEventListener("click", close);
  }, [open]);
  const readAll = async () => {
    await post("/notifications/mine/read/");
    qc.invalidateQueries({ queryKey: ["my-notifs"] });
  };
  const go = async (n) => {
    setOpen(false);
    if (!n.read) { await post("/notifications/mine/read/", { ids: [n.id] }); qc.invalidateQueries({ queryKey: ["my-notifs"] }); }
    if (n.link) nav(n.link);
  };
  const unread = data?.unread || 0;
  return (
    <div className="cbell" style={{ position: "relative" }}>
      <button className="btn ghost sm" onClick={() => setOpen((o) => !o)} aria-label={`${t("notifications")}${unread ? ` (${unread})` : ""}`} aria-expanded={open}>
        <Icon name="bell" size={17} />
        {unread > 0 && <span className="badge bad cbell-count">{unread > 9 ? "9+" : unread}</span>}
      </button>
      {open && (
        <div className="menu cbell-menu">
          <div className="row between" style={{ padding: "6px 8px" }}>
            <b>{t("notifications")}</b>
            {unread > 0 && <button type="button" className="btn ghost sm" style={{ width: "auto" }} onClick={readAll}>{t("allRead")}</button>}
          </div>
          {(data?.results || []).map((n) => (
            <button key={n.id} onClick={() => go(n)} className={n.read ? "cbell-item" : "cbell-item unread"}>
              <b style={{ fontSize: 13 }}>{n.title}</b>
              {n.body && <span className="small muted">{n.body}</span>}
              <span className="tiny dim">{dateTime(n.at)}</span>
            </button>
          ))}
          {!data?.results?.length && <div className="small muted" style={{ padding: 12 }}>{t("noNotifications")}</div>}
        </div>
      )}
    </div>
  );
}

export function WhatsAppFab({ text = "Hi GameWala, I need help" }) {
  const { business } = useSite();
  const href = waLink(business.whatsapp_number || business.phone, text);
  if (!href) return null;
  return <a className="wa-fab" href={href} target="_blank" rel="noreferrer" aria-label="Chat on WhatsApp"><WhatsAppIcon /></a>;
}

function Search() {
  const { t } = useT();
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const nav = useNavigate();
  const { data } = useQuery({ queryKey: ["suggest", q], enabled: q.trim().length >= 2, queryFn: () => get("/store/suggest/", { q }) });
  const go = (e) => {
    e.preventDefault();
    if (q.trim()) nav(`/search?q=${encodeURIComponent(q.trim())}`);
    setOpen(false);
  };
  return (
    <form className="ssearch" onSubmit={go} role="search">
      <Icon name="search" className="ic" />
      <input className="input" placeholder={t("search")} value={q} onChange={(e) => { setQ(e.target.value); setOpen(true); }} onBlur={() => setTimeout(() => setOpen(false), 200)} aria-label="Search products" />
      {open && data && (data.products.length > 0 || data.categories.length > 0) && (
        <div className="results">
          {data.categories.map((c) => <Link key={c.slug} to={`/category/${c.slug}`} className="sugg"><Icon name="tag" /> {c.name}</Link>)}
          {data.products.map((p) => (
            <Link key={p.id} to={`/product/${p.slug}`} className="sugg">
              {p.image ? <img src={p.image} alt="" /> : <span className="skel" style={{ width: 40, height: 40 }} />}
              <span className="grow ellipsis">{p.name}</span><b>{money(p.price)}</b>
            </Link>
          ))}
        </div>
      )}
    </form>
  );
}

export default function StoreLayout() {
  const { business, store } = useSite();
  const { count } = useCart();
  const { user } = useAuth();
  const { t, toggle } = useT();
  const loc = useLocation();
  const { data: cats } = useQuery({ queryKey: ["cat-tree"], queryFn: () => get("/store/categories/"), staleTime: 10 * 60e3 });
  const { data: pages } = useQuery({ queryKey: ["footer-pages"], queryFn: () => get("/store/pages/"), staleTime: 10 * 60e3 });
  useEffect(() => { window.scrollTo(0, 0); }, [loc.pathname]);
  const theme = useStoreThemes();
  const socials = business.socials || {};
  return (
    <div className="store">
      {store.announcement && <div className="announce">{store.announcement}</div>}
      <header className="shead">
        <div className="wrap">
          <div className="bar">
            <Link to="/" className="logo" aria-label="Home">
              {business.logo_url ? <img src={business.logo_url} alt={business.shop_name} /> : <><span className="mark">G</span><span className="grad-text hide-sm">{business.shop_name || "GameWala"}</span></>}
            </Link>
            <Search />
            <div className="row nowrap" style={{ gap: 4 }}>
              <ThemePicker {...theme} />
              <button className="btn ghost sm hide-sm" onClick={toggle} aria-label="Change language">{t("lang")}</button>
              <Link to="/track" className="btn ghost sm hide-sm"><Icon name="truck" size={16} />{t("track").split(" /")[0]}</Link>
              {user?.is_customer && <CustomerBell />}
              <Link to={user?.is_customer ? "/account" : "/login"} className="btn ghost sm" aria-label={t("account")}><Icon name="user" size={17} /><span className="hide-sm">{user?.is_customer ? t("account") : t("login")}</span></Link>
              <Link to="/cart" className="btn sm primary" aria-label={t("cart")}><Icon name="cart" size={17} />{count > 0 && <span>{count}</span>}</Link>
            </div>
          </div>
          <nav className="nav" aria-label="Categories">
            {rows(cats).filter((c) => c.show_in_menu).map((c) => (
              <div key={c.slug}>
                <Link to={`/category/${c.slug}`} className="top-link">{c.name}</Link>
                {c.children.length > 0 && <div className="mega">{c.children.map((k) => <Link key={k.slug} to={`/category/${k.slug}`}>{k.name}</Link>)}</div>}
              </div>
            ))}
            <div><Link to="/games" className="top-link">{t("gameLists")}</Link></div>
            <div><Link to="/repair" className="top-link">{t("repair")}</Link></div>
            <div><Link to="/exchange" className="top-link">{t("exchange")}</Link></div>
            <div><Link to="/sell" className="top-link">{t("sell")}</Link></div>
          </nav>
        </div>
      </header>
      <main className="wrap" style={{ paddingTop: 20, paddingBottom: 40, flex: 1 }}>
        <Suspense fallback={<Loading rows={8} />}><Outlet /></Suspense>
      </main>
      <footer className="sfoot">
        <div className="wrap">
          <div className="cols">
            <div>
              <div className="logo" style={{ marginBottom: 10 }}><span className="mark">G</span><span className="grad-text">{business.shop_name || "GameWala"}</span></div>
              <p className="muted small">{business.tagline}</p>
              <p className="small">{business.address_line1}, {business.address_line2}, {business.city}, {business.state} {business.pincode}</p>
              <p className="small"><a href={`tel:${business.phone}`} style={{ display: "inline" }}>📞 {business.phone}</a> · <a href={`mailto:${business.email}`} style={{ display: "inline" }}>{business.email}</a></p>
              <p className="small muted">{business.business_hours}</p>
            </div>
            <div><h4>Shop</h4>{rows(cats).slice(0, 7).map((c) => <Link key={c.slug} to={`/category/${c.slug}`}>{c.name}</Link>)}</div>
            <div><h4>Help</h4><Link to="/track">Track order / repair</Link><Link to="/repair">Book a repair</Link><Link to="/exchange">Upgrade / exchange</Link><Link to="/sell">Sell to us</Link><Link to="/faq">FAQ</Link><Link to="/contact">Contact us</Link>
              {(pages || []).map((p) => <Link key={p.slug} to={`/page/${p.slug}`}>{p.title}</Link>)}</div>
            <div><h4>Visit us</h4>{business.map_embed_url && <iframe title="Shop location" src={business.map_embed_url} style={{ width: "100%", height: 160, border: 0, borderRadius: 12 }} loading="lazy" referrerPolicy="no-referrer-when-downgrade" />}
              <div className="row mt">{Object.entries(socials).filter(([, v]) => v).map(([k, v]) => <a key={k} href={v} target="_blank" rel="noreferrer" className="badge" style={{ display: "inline-flex" }}>{k}</a>)}</div></div>
          </div>
          <div className="divider" />
          <div className="row between small dim"><span>© {new Date().getFullYear()} {business.shop_name || "GameWala"}. {business.footer_note}</span><Link to="/staff/login">Staff login</Link></div>
        </div>
      </footer>
      <WhatsAppFab />
    </div>
  );
}