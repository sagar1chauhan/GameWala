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
  const list = rows(data);
  const toLabel = (r) => (typeof fk.label === "function" ? fk.label(r) : r[fk.label || "name"] ?? r.id);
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
