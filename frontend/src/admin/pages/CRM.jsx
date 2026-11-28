import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import ResourcePage from "../../components/ResourcePage";
import { Badge, Button, Empty, Input, PageHead, Select, Tabs, Textarea, useToast } from "../../components/ui";
import { get, patch, post, rows } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { dateTime, label, money } from "../../lib/format";

const LEAD_FIELDS = [
  { name: "name", label: "Name", required: true }, { name: "phone", label: "Mobile", required: true }, { name: "email", label: "Email", type: "email" },
  { name: "source", label: "Source", type: "select", options: ["walk_in", "website", "whatsapp", "call", "instagram", "referral", "other"], default: "walk_in" },
  { name: "stage", label: "Stage", type: "select", options: ["new", "contacted", "interested", "negotiation", "won", "lost"], default: "new" },
  { name: "interest", label: "Interested in", full: true }, { name: "expected_value", label: "Expected value ₹", type: "number", default: 0 },
  { name: "owner", label: "Owner", type: "fk", fk: { url: "/staff-directory/", label: "name" } }, { name: "tags", label: "Tags", type: "multi", fk: { url: "/crm/tags/" } },
  { name: "lost_reason", label: "Lost reason", showIf: (v) => v.stage === "lost" }, { name: "notes", label: "Notes", type: "textarea" },
];

