import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { get, rows } from "../lib/api";
import { Check, Field, Input, Select, Textarea } from "./ui";

/** Loads choices from an API list endpoint. fk = {url, label: "name" | fn, value: "id", params} */
export function FkSelect({ fk, value, onChange, label, error, required, placeholder = "— Select —", multiple }) {
  const [q, setQ] = useState("");
  const { data, isLoading } = useQuery({
    queryKey: ["fk", fk.url, q, fk.params],
    queryFn: () => get(fk.url, { page_size: 100, search: q || undefined, ...(fk.params || {}) }),
    staleTime: 60e3,
  });
  const raw = rows(data);
  // fk.tree = name of the parent field: shows "Parent › Child" paths sorted like a tree (e.g. categories).
  const byId = new Map(raw.map((r) => [r.id, r]));
  const path = (r, seen = new Set()) => {
    const p = fk.tree && r[fk.tree] ? byId.get(r[fk.tree]) : null;
    return p && !seen.has(p.id) ? `${path(p, seen.add(r.id))} › ${r.name}` : r.name;
  };
  const list = fk.tree ? raw.map((r) => ({ ...r, __path: path(r) })).sort((a, b) => a.__path.localeCompare(b.__path)) : raw;
  const toLabel = (r) => (fk.tree ? r.__path : typeof fk.label === "function" ? fk.label(r) : r[fk.label || "name"] ?? r.id);
  const key = fk.value || "id";
  if (multiple) {
    const cur = (value || []).map(String);
    return (
      <Field label={label} error={error} required={required}>
        <div className="row" style={{ gap: 6 }}>
          {list.map((r) => {
            const on = cur.includes(String(r[key]));
            return (
              <button key={r[key]} type="button" className={`badge ${on ? "acc" : ""}`} style={{ cursor: "pointer" }}
                onClick={() => onChange(on ? cur.filter((x) => x !== String(r[key])).map(Number) : [...cur, String(r[key])].map(Number))}>
                {on ? "✓ " : ""}{toLabel(r)}
              </button>
            );
          })}
          {!list.length && <span className="small muted">{isLoading ? "Loading…" : "No options yet"}</span>}
        </div>
      </Field>
    );
  }
  return (
    <Field label={label} error={error} required={required}>
      {list.length >= 100 && <input className="input" placeholder="Type to filter…" value={q} onChange={(e) => setQ(e.target.value)} style={{ marginBottom: 6 }} />}
      <select className={`input ${error ? "bad" : ""}`} value={value ?? ""} onChange={(e) => onChange(e.target.value ? (isNaN(e.target.value) ? e.target.value : Number(e.target.value)) : null)}>
        <option value="">{isLoading ? "Loading…" : placeholder}</option>
        {list.map((r) => <option key={r[key]} value={r[key]}>{toLabel(r)}</option>)}
      </select>
    </Field>
  );
}

/** Renders one field from config. */
export function FormField({ f, value, onChange, error, mode }) {
  if (f.hideOn === mode) return null;
  const common = { label: f.label, error, required: f.required, hint: f.hint };
  const t = f.type || "text";
  if (f.render) return f.render({ value, onChange, error, mode });
  if (t === "textarea") return <Textarea {...common} value={value ?? ""} rows={f.rows || 4} onChange={(e) => onChange(e.target.value)} disabled={f.readOnly} />;
  if (t === "select") return <Select {...common} value={value ?? ""} options={f.options} placeholder={f.placeholder ?? "— Select —"} onChange={(e) => onChange(e.target.value)} disabled={f.readOnly} />;
  if (t === "checkbox") return <div style={{ paddingTop: 22 }}><Check label={f.label} checked={value} onChange={onChange} /></div>;
  if (t === "fk") return <FkSelect fk={f.fk} {...common} value={value} onChange={onChange} />;
  if (t === "multi") return <FkSelect fk={f.fk} {...common} value={value} onChange={onChange} multiple />;
  if (t === "json") {
    return (
      <Textarea {...common} value={typeof value === "string" ? value : JSON.stringify(value ?? f.default ?? [], null, 1)} rows={f.rows || 4}
        onChange={(e) => {
          try {
            onChange(JSON.parse(e.target.value));
          } catch {
            onChange(e.target.value);
          }
        }} />
    );
  }
  if (t === "datetime") {
    const v = value ? new Date(value).toISOString().slice(0, 16) : "";
    return <Input {...common} type="datetime-local" value={v} onChange={(e) => onChange(e.target.value ? new Date(e.target.value).toISOString() : null)} />;
  }
  return (
    <Input {...common} type={t} value={value ?? ""} step={t === "number" ? f.step || "any" : undefined} disabled={f.readOnly}
      onChange={(e) => onChange(t === "number" ? (e.target.value === "" ? null : e.target.value) : e.target.value)} placeholder={f.placeholder} />
  );
}

export function FormGrid({ fields, values, setValues, errors = {}, mode = "create" }) {
  return (
    <div className="grid g2">
      {fields.map((f) => {
        if (f.hideOn === mode || (f.showIf && !f.showIf(values))) return null;
        return (
          <div key={f.name} style={{ gridColumn: f.full || ["textarea", "json", "multi"].includes(f.type) ? "1 / -1" : undefined }}>
            <FormField f={f} mode={mode} value={values[f.name]} error={errors[f.name]}
              onChange={(v) => setValues((s) => ({ ...s, [f.name]: v }))} />
          </div>
        );
      })}
    </div>
  );
}

