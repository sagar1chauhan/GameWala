import { useQuery } from "@tanstack/react-query";
import { createContext, useContext } from "react";
import { get } from "./api";

const SiteCtx = createContext({ business: {}, store: {} });

export function SiteProvider({ children }) {
  const { data } = useQuery({ queryKey: ["public-settings"], queryFn: () => get("/settings/public/"), staleTime: 5 * 60e3 });
  return <SiteCtx.Provider value={data || { business: {}, store: {} }}>{children}</SiteCtx.Provider>;
}

export const useSite = () => useContext(SiteCtx);

export function waLink(number, text = "") {
  const n = (number || "").replace(/\D/g, "");
  if (!n) return null;
  return `https://wa.me/${n.length === 10 ? "91" + n : n}${text ? "?text=" + encodeURIComponent(text) : ""}`;
}
