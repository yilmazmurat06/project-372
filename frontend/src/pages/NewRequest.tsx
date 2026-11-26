import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api";
import RubberSegment from "../components/bits/RubberSegment";
import { Card, ErrorBox, Field, Loading, Page } from "../components/ui";
import { useToast } from "../toast";
import { TYPE_LABEL, fmtBytes, inclusiveDays } from "../format";
import { errorText, useFetch } from "../hooks";
import type { Category, Currency, MyProject, LeaveType, Product, RequestDetail, RequestRow, RequestType } from "../types";

const MAX_RECEIPT = 10 * 1024 * 1024; // 10 MiB = 10.485.760 bayt (backend ile aynı sınır)
// item_no sunucuda kaydı olan kalemlerde doludur; hasReceipt o kaleme daha önce fiş yüklendiğini gösterir.
interface Item { item_no: number | null; hasReceipt: boolean; category_id: string; spent_on: string; merchant: string; amount: string; currency_code: string; description: string; file: File | null }
const blankItem = (): Item => ({ item_no: null, hasReceipt: false, category_id: "", spent_on: "", merchant: "", amount: "", currency_code: "TRY", description: "", file: null });
const text = (v: unknown) => (v == null ? "" : String(v));
// datetime-local alanı tarayıcının yerel saatini bekler; API saati ofsetli gönderir.
const localInput = (v: unknown) => {
  if (v == null) return "";
  const d = new Date(String(v));
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
  return d.toISOString().slice(0, 16);
};

