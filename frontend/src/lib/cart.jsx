import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";

const KEY = "gw_cart_v1";
const CartCtx = createContext(null);

function load() {
  try {
    return JSON.parse(localStorage.getItem(KEY) || "[]");
  } catch {
    return [];
  }
}

export function CartProvider({ children }) {
  const [items, setItems] = useState(load);
  useEffect(() => {
    try {
      localStorage.setItem(KEY, JSON.stringify(items));
    } catch {
      /* storage may be unavailable */
    }
  }, [items]);

  const add = useCallback((product, qty = 1, variant = null) => {
    setItems((cur) => {
      const i = cur.findIndex((x) => x.product === product.id && x.variant === variant);
      if (i >= 0) {
        const n = [...cur];
        n[i] = { ...n[i], qty: Math.min(20, n[i].qty + qty) };
        return n;
      }
      return [...cur, { product: product.id, variant, qty, name: product.name, price: product.price, image: product.image, slug: product.slug }];
    });
  }, []);
  const setQty = useCallback((product, variant, qty) => setItems((cur) => cur.map((x) => (x.product === product && x.variant === variant ? { ...x, qty: Math.max(1, Math.min(20, qty)) } : x))), []);
  const remove = useCallback((product, variant) => setItems((cur) => cur.filter((x) => !(x.product === product && x.variant === variant))), []);
  const clear = useCallback(() => setItems([]), []);
  const value = useMemo(() => ({ items, add, setQty, remove, clear, count: items.reduce((s, x) => s + x.qty, 0) }), [items, add, setQty, remove, clear]);
  return <CartCtx.Provider value={value}>{children}</CartCtx.Provider>;
}

export const useCart = () => useContext(CartCtx);

export function pushRecent(id) {
  try {
    const cur = JSON.parse(localStorage.getItem("gw_recent") || "[]").filter((x) => x !== id);
    localStorage.setItem("gw_recent", JSON.stringify([id, ...cur].slice(0, 12)));
  } catch {
    /* ignore */
  }
}

export function recentIds() {
  try {
    return JSON.parse(localStorage.getItem("gw_recent") || "[]");
  } catch {
    return [];
  }
}