/** Client side validation from field config. */
export function validate(fields, values, mode) {
  const errs = {};
  fields.forEach((f) => {
    if (f.hideOn === mode || (f.showIf && !f.showIf(values))) return;
    const v = values[f.name];
    if (f.required && (v === undefined || v === null || v === "" || (Array.isArray(v) && !v.length))) errs[f.name] = "Required";
    else if (f.validate) {
      const m = f.validate(v, values);
      if (m) errs[f.name] = m;
    }
  });
  return errs;
}

/** Weight entered in grams or kg; the value saved is always kg (what Shiprocket expects). */
export function WeightInput({ label = "Weight", value, onChange, error, hint }) {
  const kg = value === "" || value == null ? "" : Number(value);
  const [unit, setUnit] = useState(() => (kg !== "" && kg > 0 && kg < 1 ? "g" : "kg"));
  const shown = kg === "" ? "" : unit === "g" ? Math.round(kg * 1000) : +kg.toFixed(3);
  const change = (v) => onChange(v === "" ? "" : unit === "g" ? +(Number(v) / 1000).toFixed(3) : Number(v));
  return (
    <Field label={label} error={error} hint={hint}>
      <div className="row nowrap" style={{ gap: 6 }}>
        <input className={`input ${error ? "bad" : ""}`} type="number" min="0" step={unit === "g" ? 1 : 0.001} value={shown} onChange={(e) => change(e.target.value)} />
        <select className="input" style={{ width: 80 }} value={unit} onChange={(e) => setUnit(e.target.value)} aria-label="Weight unit">
          <option value="g">g</option><option value="kg">kg</option>
        </select>
      </div>
    </Field>
  );
}

const SPEC_SUGGESTIONS = ["Model", "Storage", "Disc drive", "Processor", "Memory", "Graphics", "Resolution", "Frame rate", "Dimensions",
  "Connectivity", "Wireless", "Ports", "Colour", "Compatible with", "In the box", "Country of origin"];

/** Specifications as rows of Name + Value (saved as [["Storage","1 TB"], …], same as before). */
export function SpecsEditor({ label = "Specifications", value, onChange, error }) {
  const toRows = (v) => {
    let x = v;
    if (typeof x === "string") { try { x = JSON.parse(x); } catch { x = []; } }
    if (x && !Array.isArray(x) && typeof x === "object") x = Object.entries(x);
    return (Array.isArray(x) ? x : []).filter((r) => Array.isArray(r)).map((r) => [String(r[0] ?? ""), String(r[1] ?? "")]);
  };
  const [rows, setRows] = useState(() => toRows(value));
  const [raw, setRaw] = useState(null); // text while "Edit as JSON" is open
  const push = (next) => {
    setRows(next);
    onChange(next.map(([k, v]) => [k.trim(), v.trim()]).filter(([k, v]) => k || v));
  };
  const set = (i, j, v) => push(rows.map((r, n) => (n === i ? (j === 0 ? [v, r[1]] : [r[0], v]) : r)));
  const move = (i, d) => {
    const n = [...rows];
    [n[i], n[i + d]] = [n[i + d], n[i]];
    push(n);
  };
  const used = new Set(rows.map((r) => r[0].trim().toLowerCase()));
  const box = { height: 34 };

  return (
    <Field label={label} error={error} hint='Weight is taken from the "Weight (shipping)" field unless you add a Weight row here.'>
      {raw === null ? (
        <div className="stack" style={{ gap: 6 }}>
          {rows.length === 0 && <div className="small muted">No specifications yet. Add a row or pick a common one below.</div>}
          {rows.map(([k, v], i) => (
            <div key={i} className="row nowrap" style={{ gap: 6 }}>
              <input className="input" style={{ ...box, width: "34%" }} placeholder="Name (e.g. Storage)" value={k} onChange={(e) => set(i, 0, e.target.value)} aria-label={`Specification ${i + 1} name`} />
              <input className="input" style={{ ...box, flex: 1 }} placeholder="Value (e.g. 1 TB SSD)" value={v} onChange={(e) => set(i, 1, e.target.value)} aria-label={`Specification ${i + 1} value`} />
              <button type="button" className="btn ghost sm" disabled={i === 0} onClick={() => move(i, -1)} aria-label="Move up">↑</button>
              <button type="button" className="btn ghost sm" disabled={i === rows.length - 1} onClick={() => move(i, 1)} aria-label="Move down">↓</button>
              <button type="button" className="btn ghost sm" onClick={() => push(rows.filter((_, n) => n !== i))} aria-label="Remove row">✕</button>
            </div>
          ))}
          <div className="row" style={{ gap: 6 }}>
            <button type="button" className="btn sm" onClick={() => setRows([...rows, ["", ""]])}>+ Add row</button>
            <button type="button" className="btn ghost sm" onClick={() => setRaw(JSON.stringify(rows, null, 1))}>Edit as JSON</button>
          </div>
          <div className="row" style={{ gap: 6 }}>
            {SPEC_SUGGESTIONS.filter((s) => !used.has(s.toLowerCase())).map((s) => (
              <button key={s} type="button" className="badge" style={{ cursor: "pointer" }} onClick={() => setRows([...rows, [s, ""]])}>+ {s}</button>
            ))}
          </div>
        </div>
      ) : (
        <div className="stack" style={{ gap: 6 }}>
          <textarea className="input" rows={6} value={raw} onChange={(e) => setRaw(e.target.value)} />
          <div className="row" style={{ gap: 6 }}>
            <button type="button" className="btn sm primary" onClick={() => {
              try { JSON.parse(raw); } catch { return window.alert("This is not valid JSON. Check brackets and quotes."); }
              push(toRows(raw)); setRaw(null);
            }}>Apply</button>
            <button type="button" className="btn ghost sm" onClick={() => setRaw(null)}>Cancel</button>
          </div>
        </div>
      )}
    </Field>
  );
}