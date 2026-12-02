import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { del, download, fieldErrors, get, patch, post } from "../lib/api";
import { useAuth } from "../lib/auth";
import { date, dateTime, money } from "../lib/format";
import { FkSelect, FormGrid, validate } from "./FormFields";
import Icon from "./Icon";
import { Badge, Button, Drawer, Empty, Loading, PageHead, Select, useConfirm, useToast } from "./ui";

/** Renders a cell value from column config. */
export function cell(col, r) {
  if (col.render) return col.render(r);
  const v = col.key.split(".").reduce((o, k) => (o == null ? o : o[k]), r);
  if (col.money) return money(v);
  if (col.badge) return <Badge status={v} />;
  if (col.date) return date(v);
  if (col.datetime) return dateTime(v);
  if (col.bool) return v ? <Badge status="ok">Yes</Badge> : <span className="dim">No</span>;
  return v === null || v === undefined || v === "" ? <span className="dim">—</span> : String(v);
}

function useSaved(key) {
  const k = `gw_filters_${key}`;
  const [val, setVal] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(k) || "null");
    } catch {
      return null;
    }
  });
  const save = (v) => {
    setVal(v);
    try {
      if (v) localStorage.setItem(k, JSON.stringify(v));
      else localStorage.removeItem(k);
    } catch {
      /* ignore */
    }
  };
  return [val, save];
}

/**
 * Generic list + create/edit drawer + soft delete + export, driven by config.
 * cfg: {title, endpoint, module, columns, fields, filters, rowLink, rowActions, createLabel, defaults, beforeSave, toolbar, crumbs,
 *       noCreate, noEdit, noDelete, params, ordering, dateFilter}
 */
