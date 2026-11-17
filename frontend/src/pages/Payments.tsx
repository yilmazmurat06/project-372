import { Fragment, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import PayForm from "../components/PayForm";
import { Card, Empty, ErrorBox, Loading, Page } from "../components/ui";
import { fmtDateTime } from "../format";
import { useFetch } from "../hooks";
import type { PendingPayment } from "../types";

const PAGE = 50;

export default function Payments() {
  const [page, setPage] = useState(0);
  const { data, error, reload } = useFetch(() => api.get<PendingPayment[]>("/payments/pending", { limit: PAGE + 1, offset: page * PAGE }), [page]);
  const [open, setOpen] = useState<number | null>(null);
  const rows = data?.slice(0, PAGE) ?? [];

  return (
    <Page title="Ödeme bekleyen masraflar">
      <p className="muted">Bütün onaylardan geçmiş masraf talepleri. Ödeme kaydedilince talep “Tamamlandı” olur ve çalışana bildirim gider.</p>
      {error ? <ErrorBox message={error} retry={reload} /> : !data ? <Loading /> : rows.length === 0 ? (
        <Empty>Ödeme bekleyen masraf yok.</Empty>
      ) : (
        <Card className="flush">
          <div className="scroll"><table>
            <thead><tr><th>No</th><th>Başlık</th><th>Çalışan</th><th>Oluşturma</th><th /></tr></thead>
            <tbody>
              {rows.map((r) => (
                <Fragment key={r.request_id}>
                  <tr>
                    <td><Link to={`/talepler/${r.request_id}`}>#{r.request_id}</Link></td>
                    <td>{r.title}</td>
                    <td>#{r.requester_id}</td>
                    <td>{fmtDateTime(r.created_at)}</td>
                    <td className="num">
                      <button className={open === r.request_id ? "" : "primary"} onClick={() => setOpen(open === r.request_id ? null : r.request_id)}>
                        {open === r.request_id ? "Vazgeç" : "Öde"}
                      </button>
                    </td>
                  </tr>
                  {open === r.request_id && (
                    <tr className="expand">
                      <td colSpan={5}><PayForm requestId={r.request_id} compact onPaid={() => { setOpen(null); reload(); }} /></td>
                    </tr>
                  )}
                </Fragment>
              ))}
            </tbody>
          </table></div>
        </Card>
      )}
      <div className="row pager">
        <button disabled={page === 0} onClick={() => setPage(page - 1)}>← Önceki</button>
        <span className="muted">Sayfa {page + 1}</span>
        <button disabled={!data || data.length <= PAGE} onClick={() => setPage(page + 1)}>Sonraki →</button>
      </div>
    </Page>
  );
}
