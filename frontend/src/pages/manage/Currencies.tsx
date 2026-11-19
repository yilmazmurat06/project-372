import { useState, type FormEvent } from "react";
import { api } from "../../api";
import { Card, ErrorBox, Field, Loading } from "../../components/ui";
import { isoDay } from "../../format";
import { errorText, useFetch } from "../../hooks";
import { useToast } from "../../toast";
import type { Currency } from "../../types";

// Para birimi tanımı (PUT /manage/currencies) ve günlük kur girişi (PUT /manage/currencies/{kod}/rates/{tarih}).
// Masraf kalemleri harcama günündeki, o gün yoksa önceki en yakın günün kuruyla TL'ye çevrilir.
export default function Currencies() {
  const toast = useToast();
  const list = useFetch(() => api.get<Currency[]>("/catalogs/currency", { limit: 200 }));
  const [rate, setRate] = useState({ code: "", date: isoDay(), value: "" });
  const [cur, setCur] = useState({ currency_code: "", name: "", symbol: "" });
  const [problem, setProblem] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async (fn: () => Promise<unknown>, done: string, after: () => void) => {
    setBusy(true);
    setProblem(null);
    try {
      await fn();
      toast.success(done);
      after();
    } catch (err) {
      setProblem(errorText(err));
    } finally {
      setBusy(false);
    }
  };
  const saveRate = (e: FormEvent) => {
    e.preventDefault();
    run(() => api.put(`/manage/currencies/${rate.code}/rates/${rate.date}`, { rate_to_try: rate.value }), `${rate.code} kuru kaydedildi (${rate.value} ₺)`, () => setRate({ ...rate, value: "" }));
  };
  const saveCur = (e: FormEvent) => {
    e.preventDefault();
    const body = { currency_code: cur.currency_code.trim().toUpperCase(), name: cur.name.trim(), symbol: cur.symbol.trim() || null };
    run(() => api.put("/manage/currencies", body), `${body.currency_code} kaydedildi`, () => { setCur({ currency_code: "", name: "", symbol: "" }); list.reload(); });
  };
  const foreign = (list.data ?? []).filter((c) => c.currency_code !== "TRY");

  return (
    <>
      {problem && <ErrorBox message={problem} />}
      <div className="two align-start">
        <Card className="form">
          <h2>Kur girişi</h2>
          {!list.data ? <Loading /> : (
            <form onSubmit={saveRate}>
              <Field label="Para birimi">
                <select required value={rate.code} onChange={(e) => setRate({ ...rate, code: e.target.value })}>
                  <option value="">Seç…</option>
                  {foreign.map((c) => <option key={c.currency_code} value={c.currency_code}>{c.currency_code} · {c.name}</option>)}
                </select>
              </Field>
              <div className="two">
                <Field label="Tarih"><input type="date" required value={rate.date} onChange={(e) => setRate({ ...rate, date: e.target.value })} /></Field>
                <Field label="1 birim = ? ₺" hint="En fazla 6 ondalık basamak."><input type="number" step="0.000001" min="0.000001" required value={rate.value} onChange={(e) => setRate({ ...rate, value: e.target.value })} /></Field>
              </div>
              <button className="primary" disabled={busy}>Kuru kaydet</button>
              <p className="muted">Aynı gün için tekrar girilen kur öncekinin yerine geçer.</p>
            </form>
          )}
        </Card>
        <Card className="form">
          <h2>Para birimleri</h2>
          <ul className="plain chips">
            {(list.data ?? []).map((c) => (
              <li key={c.currency_code} className="file-chip">
                <span className="grow"><b>{c.currency_code}</b> {c.name}</span>
                <small className="muted">{c.symbol}</small>
                <button className="link" onClick={() => setCur({ currency_code: c.currency_code, name: c.name, symbol: c.symbol ?? "" })}>Düzenle</button>
              </li>
            ))}
          </ul>
          <form onSubmit={saveCur}>
            <div className="three">
              <Field label="Kod"><input required pattern="[A-Za-z]{3}" maxLength={3} value={cur.currency_code} onChange={(e) => setCur({ ...cur, currency_code: e.target.value })} placeholder="GBP" /></Field>
              <Field label="Ad"><input required maxLength={50} value={cur.name} onChange={(e) => setCur({ ...cur, name: e.target.value })} placeholder="İngiliz sterlini" /></Field>
              <Field label="Sembol"><input maxLength={5} value={cur.symbol} onChange={(e) => setCur({ ...cur, symbol: e.target.value })} placeholder="£" /></Field>
            </div>
            <button disabled={busy}>Para birimini kaydet</button>
          </form>
        </Card>
      </div>
    </>
  );
}
