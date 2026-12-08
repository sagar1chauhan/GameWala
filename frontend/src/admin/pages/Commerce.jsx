import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import ResourcePage from "../../components/ResourcePage";
import { Badge, Button, Empty, Input, Loading, Modal, PageHead, Select, Tabs, Timeline, useToast } from "../../components/ui";
import { del, get, patch, post, rows } from "../../lib/api";
import { useAuth } from "../../lib/auth";
import { dateTime, label, money, WARRANTY_UNITS } from "../../lib/format";
import { SpecsEditor, WeightInput } from "../../components/FormFields";

const CONDITIONS = [["new", "New"], ["preowned", "Pre-owned"], ["refurbished", "Refurbished"]];

function ProductImages({ product }) {
  const toast = useToast();
  const qc = useQueryClient();
  const ref = useRef(null);
  const [imgs, setImgs] = useState(product.images || []);
  const upload = async (files) => {
    const fd = new FormData();
    [...files].forEach((f) => fd.append("files", f));
    try {
      const p = await post(`/catalog/products/${product.id}/images/`, fd);
      setImgs(p.images);
      qc.invalidateQueries({ queryKey: ["/catalog/products/"] });
      toast("Images uploaded (WebP thumbnails created)");
    } catch (e) {
      toast(e.message, "bad");
    }
  };
  return (
    <div className="card mt stack">
      <div className="row between"><h3>Images</h3><Button size="sm" icon="upload" onClick={() => ref.current?.click()}>Upload</Button>
        <input ref={ref} type="file" multiple accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => upload(e.target.files)} /></div>
      <div className="row">
        {imgs.map((im) => (
          <div key={im.id} style={{ position: "relative" }}>
            <img src={im.thumb_url} alt={im.alt} style={{ width: 90, height: 90, objectFit: "cover", borderRadius: 10 }} />
            <button className="btn sm icon danger" style={{ position: "absolute", top: 4, right: 4 }} aria-label="Remove image"
              onClick={async () => { const p = await del(`/catalog/products/${product.id}/images/${im.id}/`); setImgs(p.images); }}>×</button>
          </div>
        ))}
        {!imgs.length && <span className="small muted">No images yet. First image is used as the main photo.</span>}
      </div>
    </div>
  );
}

export function Products() {
  const [sp] = useSearchParams();
  const toast = useToast();
  const qc = useQueryClient();
  const { can } = useAuth();
  const [imp, setImp] = useState(false);
  const fileRef = useRef(null);
  const [result, setResult] = useState(null);
  return (
    <>
      <ResourcePage cfg={{
        title: "Products", module: "catalog", endpoint: "/catalog/products/", icon: "gamepad", singular: "product", createLabel: "Add product",
        searchPlaceholder: "Name, SKU, barcode, platform…", params: sp.get("low_stock") ? { low_stock: "true" } : undefined,
        toolbar: can("catalog", "add") && <Button icon="upload" onClick={() => setImp(true)}>Import CSV</Button>,
        columns: [
          { key: "image", label: "", render: (r) => (r.image ? <img src={r.image} alt="" style={{ width: 44, height: 44, borderRadius: 8, objectFit: "cover" }} /> : <div className="skel" style={{ width: 44, height: 44 }} />) },
          { key: "name", label: "Product", sort: true, render: (r) => <div><b>{r.name}</b><div className="small muted">{r.sku} · {r.category_name}</div></div> },
          { key: "platform", label: "Platform" }, { key: "condition", label: "Condition", badge: true },
          { key: "price", label: "Price", money: true, sort: true }, { key: "mrp", label: "MRP", money: true, hidden: true },
          { key: "stock_qty", label: "Stock", sort: true, render: (r) => <Badge status={r.stock_qty <= 0 ? "bad" : r.is_low_stock ? "warn" : "ok"} tone={r.stock_qty <= 0 ? "bad" : r.is_low_stock ? "warn" : "ok"}>{r.stock_qty}</Badge> },
          { key: "is_active", label: "Live", bool: true },
        ],
        filters: [{ name: "category", label: "Category", fk: { url: "/catalog/categories/" } }, { name: "brand", label: "Brand", fk: { url: "/catalog/brands/" } },
          { name: "condition", label: "Condition", options: CONDITIONS }, { name: "is_active", label: "Live?", options: [["true", "Live"], ["false", "Hidden"]] }],
        rowActions: (r) => can("catalog", "add") && <Button size="sm" variant="ghost" title="Duplicate" onClick={async () => { await post(`/catalog/products/${r.id}/duplicate/`); toast("Duplicated (hidden copy)"); qc.invalidateQueries({ queryKey: ["/catalog/products/"] }); }}>Copy</Button>,
        fields: [
          { name: "name", label: "Name", required: true, full: true }, { name: "sku", label: "SKU", required: true }, { name: "barcode", label: "Barcode" },
          { name: "category", label: "Category", type: "fk", fk: { url: "/catalog/categories/" } }, { name: "brand", label: "Brand", type: "fk", fk: { url: "/catalog/brands/" } },
          { name: "platform", label: "Platform", placeholder: "PS5 / PS4 / Xbox Series / Switch / PC / Retro" },
          { name: "condition", label: "Condition", type: "select", options: CONDITIONS, default: "new" },
          { name: "price", label: "Selling price (incl. GST)", type: "number", required: true }, { name: "mrp", label: "MRP", type: "number" },
          { name: "cost_price", label: "Cost price", type: "number" }, { name: "stock_qty", label: "Opening stock", type: "number", hideOn: "edit", default: 0, hint: "Later changes via Inventory" },
          { name: "gst_rate", label: "GST % (blank = category/default)", type: "number" }, { name: "hsn_code", label: "HSN code" },
          { name: "warranty_months", label: "Warranty", type: "number", default: 0 }, { name: "warranty_unit", label: "Warranty in", type: "select", options: WARRANTY_UNITS, default: "month" }, { name: "low_stock_threshold", label: "Low stock alert at", type: "number", default: 2 },
          { name: "track_serial", label: "Track serial numbers", type: "checkbox" }, { name: "is_active", label: "Show on website", type: "checkbox", default: true },
          { name: "is_featured", label: "Featured", type: "checkbox" }, { name: "is_deal", label: "Deal / offer", type: "checkbox" },
          { name: "deal_ends_at", label: "Deal ends", type: "datetime", showIf: (v) => v.is_deal },
          { name: "short_description", label: "Short description", full: true }, { name: "description", label: "Description", type: "textarea" },
          { name: "specifications", label: "Specifications", type: "json", default: [], render: ({ value, onChange, error }) => <SpecsEditor value={value} onChange={onChange} error={error} /> },
          { name: "compatible_with", label: "Works with (for accessories & games)", type: "multi", fk: { url: "/catalog/products/", label: "name" } },
          { name: "tags", label: "Search tags", full: true }, { name: "weight_kg", label: "Weight (shipping)", default: 1, render: ({ value, onChange, error }) => <WeightInput label="Weight (shipping)" value={value} onChange={onChange} error={error} /> },
          { name: "seo_title", label: "SEO title", full: true }, { name: "seo_description", label: "SEO description", type: "textarea", rows: 2 },
        ],
        editExtra: (row) => <ProductImages product={row} />,
      }} />
      <Modal open={imp} onClose={() => { setImp(false); setResult(null); }} title="Import products (CSV / Excel)"
        footer={<Button variant="primary" onClick={async () => {
          const f = fileRef.current?.files?.[0];
          if (!f) return toast("Choose a file", "bad");
          const fd = new FormData();
          fd.append("file", f);
          try { const r = await post("/catalog/products/import/", fd); setResult(r); qc.invalidateQueries({ queryKey: ["/catalog/products/"] }); } catch (e) { toast(e.message, "bad"); }
        }}>Import</Button>}>
        <div className="stack">
          <p className="small muted">Columns: <span className="mono">sku, name, category, brand, platform, condition, price, mrp, stock, hsn, gst_rate, warranty_months, warranty_unit (days / months / years), description</span>. Existing SKUs are updated; stock differences are saved as adjustments.</p>
          <input ref={fileRef} type="file" accept=".csv,.xlsx" />
          {result && <div className="alert ok small">Created {result.created}, updated {result.updated}.{result.errors.length > 0 && <div style={{ color: "var(--bad)" }}>{result.errors.join(" · ")}</div>}</div>}
        </div>
      </Modal>
    </>
  );
}

