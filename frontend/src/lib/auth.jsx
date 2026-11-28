import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { ensureCsrf, get, post } from "./api";

const AuthCtx = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const d = await get("/auth/me/");
      setUser(d.authenticated ? d.user : null);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    ensureCsrf().then(refresh);
  }, [refresh]);

  const logout = useCallback(async () => {
    await post("/auth/logout/").catch(() => {});
    setUser(null);
  }, []);

  const value = useMemo(() => {
    const can = (module, action = "view") => {
      if (!user || user.is_customer) return false;
      if (user.is_super_admin) return true;
      const acts = user.permissions?.[module] || [];
      return acts.includes(action) || acts.includes("manage");
    };
    return { user, setUser, loading, refresh, logout, can, isStaff: !!user && !user.is_customer, isCustomer: !!user?.is_customer };
  }, [user, loading, refresh, logout]);

  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>;
}

export const useAuth = () => useContext(AuthCtx);
