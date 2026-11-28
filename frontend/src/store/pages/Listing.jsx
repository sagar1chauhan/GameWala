import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import { Button, Empty, Select, Skeleton } from "../../components/ui";
import { get } from "../../lib/api";
import { label } from "../../lib/format";
import { Grid } from "../ProductCard";

export default function Listing() {
  const { slug } = useParams();
  const [sp, setSp] = useSearchParams();
  const [showFilters, setShowFilters] = useState(false);
  const params = Object.fromEntries(sp.entries());
  if (slug) params.category = slug;
  const { data, isLoading } = useQuery({ queryKey: ["listing", params], queryFn: () => get("/store/products/", { page_size: 24, ...params }), placeholderData: keepPreviousData });
  const set = (k, v) => {
    const n = new URLSearchParams(sp);
    if (v) n.set(k, v);
    else n.delete(k);
    if (k !== "page") n.delete("page");
    setSp(n);
  };
  const toggleIn = (k, v) => {
    const cur = (sp.get(k) || "").split(",").filter(Boolean);
    set(k, (cur.includes(v) ? cur.filter((x) => x !== v) : [...cur, v]).join(","));
  };
  const title = data?.category?.name || (sp.get("q") ? `Results for “${sp.get("q")}”` : sp.get("deals") ? "Deals" : "All products");
  useEffect(() => { document.title = `${data?.category?.seo_title || title} | GameWala`; }, [data, title]);
  const f = data?.facets || {};
  const filters = (
    <aside className="filters card stack tight">
      <h4>Price</h4>
      <div className="row nowrap"><input className="input" placeholder="Min ₹" type="number" defaultValue={sp.get("min_price") || ""} onBlur={(e) => set("min_price", e.target.value)} />
        <input className="input" placeholder="Max ₹" type="number" defaultValue={sp.get("max_price") || ""} onBlur={(e) => set("max_price", e.target.value)} /></div>
      {f.platforms?.length > 0 && <><h4>Platform</h4>{f.platforms.map((p) => <label key={p.platform} className="check small"><input type="checkbox" checked={(sp.get("platform") || "").split(",").includes(p.platform)} onChange={() => toggleIn("platform", p.platform)} /><span>{p.platform} <span className="dim">({p.n})</span></span></label>)}</>}
      {f.brands?.length > 0 && <><h4>Brand</h4>{f.brands.map((b) => <label key={b.brand__slug} className="check small"><input type="checkbox" checked={(sp.get("brand") || "").split(",").includes(b.brand__slug)} onChange={() => toggleIn("brand", b.brand__slug)} /><span>{b.brand__name} <span className="dim">({b.n})</span></span></label>)}</>}
      <h4>Condition</h4>{["new", "preowned", "refurbished"].map((c) => <label key={c} className="check small"><input type="checkbox" checked={(sp.get("condition") || "").split(",").includes(c)} onChange={() => toggleIn("condition", c)} /><span>{c === "preowned" ? "Pre-owned" : label(c)}</span></label>)}
      <h4>More</h4>
      <label className="check small"><input type="checkbox" checked={sp.get("in_stock") === "true"} onChange={(e) => set("in_stock", e.target.checked ? "true" : "")} /><span>In stock only</span></label>
      <label className="check small"><input type="checkbox" checked={sp.get("discount") === "true"} onChange={(e) => set("discount", e.target.checked ? "true" : "")} /><span>On discount</span></label>
      <Button size="sm" variant="ghost" onClick={() => setSp(sp.get("q") ? new URLSearchParams({ q: sp.get("q") }) : new URLSearchParams())}>Clear filters</Button>
    </aside>
  );
  return (
    <div>
      <div className="section-head">
        <div><h1>{title}</h1>{data && <span className="muted small">{data.count} products</span>}{data?.category?.description && <p className="muted small">{data.category.description}</p>}</div>
        <div className="row"><Button className="show-sm" onClick={() => setShowFilters((s) => !s)}>Filters</Button>
          <Select value={sp.get("sort") || ""} onChange={(e) => set("sort", e.target.value)} options={[["", "Recommended"], ["price_asc", "Price: low to high"], ["price_desc", "Price: high to low"], ["newest", "Newest"], ["rating", "Top rated"], ["popular", "Popular"]]} /></div>
      </div>
      <div className="listing">
        <div className={showFilters ? "" : "hide-sm"}>{filters}</div>
        <div>
          {isLoading ? <div className="pgrid">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} h={320} />)}</div>
            : !data?.results.length ? <Empty icon="search" title="No products found">Try other filters or ask us on WhatsApp – we may have it in the shop.</Empty>
              : <Grid items={data.results} />}
          {data?.pages > 1 && <div className="row mt" style={{ justifyContent: "center" }}>
            <Button disabled={data.page <= 1} onClick={() => set("page", data.page - 1)}>Previous</Button><span className="small">Page {data.page} of {data.pages}</span>
            <Button disabled={data.page >= data.pages} onClick={() => set("page", data.page + 1)}>Next</Button></div>}
        </div>
      </div>
    </div>
  );
}
