import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, getToken, setToken, setUnauthorizedHandler } from "./api";
import type { Me } from "./types";

interface Auth {
  me: Me | null;
  ready: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
  has: (...roles: string[]) => boolean;
  canApprove: boolean;
  can: (permission: string) => boolean;
  displayName: string;
}

// backend/workdesk/security.py PERMISSIONS ile aynı; yalnızca menü/ekran görünürlüğü içindir, asıl kontrol backend'de.
const PERMISSIONS: Record<string, string[]> = {
  PROJECT_LEAD: ["delegation.manage"],
  DEPT_HEAD: ["delegation.manage", "report.department"],
  HR: ["employee.manage", "leave.manage", "policy.upload", "delegation.manage"],
  FINANCE: ["expense.pay", "report.finance", "delegation.manage"],
  CAFETERIA: ["cafeteria.manage"],
  ADMIN: ["asset.manage", "organization.manage", "role.assign", "config.manage", "policy.upload", "report.all", "delegation.manage"],
};
const Ctx = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [ready, setReady] = useState(!getToken());

  const logout = useCallback(() => {
    setToken(null);
    setMe(null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    if (!getToken()) return;
    api.get<Me>("/me").then(setMe).catch(logout).finally(() => setReady(true));
  }, [logout]);

  const login = async (username: string, password: string) => {
    const { access_token } = await api.login(username, password);
    setToken(access_token);
    setMe(await api.get<Me>("/me"));
  };

  const has = (...roles: string[]) => !!me && roles.some((r) => me.roles.includes(r));
  const canApprove = has("PROJECT_LEAD", "DEPT_HEAD", "HR", "FINANCE", "ADMIN");
  const can = (permission: string) => !!me && me.roles.some((r) => PERMISSIONS[r]?.includes(permission));
  const displayName = me?.first_name ? `${me.first_name} ${me.last_name ?? ""}`.trim() : me ? `Çalışan #${me.employee_id}` : "";
  return <Ctx.Provider value={{ me, ready, login, logout, has, canApprove, can, displayName }}>{children}</Ctx.Provider>;
}

export function useAuth(): Auth {
  const v = useContext(Ctx);
  if (!v) throw new Error("AuthProvider eksik");
  return v;
}
