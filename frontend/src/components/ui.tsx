import type { ReactNode } from "react";
import { STATUS_LABEL, TYPE_LABEL } from "../format";
import type { RequestType, Status } from "../types";

export const StatusBadge = ({ status }: { status: Status }) => (
  <span className={`badge s-${status.toLowerCase()}`}>{STATUS_LABEL[status]}</span>
);
export const TypeTag = ({ type }: { type: RequestType }) => <span className={`tag t-${type.toLowerCase()}`}>{TYPE_LABEL[type]}</span>;

export const Loading = () => <p className="muted" role="status">Yükleniyor…</p>;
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
