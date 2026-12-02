const inr = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const inr2 = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 2 });

export const money = (value, exact = false) => {
  const n = Number(value || 0);
  const v = Number.isFinite(n) ? n : 0;
  return (exact || Math.round(v * 100) % 100 !== 0 ? inr2 : inr).format(v);
};

export const num = (v) => new Intl.NumberFormat("en-IN").format(Number(v || 0));

const TZ = "Asia/Kolkata";
export const date = (v) => (v ? new Date(v.length === 10 ? v + "T00:00:00+05:30" : v).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric", timeZone: TZ }) : "—");
export const dateTime = (v) => (v ? new Date(v).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit", timeZone: TZ }) : "—");
export const time = (v) => (v ? new Date(v).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", timeZone: TZ }) : "—");
export const today = () => new Date(Date.now() + 5.5 * 3600e3).toISOString().slice(0, 10);
export const thisMonth = () => today().slice(0, 7);

export const label = (s) => (s || "").toString().replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());

export const validPhone = (p) => /^[6-9]\d{9}$/.test((p || "").replace(/\D/g, "").slice(-10));
export const validPin = (p) => /^[1-9]\d{5}$/.test(p || "");
export const cleanPhone = (p) => (p || "").replace(/\D/g, "").slice(-10);

const GST_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ";
export function validGstin(g) {
  g = (g || "").trim().toUpperCase();
  if (!/^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$/.test(g)) return false;
  let total = 0;
  for (let i = 0; i < 14; i++) {
    const p = GST_CHARS.indexOf(g[i]) * (i % 2 ? 2 : 1);
    total += Math.floor(p / 36) + (p % 36);
  }
  return GST_CHARS[(36 - (total % 36)) % 36] === g[14];
}

export const INDIAN_STATES = [
  "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana", "Himachal Pradesh",
  "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland", "Odisha",
  "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
  "Andaman and Nicobar Islands", "Chandigarh", "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir",
  "Ladakh", "Lakshadweep", "Puducherry",
];

/** "15 days", "1 year", "6 months" – empty when there is no warranty. */
export const warrantyText = (qty, unit = "month") => {
  const n = Number(qty || 0);
  if (n <= 0) return "";
  const word = { day: "day", year: "year" }[unit] || "month";
  return `${n} ${word}${n === 1 ? "" : "s"}`;
};
/** 0.35 → "350 g", 3.2 → "3.2 kg" */
export const weightText = (kg) => {
  const n = Number(kg || 0);
  if (n <= 0) return "";
  return n < 1 ? `${Math.round(n * 1000)} g` : `${+n.toFixed(3)} kg`;
};
export const WARRANTY_UNITS = [["day", "Days"], ["month", "Months"], ["year", "Years"]];