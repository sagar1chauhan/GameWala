// Small fetch wrapper: session cookie + CSRF header, JSON / FormData, friendly errors.
const BASE = "/api";

function cookie(name) {
  const m = document.cookie.match(new RegExp("(^|;\\s*)" + name + "=([^;]*)"));
  return m ? decodeURIComponent(m[2]) : "";
}

let csrfReady = null;
export function ensureCsrf() {
  if (cookie("csrftoken")) return Promise.resolve();
  if (!csrfReady) csrfReady = fetch(BASE + "/auth/csrf/", { credentials: "same-origin" }).catch(() => {});
  return csrfReady;
}

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data || {};
  }
}

function flatten(v) {
  if (v == null) return "";
  if (Array.isArray(v)) return v.map(flatten).join(" ");
  if (typeof v === "object") return Object.values(v).map(flatten).join(" ");
  return String(v);
}

export function errorText(data, fallback = "Something went wrong. Please try again.") {
  if (!data) return fallback;
  if (typeof data === "string") return data.slice(0, 300);
  if (data.detail) return flatten(data.detail);
  const first = Object.entries(data)[0];
  return first ? `${first[0].replace(/_/g, " ")}: ${flatten(first[1])}` : fallback;
}

export function fieldErrors(err) {
  const d = err?.data?.errors || err?.data || {};
  const out = {};
  Object.entries(d).forEach(([k, v]) => {
    if (k !== "detail" && k !== "needs_confirm") out[k] = flatten(v);
  });
  return out;
}

export async function api(path, { method = "GET", body, params, raw = false, headers = {} } = {}) {
  let url = path.startsWith("http") ? path : BASE + path;
  if (params) {
    const q = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") q.append(k, v);
    });
    const s = q.toString();
    if (s) url += (url.includes("?") ? "&" : "?") + s;
  }
  const opts = { method, credentials: "same-origin", headers: { Accept: "application/json", ...headers } };
  if (method !== "GET" && method !== "HEAD") {
    await ensureCsrf();
    opts.headers["X-CSRFToken"] = cookie("csrftoken");
    if (body instanceof FormData) opts.body = body;
    else if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
  }
  let res;
  try {
    res = await fetch(url, opts);
  } catch {
    throw new ApiError("Cannot reach the server. Check your internet / that the backend is running.", 0);
  }
  if (raw) {
    if (!res.ok) throw new ApiError("Download failed", res.status);
    return res;
  }
  if (res.status === 204) return null;
  const type = res.headers.get("content-type") || "";
  const data = type.includes("json") ? await res.json().catch(() => ({})) : await res.text();
  if (res.ok && !type.includes("json")) throw new ApiError("Server se sahi jawab nahi aaya (API route check karein).", 502);
  if (!res.ok) throw new ApiError(errorText(data), res.status, typeof data === "object" ? data : { detail: data });
  return data;
}

export const get = (p, params) => api(p, { params });
export const post = (p, body) => api(p, { method: "POST", body });
export const put = (p, body) => api(p, { method: "PUT", body });
export const patch = (p, body) => api(p, { method: "PATCH", body });
export const del = (p, body) => api(p, { method: "DELETE", body });

// list endpoints may be paginated ({results}) or plain arrays
export const rows = (d) => (Array.isArray(d) ? d : d?.results || []);

export async function download(path, filename, params) {
  const res = await api(path, { raw: true, params });
  const blob = await res.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  setTimeout(() => {
    URL.revokeObjectURL(a.href);
    a.remove();
  }, 500);
}

export function openPdf(path) {
  window.open(BASE + path, "_blank", "noopener");
}