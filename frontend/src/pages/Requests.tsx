import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { Card, Empty, ErrorBox, Loading, Page, StatusBadge, TypeTag } from "../components/ui";
import { PRIORITY_LABEL, STATUS_LABEL, TYPE_LABEL, fmtDateTime } from "../format";
import { useFetch } from "../hooks";
import type { RequestRow } from "../types";

const PAGE = 25;

export default function Requests() {
  const [params, setParams] = useSearchParams();
  const status = params.get("status") ?? "";
  const type = params.get("tur") ?? "";
  const page = Number(params.get("sayfa") ?? 0);
  const { data, error, loading, reload } = useFetch(
    () => api.get<RequestRow[]>("/requests", { status, request_type: type, limit: PAGE + 1, offset: page * PAGE }),
    [status, type, page],
  );

  const set = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    if (key !== "sayfa") next.delete("sayfa");
    setParams(next);
  };

  const rows = data?.slice(0, PAGE) ?? [];
  return (
    <Page title="Taleplerim" actions={<Link className="button primary" to="/talepler/yeni">Yeni talep</Link>}>
      <div className="row filters">
        <select value={status} onChange={(e) => set("status", e.target.value)} aria-label="Durum">
          <option value="">Tüm durumlar</option>
          {Object.entries(STATUS_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <select value={type} onChange={(e) => set("tur", e.target.value)} aria-label="Tür">
          <option value="">Tüm türler</option>
          {Object.entries(TYPE_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
      </div>
      {error ? <ErrorBox message={error} retry={reload} /> : loading && !data ? <Loading /> : rows.length === 0 ? (
        <Empty>Bu filtreyle talep yok.</Empty>
      ) : (
        <Card className="flush">
          <div className="scroll"><table className="hover">
            <thead><tr><th>No</th><th>Başlık</th><th>Tür</th><th>Öncelik</th><th>Durum</th><th>Oluşturma</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.request_id}>
                  <td>#{r.request_id}</td>
                  <td><Link to={`/talepler/${r.request_id}`}>{r.title}</Link></td>
                  <td><TypeTag type={r.request_type} /></td>
                  <td>{PRIORITY_LABEL[r.priority]}</td>
                  <td><StatusBadge status={r.status} /></td>
                  <td>{fmtDateTime(r.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
      )}
      <div className="row pager">
        <button disabled={page === 0} onClick={() => set("sayfa", String(page - 1))}>← Önceki</button>
        <span className="muted">Sayfa {page + 1}</span>
        <button disabled={!data || data.length <= PAGE} onClick={() => set("sayfa", String(page + 1))}>Sonraki →</button>
      </div>
    </Page>
  );
}
