import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Suspense, useEffect, useRef, useState } from "react";
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from "react-router-dom";
import Icon from "../components/Icon";
import { Button, Loading } from "../components/ui";
import { get, post } from "../lib/api";
import { useAuth } from "../lib/auth";
import { dateTime } from "../lib/format";
import { useSite } from "../lib/site";
import { NAV } from "./nav";

function useTheme() {
  const [theme, setTheme] = useState(() => {
    try {
      return localStorage.getItem("gw_theme") || "dark";
    } catch {
      return "dark";
    }
  });
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("gw_theme", theme);
    } catch {
      /* ignore */
    }
    return () => {
      document.documentElement.dataset.theme = "dark";
    };
  }, [theme]);
  return [theme, setTheme];
}

function GlobalSearch() {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const nav = useNavigate();
  const { can } = useAuth();
  const { data } = useQuery({
    queryKey: ["gsearch", q],
    enabled: q.trim().length >= 2,
    queryFn: async () => {
      const s = { search: q, page_size: 5 };
      const jobs = [];
      if (can("customers")) jobs.push(get("/customers/", s).then((d) => d.results.map((r) => ({ t: "Customer", label: `${r.name || "—"} · ${r.phone}`, to: `/admin/customers/${r.id}` }))));
      if (can("billing")) jobs.push(get("/billing/invoices/", s).then((d) => d.results.map((r) => ({ t: "Bill", label: `${r.number || "Draft"} · ${r.customer_name}`, to: `/admin/billing/${r.id}` }))));
      if (can("repairs")) jobs.push(get("/repairs/", s).then((d) => d.results.map((r) => ({ t: "Repair", label: `${r.job_no} · ${r.product_name}`, to: `/admin/repairs/${r.id}` }))));
      if (can("orders")) jobs.push(get("/orders/", s).then((d) => d.results.map((r) => ({ t: "Order", label: `${r.number} · ${r.name}`, to: `/admin/orders/${r.id}` }))));
      if (can("returns")) jobs.push(get("/returns/", s).then((d) => d.results.map((r) => ({ t: "Return", label: `${r.rma_no} · ${r.product_name}`, to: `/admin/returns/${r.id}` }))));
      const res = await Promise.allSettled(jobs);
      return res.flatMap((r) => (r.status === "fulfilled" ? r.value : []));
    },
  });
  useEffect(() => {
    const h = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "k") {
        e.preventDefault();
        document.getElementById("gsearch")?.focus();
      }
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, []);
  return (
    <div className="gsearch">
      <Icon name="search" size={16} style={{ position: "absolute", left: 11, top: 12, color: "var(--dim)" }} />
      <input id="gsearch" className="input" style={{ paddingLeft: 34 }} placeholder="Search customers, bills, repair IDs, orders… (Ctrl+K)" value={q}
        onChange={(e) => { setQ(e.target.value); setOpen(true); }} onBlur={() => setTimeout(() => setOpen(false), 200)} onFocus={() => setOpen(true)} />
      {open && q.trim().length >= 2 && (
        <div className="results">
          {(data || []).map((r, i) => (
            <a key={i} href={r.to} onMouseDown={(e) => { e.preventDefault(); nav(r.to); setOpen(false); setQ(""); }}>
              <span className="badge acc" style={{ marginRight: 8 }}>{r.t}</span>{r.label}
            </a>
          ))}
          {data && !data.length && <div className="small muted" style={{ padding: 12 }}>No matches</div>}
        </div>
      )}
    </div>
  );
}

function Bell() {
  const [open, setOpen] = useState(false);
  const qc = useQueryClient();
  const nav = useNavigate();
  const { data } = useQuery({ queryKey: ["my-notifs"], queryFn: () => get("/notifications/mine/"), refetchInterval: 60e3 });
  const readAll = async () => {
    await post("/notifications/mine/read/");
    qc.invalidateQueries({ queryKey: ["my-notifs"] });
  };
  return (
    <div style={{ position: "relative" }}>
      <Button variant="ghost" className="icon" icon="bell" aria-label="Notifications" onClick={() => setOpen((o) => !o)} />
      {data?.unread > 0 && <span className="badge bad" style={{ position: "absolute", top: -4, right: -6, padding: "0 6px" }}>{data.unread}</span>}
      {open && (
        <div className="menu" style={{ width: 340, maxHeight: 420, overflow: "auto" }}>
          <div className="row between" style={{ padding: "6px 8px" }}>
            <b>Notifications</b>
            <Button size="sm" variant="ghost" onClick={readAll}>Mark all read</Button>
          </div>
          {(data?.results || []).map((n) => (
            <button key={n.id} onClick={() => { setOpen(false); if (n.link) nav(n.link); }} style={{ opacity: n.read ? 0.6 : 1, flexDirection: "column", alignItems: "flex-start" }}>
              <b style={{ fontSize: 13 }}>{n.title}</b>
              {n.body && <span className="small muted">{n.body}</span>}
              <span className="tiny dim">{dateTime(n.at)}</span>
            </button>
          ))}
          {!data?.results?.length && <div className="small muted" style={{ padding: 12 }}>You are all caught up.</div>}
        </div>
      )}
    </div>
  );
}

