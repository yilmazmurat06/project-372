import type { ComponentProps } from "react";
import { useTheme } from "../theme";
import MagicBento from "./bits/MagicBento";

// MagicBento'nun kendi koyu/açık paletleri yerine uygulamanın jetonlarını kullanır: kartlar diğer
// sayfalardaki .card ile aynı zemin, kenar ve metin rengine sahip olur, tema değişince birlikte değişir.
export default function Bento(props: ComponentProps<typeof MagicBento>) {
  const { resolved, palette } = useTheme();
  return (
    <MagicBento
      theme={resolved}
      glowColor={palette.accent}
      textAutoHide={false}
      radius={14}
      gap={14}
      {...props}
      style={{
        ["--mb-surface" as string]: "var(--surface)",
        ["--mb-edge" as string]: "var(--line)",
        ["--mb-ink" as string]: "var(--text)",
        ["--mb-muted" as string]: "var(--muted)",
        ["--mb-line" as string]: "var(--line)",
        ...props.style,
      }}
    />
  );
}
