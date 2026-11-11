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

const NEXT: Record<Mode, Mode> = { system: "light", light: "dark", dark: "system" };
const LABEL: Record<Mode, string> = { system: "Tema: sistem", light: "Tema: açık", dark: "Tema: koyu" };

export function ThemeToggle() {
  const { mode, setMode } = useTheme();
  return (
    <button className="link theme-toggle" onClick={() => setMode(NEXT[mode])} title="Temayı değiştir">
      {LABEL[mode]}
    </button>
  );
}
