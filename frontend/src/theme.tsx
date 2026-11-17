import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

// Tek renk sistemi: açık ve koyu tema aynı yapıyı, aynı vurgu tonunu ve aynı efektleri kullanır;
// yalnızca zemin/metin parlaklığı yer değiştirir. Renk jetonları styles.css'te, JS'in literal renk
// isteyen bileşenleri (WebGL arka plan, parlayan metin, kart ışığı) için karşılıkları burada.
export type Mode = "system" | "light" | "dark";
export type Resolved = "light" | "dark";

export const PALETTE = {
  light: { accent: "#5b4ff0", text: "#18181b", muted: "#63636e", aurora: ["#c9c4ff", "#5b4ff0"] },
  dark: { accent: "#8b80ff", text: "#f4f4f5", muted: "#a1a1aa", aurora: ["#f4f4f5", "#7a6dff"] },
} as const;

const KEY = "workdesk.theme";
const read = (): Mode => {
  try {
    const v = localStorage.getItem(KEY);
    return v === "light" || v === "dark" ? v : "system";
  } catch {
    return "system";
  }
};
const query = () => window.matchMedia("(prefers-color-scheme: dark)");

interface Theme { mode: Mode; resolved: Resolved; palette: (typeof PALETTE)[Resolved]; setMode: (m: Mode) => void }
const Ctx = createContext<Theme | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [mode, setModeState] = useState<Mode>(read);
  const [systemDark, setSystemDark] = useState(() => query().matches);

  useEffect(() => {
    const mq = query();
    const on = (e: MediaQueryListEvent) => setSystemDark(e.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    if (mode === "system") root.removeAttribute("data-theme");
    else root.setAttribute("data-theme", mode);
  }, [mode]);

  const setMode = (m: Mode) => {
    setModeState(m);
    try {
      if (m === "system") localStorage.removeItem(KEY);
      else localStorage.setItem(KEY, m);
    } catch {
      /* yoksay */
    }
  };

  const resolved: Resolved = mode === "system" ? (systemDark ? "dark" : "light") : mode;
  return <Ctx.Provider value={{ mode, resolved, palette: PALETTE[resolved], setMode }}>{children}</Ctx.Provider>;
}

export function useTheme(): Theme {
  const v = useContext(Ctx);
  if (!v) throw new Error("ThemeProvider eksik");
  return v;
}

// Açık/koyu arasında geçiş. İlk açılışta (kayıtlı seçim yoksa) sistem teması kullanılır; düğme o anki
// görünümün tersine geçer ve seçimi saklar.
const Sun = () => (
  <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
    <circle cx="12" cy="12" r="4" />
    <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
  </svg>
);
const Moon = () => (
  <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
  </svg>
);

export function ThemeToggle() {
  const { resolved, setMode } = useTheme();
  const next = resolved === "dark" ? "light" : "dark";
  const label = next === "dark" ? "Koyu temaya geç" : "Açık temaya geç";
  return (
    <button className="icon-btn theme-toggle" onClick={() => setMode(next)} aria-label={label} title={label}>
      {resolved === "dark" ? <Sun /> : <Moon />}
    </button>
  );
}