export function CatalogSetup() {
  const [tab, setTab] = useState("categories");
  const toast = useToast();
  const [imp, setImp] = useState(null);
  return (
    <div>
      <Tabs value={tab} onChange={setTab} tabs={[["categories", "Categories"], ["brands", "Brands"], ["collections", "Collections"], ["games", "Game lists"]]} />
      {tab === "categories" && <ResourcePage key="c" cfg={{
        title: "Categories", module: "catalog", endpoint: "/catalog/categories/", singular: "category", icon: "tag",
        columns: [{ key: "name", label: "Name", render: (r) => <span>{r.parent_name ? <span className="dim">{r.parent_name} › </span> : ""}<b>{r.name}</b></span> },
          { key: "product_count", label: "Products" }, { key: "sort_order", label: "Order" }, { key: "gst_rate", label: "GST %" }, { key: "is_active", label: "Visible", bool: true }],
        fields: [{ name: "name", label: "Name", required: true }, { name: "parent", label: "Parent category", type: "fk", fk: { url: "/catalog/categories/", tree: "parent" } },
          { name: "sort_order", label: "Sort order", type: "number", default: 0 }, { name: "icon", label: "Icon / emoji" },
          { name: "gst_rate", label: "Default GST % for this category", type: "number" }, { name: "hsn_code", label: "Default HSN" },
          { name: "is_active", label: "Visible", type: "checkbox", default: true }, { name: "show_in_menu", label: "Show in menu", type: "checkbox", default: true },
          { name: "description", label: "Description", type: "textarea" }, { name: "seo_title", label: "SEO title", full: true }, { name: "seo_description", label: "SEO description", full: true }],
        editExtra: (row, { qc }) => <div className="card mt"><h3>Category image</h3>{row.image_url && <img src={row.image_url} alt="" style={{ width: 120, borderRadius: 10 }} />}
          <input type="file" accept="image/*" onChange={async (e) => { const fd = new FormData(); fd.append("file", e.target.files[0]); try { await post(`/catalog/categories/${row.id}/image/`, fd); toast("Image saved"); qc.invalidateQueries({ queryKey: ["/catalog/categories/"] }); } catch (er) { toast(er.message, "bad"); } }} /></div>,
      }} />}
      {tab === "brands" && <ResourcePage key="b" cfg={{ title: "Brands", module: "catalog", endpoint: "/catalog/brands/", singular: "brand",
        columns: [{ key: "name", label: "Name" }, { key: "is_active", label: "Active", bool: true }],
        fields: [{ name: "name", label: "Name", required: true }, { name: "sort_order", label: "Order", type: "number", default: 0 }, { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />}
      {tab === "collections" && <ResourcePage key="co" cfg={{ title: "Collections", module: "catalog", endpoint: "/catalog/collections/", singular: "collection",
        columns: [{ key: "name", label: "Name" }, { key: "slug", label: "Slug" }, { key: "is_active", label: "Active", bool: true }],
        fields: [{ name: "name", label: "Name", required: true }, { name: "description", label: "Description", type: "textarea" },
          { name: "products", label: "Products", type: "multi", fk: { url: "/catalog/products/" } }, { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />}
      {tab === "games" && <ResourcePage key="g" cfg={{ title: "Game lists", module: "catalog", endpoint: "/catalog/game-titles/", singular: "game", sub: "Searchable list of game titles per platform (shown on the website)",
        toolbar: <Button icon="upload" onClick={() => setImp(true)}>Import CSV</Button>,
        columns: [{ key: "platform", label: "Platform", sort: true }, { key: "title", label: "Title", sort: true }, { key: "genre", label: "Genre" }, { key: "price_note", label: "Note" }, { key: "available", label: "Available", bool: true }],
        filters: [{ name: "platform", label: "Platform", options: ["PS2", "PS3", "PS4", "PS5", "PSP", "Switch", "Xbox"] }],
        fields: [{ name: "platform", label: "Platform", required: true }, { name: "title", label: "Title", required: true }, { name: "genre", label: "Genre" }, { name: "region", label: "Region" },
          { name: "price_note", label: "Price note" }, { name: "available", label: "Available", type: "checkbox", default: true }, { name: "product", label: "Linked product", type: "fk", fk: { url: "/catalog/products/" } }] }} />}
      <Modal open={!!imp} onClose={() => setImp(null)} title="Import game list" footer={null}>
        <p className="small muted">CSV / Excel columns: <span className="mono">platform, title, genre, region, price_note, available</span></p>
        <input type="file" accept=".csv,.xlsx" onChange={async (e) => { const fd = new FormData(); fd.append("file", e.target.files[0]); try { const r = await post("/catalog/game-titles/import/", fd); toast(`${r.imported} titles imported`); setImp(null); } catch (er) { toast(er.message, "bad"); } }} />
      </Modal>
    </div>
  );
}

export function Inventory() {
  const [tab, setTab] = useState("movements");
  return (
    <div>
      <Tabs value={tab} onChange={setTab} tabs={[["movements", "Stock in / out"], ["purchases", "Purchases"], ["suppliers", "Suppliers"], ["serials", "Serial numbers"], ["locations", "Locations"]]} />
      {tab === "movements" && <ResourcePage key="m" cfg={{
        title: "Stock movements", module: "inventory", endpoint: "/inventory/movements/", createLabel: "Stock entry", noEdit: true, noDelete: true, icon: "box",
        columns: [{ key: "created_at", label: "When", datetime: true }, { key: "product_name", label: "Product" }, { key: "type", label: "Type", badge: true },
          { key: "qty", label: "Qty", render: (r) => <b style={{ color: r.qty < 0 ? "var(--bad)" : "var(--ok)" }}>{r.qty > 0 ? "+" : ""}{r.qty}</b> },
          { key: "balance_after", label: "Balance" }, { key: "reference", label: "Reference" }, { key: "note", label: "Note" }, { key: "by", label: "By" }],
        filters: [{ name: "type", label: "Type", options: ["in", "out", "adjust", "transfer", "damaged", "sale", "return", "purchase", "order", "cancel", "buyback"] }, { name: "product", label: "Product", fk: { url: "/catalog/products/" } }],
        fields: [{ name: "product", label: "Product", type: "fk", required: true, fk: { url: "/catalog/products/", label: (p) => `${p.name} (stock ${p.stock_qty})` } },
          { name: "type", label: "Type", type: "select", required: true, options: [["in", "Stock in"], ["out", "Stock out"], ["adjust", "Adjustment (+/−)"], ["damaged", "Move to damaged"], ["transfer", "Transfer between locations"]] },
          { name: "qty", label: "Quantity", type: "number", required: true }, { name: "reference", label: "Reference" },
          { name: "location_from", label: "From location", type: "fk", fk: { url: "/inventory/locations/" }, showIf: (v) => v.type === "transfer" },
          { name: "location_to", label: "To location", type: "fk", fk: { url: "/inventory/locations/" }, showIf: (v) => v.type === "transfer" },
          { name: "note", label: "Note", full: true }],
      }} />}
      {tab === "purchases" && <ResourcePage key="p" cfg={{
        title: "Purchase records", module: "inventory", endpoint: "/inventory/purchases/", singular: "purchase",
        columns: [{ key: "date", label: "Date", date: true }, { key: "bill_no", label: "Bill no" }, { key: "supplier_name", label: "Supplier" }, { key: "total", label: "Total", money: true },
          { key: "stock_posted", label: "Stock posted", bool: true }],
        rowActions: (r, { qc, toast }) => !r.stock_posted && <Button size="sm" variant="ok" onClick={async () => { try { await post(`/inventory/purchases/${r.id}/post-stock/`); toast("Stock added"); qc.invalidateQueries({ queryKey: ["/inventory/purchases/"] }); } catch (e) { toast(e.message, "bad"); } }}>Post stock</Button>,
        fields: [{ name: "supplier", label: "Supplier", type: "fk", fk: { url: "/inventory/suppliers/" } }, { name: "bill_no", label: "Supplier bill no" }, { name: "date", label: "Date", type: "date", required: true },
          { name: "items", label: 'Items JSON: [{"product": id, "qty": 2, "unit_cost": 1000, "serials": "SN1\\nSN2"}]', type: "json", default: [] }, { name: "notes", label: "Notes", type: "textarea" }],
      }} />}
      {tab === "suppliers" && <ResourcePage key="s" cfg={{ title: "Suppliers", module: "inventory", endpoint: "/inventory/suppliers/", singular: "supplier",
        columns: [{ key: "name", label: "Name" }, { key: "phone", label: "Phone" }, { key: "gstin", label: "GSTIN" }, { key: "contact_person", label: "Contact" }],
        fields: [{ name: "name", label: "Name", required: true }, { name: "contact_person", label: "Contact person" }, { name: "phone", label: "Phone" }, { name: "email", label: "Email", type: "email" },
          { name: "gstin", label: "GSTIN" }, { name: "address", label: "Address", type: "textarea" }, { name: "notes", label: "Notes", type: "textarea" }] }} />}
      {tab === "serials" && <ResourcePage key="se" cfg={{ title: "Serial numbers", module: "inventory", endpoint: "/inventory/serials/", noDelete: true,
        columns: [{ key: "serial", label: "Serial" }, { key: "product_name", label: "Product" }, { key: "status", label: "Status", badge: true }, { key: "reference", label: "Reference" }],
        filters: [{ name: "status", label: "Status", options: ["in_stock", "sold", "returned", "damaged", "in_repair"] }],
        fields: [{ name: "product", label: "Product", type: "fk", required: true, fk: { url: "/catalog/products/" } }, { name: "serial", label: "Serial", required: true },
          { name: "status", label: "Status", type: "select", options: ["in_stock", "sold", "returned", "damaged", "in_repair"], default: "in_stock" }] }} />}
      {tab === "locations" && <ResourcePage key="l" cfg={{ title: "Stock locations", module: "inventory", endpoint: "/inventory/locations/", export: false,
        columns: [{ key: "name", label: "Name" }], fields: [{ name: "name", label: "Name", required: true }] }} />}
    </div>
  );
}

export function Coupons() {
  return <ResourcePage cfg={{
    title: "Coupons & offers", module: "coupons", endpoint: "/coupons/", singular: "coupon", icon: "tag",
    columns: [{ key: "code", label: "Code", render: (r) => <b className="mono">{r.code}</b> }, { key: "type", label: "Type", badge: true },
      { key: "value", label: "Value" }, { key: "min_order", label: "Min order", money: true }, { key: "used_count", label: "Used" }, { key: "ends_at", label: "Ends", date: true }, { key: "is_active", label: "Active", bool: true }],
    fields: [{ name: "code", label: "Code", required: true }, { name: "type", label: "Type", type: "select", required: true, options: [["percent", "Percentage"], ["flat", "Flat ₹"], ["free_shipping", "Free shipping"], ["bogo", "Buy 1 Get 1 (cheapest free)"]], default: "percent" },
      { name: "value", label: "Value (% or ₹)", type: "number", default: 0 }, { name: "max_discount", label: "Max discount ₹", type: "number" }, { name: "min_order", label: "Min order ₹", type: "number", default: 0 },
      { name: "starts_at", label: "Starts", type: "datetime" }, { name: "ends_at", label: "Ends", type: "datetime" }, { name: "usage_limit", label: "Total usage limit", type: "number" },
      { name: "per_customer_limit", label: "Per customer", type: "number", default: 1 }, { name: "categories", label: "Only for categories (empty = all)", type: "multi", fk: { url: "/catalog/categories/" } },
      { name: "description", label: "Description", full: true }, { name: "is_active", label: "Active", type: "checkbox", default: true }],
  }} />;
}

export function Website() {
  const [tab, setTab] = useState("banners");
  const toast = useToast();
  return (
    <div>
      <Tabs value={tab} onChange={setTab} tabs={[["banners", "Banners"], ["sections", "Homepage sections"], ["pages", "Pages & policies"], ["faqs", "FAQ"], ["testimonials", "Testimonials"], ["messages", "Contact inbox"], ["themes", "Themes"]]} />
      {tab === "banners" && <ResourcePage key="b" cfg={{ title: "Banners", module: "cms", endpoint: "/cms/banners/", singular: "banner",
        columns: [{ key: "image_url", label: "", render: (r) => (r.image_url ? <img src={r.image_url} alt="" style={{ width: 120, height: 48, objectFit: "cover", borderRadius: 8 }} /> : <span className="dim">no image</span>) },
          { key: "title", label: "Title" }, { key: "position", label: "Position", badge: true }, { key: "sort_order", label: "Order" }, { key: "is_active", label: "Active", bool: true }],
        fields: [{ name: "title", label: "Title", required: true, full: true }, { name: "subtitle", label: "Subtitle", full: true }, { name: "link", label: "Link (e.g. /category/ps5)" },
          { name: "button_text", label: "Button text" }, { name: "position", label: "Position", type: "select", options: [["hero", "Home hero"], ["offer", "Offer strip"], ["category", "Category"]], default: "hero" },
          { name: "sort_order", label: "Order", type: "number", default: 0 }, { name: "starts_at", label: "Show from", type: "datetime" }, { name: "ends_at", label: "Show until", type: "datetime" },
          { name: "is_active", label: "Active", type: "checkbox", default: true }],
        editExtra: (row, { qc }) => <div className="card mt stack"><h3>Images</h3>
          {["image", "mobile_image"].map((fld) => <div key={fld} className="field"><label>{fld === "image" ? "Desktop image (1600×640)" : "Mobile image (optional)"}</label>
            <input type="file" accept="image/*" onChange={async (e) => { const fd = new FormData(); fd.append("file", e.target.files[0]); fd.append("field", fld); try { await post(`/cms/banners/${row.id}/upload/`, fd); toast("Uploaded"); qc.invalidateQueries({ queryKey: ["/cms/banners/"] }); } catch (er) { toast(er.message, "bad"); } }} /></div>)}</div> }} />}
      {tab === "sections" && <ResourcePage key="s" cfg={{ title: "Homepage sections", module: "cms", endpoint: "/cms/sections/", singular: "section", export: false,
        intro: <SectionHelp />,
        columns: [{ key: "sort_order", label: "Order" }, { key: "type", label: "Type", badge: true }, { key: "title", label: "Title" }, { key: "is_active", label: "Active", bool: true }],
        fields: [{ name: "type", label: "Type", type: "select", required: true, options: [["hero", "Hero banners"], ["category_tiles", "Category tiles"], ["featured", "Featured products"], ["deals", "Deals + countdown"], ["trust", "Trust badges"], ["brands", "Brand strip"], ["testimonials", "Testimonials"], ["collection", "Collection"], ["new", "New arrivals"], ["sell_cta", "Sell/Exchange banner"], ["store_visit", "Visit our store"]] },
          { name: "title", label: "Title" }, { name: "subtitle", label: "Subtitle" }, { name: "sort_order", label: "Order", type: "number", default: 0 },
          { name: "config", label: 'Config JSON e.g. {"limit": 8, "collection": "ps5-bundles"}', type: "json", default: {} }, { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />}
      {tab === "pages" && <ResourcePage key="p" cfg={{ title: "Pages & policies", module: "cms", endpoint: "/cms/pages/", singular: "page",
        columns: [{ key: "title", label: "Title" }, { key: "slug", label: "URL", render: (r) => <a href={`/page/${r.slug}`} target="_blank" rel="noreferrer">/page/{r.slug}</a> }, { key: "show_in_footer", label: "Footer", bool: true }, { key: "is_active", label: "Active", bool: true }],
        fields: [{ name: "title", label: "Title", required: true }, { name: "slug", label: "URL slug", required: true }, { name: "body", label: "Text (# heading, - bullet)", type: "textarea", rows: 14 },
          { name: "seo_description", label: "SEO description", full: true }, { name: "show_in_footer", label: "Show in footer", type: "checkbox", default: true }, { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />}
      {tab === "faqs" && <ResourcePage key="f" cfg={{ title: "FAQ", module: "cms", endpoint: "/cms/faqs/", singular: "question",
        columns: [{ key: "question", label: "Question" }, { key: "category", label: "Category" }, { key: "is_active", label: "Active", bool: true }],
        fields: [{ name: "question", label: "Question", required: true, full: true }, { name: "answer", label: "Answer", type: "textarea", required: true }, { name: "category", label: "Category" },
          { name: "sort_order", label: "Order", type: "number", default: 0 }, { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />}
      {tab === "testimonials" && <ResourcePage key="t" cfg={{ title: "Testimonials", module: "cms", endpoint: "/cms/testimonials/", singular: "testimonial",
        intro: <div className="alert info small mb">Only publish real customer feedback (with their permission).</div>,
        columns: [{ key: "name", label: "Name" }, { key: "text", label: "Text", render: (r) => <span className="ellipsis" style={{ maxWidth: 380, display: "inline-block" }}>{r.text}</span> }, { key: "rating", label: "★" }, { key: "is_active", label: "Active", bool: true }],
        fields: [{ name: "name", label: "Customer name", required: true }, { name: "location", label: "Area / city" }, { name: "rating", label: "Rating", type: "number", default: 5 },
          { name: "text", label: "Text", type: "textarea", required: true }, { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />}
      {tab === "messages" && <ResourcePage key="m" cfg={{ title: "Contact inbox", module: "cms", endpoint: "/cms/messages/", noCreate: true,
        columns: [{ key: "created_at", label: "When", datetime: true }, { key: "name", label: "Name" }, { key: "phone", label: "Phone" }, { key: "subject", label: "Subject" }, { key: "message", label: "Message" }, { key: "status", label: "Status", badge: true }],
        filters: [{ name: "status", label: "Status", options: ["new", "replied", "closed"] }],
        fields: [{ name: "status", label: "Status", type: "select", options: ["new", "replied", "closed"] }, { name: "notes", label: "Internal notes", type: "textarea" }, { name: "message", label: "Message", type: "textarea", readOnly: true }] }} />}
      {tab === "themes" && <ResourcePage key="th" cfg={{ title: "Store themes", module: "cms", endpoint: "/cms/themes/", singular: "theme", export: false,
        intro: <div className="alert info small mb">Customers choose a theme from the header dropdown. The default theme is shown until they choose. Keep text readable on the background.</div>,
        columns: [{ key: "preview", label: "Preview", render: (r) => <div style={{ display: "flex", alignItems: "center", gap: 8, background: r.bg, border: `1px solid ${r.line}`, borderRadius: 10, padding: "6px 10px", width: 170 }}>
            <span style={{ background: r.panel, color: r.text, borderRadius: 6, padding: "2px 8px", fontSize: 12 }}>Aa</span>
            <span style={{ background: `linear-gradient(135deg, ${r.accent}, ${r.accent2})`, borderRadius: 6, width: 54, height: 18 }} /></div> },
          { key: "name", label: "Name" }, { key: "mode", label: "Mode", badge: true }, { key: "sort_order", label: "Order" }, { key: "is_default", label: "Default", bool: true }, { key: "is_active", label: "Active", bool: true }],
        fields: [{ name: "name", label: "Name", required: true }, { name: "mode", label: "Mode", type: "select", options: [["dark", "Dark"], ["light", "Light"]], default: "dark" },
          { name: "bg", label: "Page background", type: "color", default: "#0b0d14" }, { name: "panel", label: "Card background", type: "color", default: "#141826" },
          { name: "line", label: "Border", type: "color", default: "#262c40" }, { name: "text", label: "Text", type: "color", default: "#e8eaf3" },
          { name: "muted", label: "Secondary text", type: "color", default: "#9aa3bd" }, { name: "accent", label: "Accent 1 (buttons)", type: "color", default: "#8b5cf6" },
          { name: "accent2", label: "Accent 2 (gradient end)", type: "color", default: "#22d3ee" }, { name: "sort_order", label: "Order", type: "number", default: 0 },
          { name: "is_default", label: "Default theme", type: "checkbox", default: false }, { name: "is_active", label: "Active", type: "checkbox", default: true }] }} />}
    </div>
  );
}

const SECTION_EXAMPLES = {
  "All sections": { label: "SMALL LABEL ABOVE THE HEADING", hi: { label: "हिंदी लेबल", title: "हिंदी हेडिंग", subtitle: "हिंदी उपशीर्षक" } },
  hero: { pills: ["Fast delivery in Indore", "Exchange available"], bullets: ["Every device tested", "GST invoice"], secondary_button: { text: "Upgrade your console", link: "/exchange" },
    card: { title: "Same-day pickup", text: "Order before 5 PM", badge: "In stock" }, footer_note: "Shop open daily at MG Road" },
  category_tiles: { label: "SHOP BY PLATFORM", subtitle: "Genuine stock, checked in our Indore store", show_stock: true },
  deals: { label: "LIMITED OFFERS", countdown_label: "OFFER ENDS IN" },
  featured: { label: "OUR PICKS", view_all_link: "/search?sort=popular", view_all_text: "View all", limit: 8 },
  collection: { collection: "ps5-bundles", limit: 8, view_all_link: "/search" },
  trust: { items: [{ emoji: "🛡️", title: "Warranty", text: "On consoles & pre-owned" }, { icon: "truck", title: "Free delivery", text: "Above ₹999" }] },
  testimonials: { label: "REVIEWS", show_summary: true },
  sell_cta: { label: "SERVICES", subtitle: "Pay only the difference", cards: [{ icon: "🔄", color: "violet", badge: "Exchange", title: "PS4 → PS5", text: "Get an offer for your old console", stats: [{ label: "Turnaround", value: "Same day" }], button: "Get exchange value", link: "/exchange" }] },
  store_visit: { badge: "Open today till 9 PM", text: "Walk in, test any console before you buy.", stats: [{ value: "6", label: "Demo stations" }], maps_link: "https://maps.app.goo.gl/…", maps_button: "Get directions", call_button: "Call store" },
};

function SectionHelp() {
  return (
    <details className="card mb small">
      <summary className="bold" style={{ cursor: "pointer" }}>How to edit homepage text (config examples)</summary>
      <div className="stack mt">
        <p className="muted">Title and Subtitle fields set the heading. Everything else goes in <b>Config JSON</b>. Leave a key out to hide that item. Hero headline = the banner Title; use <code>|</code> for the coloured second line, e.g. <code>NEXT-GEN GAMING|HAS ARRIVED</code>. Trust badges default to Settings → Store. Use only claims that are true for your shop.</p>
        {Object.entries(SECTION_EXAMPLES).map(([k, v]) => (
          <div key={k}><b>{k}</b><pre className="mono" style={{ whiteSpace: "pre-wrap", background: "var(--bg2)", padding: 10, borderRadius: 8, margin: "4px 0 0" }}>{JSON.stringify(v, null, 1)}</pre></div>
        ))}
      </div>
    </details>
  );
}

export function Reviews() {
  return <ResourcePage cfg={{ title: "Reviews", module: "reviews", endpoint: "/catalog/reviews/", noCreate: true, icon: "star",
    columns: [{ key: "product_name", label: "Product" }, { key: "name", label: "By" }, { key: "rating", label: "★" }, { key: "title", label: "Title" }, { key: "body", label: "Review" },
      { key: "verified_purchase", label: "Verified", bool: true }, { key: "status", label: "Status", badge: true }],
    filters: [{ name: "status", label: "Status", options: ["pending", "approved", "rejected"] }], params: undefined,
    rowActions: (r, { qc, toast }) => r.status === "pending" && <>
      <Button size="sm" variant="ok" onClick={async () => { await patch(`/catalog/reviews/${r.id}/`, { status: "approved" }); toast("Approved"); qc.invalidateQueries({ queryKey: ["/catalog/reviews/"] }); }}>Approve</Button>
      <Button size="sm" variant="danger" onClick={async () => { await patch(`/catalog/reviews/${r.id}/`, { status: "rejected" }); toast("Rejected"); qc.invalidateQueries({ queryKey: ["/catalog/reviews/"] }); }}>Reject</Button></>,
    fields: [{ name: "status", label: "Status", type: "select", options: ["pending", "approved", "rejected"] }, { name: "title", label: "Title" }, { name: "body", label: "Review", type: "textarea" }] }} />;
}

export function Orders() {
  return <ResourcePage cfg={{ title: "Online orders", module: "orders", endpoint: "/orders/", noCreate: true, noEdit: true, icon: "cart", rowLink: (r) => `/admin/orders/${r.id}`,
    columns: [{ key: "number", label: "Order", render: (r) => <b>{r.number}</b> }, { key: "created_at", label: "Date", datetime: true, sort: true }, { key: "name", label: "Customer", render: (r) => <div>{r.name}<div className="small muted">{r.phone} · {r.city}</div></div> },
      { key: "total", label: "Total", money: true, sort: true }, { key: "payment_method", label: "Pay via", badge: true }, { key: "payment_status", label: "Payment", badge: true }, { key: "status", label: "Status", badge: true }],
    filters: [{ name: "status", label: "Status", options: ["pending_payment", "placed", "confirmed", "packed", "shipped", "out_for_delivery", "delivered", "ready_for_pickup", "cancelled", "returned"] },
      { name: "payment_status", label: "Payment", options: ["pending", "submitted", "paid", "failed", "refunded", "cod"] }, { name: "payment_method", label: "Method", options: ["razorpay", "upi", "bank", "cod"] }] }} />;
}

export function OrderDetail() {
  const { id } = useParams();
  const { can } = useAuth();
  const toast = useToast();
  const [st, setSt] = useState("");
  const { data: o, isLoading, refetch } = useQuery({ queryKey: ["order", id], queryFn: () => get(`/orders/${id}/full/`) });
  if (isLoading) return <Loading />;
  if (!o) return <Empty title="Order not found" />;
  const act = async (fn, msg) => { try { await fn(); toast(msg); refetch(); } catch (e) { toast(e.message, "bad"); } };
  return (
    <div>
      <PageHead title={o.number} crumbs={["Orders"]} sub={`${dateTime(o.created_at)} · ${o.name} · ${o.phone}`}>
        <Badge status={o.status}>{o.status_label}</Badge><Badge status={o.payment_status} />
        {can("orders", "edit") && <><Select value={st} placeholder="Change status…" onChange={(e) => setSt(e.target.value)} options={["confirmed", "packed", "shipped", "out_for_delivery", "delivered", "ready_for_pickup", "cancelled", "returned"].map((s) => [s, label(s)])} />
          {st && <Button variant="primary" onClick={() => act(() => post(`/orders/${id}/set-status/`, { status: st }), "Updated").then(() => setSt(""))}>Apply</Button>}</>}
      </PageHead>
      <div className="grid" style={{ gridTemplateColumns: "minmax(0,1fr) 340px" }}>
        <div className="stack">
          <div className="card flat table-wrap"><table className="t"><thead><tr><th>Item</th><th>Qty</th><th className="right">Price</th><th className="right">Total</th></tr></thead>
            <tbody>{o.items.map((i, k) => <tr key={k}><td>{i.name}</td><td>{i.qty}</td><td className="right">{money(i.price)}</td><td className="right">{money(i.total)}</td></tr>)}</tbody></table>
            <div className="kv" style={{ padding: 16 }}><div>Subtotal</div><div className="right">{money(o.subtotal)}</div><div>Discount</div><div className="right">− {money(o.discount)}</div><div>Shipping</div><div className="right">{money(o.shipping)}</div>{Number(o.cod_fee) > 0 && <><div>COD fee</div><div className="right">{money(o.cod_fee)}</div></>}<div><b>Total</b></div><div className="right"><b>{money(o.total)}</b></div></div></div>
          <div className="card"><h3>Payments</h3>{o.payments.map((p) => <div key={p.id} className="row between small" style={{ padding: "6px 0" }}><span>{p.method} · {p.mode} {p.utr && `· UTR ${p.utr}`} {p.razorpay_payment_id}</span><span className="row"><b>{money(p.amount)}</b><Badge status={p.status} />
            {p.status === "submitted" && can("payments", "approve") && <Button size="sm" variant="ok" onClick={() => act(() => post(`/payments/${p.id}/verify/`), "Payment verified")}>Verify</Button>}
            {p.status === "submitted" && can("payments", "reject") && <Button size="sm" variant="danger" onClick={() => act(() => post(`/payments/${p.id}/reject/`, { reason: "UTR not found" }), "Rejected")}>Reject</Button>}
            {p.proof && <a className="btn sm" href={`/media/${p.proof}`} target="_blank" rel="noreferrer">Proof</a>}</span></div>)}{!o.payments.length && <div className="small muted">No payment record ({o.payment_method}).</div>}</div>
          <div className="card"><h3>Timeline</h3><Timeline items={o.timeline} /></div>
        </div>
        <div className="stack">
          <div className="card small"><h3>Deliver to</h3><b>{o.name}</b><div>{o.address}</div><div>{o.phone} {o.email}</div>{o.gstin && <div>GSTIN {o.gstin}</div>}<div className="mt"><Badge status={o.delivery_mode}>{o.delivery_mode === "pickup" ? "Store pickup" : "Ship"}</Badge></div>{o.customer_id && <Link to={`/admin/customers/${o.customer_id}`}>Customer 360 →</Link>}</div>
          <div className="card stack tight"><h3>Fulfilment</h3>
            {o.invoice_id ? <Link className="btn" to={`/admin/billing/${o.invoice_id}`}>Open invoice</Link> : can("orders", "approve") && <Button onClick={() => act(() => post(`/orders/${id}/make-invoice/`), "Invoice created")}>Generate GST invoice</Button>}
            {can("shipping", "add") && o.delivery_mode === "ship" && <Button icon="truck" onClick={() => act(() => post("/shipments/", { target: "order", id: o.id, direction: "forward" }), "Shipment draft – confirm it in Shipments")}>Create shipment</Button>}
            {o.shipments.map((s, k) => <div key={k} className="small">{s.courier} {s.awb} <Badge status={s.status} /></div>)}
            <Link className="small" to="/admin/shipments">Go to Shipments →</Link>
          </div>
        </div>
      </div>
    </div>
  );
}

export function Payments() {
  return <ResourcePage cfg={{ title: "Payments", module: "payments", endpoint: "/payments/", noCreate: true, noEdit: true, noDelete: true, icon: "wallet",
    columns: [{ key: "created_at", label: "When", datetime: true }, { key: "order_number", label: "Order" }, { key: "customer", label: "Customer" }, { key: "method", label: "Method", badge: true },
      { key: "amount", label: "Amount", money: true }, { key: "utr", label: "UTR / ref", render: (r) => r.utr || r.razorpay_payment_id || "—" }, { key: "mode", label: "Mode", badge: true }, { key: "status", label: "Status", badge: true }],
    filters: [{ name: "status", label: "Status", options: ["created", "submitted", "paid", "failed", "rejected", "refunded"] }, { name: "method", label: "Method", options: ["razorpay", "upi", "bank"] }],
    rowActions: (r, { qc, toast, can, confirm }) => <>
      {r.proof_url && <a className="btn sm" href={r.proof_url} target="_blank" rel="noreferrer">Proof</a>}
      {r.status === "submitted" && can("payments", "approve") && <Button size="sm" variant="ok" onClick={async () => { try { await post(`/payments/${r.id}/verify/`); toast("Verified – order marked paid"); qc.invalidateQueries({ queryKey: ["/payments/"] }); } catch (e) { toast(e.message, "bad"); } }}>Verify</Button>}
      {r.status === "submitted" && can("payments", "reject") && <Button size="sm" variant="danger" onClick={async () => { const reason = await confirm({ title: "Reject payment", reason: true, reasonRequired: true, danger: true }); if (!reason) return; await post(`/payments/${r.id}/reject/`, { reason }); qc.invalidateQueries({ queryKey: ["/payments/"] }); }}>Reject</Button>}
      {["paid", "partially_refunded"].includes(r.status) && can("payments", "manage") && <Button size="sm" onClick={async () => { const ok = await confirm({ title: `Refund ${money(r.amount - r.refund_amount)}?`, danger: true, okText: "Refund" }); if (!ok) return; try { await post(`/payments/${r.id}/refund/`, {}); toast("Refunded"); qc.invalidateQueries({ queryKey: ["/payments/"] }); } catch (e) { toast(e.message, "bad"); } }}>Refund</Button>}
    </> }} />;
}

export function Shipments() {
  const [sp] = useSearchParams();
  const [cfm, setCfm] = useState(null);
  const toast = useToast();
  const qc = useQueryClient();
  const { can } = useAuth();
  const refresh = () => qc.invalidateQueries({ queryKey: ["/shipments/"] });
  return (
    <>
      <ResourcePage cfg={{ title: "Shipments (Shiprocket)", module: "shipping", endpoint: "/shipments/", noCreate: true, noEdit: true, icon: "truck",
        sub: "Every shipment needs admin confirmation and client confirmation before booking.", params: sp.get("ref") ? { search: sp.get("ref") } : undefined,
        toolbar: can("shipping", "edit") && <Button icon="refresh" onClick={async () => { const r = await post("/shipments-simulate/").catch((e) => ({ detail: e.message })); toast(r.advanced !== undefined ? `Mock: advanced ${r.advanced} shipments` : r.detail, r.advanced !== undefined ? "ok" : "bad"); refresh(); }}>Simulate tracking (mock)</Button>,
        columns: [{ key: "ref", label: "For", render: (r) => <div><b>{r.ref}</b><div className="small muted">{r.target_type} · {r.direction}</div></div> }, { key: "name", label: "Customer", render: (r) => <div>{r.name}<div className="small muted">{r.city} {r.pincode}</div></div> },
          { key: "status", label: "Status", badge: true }, { key: "admin_confirmed_at", label: "Admin ✓", render: (r) => (r.admin_confirmed_at ? <Badge status="ok">{r.admin_confirmed_by_name}</Badge> : <Badge status="pending">No</Badge>) },
          { key: "client_confirmed", label: "Client ✓", bool: true }, { key: "awb", label: "AWB", render: (r) => r.awb ? <span>{r.courier}<div className="mono small">{r.awb}</div></span> : "—" }, { key: "mode", label: "Mode", badge: true },
          { key: "last_error", label: "Last error", render: (r) => (r.last_error ? <span className="small" style={{ color: "var(--bad)", maxWidth: 260, display: "inline-block", wordBreak: "break-word" }} title={r.last_error}>{r.last_error}</span> : "—") }],
        filters: [{ name: "status", label: "Status", options: ["awaiting_confirmation", "pickup_scheduled", "picked_up", "in_transit", "out_for_delivery", "delivered", "cancelled", "failed"] }, { name: "direction", label: "Direction", options: ["forward", "reverse"] }],
        rowActions: (r) => <>
          {["awaiting_confirmation", "failed", "draft"].includes(r.status) && can("shipping", "approve") && <Button size="sm" onClick={() => setCfm({ ...r, client: r.client_confirmed })}>Confirm & book</Button>}
          {r.awb && <Button size="sm" variant="ghost" onClick={async () => { await post(`/shipments/${r.id}/refresh/`); refresh(); }}>Track</Button>}
          {r.label_url && <a className="btn sm" href={r.label_url} target="_blank" rel="noreferrer">Label</a>}
          {can("shipping", "approve") && !["delivered", "cancelled", "rto"].includes(r.status) && <Button size="sm" variant="ghost" onClick={async () => {
            const reason = window.prompt("Cancel this shipment? Reason:", "Cancelled by admin");
            if (reason === null) return;
            try { await post(`/shipments/${r.id}/cancel/`, { reason }); toast(r.mode === "LIVE" && r.awb ? "Cancelled here and in Shiprocket" : "Shipment cancelled"); }
            catch (e) {
              if (!e.data?.shiprocket_error || !window.confirm(`${e.message}\n\nCancel here only (not in Shiprocket)?`)) { toast(e.message, "bad"); refresh(); return; }
              try { await post(`/shipments/${r.id}/cancel/`, { reason, local_only: true }); toast("Cancelled here only"); } catch (e2) { toast(e2.message, "bad"); }
            }
            refresh();
          }}>Cancel</Button>}
        </> }} />
      <Modal open={!!cfm} onClose={() => setCfm(null)} title={`Book shipment ${cfm?.ref}`} footer={<>
        <Button onClick={async () => { try { await post(`/shipments/${cfm.id}/confirm/`, { client_confirmed: cfm.client, weight_kg: cfm.weight_kg, courier_id: cfm.courier_id }); toast("Confirmation saved"); refresh(); } catch (e) { toast(e.message, "bad"); } }}>Save confirmation</Button>
        <Button variant="primary" onClick={async () => { try { await post(`/shipments/${cfm.id}/confirm/`, { client_confirmed: cfm.client, weight_kg: cfm.weight_kg, courier_id: cfm.courier_id }); await post(`/shipments/${cfm.id}/book/`); toast("Booked with Shiprocket"); setCfm(null); refresh(); } catch (e) { toast(e.message, "bad"); setCfm((x) => x && { ...x, last_error: e.message }); refresh(); } }}>Confirm & book now</Button></>}>
        {cfm && <ShipConfirm s={cfm} set={setCfm} />}
      </Modal>
    </>
  );
}

function ShipConfirm({ s, set }) {
  const { data } = useQuery({ queryKey: ["rates", s.pincode, s.weight_kg], queryFn: () => get("/shipments/rates/", { pincode: s.pincode, weight: s.weight_kg, cod: Number(s.cod_amount) > 0 ? 1 : 0 }) });
  return (
    <div className="stack">
      <div className="small">{s.direction === "reverse" ? "Pickup from" : "Deliver to"}: <b>{s.name}</b>, {s.address}, {s.city} {s.pincode} · {s.phone}</div>
      <div className="grid g2"><WeightInput label="Weight" value={s.weight_kg} onChange={(v) => set({ ...s, weight_kg: v })} />
        <Select label="Courier" value={s.courier_id || ""} placeholder="Shiprocket recommended" onChange={(e) => set({ ...s, courier_id: e.target.value })} options={(data?.couriers || []).map((c) => [c.courier_id, `${c.name} – ₹${c.rate} – ${c.etd || c.days + " days"}`])} /></div>
      {data?.mode === "MOCK" && <div className="alert info small">Shiprocket is in MOCK mode – booking is simulated.</div>}
      {s.last_error && <div className="alert bad small">{s.last_error}</div>}
      <label className="check"><input type="checkbox" checked={!!s.client} onChange={(e) => set({ ...s, client: e.target.checked })} /><span>Client has confirmed this shipment (address, date, charges)</span></label>
    </div>
  );
}

export const __rows = rows;