function QuickCreate() {
  const [open, setOpen] = useState(false);
  const { can } = useAuth();
  const items = [
    ["/admin/billing/new", "New bill", "billing", "add"], ["/admin/customers/new", "New customer", "customers", "add"],
    ["/admin/repairs/new", "Repair intake", "repairs", "add"], ["/admin/returns/new", "Return", "returns", "add"],
    ["/admin/crm?new=1", "Lead", "crm", "add"], ["/admin/hr/leaves?apply=1", "Apply leave", null],
  ].filter(([, , m, a]) => !m || can(m, a));
  return (
    <div style={{ position: "relative" }}>
      <Button variant="primary" size="sm" icon="plus" onClick={() => setOpen((o) => !o)}><span className="hide-sm">Create</span></Button>
      {open && (
        <div className="menu" onMouseLeave={() => setOpen(false)}>
          {items.map(([to, label]) => <Link key={to} to={to} onClick={() => setOpen(false)}><Icon name="plus" size={15} />{label}</Link>)}
        </div>
      )}
    </div>
  );
}

export default function AdminLayout() {
  const { user, loading, can, logout } = useAuth();
  const { business } = useSite();
  const [theme, setTheme] = useTheme();
  const [collapsed, setCollapsed] = useState(false);
  const [mobile, setMobile] = useState(false);
  const [menu, setMenu] = useState(false);
  const loc = useLocation();
  const nav = useNavigate();
  const mainRef = useRef(null);
  useEffect(() => {
    setMobile(false);
  }, [loc.pathname]);

  if (loading) return <div className="center-page"><span className="spin" /></div>;
  if (!user || user.is_customer) return <Navigate to={`/staff/login?next=${encodeURIComponent(loc.pathname)}`} replace />;
  if (user.must_change_password && loc.pathname !== "/admin/profile") return <Navigate to="/admin/profile?force=1" replace />;

  const groups = NAV.map((g) => ({ ...g, items: g.items.filter((i) => i.always || can(i.module, i.action || "view")) })).filter((g) => g.items.length);

  return (
    <div className={`admin ${collapsed ? "collapsed" : ""} ${mobile ? "mobile-open" : ""}`}>
      <aside className="side" aria-label="Main navigation">
        <Link to="/admin" className="brand">
          {business.logo_url ? <img src={business.logo_url} alt="" style={{ height: 30 }} /> : <span className="logo"><span className="mark">G</span></span>}
          <span className="lbl grad-text">{business.shop_name || "GameWala"}</span>
        </Link>
        {groups.map((g) => (
          <div key={g.group || "main"}>
            {g.group && <div className="grp">{g.group}</div>}
            {g.items.map((i) => (
              <NavLink key={i.to} to={i.to} end={i.end} title={i.label}>
                <Icon name={i.icon} /> <span className="lbl">{i.label}</span>
              </NavLink>
            ))}
          </div>
        ))}
        <div className="grp">Store</div>
        <a href="/" target="_blank" rel="noreferrer"><Icon name="globe" /> <span className="lbl">View website</span></a>
      </aside>
      <div style={{ minWidth: 0 }}>
        <header className="top">
          <Button variant="ghost" className="icon show-sm" icon="menu" aria-label="Open menu" onClick={() => setMobile(true)} />
          <Button variant="ghost" className="icon hide-sm" icon="menu" aria-label="Collapse sidebar" onClick={() => setCollapsed((c) => !c)} />
          <GlobalSearch />
          <div className="row nowrap" style={{ marginLeft: "auto", gap: 6 }}>
            <QuickCreate />
            <Button variant="ghost" className="icon" icon={theme === "dark" ? "sun" : "moon"} aria-label="Toggle theme" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} />
            <Bell />
            <div style={{ position: "relative" }}>
              <Button variant="ghost" onClick={() => setMenu((m) => !m)}>
                <span className="badge acc">{(user.name || "U")[0]}</span><span className="hide-sm">{user.name}</span><Icon name="down" size={14} />
              </Button>
              {menu && (
                <div className="menu" onMouseLeave={() => setMenu(false)}>
                  <div style={{ padding: "6px 10px" }}><b>{user.name}</b><div className="small muted">{user.role?.name}</div></div>
                  <Link to="/admin/my" onClick={() => setMenu(false)}><Icon name="user" size={15} />My Panel</Link>
                  <Link to="/admin/profile" onClick={() => setMenu(false)}><Icon name="key" size={15} />Password & security</Link>
                  <button onClick={async () => { await logout(); nav("/staff/login"); }}><Icon name="logout" size={15} />Log out</button>
                </div>
              )}
            </div>
          </div>
        </header>
        {mobile && <div className="overlay" style={{ zIndex: 45 }} onClick={() => setMobile(false)} />}
        <main className="main" ref={mainRef}>
          <Suspense fallback={<Loading rows={8} />}>
            <Outlet />
          </Suspense>
        </main>
      </div>
    </div>
  );
}
