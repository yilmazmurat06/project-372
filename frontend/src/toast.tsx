import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import SwipeToast from "./components/bits/SwipeToast";

// Tek bir bildirim balonu: başarı ve hata mesajları sağ altta çıkar, birkaç saniyede kapanır ya da kaydırılarak atılır.
type Kind = "ok" | "error";
interface Item { id: number; kind: Kind; title: string; description?: string }
interface Toast { success: (title: string, description?: string) => void; error: (title: string, description?: string) => void }
const Ctx = createContext<Toast | null>(null);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [item, setItem] = useState<Item | null>(null);
  const show = useCallback((kind: Kind, title: string, description?: string) => setItem({ id: Date.now(), kind, title, description }), []);
  const [api] = useState<Toast>(() => ({
    success: (t, d) => show("ok", t, d),
    error: (t, d) => show("error", t, d),
  }));
  return (
    <Ctx.Provider value={api}>
      {children}
      {item && (
        <SwipeToast
          key={item.id}
          open
          title={item.title}
          description={item.description}
          icon={<span className={`toast-dot ${item.kind}`} aria-hidden="true" />}
          background="var(--surface)"
          color="var(--text)"
          fuseColor={item.kind === "ok" ? "var(--ok)" : "var(--danger)"}
          duration={item.kind === "ok" ? 4000 : 7000}
          onClose={() => setItem((cur) => (cur?.id === item.id ? null : cur))}
        />
      )}
    </Ctx.Provider>
  );
}

export function useToast(): Toast {
  const v = useContext(Ctx);
  if (!v) throw new Error("ToastProvider eksik");
  return v;
}
