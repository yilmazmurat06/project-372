import { Fragment, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { Card, ErrorBox, Field, HoldToConfirm, Loading, Page, StatusBadge, TypeTag } from "../components/ui";
import { useToast } from "../toast";
import { useAuth } from "../auth";
import PayForm from "../components/PayForm";
import { PRIORITY_LABEL, ROLE_LABEL, STEP_LABEL, fmtBytes, fmtDate, fmtDateTime, fmtMoney, isoDay } from "../format";
import { errorText, useFetch } from "../hooks";
import type { Category, LeaveType, Product, RequestDetail as Detail, VehicleRow } from "../types";

const LABELS: Record<string, string> = {
  leave_type_id: "İzin türü", start_date: "Başlangıç", end_date: "Bitiş", day_count: "Gün", balance_applied: "Bakiyeye işlendi",
  business_purpose: "Amaç", trip_start: "Seyahat başı", trip_end: "Seyahat sonu",
  vehicle_id: "Araç", start_at: "Başlangıç", end_at: "Bitiş", destination: "Varış yeri", purpose: "Amaç",
  product_id: "Ürün", seat_count: "Koltuk", duration_months: "Süre (ay)", justification: "Gerekçe",
};
const show = (k: string, v: unknown) =>
  v == null || v === "" ? "—" : typeof v === "boolean" ? (v ? "Evet" : "Hayır") : /_at$/.test(k) ? fmtDateTime(String(v)) : /date|trip_/.test(k) ? fmtDate(String(v)) : String(v);

export default function RequestDetail() {
  const id = Number(useParams().id);
  const { me, has } = useAuth();
  const toast = useToast();
  const { data, error, loading, reload } = useFetch(() => api.get<Detail>(`/requests/${id}`), [id]);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [comment, setComment] = useState("");
  const [vehicleId, setVehicleId] = useState("");
  const vehicles = useFetch(() => api.get<VehicleRow[]>("/catalogs/vehicle"));
  // Numaralar yerine adlar; katalog gelmezse numara gösterilir.
  const names = useFetch(async () => {
    const [leave, product, category] = await Promise.all([
      api.get<LeaveType[]>("/catalogs/leave_type"), api.get<Product[]>("/catalogs/software_product"),
      api.get<Category[]>("/catalogs/expense_category"),
    ]);
    return { leave, product, category };
  });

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
  const decide = (decision: "APPROVED" | "REJECTED" | "REVISE") =>
    act(
      () => api.post(`/requests/${id}/decision`, { decision, comment: comment.trim() || null, vehicle_id: decision === "APPROVED" && vehicleId ? Number(vehicleId) : null }),
      decision === "APPROVED" ? "Talep onaylandı" : decision === "REVISE" ? "Düzeltme istendi" : "Talep reddedildi",
    );

  const openReceipt = async (fileId: number) => {
    // Pencere tıklama anında açılmalı; indirme bittikten sonra açılırsa tarayıcı engelleyebilir.
    const tab = window.open("", "_blank");
    try {
      const url = URL.createObjectURL(await api.blob(`/receipts/${fileId}`));
      if (tab) tab.location.href = url;
      else setProblem("Tarayıcı yeni sekmeyi engelledi; açılır pencerelere izin verin.");
    } catch (e) {
      tab?.close();
      setProblem(errorText(e));
    }
  };
  // Onaylı izin başlamadan, onaylı araç rezervasyonu bitmeden sahibi tarafından iptal edilebilir (backend de denetler).
  const cancellable =
    data.status === "DRAFT" || data.status === "PENDING" ||
    (data.status === "APPROVED" && data.request_type === "LEAVE" && String(data.detail?.start_date) > isoDay()) ||
    (data.status === "APPROVED" && data.request_type === "VEHICLE" && new Date(String(data.detail?.end_at)) > new Date());

  const pendingStep = data.steps.find((s) => s.status === "PENDING");
  const named = (key: string, value: unknown) => {
    if (value == null) return show(key, value);
    if (key === "leave_type_id") return names.data?.leave.find((x) => x.leave_type_id === value)?.name ?? `#${value}`;
    if (key === "product_id") {
      const p = names.data?.product.find((x) => x.product_id === value);
      return p ? `${p.vendor} · ${p.name}` : `#${value}`;
    }
    if (key === "vehicle_id") return vehicles.data?.find((x) => x.vehicle_id === value)?.plate ?? `#${value}`;
    return show(key, value);
  };
  return (
    <Page title={`#${data.request_id} · ${data.title}`} actions={<Link to="/talepler">← Taleplerim</Link>}>
      {problem && <ErrorBox message={problem} />}
      <Card>
        <div className="row spread">
          <div className="row"><TypeTag type={data.request_type} /><StatusBadge status={data.status} /><span className="muted">Öncelik: {PRIORITY_LABEL[data.priority]}</span></div>
          <div className="row">
            {mine && (data.status === "REJECTED" || data.status === "CANCELLED") && <Link className="button" to={`/talepler/yeni?kaynak=${id}`}>Düzeltip yeniden başvur</Link>}
            {mine && data.status === "DRAFT" && <Link className="button" to={`/talepler/${id}/duzenle`}>Düzenle</Link>}
            {mine && data.status === "DRAFT" && <button className="primary" disabled={busy} onClick={() => act(() => api.post(`/requests/${id}/submit`), "Talep onaya gönderildi")}>Onaya gönder</button>}
            {mine && cancellable && (
              <HoldToConfirm disabled={busy} onConfirm={() => act(() => api.post(`/requests/${id}/cancel`), "Talep iptal edildi")}>İptal için basılı tut</HoldToConfirm>
            )}
          </div>
        </div>
        {data.description && <p>{data.description}</p>}
        <dl className="kv">
          <dt>Talep eden</dt><dd>{data.requester_name ?? `#${data.requester_id}`}</dd>
          <dt>Oluşturma</dt><dd>{fmtDateTime(data.created_at)}</dd>
          {data.project_id && (<><dt>Proje</dt><dd>#{data.project_id}</dd></>)}
          {data.payment && (<><dt>Ödeme</dt><dd>{fmtMoney(data.payment.amount_try)} · {fmtDateTime(data.payment.paid_at)}{data.payment.bank_ref ? ` · ref ${data.payment.bank_ref}` : ""}</dd></>)}
          {data.context?.monthly_try != null && (<><dt>Maliyet</dt><dd>{fmtMoney(data.context.monthly_try)} / ay · toplam {fmtMoney(data.context.total_try!)}</dd></>)}
          {data.context?.remaining_days != null && (<><dt>{data.context.year} izin bakiyesi</dt><dd>
            {data.context.remaining_days} gün kalan
            {data.context.remaining_after !== data.context.remaining_days && <> · onaylanırsa {data.context.remaining_after} gün</>}
            {data.context.remaining_after! < -5 && <> <span className="badge s-rejected">−5 sınırını aşıyor, onaylanamaz</span></>}
          </dd></>)}
          {Object.entries(data.detail ?? {}).filter(([k]) => k !== "request_id" && k !== "request_type" && k !== "is_active").map(([k, v]) => (
            <Fragment key={k}><dt>{LABELS[k] ?? k}</dt><dd>{named(k, v)}</dd></Fragment>
          ))}
        </dl>
      </Card>

      {data.items && (
        <Card className="flush">
          <h2 className="pad">Masraf kalemleri</h2>
          <div className="scroll"><table>
            <thead><tr><th>#</th><th>Tarih</th><th>Kategori</th><th>İşyeri</th><th>Açıklama</th><th className="num">Tutar</th><th>Fiş</th></tr></thead>
            <tbody>
              {data.items.map((i) => {
                const r = data.receipts?.find((x) => x.item_no === i.item_no);
                return (
                  <tr key={i.item_no}>
                    <td>{i.item_no}</td><td>{fmtDate(i.spent_on)}</td><td>{names.data?.category.find((c) => c.category_id === i.category_id)?.name ?? `#${i.category_id}`}</td><td>{i.merchant}</td><td>{i.description ?? "—"}</td>
                    <td className="num">
                      {fmtMoney(i.amount, i.currency_code)}
                      {i.currency_code !== "TRY" && data.context?.items?.[i.item_no]?.amount_try != null && <><br /><small className="muted">≈ {fmtMoney(data.context.items[i.item_no].amount_try!)}</small></>}
                      {data.context?.items?.[i.item_no]?.over_limit && <><br /><span className="badge s-rejected">Kalem üst sınırı {fmtMoney(data.context.items[i.item_no].category_limit!)} aşıldı</span></>}
                    </td>
                    <td>{r ? <button className="link" onClick={() => openReceipt(r.file_id)}>Aç ({fmtBytes(r.size_bytes)})</button> : "—"}</td>
                  </tr>
                );
              })}
            </tbody>
          </table></div>
          {data.context?.total_try != null && <p className="pad"><b>Toplam (TL karşılığı): {fmtMoney(data.context.total_try)}</b></p>}
        </Card>
      )}

      <Card>
        <h2>Onay adımları</h2>
        {data.steps.length === 0 ? <p className="muted">Talep henüz onaya gönderilmedi.</p> : (
          <ol className="steps">
            {data.steps.map((s) => (
              <li key={s.step_no} className={`step st-${s.status.toLowerCase()}`}>
                <b>{s.step_no}. adım</b> — {STEP_LABEL[s.status]}
                <small className="muted"> {s.approver_id ? s.approver_name ?? `Çalışan #${s.approver_id}` : `${ROLE_LABEL[s.approver_role ?? ""] ?? "Rol"} rolü`}{s.decided_by_name && s.decided_by_id !== s.approver_id ? ` · karar: ${s.decided_by_name}` : ""}{s.delegation_id ? " (vekâleten)" : ""}</small>
                {s.decided_at && <small className="muted"> · {fmtDateTime(s.decided_at)}</small>}
                {s.comment && <div className="note">“{s.comment}”</div>}
              </li>
            ))}
          </ol>
        )}
      </Card>

      {/* Karar yetkisini backend söyler; bildirimden ya da listeden gelinse de kart görünür. */}
      {data.can_decide && !mine && data.status === "PENDING" && pendingStep && (
        <Card>
          <h2>Karar ver</h2>
          {data.request_type === "VEHICLE" && !data.steps.some((s) => s.status === "WAITING") && (
            <Field label="Araç ataması" hint={data.context?.free_vehicle_ids?.length === 0 ? "Bu saat aralığında boş araç yok." : "Listede yalnız bu saatlerde boş olan araçlar var."}>
              <select value={vehicleId} onChange={(e) => setVehicleId(e.target.value)}>
                <option value="">— seçme —</option>
                {vehicles.data?.filter((v) => v.status === "AVAILABLE" && (data.context?.free_vehicle_ids?.includes(v.vehicle_id) ?? true)).map((v) => <option key={v.vehicle_id} value={v.vehicle_id}>{v.plate} · {v.brand} {v.model}</option>)}
              </select>
            </Field>
          )}
          <Field label="Yorum" hint="Düzeltme isteği için en fazla 480 karakterlik bir gerekçe yaz."><textarea rows={2} maxLength={500} value={comment} onChange={(e) => setComment(e.target.value)} /></Field>
          <div className="row">
            <button className="primary" disabled={busy} onClick={() => decide("APPROVED")}>Onayla</button>
            <button disabled={busy || !comment.trim() || [...comment.trim()].length > 480} onClick={() => decide("REVISE")}>Düzeltme iste</button>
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
