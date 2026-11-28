import { createContext, forwardRef, useCallback, useContext, useEffect, useRef, useState } from "react";
import { label as lbl } from "../lib/format";
import Icon from "./Icon";

/* ---------------- toast */
const ToastCtx = createContext(() => {});
export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const push = useCallback((text, kind = "ok") => {
    const id = Math.random();
    setItems((s) => [...s, { id, text, kind }]);
    setTimeout(() => setItems((s) => s.filter((t) => t.id !== id)), kind === "bad" ? 6000 : 3500);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className={`toast ${t.kind}`}>{t.text}</div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}
export const useToast = () => useContext(ToastCtx);

/* ---------------- basic controls */
export function Button({ children, variant = "", size = "", icon, loading, className = "", ...rest }) {
  return (
    <button type="button" className={`btn ${variant} ${size} ${className}`} disabled={loading || rest.disabled} {...rest}>
      {loading ? <span className="spin" /> : icon ? <Icon name={icon} size={size === "sm" ? 15 : 17} /> : null}
      {children}
    </button>
  );
}

export function Field({ label, error, hint, children, required }) {
  return (
    <div className="field">
      {label && (
        <label>
          {label}
          {required && <span style={{ color: "var(--bad)" }}> *</span>}
        </label>
      )}
      {children}
      {error ? <div className="err">{error}</div> : hint ? <div className="hint">{hint}</div> : null}
    </div>
  );
}

export const Input = forwardRef(function Input({ label, error, hint, required, className = "", ...rest }, ref) {
  const el = <input ref={ref} className={`input ${error ? "bad" : ""} ${className}`} aria-invalid={!!error} required={required} {...rest} />;
  return label ? <Field label={label} error={error} hint={hint} required={required}>{el}</Field> : el;
});

export function Textarea({ label, error, hint, required, ...rest }) {
  const el = <textarea className={`input ${error ? "bad" : ""}`} required={required} {...rest} />;
  return label ? <Field label={label} error={error} hint={hint} required={required}>{el}</Field> : el;
}

export function Select({ label, error, hint, options = [], placeholder, required, ...rest }) {
  const el = (
    <select className={`input ${error ? "bad" : ""}`} required={required} {...rest}>
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {options.map((o) => {
        const [v, t] = Array.isArray(o) ? o : typeof o === "object" ? [o.value, o.label] : [o, lbl(o)];
        return (
          <option key={String(v)} value={v}>
            {t}
          </option>
        );
      })}
    </select>
  );
  return label ? <Field label={label} error={error} hint={hint} required={required}>{el}</Field> : el;
}

export function Check({ label, checked, onChange, ...rest }) {
  return (
    <label className="check">
      <input type="checkbox" checked={!!checked} onChange={(e) => onChange?.(e.target.checked)} {...rest} />
      <span>{label}</span>
    </label>
  );
}

export function Seg({ value, onChange, options }) {
  return (
    <div className="seg" role="tablist">
      {options.map(([v, t]) => (
        <button key={v} type="button" className={value === v ? "on" : ""} onClick={() => onChange(v)} role="tab" aria-selected={value === v}>
          {t}
        </button>
      ))}
    </div>
  );
}

/* ---------------- status badges (consistent colours everywhere) */
const TONE = {
  ok: ["paid", "completed", "delivered", "approved", "present", "final", "active", "sent", "read", "profile_completed", "won", "in_warranty",
    "accepted", "item_received", "ready_for_pickup", "ready_for_delivery", "repair_completed", "locked", "ok", "mock", "booked", "estimate_approved", "done", "open"],
  warn: ["pending", "partial", "pending_payment", "submitted", "profile_pending", "inspection_pending", "waiting_parts", "half_day", "draft",
    "offer_sent", "estimate_sent", "requested", "under_review", "under_evaluation", "review", "awaiting_confirmation", "queued", "negotiation", "late", "inspection"],
  bad: ["cancelled", "rejected", "failed", "absent", "unpaid", "expired", "lost", "rto", "error", "refunded"],
  info: ["in_repair", "shipped", "in_transit", "out_for_delivery", "placed", "confirmed", "packed", "leave", "pickup_scheduled", "picked_up",
    "quality_check", "received", "product_received", "refund_processing", "contacted", "interested", "old_device_received", "scheduled", "running", "delivered_"],
  acc: ["holiday", "weekly_off", "gst", "new", "live"],
};
export function Badge({ status, children, tone }) {
  const s = (status || "").toString().toLowerCase();
  const t = tone || Object.keys(TONE).find((k) => TONE[k].includes(s)) || "";
  return <span className={`badge ${t}`}>{children || lbl(s)}</span>;
}

/* ---------------- overlays */
export function Modal({ open, onClose, title, children, footer, wide }) {
  useEsc(open, onClose);
  if (!open) return null;
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div className={`modal ${wide ? "wide" : ""}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="card-head">
          <h3 style={{ margin: 0 }}>{title}</h3>
          <Button variant="ghost" size="sm" icon="x" className="icon" aria-label="Close" onClick={onClose} />
        </div>
        <div className="body">{children}</div>
        {footer && <div className="foot">{footer}</div>}
      </div>
    </div>
  );
}

export function Drawer({ open, onClose, title, children, footer }) {
  useEsc(open, onClose);
  if (!open) return null;
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <aside className="drawer" role="dialog" aria-modal="true" aria-label={title}>
        <div className="card-head">
          <h3 style={{ margin: 0 }}>{title}</h3>
          <Button variant="ghost" size="sm" icon="x" className="icon" aria-label="Close" onClick={onClose} />
        </div>
        <div className="body">{children}</div>
        {footer && <div className="foot">{footer}</div>}
      </aside>
    </div>
  );
}

function useEsc(open, onClose) {
  useEffect(() => {
    if (!open) return undefined;
    const h = (e) => e.key === "Escape" && onClose?.();
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [open, onClose]);
}

/** Confirm dialog with optional reason / typed confirmation. Returns a promise via useConfirm(). */
const ConfirmCtx = createContext(null);
export function ConfirmProvider({ children }) {
  const [state, setState] = useState(null);
  const [text, setText] = useState("");
  const resolver = useRef(null);
  const ask = useCallback((opts) => {
    setText("");
    setState(opts);
    return new Promise((res) => (resolver.current = res));
  }, []);
  const close = (val) => {
    resolver.current?.(val);
    setState(null);
  };
  const needTyped = state?.typed;
  const ok = !state?.reasonRequired || text.trim();
  return (
    <ConfirmCtx.Provider value={ask}>
      {children}
      <Modal open={!!state} onClose={() => close(false)} title={state?.title || "Are you sure?"}
        footer={<>
          <Button onClick={() => close(false)}>Cancel</Button>
          <Button variant={state?.danger ? "danger" : "primary"} disabled={!ok || (needTyped && text !== needTyped)}
            onClick={() => close(state?.reason || needTyped ? text || true : true)}>
            {state?.okText || "Confirm"}
          </Button>
        </>}>
        <div className="stack">
          {state?.message && <p className="muted" style={{ whiteSpace: "pre-line" }}>{state.message}</p>}
          {state?.reason && <Textarea label={state.reasonLabel || "Reason"} value={text} onChange={(e) => setText(e.target.value)} autoFocus />}
          {needTyped && <Input label={`Type ${needTyped} to confirm`} value={text} onChange={(e) => setText(e.target.value)} autoFocus />}
        </div>
      </Modal>
    </ConfirmCtx.Provider>
  );
}
export const useConfirm = () => useContext(ConfirmCtx);

/* ---------------- misc */
export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map(([v, t]) => (
        <button key={v} className={value === v ? "on" : ""} onClick={() => onChange(v)} role="tab" aria-selected={value === v}>
          {t}
        </button>
      ))}
    </div>
  );
}

export function Empty({ icon = "box", title = "Nothing here yet", children }) {
  return (
    <div className="empty">
      <div className="ico"><Icon name={icon} size={36} /></div>
      <h3>{title}</h3>
      {children && <div className="muted">{children}</div>}
    </div>
  );
}

export function Skeleton({ h = 16, w = "100%", style }) {
  return <div className="skel" style={{ height: h, width: w, ...style }} />;
}

export function Loading({ rows = 4 }) {
  return (
    <div className="stack" style={{ padding: 16 }}>
      {Array.from({ length: rows }).map((_, i) => <Skeleton key={i} h={18} w={`${90 - i * 8}%`} />)}
    </div>
  );
}

export function PageHead({ title, crumbs = [], children, sub }) {
  return (
    <div className="page-head">
      <div>
        {crumbs.length > 0 && <div className="crumbs">{crumbs.join(" / ")}</div>}
        <h1 style={{ marginBottom: 2 }}>{title}</h1>
        {sub && <div className="muted">{sub}</div>}
      </div>
      <div className="row">{children}</div>
    </div>
  );
}

export function Stat({ label, value, sub, icon }) {
  return (
    <div className="card stat">
      <div className="row between nowrap">
        <div className="l">{label}</div>
        {icon && <Icon name={icon} size={18} style={{ color: "var(--acc)", position: "relative", zIndex: 1 }} />}
      </div>
      <div className="v">{value}</div>
      {sub && <div className="small muted">{sub}</div>}
    </div>
  );
}

export function Timeline({ items = [] }) {
  if (!items.length) return <div className="muted small">No updates yet.</div>;
  return (
    <div className="timeline">
      {items.map((e, i) => (
        <div key={e.id || i} className={`ev ${i === items.length - 1 ? "last" : ""}`}>
          <div className="row" style={{ gap: 8 }}>
            <Badge status={e.status} />
            <span className="small dim">{e.at ? new Date(e.at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" }) : ""}</span>
            {e.by && <span className="small muted">by {e.by}</span>}
          </div>
          {(e.public_message || e.message) && <div style={{ marginTop: 4 }}>{e.public_message || e.message}</div>}
          {e.note && <div className="small muted">{e.note}</div>}
        </div>
      ))}
    </div>
  );
}
