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
}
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
  return <Ctx.Provider value={{ me, ready, login, logout, has, canApprove }}>{children}</Ctx.Provider>;
}

export function useAuth(): Auth {
  const v = useContext(Ctx);
  if (!v) throw new Error("AuthProvider eksik");
  return v;
}