function Pipeline() {
  const toast = useToast();
  const { data, refetch } = useQuery({ queryKey: ["pipeline"], queryFn: () => get("/crm/leads/pipeline/") });
  const drag = useRef(null);
  return (
    <div style={{ display: "grid", gridAutoFlow: "column", gridAutoColumns: "minmax(240px, 1fr)", gap: 12, overflowX: "auto", paddingBottom: 8 }}>
      {(data || []).map((col) => (
        <div key={col.stage} className="card" style={{ padding: 10, minHeight: 300 }} onDragOver={(e) => e.preventDefault()}
          onDrop={async () => { if (!drag.current) return; try { await patch(`/crm/leads/${drag.current}/`, { stage: col.stage }); refetch(); } catch (e) { toast(e.message, "bad"); } drag.current = null; }}>
          <div className="row between" style={{ marginBottom: 8 }}><b>{col.label}</b><Badge status={col.stage}>{col.count}</Badge></div>
          <div className="stack tight">
            {col.items.map((l) => (
              <div key={l.id} draggable onDragStart={() => (drag.current = l.id)} className="card" style={{ padding: 10, cursor: "grab", background: "var(--panel2)" }}>
                <b>{l.name}</b><div className="small muted">{l.interest}</div>
                <div className="row between small"><span>{l.phone}</span><span>{money(l.expected_value)}</span></div>
                {l.next_follow_up && <div className="tiny dim">Next: {dateTime(l.next_follow_up)}</div>}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

export default function CRM() {
  const [sp] = useSearchParams();
  const [tab, setTab] = useState(sp.get("new") ? "leads" : "pipeline");
  return (
    <div>
      <PageHead title="CRM" sub="Leads, follow-ups and segments" />
      <Tabs value={tab} onChange={setTab} tabs={[["pipeline", "Pipeline"], ["leads", "Leads"], ["followups", "Follow-ups"], ["segments", "Segments"], ["tags", "Tags"]]} />
      {tab === "pipeline" && <Pipeline />}
      {tab === "leads" && <ResourcePage cfg={{ title: "Leads", module: "crm", endpoint: "/crm/leads/", singular: "lead", createLabel: "Add lead", fields: LEAD_FIELDS,
        columns: [{ key: "name", label: "Name" }, { key: "phone", label: "Mobile" }, { key: "interest", label: "Interest" }, { key: "stage", label: "Stage", badge: true },
          { key: "source", label: "Source", badge: true }, { key: "owner_name", label: "Owner" }, { key: "expected_value", label: "Value", money: true }, { key: "next_follow_up", label: "Next follow-up", datetime: true }],
        filters: [{ name: "stage", label: "Stage", options: ["new", "contacted", "interested", "negotiation", "won", "lost"] }, { name: "source", label: "Source", options: ["walk_in", "website", "whatsapp", "call", "instagram", "referral", "other"] }],
        rowActions: (r, { toast, qc }) => !r.customer && <Button size="sm" onClick={async () => { await post(`/crm/leads/${r.id}/convert/`, { won: true }); toast("Converted to customer"); qc.invalidateQueries({ queryKey: ["/crm/leads/"] }); }}>Convert</Button>,
      }} />}
      {tab === "followups" && <ResourcePage cfg={{ title: "Follow-ups", module: "crm", endpoint: "/crm/follow-ups/", singular: "follow-up", createLabel: "Add follow-up", params: { status: "open" },
        columns: [{ key: "due_at", label: "Due", datetime: true, sort: true }, { key: "title", label: "Task" }, { key: "lead_name", label: "Lead" }, { key: "customer_name", label: "Customer" }, { key: "assigned_name", label: "Assigned to" }, { key: "status", label: "Status", badge: true }],
        rowActions: (r, { toast, qc }) => r.status === "open" && <Button size="sm" variant="ok" onClick={async () => { await post(`/crm/follow-ups/${r.id}/done/`, {}); toast("Done"); qc.invalidateQueries({ queryKey: ["/crm/follow-ups/"] }); }}>Done</Button>,
        fields: [{ name: "title", label: "Task", required: true, full: true }, { name: "due_at", label: "Due", type: "datetime", required: true },
          { name: "assigned_to", label: "Assign to", type: "fk", fk: { url: "/staff-directory/", label: "name" } }, { name: "lead", label: "Lead", type: "fk", fk: { url: "/crm/leads/" } },
          { name: "customer", label: "Customer", type: "fk", fk: { url: "/customers/", label: (c) => `${c.name || "—"} ${c.phone}` } }, { name: "note", label: "Note", type: "textarea" }] }} />}
      {tab === "segments" && <Segments />}
      {tab === "tags" && <ResourcePage cfg={{ title: "Tags", module: "crm", endpoint: "/crm/tags/", singular: "tag", export: false, columns: [{ key: "name", label: "Tag" }, { key: "color", label: "Colour" }],
        fields: [{ name: "name", label: "Name", required: true }, { name: "color", label: "Colour", type: "select", options: ["violet", "blue", "green", "amber", "red"] }] }} />}
    </div>
  );
}

export function Segments() {
  const { data: segs } = useQuery({ queryKey: ["segments"], queryFn: () => get("/crm/segments/") });
  const [code, setCode] = useState("all");
  const [param, setParam] = useState("");
  const seg = (segs || []).find((s) => s.code === code);
  const { data } = useQuery({ queryKey: ["seg", code, param], queryFn: () => get("/crm/segments/", { code, ...(seg?.param ? { [seg.param]: param } : {}) }) });
  return (
    <div className="card stack">
      <div className="row"><Select value={code} onChange={(e) => setCode(e.target.value)} options={(segs || []).map((s) => [s.code, s.label])} />
        {seg?.param && <Input placeholder={seg.param} value={param} onChange={(e) => setParam(e.target.value)} />}</div>
      <h2>{data?.count ?? "…"} customers</h2>
      {(data?.sample || []).map((c) => <Link key={c.id} to={`/admin/customers/${c.id}`} className="small">{c.name || "—"} · {c.phone}</Link>)}
      <div className="small muted">Use segments when creating WhatsApp campaigns.</div>
    </div>
  );
}

export function WhatsApp() {
  const [tab, setTab] = useState("inbox");
  return (
    <div>
      <PageHead title="WhatsApp" sub="Meta WhatsApp Cloud API – inbox, templates and campaigns" />
      <Tabs value={tab} onChange={setTab} tabs={[["inbox", "Inbox"], ["campaigns", "Campaigns"], ["templates", "Templates"], ["quick", "Quick replies"]]} />
      {tab === "inbox" && <Inbox />}
      {tab === "campaigns" && <Campaigns />}
      {tab === "templates" && <ResourcePage cfg={{ title: "Message templates", module: "whatsapp", endpoint: "/whatsapp/templates/", singular: "template",
        sub: "Submit to Meta for approval, then Sync to update the status.",
        toolbar: <Button icon="refresh" onClick={async () => { await post("/whatsapp/templates/sync/"); window.location.reload(); }}>Sync status</Button>,
        columns: [{ key: "name", label: "Name", render: (r) => <span className="mono">{r.name}</span> }, { key: "category", label: "Category", badge: true }, { key: "language", label: "Lang" },
          { key: "body", label: "Body", render: (r) => <span className="small">{r.body.slice(0, 90)}</span> }, { key: "status", label: "Status", badge: true }],
        rowActions: (r, { toast, qc }) => ["draft", "rejected"].includes(r.status) && <Button size="sm" onClick={async () => { try { await post(`/whatsapp/templates/${r.id}/submit/`); toast("Submitted to Meta"); qc.invalidateQueries({ queryKey: ["/whatsapp/templates/"] }); } catch (e) { toast(e.message, "bad"); } }}>Submit</Button>,
        fields: [{ name: "name", label: "Name (lowercase_underscore)", required: true }, { name: "language", label: "Language code", default: "en" },
          { name: "category", label: "Category", type: "select", options: ["MARKETING", "UTILITY", "AUTHENTICATION"], default: "MARKETING" }, { name: "header_text", label: "Header (optional)" },
          { name: "body", label: "Body – use {{1}}, {{2}}", type: "textarea", required: true }, { name: "footer", label: "Footer" },
          { name: "example_values", label: 'Example values JSON ["Rahul"]', type: "json", default: [] },
          { name: "variable_mapping", label: 'Customer fields for variables JSON ["name"]', type: "json", default: [] }, { name: "buttons", label: "Buttons JSON", type: "json", default: [] }] }} />}
      {tab === "quick" && <ResourcePage cfg={{ title: "Quick replies", module: "whatsapp", endpoint: "/whatsapp/quick-replies/", singular: "quick reply", export: false,
        columns: [{ key: "title", label: "Title" }, { key: "text", label: "Text" }], fields: [{ name: "title", label: "Title", required: true }, { name: "text", label: "Text", type: "textarea", required: true }] }} />}
    </div>
  );
}

function Campaigns() {
  return <ResourcePage cfg={{ title: "Campaigns", module: "whatsapp", endpoint: "/whatsapp/campaigns/", singular: "campaign", createLabel: "New campaign",
    sub: "Only opted-in customers receive messages; others are skipped automatically.",
    columns: [{ key: "name", label: "Campaign" }, { key: "template_name", label: "Template" }, { key: "segment", label: "Audience", render: (r) => label(r.segment) },
      { key: "status", label: "Status", badge: true }, { key: "total", label: "Total" }, { key: "sent", label: "Sent" }, { key: "delivered", label: "Delivered" }, { key: "read", label: "Read" }, { key: "failed", label: "Failed" }, { key: "skipped", label: "Skipped" }],
    rowActions: (r, { toast, qc }) => <>
      {r.status === "draft" && <Button size="sm" variant="primary" onClick={async () => { try { await post(`/whatsapp/campaigns/${r.id}/launch/`); toast("Launched"); } catch (e) { toast(e.message, "bad"); } qc.invalidateQueries({ queryKey: ["/whatsapp/campaigns/"] }); }}>Launch</Button>}
      {["running", "scheduled"].includes(r.status) && <Button size="sm" onClick={async () => { await post(`/whatsapp/campaigns/${r.id}/run-now/`); qc.invalidateQueries({ queryKey: ["/whatsapp/campaigns/"] }); }}>Send next batch</Button>}
      {r.failed > 0 && <Button size="sm" onClick={async () => { await post(`/whatsapp/campaigns/${r.id}/retry-failed/`); toast("Failed recipients re-queued"); qc.invalidateQueries({ queryKey: ["/whatsapp/campaigns/"] }); }}>Retry failed</Button>}
    </>,
    fields: [{ name: "name", label: "Name", required: true }, { name: "template", label: "Approved template", type: "fk", required: true, fk: { url: "/whatsapp/templates/", params: { status: "approved" } } },
      { name: "segment", label: "Audience", type: "select", default: "opted_in", options: [["all", "All customers"], ["opted_in", "WhatsApp opted-in"], ["bought_platform", "Bought a platform"], ["bought_category", "Bought from category"], ["repair_customers", "Repair customers"], ["inactive_90", "Inactive 90 days"], ["tag", "Has tag"], ["city", "City"], ["birthday_month", "Birthday this month"], ["business", "Business customers"]] },
      { name: "segment_params", label: 'Segment value JSON e.g. {"platform":"PS5"} / {"tag":"VIP"}', type: "json", default: {} },
      { name: "scheduled_at", label: "Schedule (empty = send on launch)", type: "datetime" }, { name: "throttle_per_minute", label: "Messages per minute", type: "number", default: 30 }] }} />;
}

function Inbox() {
  const [sp] = useSearchParams();
  const toast = useToast();
  const qc = useQueryClient();
  const { can } = useAuth();
  const [q, setQ] = useState("");
  const [active, setActive] = useState(sp.get("c") ? Number(sp.get("c")) : null);
  const [text, setText] = useState("");
  const [tpl, setTpl] = useState("");
  const [newPhone, setNewPhone] = useState("");
  const endRef = useRef(null);
  const { data: convs } = useQuery({ queryKey: ["convs", q], queryFn: () => get("/whatsapp/conversations/", { search: q, page_size: 50 }), refetchInterval: 15e3 });
  const { data: msgs, refetch } = useQuery({ queryKey: ["msgs", active], enabled: !!active, queryFn: () => get(`/whatsapp/conversations/${active}/messages/`), refetchInterval: 8e3 });
  const { data: quick } = useQuery({ queryKey: ["quick"], queryFn: () => get("/whatsapp/quick-replies/") });
  const { data: tpls } = useQuery({ queryKey: ["tpl-approved"], queryFn: () => get("/whatsapp/templates/", { status: "approved" }) });
  const conv = rows(convs).find((c) => c.id === active);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs]);
  const send = async (body) => {
    try {
      await post(`/whatsapp/conversations/${active}/send/`, body);
      setText("");
      refetch();
      qc.invalidateQueries({ queryKey: ["convs"] });
    } catch (e) {
      toast(e.message, "bad");
    }
  };
  return (
    <div className="card flat chat">
      <div className="list">
        <div className="toolbar"><input className="input" placeholder="Search chats" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        {can("whatsapp", "add") && <div className="toolbar"><input className="input" placeholder="New chat: mobile" value={newPhone} onChange={(e) => setNewPhone(e.target.value)} />
          <Button size="sm" onClick={async () => { try { const c = await post("/whatsapp/conversations/start/", { phone: newPhone }); setActive(c.id); setNewPhone(""); qc.invalidateQueries({ queryKey: ["convs"] }); } catch (e) { toast(e.message, "bad"); } }}>Start</Button></div>}
        {rows(convs).map((c) => (
          <button key={c.id} onClick={() => setActive(c.id)} className="row between" style={{ width: "100%", padding: "10px 14px", border: 0, borderBottom: "1px solid var(--line)", background: c.id === active ? "var(--acc-soft)" : "transparent", cursor: "pointer", textAlign: "left" }}>
            <div className="grow"><b>{c.customer_name || c.name || c.phone}</b><div className="small muted ellipsis">{c.last_message}</div></div>
            <div className="stack tight" style={{ alignItems: "flex-end" }}>{c.unread > 0 && <Badge status="info">{c.unread}</Badge>}<span className="tiny dim">{dateTime(c.last_message_at)}</span></div>
          </button>
        ))}
        {!rows(convs).length && <Empty icon="chat" title="No conversations yet" />}
      </div>
      <div style={{ display: "flex", flexDirection: "column", minHeight: 0 }}>
        {!conv ? <Empty icon="chat" title="Select a conversation" /> : (
          <>
            <div className="card-head">
              <div><b>{conv.customer_name || conv.name || conv.phone}</b> <span className="small muted">+91 {conv.phone}</span> {conv.in_session ? <Badge status="ok">24h window open</Badge> : <Badge status="warn">Template only</Badge>} {!conv.opted_in && <Badge status="bad">Not opted-in</Badge>}</div>
              <div className="row">{conv.customer && <Link className="btn sm" to={`/admin/customers/${conv.customer}`}>Customer 360</Link>}
                <Button size="sm" variant="ghost" onClick={async () => { await post(`/whatsapp/conversations/${active}/simulate-inbound/`, { text: "Hi, is this available?" }).catch((e) => toast(e.message, "bad")); refetch(); }}>Simulate reply (mock)</Button></div>
            </div>
            <div className="msgs grow">
              {(msgs || []).map((m) => (
                <div key={m.id} className={`bubble ${m.note ? "note" : m.direction === "out" ? "out" : ""}`}>
                  {m.note && <b className="small">Internal note · </b>}{m.body}
                  <div className="tiny dim">{dateTime(m.at)} {m.by && `· ${m.by}`} {m.direction === "out" && !m.note && `· ${m.status}`} {m.error && <span style={{ color: "var(--bad)" }}>{m.error}</span>}</div>
                </div>
              ))}
              <div ref={endRef} />
            </div>
            <div className="toolbar" style={{ borderTop: "1px solid var(--line)", borderBottom: 0 }}>
              <select className="input" style={{ maxWidth: 150 }} value="" onChange={(e) => setText(e.target.value)}><option value="">Quick reply…</option>{rows(quick).map((r) => <option key={r.id} value={r.text}>{r.title}</option>)}</select>
              <Textarea value={text} onChange={(e) => setText(e.target.value)} placeholder={conv.in_session ? "Type a message" : "Outside 24h – send a template"} rows={1} style={{ minHeight: 40, flex: 1 }}
                onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); if (text.trim()) send({ text }); } }} />
              <Button variant="primary" onClick={() => text.trim() && send({ text })}>Send</Button>
              <Button onClick={async () => { if (!text.trim()) return; await post(`/whatsapp/conversations/${active}/note/`, { text }); setText(""); refetch(); }}>Note</Button>
              <select className="input" style={{ maxWidth: 170 }} value={tpl} onChange={(e) => setTpl(e.target.value)}><option value="">Template…</option>{rows(tpls).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select>
              {tpl && <Button onClick={() => { const params = (prompt("Variables, comma separated (e.g. Rahul)") || "").split(",").map((x) => x.trim()).filter(Boolean); send({ template: Number(tpl), params }); setTpl(""); }}>Send template</Button>}
            </div>
          </>
        )}
      </div>
    </div>
  );
}