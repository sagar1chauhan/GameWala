import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge, Loading, PageHead, Stat } from "../../components/ui";
import { get } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { label, money } from "../../lib/format";

export default function Dashboard() {
  const { user } = useAuth();
  const { data, isLoading } = useQuery({ queryKey: ["dashboard"], queryFn: () => get("/dashboard/"), refetchInterval: 120e3 });
  if (isLoading) return <Loading rows={10} />;
  const d = data || {};
  const approvals = Object.entries(d.approvals || {}).filter(([, n]) => n > 0);
  return (
    <div>
      <PageHead title={`Hello, ${user?.name?.split(" ")[0] || ""}`} sub={`${user?.role?.name || ""} · ${new Date().toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" })}`} />
      <div className="grid g4">
        {d.sales && <Stat label="Sales today" value={money(d.sales.today)} sub={`${d.sales.bills_today} bills`} icon="bill" />}
        {d.sales && <Stat label="Sales this month" value={money(d.sales.month)} sub={`Dues ${money(d.sales.dues)}`} icon="chart" />}
        {d.orders && <Stat label="Online orders pending" value={d.orders.pending} sub={`${d.orders.payment_verification} payments to verify`} icon="cart" />}
        {d.repairs && <Stat label="Active repairs" value={d.repairs.active} sub={`${d.repairs.completed_month} completed this month`} icon="wrench" />}
        {d.customers && <Stat label="Customers" value={d.customers.total} sub={`${d.customers.pending_profiles} profiles pending`} icon="users" />}
        {d.attendance_today && <Stat label="Present today" value={`${d.attendance_today.present}/${d.attendance_today.staff}`} sub={`${d.attendance_today.late} late · ${d.attendance_today.on_leave} on leave`} icon="fingerprint" />}
        {d.low_stock && <Stat label="Low stock items" value={d.low_stock.count} icon="box" />}
        {d.returns && <Stat label="Open returns" value={d.returns.open} icon="undo" />}
      </div>
      <div className="grid g3 mt" style={{ gridTemplateColumns: d.sales ? "2fr 1fr" : "1fr" }}>
        {d.sales && (
          <div className="card">
            <h3>Sales – last 30 days</h3>
            <div style={{ height: 260 }}>
              <ResponsiveContainer>
                <AreaChart data={(d.sales.trend || []).map((r) => ({ ...r, total: Number(r.total) }))}>
                  <defs><linearGradient id="g1" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#8b5cf6" stopOpacity={0.5} /><stop offset="1" stopColor="#8b5cf6" stopOpacity={0} /></linearGradient></defs>
                  <CartesianGrid stroke="var(--line)" vertical={false} />
                  <XAxis dataKey="date" tick={{ fill: "var(--dim)", fontSize: 11 }} tickFormatter={(v) => v.slice(5)} />
                  <YAxis tick={{ fill: "var(--dim)", fontSize: 11 }} tickFormatter={(v) => `${Math.round(v / 1000)}k`} />
                  <Tooltip contentStyle={{ background: "var(--panel)", border: "1px solid var(--line2)", borderRadius: 10 }} formatter={(v) => money(v)} />
                  <Area dataKey="total" stroke="#8b5cf6" fill="url(#g1)" strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
            <div className="row small muted">Collected today: {Object.entries(d.sales.collection_today || {}).map(([k, v]) => `${k.toUpperCase()} ${money(v)}`).join(" · ") || "nothing yet"}</div>
          </div>
        )}
        <div className="card">
          <h3>Pending approvals</h3>
          {approvals.length ? approvals.map(([k, n]) => (
            <Link key={k} to={{ "Leave requests": "/admin/hr/leaves", "Attendance corrections": "/admin/hr/attendance?tab=corrections", "Exchange requests": "/admin/exchanges", "Sell-to-us requests": "/admin/sell-requests", "Return requests": "/admin/returns" }[k] || "/admin"}
              className="row between" style={{ padding: "8px 0", borderBottom: "1px solid var(--line)" }}>
              <span>{k}</span><Badge status="pending">{n}</Badge>
            </Link>
          )) : <div className="muted small">Nothing waiting for you.</div>}
        </div>
      </div>
      <div className="grid g2 mt">
        {d.repairs && (
          <div className="card">
            <h3>Repairs by status</h3>
            <div style={{ height: 240 }}>
              <ResponsiveContainer>
                <BarChart data={(d.repairs.by_status || []).map((r) => ({ name: label(r.status), n: r.n }))} layout="vertical" margin={{ left: 40 }}>
                  <XAxis type="number" hide /><YAxis type="category" dataKey="name" width={130} tick={{ fill: "var(--muted)", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "var(--panel)", border: "1px solid var(--line2)", borderRadius: 10 }} />
                  <Bar dataKey="n" fill="#22d3ee" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        )}
        {d.low_stock && (
          <div className="card">
            <div className="row between"><h3>Low stock</h3><Link className="small" to="/admin/products?low_stock=true">View all →</Link></div>
            {d.low_stock.items.map((p) => (
              <div key={p.id} className="row between" style={{ padding: "7px 0", borderBottom: "1px solid var(--line)" }}>
                <span className="ellipsis grow">{p.name}</span><Badge status={p.stock_qty > 0 ? "warn" : "bad"} tone={p.stock_qty > 0 ? "warn" : "bad"}>{p.stock_qty} left</Badge>
              </div>
            ))}
            {!d.low_stock.items.length && <div className="muted small">All products are well stocked.</div>}
          </div>
        )}
      </div>
    </div>
  );
}
