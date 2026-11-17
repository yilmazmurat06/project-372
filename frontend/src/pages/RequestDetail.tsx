import { Fragment, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { Card, ErrorBox, Field, HoldToConfirm, Loading, Page, StatusBadge, TypeTag } from "../components/ui";
import { useToast } from "../toast";
import { useAuth } from "../auth";
import PayForm from "../components/PayForm";
import { PRIORITY_LABEL, STEP_LABEL, fmtBytes, fmtDate, fmtDateTime, fmtMoney } from "../format";
import { errorText, useFetch } from "../hooks";
import type { RequestDetail as Detail, VehicleRow } from "../types";

const LABELS: Record<string, string> = {
  leave_type_id: "İzin türü no", start_date: "Başlangıç", end_date: "Bitiş", day_count: "Gün", balance_applied: "Bakiyeye işlendi",
  business_purpose: "Amaç", trip_start: "Seyahat başı", trip_end: "Seyahat sonu",
  vehicle_id: "Araç no", start_at: "Başlangıç", end_at: "Bitiş", destination: "Varış yeri", purpose: "Amaç",
  product_id: "Ürün no", seat_count: "Koltuk", duration_months: "Süre (ay)", justification: "Gerekçe",
};
const show = (k: string, v: unknown) =>
  v == null || v === "" ? "—" : typeof v === "boolean" ? (v ? "Evet" : "Hayır") : /_at$/.test(k) ? fmtDateTime(String(v)) : /date|trip_/.test(k) ? fmtDate(String(v)) : String(v);

export default function RequestDetail() {
  const id = Number(useParams().id);
  const [params] = useSearchParams();
  const { me, has } = useAuth();
  const toast = useToast();
  const { data, error, loading, reload } = useFetch(() => api.get<Detail>(`/requests/${id}`), [id]);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [comment, setComment] = useState("");
  const [vehicleId, setVehicleId] = useState("");
  const vehicles = useFetch(() => (params.get("karar") ? api.get<VehicleRow[]>("/catalogs/vehicle") : Promise.resolve([] as VehicleRow[])), [params.get("karar")]);

  if (loading && !data) return <Loading />;
  if (error || !data) return <ErrorBox message={error ?? "Talep alınamadı."} retry={reload} />;

  const mine = data.requester_id === me?.employee_id;
  const act = async (fn: () => Promise<unknown>, done: string) => {
    setBusy(true);
    setProblem(null);
    try {
      await fn();
      toast.success(done);
      reload();
    } catch (e) {
      setProblem(errorText(e));
      toast.error("İşlem tamamlanamadı", errorText(e));
    } finally {
      setBusy(false);
    }
  };
  const decide = (decision: "APPROVED" | "REJECTED") =>
    act(
      () => api.post(`/requests/${id}/decision`, { decision, comment: comment.trim() || null, vehicle_id: vehicleId ? Number(vehicleId) : null }),
      decision === "APPROVED" ? "Talep onaylandı" : "Talep reddedildi",
    );

  const openReceipt = async (fileId: number) => {
    try {
      window.open(URL.createObjectURL(await api.blob(`/receipts/${fileId}`)), "_blank");
    } catch (e) {
      setProblem(errorText(e));
    }
  };

  const pendingStep = data.steps.find((s) => s.status === "PENDING");
  return (
    <Page title={`#${data.request_id} · ${data.title}`} actions={<Link to="/talepler">← Taleplerim</Link>}>
      {problem && <ErrorBox message={problem} />}
      <Card>
        <div className="row spread">
          <div className="row"><TypeTag type={data.request_type} /><StatusBadge status={data.status} /><span className="muted">Öncelik: {PRIORITY_LABEL[data.priority]}</span></div>
          <div className="row">
            {mine && data.status === "DRAFT" && <button className="primary" disabled={busy} onClick={() => act(() => api.post(`/requests/${id}/submit`), "Talep onaya gönderildi")}>Onaya gönder</button>}
            {mine && (data.status === "DRAFT" || data.status === "PENDING") && (
              <HoldToConfirm disabled={busy} onConfirm={() => act(() => api.post(`/requests/${id}/cancel`), "Talep iptal edildi")}>İptal için basılı tut</HoldToConfirm>
            )}
          </div>
        </div>
        {data.description && <p>{data.description}</p>}
        <dl className="kv">
          <dt>Oluşturma</dt><dd>{fmtDateTime(data.created_at)}</dd>
          {data.project_id && (<><dt>Proje</dt><dd>#{data.project_id}</dd></>)}
          {Object.entries(data.detail ?? {}).filter(([k]) => k !== "request_id" && k !== "request_type" && k !== "is_active").map(([k, v]) => (
            <Fragment key={k}><dt>{LABELS[k] ?? k}</dt><dd>{show(k, v)}</dd></Fragment>
          ))}
        </dl>
      </Card>

      {data.items && (
        <Card className="flush">
          <h2 className="pad">Masraf kalemleri</h2>
          <div className="scroll"><table>
            <thead><tr><th>#</th><th>Tarih</th><th>İşyeri</th><th>Açıklama</th><th className="num">Tutar</th><th>Fiş</th></tr></thead>
            <tbody>
              {data.items.map((i) => {
                const r = data.receipts?.find((x) => x.item_no === i.item_no);
                return (
                  <tr key={i.item_no}>
                    <td>{i.item_no}</td><td>{fmtDate(i.spent_on)}</td><td>{i.merchant}</td><td>{i.description ?? "—"}</td>
                    <td className="num">{fmtMoney(i.amount, i.currency_code)}</td>
                    <td>{r ? <button className="link" onClick={() => openReceipt(r.file_id)}>Aç ({fmtBytes(r.size_bytes)})</button> : "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table></div>
        </Card>
      )}

      <Card>
        <h2>Onay adımları</h2>
        {data.steps.length === 0 ? <p className="muted">Talep henüz onaya gönderilmedi.</p> : (
          <ol className="steps">
            {data.steps.map((s) => (
              <li key={s.step_no} className={`step st-${s.status.toLowerCase()}`}>
                <b>{s.step_no}. adım</b> — {STEP_LABEL[s.status]}
                <small className="muted"> {s.approver_id ? `Çalışan #${s.approver_id}` : "Rol ataması"}{s.delegation_id ? " · vekâleten" : ""}</small>
                {s.decided_at && <small className="muted"> · {fmtDateTime(s.decided_at)}</small>}
                {s.comment && <div className="note">“{s.comment}”</div>}
              </li>
            ))}
          </ol>
        )}
      </Card>

      {params.get("karar") && data.can_decide && !mine && data.status === "PENDING" && pendingStep && (
        <Card>
          <h2>Karar ver</h2>
          {data.request_type === "VEHICLE" && (
            <Field label="Araç ataması" hint="Araç adımında son onaylayıcı boşta bir araç seçer.">
              <select value={vehicleId} onChange={(e) => setVehicleId(e.target.value)}>
                <option value="">— seçme —</option>
                {vehicles.data?.filter((v) => v.status === "AVAILABLE").map((v) => <option key={v.vehicle_id} value={v.vehicle_id}>{v.plate} · {v.brand} {v.model}</option>)}
              </select>
            </Field>
          )}
          <Field label="Yorum (isteğe bağlı)"><textarea rows={2} maxLength={500} value={comment} onChange={(e) => setComment(e.target.value)} /></Field>
          <div className="row">
            <button className="primary" disabled={busy} onClick={() => decide("APPROVED")}>Onayla</button>
            <HoldToConfirm disabled={busy} onConfirm={() => decide("REJECTED")}>Reddetmek için basılı tut</HoldToConfirm>
          </div>
        </Card>
      )}
      {has("FINANCE") && data.request_type === "EXPENSE" && data.status === "APPROVED" && (
        <Card>
          <h2>Ödeme</h2>
          <p className="muted">Talep bütün onaylardan geçti. Tutar kalemlerin harcama günündeki kurla TL karşılığı olarak hesaplanır.</p>
          <PayForm requestId={data.request_id} onPaid={reload} />
        </Card>
      )}
    </Page>
  );
}