export default function ResourcePage({ cfg }) {
  const { can } = useAuth();
  const nav = useNavigate();
  const qc = useQueryClient();
  const toast = useToast();
  const confirm = useConfirm();
  const [saved, setSaved] = useSaved(cfg.endpoint);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [filters, setFilters] = useState(saved || {});
  const [ordering, setOrdering] = useState(cfg.ordering || "");
  const [hidden, setHidden] = useState(() => new Set(cfg.columns.filter((c) => c.hidden).map((c) => c.key)));
  const [showCols, setShowCols] = useState(false);
  const [selected, setSelected] = useState(new Set());
  const [editing, setEditing] = useState(null); // {} for new, row for edit
  const [values, setValues] = useState({});
  const [errors, setErrors] = useState({});

  useEffect(() => {
    const t = setTimeout(() => setDebounced(search), 300);
    return () => clearTimeout(t);
  }, [search]);
  useEffect(() => setPage(1), [debounced, filters, ordering]);

  const params = { page, search: debounced, ordering, ...cfg.params, ...filters };
  const key = [cfg.endpoint, params];
  const { data, isLoading, isFetching, error } = useQuery({ queryKey: key, queryFn: () => get(cfg.endpoint, params), placeholderData: keepPreviousData });
  const list = Array.isArray(data) ? data : data?.results || [];
  const total = Array.isArray(data) ? list.length : data?.count || 0;
  const pages = Array.isArray(data) ? 1 : data?.pages || 1;

  const m = cfg.module;
  const canAdd = !cfg.noCreate && can(m, "add");
  const canEdit = !cfg.noEdit && can(m, "edit");
  const canDelete = !cfg.noDelete && can(m, "delete");
  const canExport = cfg.export !== false && can(m, "export");
  const fields = cfg.fields || [];

  const saveMut = useMutation({
    mutationFn: (body) => (editing?.id ? patch(`${cfg.endpoint}${editing.id}/`, body) : post(cfg.endpoint, body)),
    onSuccess: (res) => {
      toast(editing?.id ? "Saved" : "Created");
      qc.invalidateQueries({ queryKey: [cfg.endpoint] });
      qc.invalidateQueries({ queryKey: ["fk", cfg.endpoint] });
      setEditing(null);
      cfg.onSaved?.(res);
    },
    onError: (e) => {
      setErrors(fieldErrors(e));
      toast(e.message, "bad");
    },
  });

  const open = (row) => {
    setErrors({});
    const base = row ? { ...row } : { ...(cfg.defaults || {}) };
    fields.forEach((f) => {
      if (base[f.name] === undefined && f.default !== undefined) base[f.name] = f.default;
    });
    setValues(base);
    setEditing(row || {});
  };

  const submit = () => {
    const mode = editing?.id ? "edit" : "create";
    const errs = validate(fields, values, mode);
    setErrors(errs);
    if (Object.keys(errs).length) return toast("Please fix the highlighted fields", "bad");
    const body = {};
    fields.forEach((f) => {
      if (f.hideOn === mode || f.readOnly || (f.showIf && !f.showIf(values))) return;
      let v = values[f.name];
      if (v === "" && ["number", "fk", "date", "datetime", "time"].includes(f.type)) v = null;
      body[f.name] = v;
    });
    saveMut.mutate(cfg.beforeSave ? cfg.beforeSave(body, values) : body);
  };

  const remove = async (row) => {
    const reason = await confirm({ title: `Delete ${row.name || row.title || row.number || "record"}?`, danger: true, okText: "Move to Trash",
      message: "It will move to Trash and can be restored later.", reason: true, reasonLabel: "Reason (optional)" });
    if (reason === false) return;
    try {
      await del(`${cfg.endpoint}${row.id}/`, { reason: typeof reason === "string" ? reason : "" });
      toast("Moved to Trash");
    } catch (e) {
      if (e.status === 409 && e.data?.needs_confirm) {
        const ok = await confirm({ title: "Linked records found", danger: true, okText: "Delete anyway",
          message: `${e.data.blockers.join("\n")}\n\nLinked records are kept. Continue?` });
        if (!ok) return;
        await del(`${cfg.endpoint}${row.id}/`, { reason: typeof reason === "string" ? reason : "", confirm: true });
        toast("Moved to Trash");
      } else return toast(e.message, "bad");
    }
    qc.invalidateQueries({ queryKey: [cfg.endpoint] });
    qc.invalidateQueries({ queryKey: ["fk", cfg.endpoint] });
  };

  const bulkDelete = async () => {
    const reason = await confirm({ title: `Delete ${selected.size} records?`, danger: true, okText: "Move to Trash", reason: true });
    if (reason === false) return;
    const res = await post(`${cfg.endpoint}bulk_delete/`, { ids: [...selected], reason: typeof reason === "string" ? reason : "" });
    toast(`${res.deleted} moved to Trash${res.skipped.length ? `, ${res.skipped.length} skipped (linked data)` : ""}`);
    setSelected(new Set());
    qc.invalidateQueries({ queryKey: [cfg.endpoint] });
    qc.invalidateQueries({ queryKey: ["fk", cfg.endpoint] });
  };

  const cols = useMemo(() => cfg.columns.filter((c) => !hidden.has(c.key)), [cfg.columns, hidden]);
  const sortBy = (c) => {
    const f = c.sort === true ? c.key : c.sort;
    if (!f) return;
    setOrdering(ordering === f ? `-${f}` : f);
  };
  const toggleSel = (id) => setSelected((s) => {
    const n = new Set(s);
    n.has(id) ? n.delete(id) : n.add(id);
    return n;
  });
  const rowClick = (r) => {
    if (cfg.rowLink) nav(cfg.rowLink(r));
    else if (canEdit && fields.length) open(r);
  };

  return (
    <div>
      <PageHead title={cfg.title} crumbs={cfg.crumbs || []} sub={cfg.sub}>
        {cfg.toolbar}
        {canExport && (
          <Button icon="download" onClick={() => download(`${cfg.endpoint}export/`, `${m}.csv`, { search: debounced, ...cfg.params, ...filters })
            .catch((e) => toast(e.message, "bad"))}>Export</Button>
        )}
        {canAdd && fields.length > 0 && (
          <Button variant="primary" icon="plus" onClick={() => (cfg.createLink ? nav(cfg.createLink) : open(null))}>{cfg.createLabel || "Add"}</Button>
        )}
      </PageHead>
      {cfg.intro}
      <div className="card flat">
        <div className="toolbar">
          <div style={{ position: "relative", flex: "1 1 220px", maxWidth: 360 }}>
            <Icon name="search" size={16} style={{ position: "absolute", left: 11, top: 12, color: "var(--dim)" }} />
            <input className="input" style={{ paddingLeft: 34 }} placeholder={cfg.searchPlaceholder || "Search…"} value={search}
              onChange={(e) => setSearch(e.target.value)} aria-label="Search" />
          </div>
          {(cfg.filters || []).map((f) => (
            <div key={f.name} style={{ minWidth: 150 }}>
              {f.fk ? (
                <FkSelect fk={f.fk} value={filters[f.name] || ""} placeholder={f.label} onChange={(v) => setFilters((s) => ({ ...s, [f.name]: v ?? "" }))} />
              ) : f.type === "date" ? (
                <input type="date" className="input" title={f.label} value={filters[f.name] || ""} onChange={(e) => setFilters((s) => ({ ...s, [f.name]: e.target.value }))} />
              ) : (
                <Select value={filters[f.name] || ""} options={f.options} placeholder={f.label} onChange={(e) => setFilters((s) => ({ ...s, [f.name]: e.target.value }))} />
              )}
            </div>
          ))}
          <div className="row" style={{ marginLeft: "auto", gap: 6 }}>
            {isFetching && <span className="spin" />}
            {Object.values(filters).some(Boolean) && <Button size="sm" variant="ghost" onClick={() => setFilters({})}>Clear</Button>}
            {(cfg.filters || []).length > 0 && (
              <Button size="sm" variant="ghost" icon="check" title="Remember these filters" onClick={() => { setSaved(Object.values(filters).some(Boolean) ? filters : null); toast(saved ? "Saved filter updated" : "Filter saved"); }}>
                Save filter
              </Button>
            )}
            <div style={{ position: "relative" }}>
              <Button size="sm" variant="ghost" icon="eye" onClick={() => setShowCols((s) => !s)}>Columns</Button>
              {showCols && (
                <div className="menu" style={{ top: 34 }}>
                  {cfg.columns.map((c) => (
                    <label key={c.key} className="check" style={{ padding: "6px 8px" }}>
                      <input type="checkbox" checked={!hidden.has(c.key)} onChange={() => setHidden((h) => {
                        const n = new Set(h);
                        n.has(c.key) ? n.delete(c.key) : n.add(c.key);
                        return n;
                      })} />
                      <span>{c.label}</span>
                    </label>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
        {selected.size > 0 && canDelete && (
          <div className="toolbar" style={{ background: "var(--acc-soft)" }}>
            <b>{selected.size} selected</b>
            <Button size="sm" variant="danger" icon="trash" onClick={bulkDelete}>Move to Trash</Button>
            <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>Clear</Button>
          </div>
        )}
        {error ? (
          <div className="alert bad" style={{ margin: 16 }}>{error.message}</div>
        ) : isLoading ? (
          <Loading rows={6} />
        ) : !list.length ? (
          <Empty icon={cfg.icon || "box"} title={cfg.emptyTitle || "No records found"}>{debounced || Object.values(filters).some(Boolean) ? "Try a different search or filter." : cfg.emptyText}</Empty>
        ) : (
          <div className="table-wrap">
            <table className="t cards">
              <thead>
                <tr>
                  {canDelete && <th style={{ width: 36 }}><input type="checkbox" aria-label="Select all" checked={list.every((r) => selected.has(r.id))} onChange={(e) => setSelected(e.target.checked ? new Set(list.map((r) => r.id)) : new Set())} /></th>}
                  {cols.map((c) => (
                    <th key={c.key} className={c.sort ? "sortable" : ""} onClick={() => sortBy(c)} style={{ textAlign: c.money || c.right ? "right" : undefined }}>
                      {c.label}{ordering.replace("-", "") === (c.sort === true ? c.key : c.sort) ? (ordering.startsWith("-") ? " ↓" : " ↑") : ""}
                    </th>
                  ))}
                  <th style={{ width: 1 }} />
                </tr>
              </thead>
              <tbody>
                {list.map((r) => (
                  <tr key={r.id} className={cfg.rowLink || (canEdit && fields.length) ? "click" : ""}>
                    {canDelete && <td data-l="" onClick={(e) => e.stopPropagation()}><input type="checkbox" aria-label="Select row" checked={selected.has(r.id)} onChange={() => toggleSel(r.id)} /></td>}
                    {cols.map((c) => (
                      <td key={c.key} data-l={c.label} onClick={() => rowClick(r)} style={{ textAlign: c.money || c.right ? "right" : undefined }}>{cell(c, r)}</td>
                    ))}
                    <td data-l="" onClick={(e) => e.stopPropagation()}>
                      <div className="row nowrap" style={{ gap: 4, justifyContent: "flex-end" }}>
                        {cfg.rowActions?.(r, { qc, toast, confirm, can })}
                        {canEdit && fields.length > 0 && !cfg.rowLink && <Button size="sm" variant="ghost" className="icon" icon="edit" aria-label="Edit" onClick={() => open(r)} />}
                        {canDelete && <Button size="sm" variant="ghost" className="icon" icon="trash" aria-label="Delete" onClick={() => remove(r)} />}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="pager">
          <span className="small muted">{total} record{total === 1 ? "" : "s"}</span>
          {pages > 1 && (
            <div className="row" style={{ gap: 6 }}>
              <Button size="sm" disabled={page <= 1} onClick={() => setPage(page - 1)}>Prev</Button>
              <span className="small">Page {page} of {pages}</span>
              <Button size="sm" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</Button>
            </div>
          )}
        </div>
      </div>
      <Drawer open={!!editing} onClose={() => setEditing(null)} title={editing?.id ? `Edit ${cfg.singular || ""}` : cfg.createLabel || `New ${cfg.singular || ""}`}
        footer={<>
          <Button onClick={() => setEditing(null)}>Cancel</Button>
          <Button variant="primary" loading={saveMut.isPending} onClick={submit}>Save</Button>
        </>}>
        {editing && <FormGrid fields={fields} values={values} setValues={setValues} errors={errors} mode={editing.id ? "edit" : "create"} />}
        {editing?.id && cfg.editExtra?.(editing, { qc, toast })}
      </Drawer>
    </div>
  );
}