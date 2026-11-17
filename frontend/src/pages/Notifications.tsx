import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { Card, Empty, ErrorBox, Loading, Page } from "../components/ui";
import { fmtDateTime } from "../format";
import { errorText, useFetch } from "../hooks";
import { useToast } from "../toast";
import type { Notification } from "../types";

const PAGE = 30;

export default function Notifications() {
  const [params, setParams] = useSearchParams();
  const page = Number(params.get("sayfa") ?? 0);
  const toast = useToast();
  const { data, error, reload } = useFetch(() => api.get<Notification[]>("/notifications", { limit: PAGE + 1, offset: page * PAGE }), [page]);
  const [read, setRead] = useState<Set<number>>(new Set());
  const [busy, setBusy] = useState(false);

  const rows = (data ?? []).slice(0, PAGE).map((n) => (read.has(n.notification_id) ? { ...n, is_read: true } : n));
  const unread = rows.filter((n) => !n.is_read);

  const mark = async (ids: number[]) => {
    if (!ids.length) return;
    setBusy(true);
    try {
      await Promise.all(ids.map((id) => api.put(`/notifications/${id}/read`)));
      setRead((prev) => new Set([...prev, ...ids]));
    } catch (e) {
      toast.error("Bildirim güncellenemedi", errorText(e));
    } finally {
      setBusy(false);
    }
  };
  const go = (p: number) => setParams(p ? { sayfa: String(p) } : {});

  return (
    <Page
      title="Bildirimler"
      actions={<button disabled={busy || unread.length === 0} onClick={() => mark(unread.map((n) => n.notification_id))}>Bu sayfadakileri okundu say</button>}
    >
      {error ? <ErrorBox message={error} retry={reload} /> : !data ? <Loading /> : rows.length === 0 ? (
        <Empty>Bildirim yok.</Empty>
      ) : (
        <Card className="flush">
          <ul className="plain notifications">
            {rows.map((n) => (
              <li key={n.notification_id} className={n.is_read ? "" : "unread"}>
                <span className="dot" aria-hidden="true" />
                <div className="grow">
                  <div>{n.message}</div>
                  <small className="muted">
                    {fmtDateTime(n.created_at)}
                    {n.request_id && <> · <Link to={`/talepler/${n.request_id}`} onClick={() => !n.is_read && mark([n.notification_id])}>Talep #{n.request_id}</Link></>}
                  </small>
                </div>
                {!n.is_read && <button className="link" disabled={busy} onClick={() => mark([n.notification_id])}>Okundu</button>}
              </li>
            ))}
          </ul>
        </Card>
      )}
      <div className="row pager">
        <button disabled={page === 0} onClick={() => go(page - 1)}>← Yeni</button>
        <span className="muted">Sayfa {page + 1}</span>
        <button disabled={!data || data.length <= PAGE} onClick={() => go(page + 1)}>Eski →</button>
      </div>
    </Page>
  );
}
