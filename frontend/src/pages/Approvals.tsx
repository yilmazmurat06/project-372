import { Link } from "react-router-dom";
import { api } from "../api";
import { Card, Empty, ErrorBox, Loading, Page, TypeTag } from "../components/ui";
import { PRIORITY_LABEL, STEP_LABEL, fmtDateTime } from "../format";
import { useFetch } from "../hooks";
import type { RequestRow } from "../types";

interface Inbox { items: (RequestRow & { step_no: number })[]; next_after: number | null }
interface Done { request_id: number; step_no: number; status: keyof typeof STEP_LABEL; decided_at: string; comment: string | null; delegation_id: number | null; title: string; request_type: RequestRow["request_type"] }

export default function Approvals() {
  const inbox = useFetch(() => api.get<Inbox>("/approvals", { limit: 100 }));
  const history = useFetch(() => api.get<Done[]>("/approvals/history", { limit: 20 }));
  return (
    <Page title="Onay kutusu">
      <h2>Bekleyenler</h2>
      {inbox.error ? <ErrorBox message={inbox.error} retry={inbox.reload} /> : inbox.loading && !inbox.data ? <Loading /> : inbox.data!.items.length === 0 ? (
        <Empty>Onayını bekleyen talep yok.</Empty>
      ) : (
        <Card className="flush">
          <div className="scroll"><table className="hover">
            <thead><tr><th>No</th><th>Talep eden</th><th>Başlık</th><th>Tür</th><th>Öncelik</th><th>Adım</th><th>Tarih</th><th /></tr></thead>
            <tbody>
              {inbox.data!.items.map((r) => (
                <tr key={r.request_id}>
                  <td>#{r.request_id}</td><td>{r.requester_name ?? `#${r.requester_id}`}</td><td>{r.title}</td><td><TypeTag type={r.request_type} /></td>
                  <td>{PRIORITY_LABEL[r.priority]}</td><td>{r.step_no}</td><td>{fmtDateTime(r.created_at)}</td>
                  <td><Link className="button" to={`/talepler/${r.request_id}?karar=1`}>İncele</Link></td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
      )}
      {inbox.data?.next_after && <p className="muted">İlk 100 talep gösteriliyor.</p>}

      <h2>Son kararlarım</h2>
      {history.error ? <ErrorBox message={history.error} retry={history.reload} /> : history.loading && !history.data ? <Loading /> : history.data!.length === 0 ? (
        <Empty>Henüz karar vermedin.</Empty>
      ) : (
        <Card className="flush">
          <div className="scroll"><table>
            <thead><tr><th>No</th><th>Başlık</th><th>Tür</th><th>Karar</th><th>Not</th><th>Tarih</th></tr></thead>
            <tbody>
              {history.data!.map((h) => (
                <tr key={`${h.request_id}-${h.step_no}`}>
                  <td><Link to={`/talepler/${h.request_id}`}>#{h.request_id}</Link></td><td>{h.title}</td>
                  <td><TypeTag type={h.request_type} /></td>
                  <td>{STEP_LABEL[h.status]}{h.delegation_id ? " (vekâleten)" : ""}</td>
                  <td>{h.comment ?? "—"}</td><td>{fmtDateTime(h.decided_at)}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
      )}
    </Page>
  );
}