export default function NewRequest() {
  const nav = useNavigate();
  const toast = useToast();
  const catalogs = useFetch(async () => {
    const [leave, category, currency, product] = await Promise.all([
      api.get<LeaveType[]>("/catalogs/leave_type"), api.get<Category[]>("/catalogs/expense_category"),
      api.get<Currency[]>("/catalogs/currency"), api.get<Product[]>("/catalogs/software_product"),
    ]);
    // Proje listesi gelmezse form yine çalışsın: proje alanı isteğe bağlı.
    const projects = await api.get<MyProject[]>("/me/projects").catch(() => [] as MyProject[]);
    return { leave, category, currency, product, projects };
  });

  const [params] = useSearchParams();
  const initial = params.get("tur");
  const [type, setType] = useState<RequestType>(initial && initial in TYPE_LABEL ? (initial as RequestType) : "LEAVE");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState("NORMAL");
  const [project, setProject] = useState("");
  const [leave, setLeave] = useState({ leave_type_id: "", start_date: "", end_date: "", day_count: "" });
  const [expense, setExpense] = useState({ business_purpose: "", trip_start: "", trip_end: "" });
  const [items, setItems] = useState<Item[]>([blankItem()]);
  const [vehicle, setVehicle] = useState({ start_at: "", end_at: "", destination: "", purpose: "" });
  const [software, setSoftware] = useState({ product_id: "", seat_count: "1", duration_months: "12", justification: "" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Düzenleme: /talepler/:id/duzenle. Yeni talepte de taslak bir kez oluştuktan sonra aynı kayıt güncellenir.
  const { id } = useParams();
  const draftId = useRef<number | null>(id ? Number(id) : null);
  const savedItems = useRef<number[]>([]);
  // ?kaynak=n: reddedilen/iptal edilen talebin alanlarıyla yeni talep (fiş dosyaları yeniden seçilir).
  const source = id ?? params.get("kaynak");
  const existing = useFetch(() => (source ? api.get<RequestDetail>(`/requests/${source}`) : Promise.resolve(null)), [source]);
  useEffect(() => {
    const r = existing.data;
    if (!r) return;
    const d = r.detail ?? {};
    setType(r.request_type);
    setTitle(r.title);
    setDescription(r.description ?? "");
    setPriority(r.priority);
    setProject(text(r.project_id));
    if (r.request_type === "LEAVE") setLeave({ leave_type_id: text(d.leave_type_id), start_date: text(d.start_date), end_date: text(d.end_date), day_count: text(d.day_count) });
    if (r.request_type === "EXPENSE") setExpense({ business_purpose: text(d.business_purpose), trip_start: text(d.trip_start), trip_end: text(d.trip_end) });
    if (r.request_type === "VEHICLE") setVehicle({ start_at: localInput(d.start_at), end_at: localInput(d.end_at), destination: text(d.destination), purpose: text(d.purpose) });
    if (r.request_type === "SOFTWARE") setSoftware({ product_id: text(d.product_id), seat_count: text(d.seat_count), duration_months: text(d.duration_months), justification: text(d.justification) });
    savedItems.current = id ? (r.items ?? []).map((i) => i.item_no) : [];
    if (r.items?.length) {
      setItems(r.items.map((i) => ({
        item_no: id ? i.item_no : null, hasReceipt: !!id && !!r.receipts?.some((f) => f.item_no === i.item_no), category_id: String(i.category_id),
        spent_on: i.spent_on, merchant: i.merchant ?? "", amount: String(i.amount), currency_code: i.currency_code,
        description: i.description ?? "", file: null,
      })));
    }
  }, [existing.data]);

  if (source && existing.error) return <ErrorBox message={existing.error} retry={existing.reload} />;
  if (source && !existing.data) return <Loading />;
  if (id && existing.data && existing.data.status !== "DRAFT") {
    return <ErrorBox message="Yalnızca taslak talep düzenlenebilir." />;
  }
  if (catalogs.error) return <ErrorBox message={catalogs.error} retry={catalogs.reload} />;
  if (!catalogs.data) return <Loading />;
  const c = catalogs.data;

  const setLeaveDates = (patch: Partial<typeof leave>) => {
    const next = { ...leave, ...patch };
    const days = inclusiveDays(next.start_date, next.end_date);
    if (days && ("start_date" in patch || "end_date" in patch)) next.day_count = String(days);
    setLeave(next);
  };
  const setItem = (i: number, patch: Partial<Item>) => setItems(items.map((it, k) => (k === i ? { ...it, ...patch } : it)));
  const iso = (local: string) => new Date(local).toISOString();
  const opt = (v: string) => v.trim() || null;

  const payload = () => ({
    request_type: type, title, description: opt(description), priority, project_id: project ? Number(project) : null,
    leave: type === "LEAVE" ? { leave_type_id: Number(leave.leave_type_id), start_date: leave.start_date, end_date: leave.end_date, day_count: Number(leave.day_count) } : null,
    expense: type === "EXPENSE" ? { business_purpose: expense.business_purpose, trip_start: opt(expense.trip_start), trip_end: opt(expense.trip_end) } : null,
    vehicle: type === "VEHICLE" ? { start_at: iso(vehicle.start_at), end_at: iso(vehicle.end_at), destination: vehicle.destination, purpose: opt(vehicle.purpose) } : null,
    software: type === "SOFTWARE" ? { product_id: Number(software.product_id), seat_count: Number(software.seat_count), duration_months: Number(software.duration_months), justification: opt(software.justification) } : null,
  });

  const save = async (e: FormEvent, submit: boolean) => {
    e.preventDefault();
    setError(null);
    // "Taslak olarak kaydet" submit düğmesi değil; tarayıcının zorunlu alan uyarısını elle tetikliyoruz.
    const form = (e.currentTarget as HTMLElement).closest("form");
    if (form && !form.reportValidity()) return;
    for (const it of type === "EXPENSE" ? items : []) {
      if (it.file && it.file.size > MAX_RECEIPT) return setError(`"${it.file.name}" ${fmtBytes(it.file.size)}; fiş en fazla 10 MiB olabilir.`);
    }
    setBusy(true);
    const next = items.map((it) => ({ ...it }));
    try {
      let rid = draftId.current;
      if (rid === null) {
        rid = (await api.post<RequestRow>("/requests", payload())).request_id;
        draftId.current = rid;
      } else {
        await api.put(`/requests/${rid}`, payload());
      }
      if (type === "EXPENSE") {
        const kept = next.map((it) => it.item_no);
        for (const n of savedItems.current.filter((n) => !kept.includes(n))) {
          await api.del(`/requests/${rid}/items/${n}`);
          savedItems.current = savedItems.current.filter((k) => k !== n);
        }
        for (const it of next) {
          const n = it.item_no ?? Math.max(0, ...savedItems.current) + 1;
          await api.put(`/requests/${rid}/items/${n}`, {
            category_id: Number(it.category_id), spent_on: it.spent_on, merchant: it.merchant,
            amount: it.amount, currency_code: it.currency_code, description: opt(it.description),
          });
          it.item_no = n;
          if (!savedItems.current.includes(n)) savedItems.current.push(n);
          if (it.file) {
            await api.upload(`/requests/${rid}/items/${n}/receipt`, it.file);
            it.file = null;
            it.hasReceipt = true;
          }
        }
      }
      if (submit) await api.post(`/requests/${rid}/submit`);
      toast.success(submit ? "Talep onaya gönderildi" : "Taslak kaydedildi", `#${rid} · ${title}`);
      nav(`/talepler/${rid}`);
    } catch (err) {
      setError(errorText(err) + (draftId.current ? `\n\nTaslak #${draftId.current} kayıtlı. Düzeltip yeniden kaydedebilirsin; yeni bir talep açılmaz.` : ""));
    } finally {
      setItems(next);
      setBusy(false);
    }
  };

  return (
    <Page title={id ? `Taslağı düzenle · #${id}` : source ? `#${source} talebinden yeni talep` : "Yeni talep"} actions={id ? <Link to={`/talepler/${id}`}>← Talep</Link> : undefined}>
      <Card className="form">
      <form onSubmit={(e) => save(e, true)}>
        {!id && source && <p className="muted">Alanlar önceki talepten dolduruldu. Gerekli düzeltmeyi yap{type === "EXPENSE" ? " ve fişleri yeniden seç" : ""}.</p>}
        {/* Taslak oluştuktan sonra tür değişmez. */}
        {id ? <p className="muted">Talep türü: {TYPE_LABEL[type]}</p> : <div className="seg-wrap">
          <RubberSegment
            aria-label="Talep türü"
            items={(Object.keys(TYPE_LABEL) as RequestType[]).map((t) => ({ value: t, label: TYPE_LABEL[t] }))}
            value={type}
            onChange={(v) => setType(v as RequestType)}
            trackColor="var(--surface-2)"
            thumbColor="var(--accent)"
            textColor="var(--muted)"
            activeTextColor="var(--accent-text)"
            radius={10}
          />
        </div>}

        <Field label="Başlık"><input value={title} onChange={(e) => setTitle(e.target.value)} maxLength={150} required /></Field>
        <div className="two">
          <Field label="Öncelik">
            <select value={priority} onChange={(e) => setPriority(e.target.value)}><option value="LOW">Düşük</option><option value="NORMAL">Normal</option><option value="HIGH">Yüksek</option></select>
          </Field>
          <Field label="Proje (isteğe bağlı)" hint={c.projects.length ? "Bugün üyesi olduğun aktif projeler." : "Şu an üyesi olduğun aktif proje yok."}>
            <select value={project} onChange={(e) => setProject(e.target.value)} disabled={!c.projects.length}>
              <option value="">Projesiz</option>
              {c.projects.map((p) => <option key={p.project_id} value={p.project_id}>{p.code} · {p.name}</option>)}
            </select>
          </Field>
        </div>
        <Field label="Açıklama (isteğe bağlı)"><textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} /></Field>

        {type === "LEAVE" && (
          <>
            <Field label="İzin türü">
              <select value={leave.leave_type_id} onChange={(e) => setLeave({ ...leave, leave_type_id: e.target.value })} required>
                <option value="">Seç…</option>{c.leave.map((l) => <option key={l.leave_type_id} value={l.leave_type_id}>{l.name}</option>)}
              </select>
            </Field>
            <div className="three">
              <Field label="Başlangıç"><input type="date" value={leave.start_date} onChange={(e) => setLeaveDates({ start_date: e.target.value })} required /></Field>
              <Field label="Bitiş"><input type="date" min={leave.start_date} value={leave.end_date} onChange={(e) => setLeaveDates({ end_date: e.target.value })} required /></Field>
              <Field label="Gün sayısı" hint="Takvim günü; hafta sonlarını düşmek için değiştirebilirsin."><input type="number" min={1} value={leave.day_count} onChange={(e) => setLeave({ ...leave, day_count: e.target.value })} required /></Field>
            </div>
          </>
        )}

        {type === "EXPENSE" && (
          <>
            <Field label="Görev amacı"><input value={expense.business_purpose} onChange={(e) => setExpense({ ...expense, business_purpose: e.target.value })} maxLength={255} required /></Field>
            <div className="two">
              <Field label="Seyahat başlangıcı"><input type="date" value={expense.trip_start} onChange={(e) => setExpense({ ...expense, trip_start: e.target.value })} /></Field>
              <Field label="Seyahat bitişi"><input type="date" min={expense.trip_start} value={expense.trip_end} onChange={(e) => setExpense({ ...expense, trip_end: e.target.value })} /></Field>
            </div>
            <h2>Kalemler</h2>
            {items.map((it, i) => (
              <fieldset key={i} className="item">
                <legend>Kalem {i + 1}</legend>
                <div className="three">
                  <Field label="Kategori">
                    <select value={it.category_id} onChange={(e) => setItem(i, { category_id: e.target.value })} required>
                      <option value="">Seç…</option>
                      {c.category.map((k) => <option key={k.category_id} value={k.category_id}>{k.name}{k.max_per_item ? ` (üst sınır ${k.max_per_item} ₺)` : ""}</option>)}
                    </select>
                  </Field>
                  <Field label="Harcama tarihi"><input type="date" value={it.spent_on} onChange={(e) => setItem(i, { spent_on: e.target.value })} required /></Field>
                  <Field label="İşyeri"><input value={it.merchant} maxLength={120} onChange={(e) => setItem(i, { merchant: e.target.value })} required /></Field>
                </div>
                <div className="three">
                  <Field label="Tutar"><input type="number" step="0.01" min="0.01" value={it.amount} onChange={(e) => setItem(i, { amount: e.target.value })} required /></Field>
                  <Field label="Para birimi"><select value={it.currency_code} onChange={(e) => setItem(i, { currency_code: e.target.value })}>{c.currency.map((k) => <option key={k.currency_code} value={k.currency_code}>{k.currency_code}</option>)}</select></Field>
                  <Field label="Fiş (JPEG/PNG/PDF, en çok 10 MiB)" hint={it.hasReceipt && !it.file ? "Fiş yüklü; değiştirmek için yeni dosya seç." : undefined}>
                    {it.file ? (
                      <div className="file-chip">
                        <span className="grow" title={it.file.name}>{it.file.name}</span>
                        <small className="muted">{fmtBytes(it.file.size)}</small>
                        <button type="button" className="icon-btn" aria-label={`${it.file.name} dosyasını kaldır`} title="Dosyayı kaldır" onClick={() => setItem(i, { file: null })}>×</button>
                      </div>
                    ) : (
                      <input type="file" accept="image/jpeg,image/png,application/pdf" onChange={(e) => setItem(i, { file: e.target.files?.[0] ?? null })} />
                    )}
                  </Field>
                </div>
                <Field label="Açıklama (isteğe bağlı)"><input value={it.description} maxLength={255} onChange={(e) => setItem(i, { description: e.target.value })} /></Field>
                {items.length > 1 && <button type="button" className="link" onClick={() => setItems(items.filter((_, k) => k !== i))}>Kalemi sil</button>}
              </fieldset>
            ))}
            {items.length < 100 && <button type="button" onClick={() => setItems([...items, blankItem()])}>+ Kalem ekle</button>}
          </>
        )}

        {type === "VEHICLE" && (
          <>
            <div className="two">
              <Field label="Alış"><input type="datetime-local" value={vehicle.start_at} onChange={(e) => setVehicle({ ...vehicle, start_at: e.target.value })} required /></Field>
              <Field label="Dönüş"><input type="datetime-local" min={vehicle.start_at} value={vehicle.end_at} onChange={(e) => setVehicle({ ...vehicle, end_at: e.target.value })} required /></Field>
            </div>
            <Field label="Varış yeri"><input value={vehicle.destination} maxLength={150} onChange={(e) => setVehicle({ ...vehicle, destination: e.target.value })} required /></Field>
            <Field label="Amaç (isteğe bağlı)" hint="Araç, son onayda boşta olanlardan atanır."><input value={vehicle.purpose} maxLength={255} onChange={(e) => setVehicle({ ...vehicle, purpose: e.target.value })} /></Field>
          </>
        )}

        {type === "SOFTWARE" && (
          <>
            <Field label="Ürün">
              <select value={software.product_id} onChange={(e) => setSoftware({ ...software, product_id: e.target.value })} required>
                <option value="">Seç…</option>{c.product.map((p) => <option key={p.product_id} value={p.product_id}>{p.vendor} · {p.name} ({p.monthly_cost} ₺/ay)</option>)}
              </select>
            </Field>
            <div className="two">
              <Field label="Koltuk sayısı"><input type="number" min={1} max={100} value={software.seat_count} onChange={(e) => setSoftware({ ...software, seat_count: e.target.value })} required /></Field>
              <Field label="Süre (ay)"><input type="number" min={1} max={120} value={software.duration_months} onChange={(e) => setSoftware({ ...software, duration_months: e.target.value })} required /></Field>
            </div>
            <Field label="Gerekçe (isteğe bağlı)"><textarea rows={2} value={software.justification} onChange={(e) => setSoftware({ ...software, justification: e.target.value })} /></Field>
          </>
        )}

        {error && <ErrorBox message={error} />}
        <div className="row">
          <button className="primary" disabled={busy}>{busy ? "Kaydediliyor…" : "Kaydet ve onaya gönder"}</button>
          <button type="button" disabled={busy} onClick={(e) => save(e, false)}>Taslak olarak kaydet</button>
        </div>
      </form>
      </Card>
    </Page>
  );
}
