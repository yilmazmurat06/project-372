import { useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import EmployeePicker from "../components/EmployeePicker";
import { Card, Empty, ErrorBox, Field, HoldToConfirm, Loading, Page } from "../components/ui";
import { TYPE_LABEL, addDays, fmtDate, isoDay } from "../format";
import { errorText, useFetch } from "../hooks";
import { useToast } from "../toast";
import type { Delegation, EmployeeSummary, RequestType } from "../types";

const state = (d: Delegation, today: string) =>
  d.start_date > today ? { label: "Başlayacak", cls: "s-draft" } :
  d.end_date < today ? { label: "Bitti", cls: "s-cancelled" } :
  { label: "Geçerli", cls: "s-approved" };

export default function Delegations() {
  const { me } = useAuth();
  const toast = useToast();
  const { data, error, reload } = useFetch(() => api.get<Delegation[]>("/delegations"));
  // Liste yalnızca numara döndürür; bu oturumda seçilen kişilerin adları burada tutulur.
  const [names, setNames] = useState<Record<number, string>>({});
  const today = isoDay();
  const [delegate, setDelegate] = useState<EmployeeSummary | null>(null);
  const [start, setStart] = useState(today);
  const [end, setEnd] = useState(addDays(today, 6));
  const [type, setType] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!delegate) return setProblem("Vekil seçmelisin.");
    setBusy(true);
    setProblem(null);
    try {
      await api.post("/delegations", { delegate_id: delegate.employee_id, start_date: start, end_date: end, request_type: type || null, reason: reason.trim() || null });
      setNames((n) => ({ ...n, [delegate.employee_id]: `${delegate.first_name} ${delegate.last_name}` }));
      toast.success("Vekâlet verildi", `${delegate.first_name} ${delegate.last_name} · ${fmtDate(start)} – ${fmtDate(end)}`);
      setDelegate(null);
      setReason("");
      reload();
    } catch (err) {
      setProblem(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const revoke = async (d: Delegation) => {
    setProblem(null);
    try {
      await api.del(`/delegations/${d.delegation_id}`);
      toast.success("Vekâlet sonlandırıldı");
      reload();
    } catch (err) {
      setProblem(errorText(err));
      toast.error("Vekâlet sonlandırılamadı", errorText(err));
    }
  };

  const who = (id: number) => (id === me?.employee_id ? "Sen" : names[id] ?? `Çalışan #${id}`);
  const given = (data ?? []).filter((d) => d.delegator_id === me?.employee_id);
  const received = (data ?? []).filter((d) => d.delegate_id === me?.employee_id);

  const Table = ({ rows, mine }: { rows: Delegation[]; mine: boolean }) =>
    rows.length === 0 ? <Empty>{mine ? "Henüz vekâlet vermedin." : "Sana verilmiş vekâlet yok."}</Empty> : (
      <Card className="flush">
        <div className="scroll"><table>
          <thead><tr><th>{mine ? "Vekil" : "Vekâlet veren"}</th><th>Tarihler</th><th>Talep türü</th><th>Gerekçe</th><th>Durum</th>{mine && <th />}</tr></thead>
          <tbody>
            {rows.map((d) => {
              const s = state(d, today);
              return (
                <tr key={d.delegation_id}>
                  <td>{who(mine ? d.delegate_id : d.delegator_id)}</td>
                  <td>{fmtDate(d.start_date)} – {fmtDate(d.end_date)}</td>
                  <td>{d.request_type ? TYPE_LABEL[d.request_type] : "Tümü"}</td>
                  <td>{d.reason ?? "—"}</td>
                  <td><span className={`badge ${s.cls}`}>{s.label}</span></td>
                  {mine && <td>{d.end_date >= today && <HoldToConfirm onConfirm={() => revoke(d)}>İptal için basılı tut</HoldToConfirm>}</td>}
                </tr>
              );
            })}
          </tbody>
        </table></div>
      </Card>
    );

  return (
    <Page title="Vekâlet">
      <p className="muted">İzindeyken onay adımlarını belirlediğin tarih aralığında bir çalışma arkadaşın senin adına karar verir. Kararı kimin verdiği kayda geçer.</p>
      <Card className="form">
        <form onSubmit={submit}>
          <h2>Yeni vekâlet</h2>
          <Field label="Vekil"><EmployeePicker value={delegate} onChange={setDelegate} required /></Field>
          <div className="three">
            <Field label="Başlangıç"><input type="date" value={start} min={today} onChange={(e) => setStart(e.target.value)} required /></Field>
            <Field label="Bitiş"><input type="date" value={end} min={start} onChange={(e) => setEnd(e.target.value)} required /></Field>
            <Field label="Talep türü">
              <select value={type} onChange={(e) => setType(e.target.value)}>
                <option value="">Tüm türler</option>
                {(Object.keys(TYPE_LABEL) as RequestType[]).map((t) => <option key={t} value={t}>{TYPE_LABEL[t]}</option>)}
              </select>
            </Field>
          </div>
          <Field label="Gerekçe (isteğe bağlı)"><input value={reason} maxLength={255} placeholder="ör. Yıllık izin" onChange={(e) => setReason(e.target.value)} /></Field>
          {problem && <ErrorBox message={problem} />}
          <button className="primary" disabled={busy}>{busy ? "Kaydediliyor…" : "Vekâlet ver"}</button>
        </form>
      </Card>

      {error ? <ErrorBox message={error} retry={reload} /> : !data ? <Loading /> : (
        <>
          <h2>Verdiğim vekâletler</h2>
          <Table rows={given} mine />
          <h2>Bana verilen vekâletler</h2>
          <Table rows={received} mine={false} />
        </>
      )}
    </Page>
  );
}
