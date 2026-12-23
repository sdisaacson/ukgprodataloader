// Role context: one /api/me fetch per session load. The backend enforces
// everything server-side; this only hides what it already refuses.
import { createContext, useContext, useEffect, useState } from "react";
import { apiFetch } from "./api";

const RoleContext = createContext({ role: "loading", tenant: null });

export function RoleProvider({ children }) {
  const [me, setMe] = useState({ role: "loading", tenant: null });
  useEffect(() => {
    apiFetch("/api/me")
      .then((m) => setMe({ role: m.role, tenant: m.tenant ?? null }))
      .catch(() => setMe({ role: "none", tenant: null }));
  }, []);
  return <RoleContext.Provider value={me}>{children}</RoleContext.Provider>;
}

export function useRole() {
  return useContext(RoleContext);
}
