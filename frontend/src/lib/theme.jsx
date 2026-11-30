// Store colour themes: admin manages them (Admin → Website → Themes), customers pick one in the header.
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { get } from "./api";

const KEY = "gw_theme";
const VARS = ["--bg", "--bg2", "--panel", "--panel2", "--line", "--line2", "--text", "--muted", "--dim", "--acc", "--acc2", "--acc-soft", "--grad", "color-scheme"];

export function applyTheme(t) {
  const root = document.documentElement;
  if (!t) {
    VARS.forEach((v) => root.style.removeProperty(v));
    return;
  }
  const mix = (a, b, pct) => `color-mix(in srgb, ${a} ${pct}%, ${b})`;
  const vars = {
    "--bg": t.bg, "--bg2": mix(t.bg, t.text, 95), "--panel": t.panel, "--panel2": mix(t.panel, t.text, 94),
    "--line": t.line, "--line2": mix(t.line, t.text, 85), "--text": t.text, "--muted": t.muted, "--dim": mix(t.muted, t.bg, 70),
    "--acc": t.accent, "--acc2": t.accent2, "--acc-soft": mix(t.accent, "transparent", 14),
    "--grad": `linear-gradient(135deg, ${t.accent}, ${t.accent2})`, "color-scheme": t.mode,
  };
  Object.entries(vars).forEach(([k, v]) => root.style.setProperty(k, v));
  root.dataset.theme = t.mode;
}

export function useStoreThemes() {
  const { data } = useQuery({ queryKey: ["store-themes"], queryFn: () => get("/store/themes/"), staleTime: 10 * 60e3 });
  const themes = Array.isArray(data) ? data : [];
  const [chosen, setChosen] = useState(() => {
    try { return localStorage.getItem(KEY) || ""; } catch { return ""; }
  });
  const current = themes.find((t) => String(t.id) === chosen) || themes.find((t) => t.is_default) || themes[0] || null;
  useEffect(() => {
    if (current) applyTheme(current);
    else document.documentElement.dataset.theme = "dark";
  }, [current]);
  useEffect(() => () => applyTheme(null), []);
  const choose = (id) => {
    setChosen(String(id));
    try { localStorage.setItem(KEY, String(id)); } catch { /* ignore */ }
  };
  return { themes, current, choose };
}

export function ThemePicker({ themes, current, choose }) {
  if (themes.length < 2) return null;
  return (
    <select className="input theme-select" aria-label="Theme" title="Theme" value={current?.id ?? ""} onChange={(e) => choose(e.target.value)}>
      {themes.map((t) => <option key={t.id} value={t.id}>🎨 {t.name}</option>)}
    </select>
  );
}