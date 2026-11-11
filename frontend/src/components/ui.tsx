import type { HTMLAttributes, ReactNode } from "react";
import { useTheme } from "../theme";
import HoldButton from "./bits/HoldButton";
import LatticeLoader from "./bits/LatticeLoader";
import SpotlightCard from "./bits/SpotlightCard";
import { STATUS_LABEL, TYPE_LABEL } from "../format";
import type { RequestType, Status } from "../types";

export const StatusBadge = ({ status }: { status: Status }) => (
  <span className={`badge s-${status.toLowerCase()}`}>{STATUS_LABEL[status]}</span>
);
export const TypeTag = ({ type }: { type: RequestType }) => <span className={`tag t-${type.toLowerCase()}`}>{TYPE_LABEL[type]}</span>;

export const Loading = ({ label = "Yükleniyor" }: { label?: string }) => (
  <div className="loading">
    <LatticeLoader label={label} color="var(--accent)" showTimer={false} />
  </div>
);

// Uygulamanın ortak kartı: ana sayfadaki bento kartlarıyla aynı zemin ve kenar, imleci izleyen hafif ışık.
export function Card({ className = "", children, ...rest }: HTMLAttributes<HTMLDivElement>) {
  const { resolved, palette } = useTheme();
  return (
    <SpotlightCard
      className={`card ${className}`.trim()}
      theme={resolved}
      spotlightColor={palette.accent}
      intensity={resolved === "light" ? 0.1 : 0.14}
      style={{
        ["--spotlight-card-surface" as string]: "var(--surface)",
        ["--spotlight-card-border" as string]: "var(--line)",
        ["--spotlight-card-shadow" as string]: "var(--shadow)",
      }}
      {...rest}
    >
      {children}
    </SpotlightCard>
  );
}

// Geri alınamayan işlemler (iptal, ret) için basılı tutarak onay; tarayıcının confirm() penceresinin yerine.
export function HoldToConfirm({ children, onConfirm, disabled }: { children: ReactNode; onConfirm: () => void; disabled?: boolean }) {
  return (
    <HoldButton
      size="sm"
      radius={9}
      holdTime={900}
      backgroundColor="var(--surface-2)"
      textColor="var(--danger)"
      fillColor="var(--danger)"
      fillTextColor="var(--accent-text)"
      doneLabel="Tamam"
      disabled={disabled}
      onHold={onConfirm}
    >
      {children}
    </HoldButton>
  );
}
export const ErrorBox = ({ message, retry }: { message: string; retry?: () => void }) => (
  <div className="alert" role="alert">
    <span style={{ whiteSpace: "pre-line" }}>{message}</span>
    {retry && (
      <button className="link" onClick={retry}>
        Tekrar dene
      </button>
    )}
  </div>
);
export const Empty = ({ children }: { children: ReactNode }) => <p className="empty">{children}</p>;

export function Page({ title, actions, children }: { title: string; actions?: ReactNode; children: ReactNode }) {
  return (
    <section>
      <header className="page-head">
        <h1>{title}</h1>
        <div className="row">{actions}</div>
      </header>
      {children}
    </section>
  );
}

export const Field = ({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) => (
  <label className="field">
    <span>{label}</span>
    {children}
    {hint && <small className="muted">{hint}</small>}
  </label>
);
