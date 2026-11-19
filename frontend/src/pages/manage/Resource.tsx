import { useState, type FormEvent, type ReactNode } from "react";
import { api } from "../../api";
import { Card, Empty, ErrorBox, Field, Loading } from "../../components/ui";
import { fmtDate, fmtMoney } from "../../format";
import { errorText, useFetch } from "../../hooks";
import { useToast } from "../../toast";
import EmployeeIdField from "./EmployeeIdField";

// /manage/{table} uçları için genel liste + ekleme/düzenleme formu. Alan listesi backend'deki
// Pydantic modelleriyle (admin.py) birebir aynıdır; backend bilinmeyen alanı reddeder (extra=forbid).
export type FieldType = "text" | "number" | "decimal" | "date" | "bool" | "select" | "employee";
export interface FieldSpec {
  name: string;
  label: string;
  type: FieldType;
  required?: boolean;
  options?: [string, string][];
  min?: number;
  max?: number;
  maxLength?: number;
  hint?: string;
  hideInTable?: boolean;
  default?: string | number | boolean;
}
export interface ResourceSpec {
  table: string;
  pk: string;
  title: string;
  fields: FieldSpec[];
  rowActions?: (row: Row, reload: () => void) => ReactNode;
}
type Row = Record<string, unknown>;
const PAGE = 50;

const blank = (fields: FieldSpec[]): Row =>
  Object.fromEntries(fields.map((f) => [f.name, f.default ?? (f.type === "bool" ? false : f.type === "employee" ? null : "")]));

function toPayload(fields: FieldSpec[], form: Row): Row {
  const out: Row = {};
  for (const f of fields) {
    const v = form[f.name];
    if (f.type === "bool") out[f.name] = !!v;
    else if (f.type === "employee") out[f.name] = v == null || v === "" ? null : Number(v);
    else if (v === "" || v == null) out[f.name] = null;
    else if (f.type === "number") out[f.name] = Number(v);
    else out[f.name] = typeof v === "string" ? v.trim() : v;
  }
  return out;
}

function cell(f: FieldSpec, v: unknown) {
  if (v == null || v === "") return "—";
  if (f.type === "bool") return v ? "Evet" : "Hayır";
  if (f.type === "date") return fmtDate(String(v));
  if (f.type === "decimal" && /cost|amount|max_per_item/.test(f.name)) return fmtMoney(String(v));
  if (f.type === "select") return f.options?.find(([k]) => k === String(v))?.[1] ?? String(v);
  if (f.type === "employee") return `#${v}`;
  return String(v);
}

export function FormFields({ fields, form, set }: { fields: FieldSpec[]; form: Row; set: (name: string, v: unknown) => void }) {
  return (
    <div className="form-grid">
      {fields.map((f) => {
        const v = form[f.name];
        const common = { required: f.required, "aria-label": f.label };
        return (
          <Field key={f.name} label={f.label + (f.required ? "" : " (isteğe bağlı)")} hint={f.hint}>
            {f.type === "bool" ? (
              <label className="check"><input type="checkbox" checked={!!v} onChange={(e) => set(f.name, e.target.checked)} /> Evet</label>
            ) : f.type === "select" ? (
              <select {...common} value={String(v ?? "")} onChange={(e) => set(f.name, e.target.value)}>
                {!f.required && <option value="">—</option>}
                {f.required && v === "" && <option value="" disabled>Seç…</option>}
                {f.options?.map(([k, l]) => <option key={k} value={k}>{l}</option>)}
              </select>
            ) : f.type === "employee" ? (
              <EmployeeIdField value={v == null || v === "" ? null : Number(v)} onChange={(id) => set(f.name, id)} label={f.label} />
            ) : (
              <input
                {...common}
                type={f.type === "date" ? "date" : f.type === "text" ? "text" : "number"}
                step={f.type === "decimal" ? "0.01" : f.type === "number" ? "1" : undefined}
                min={f.min}
                max={f.max}
                maxLength={f.maxLength}
                value={String(v ?? "")}
                onChange={(e) => set(f.name, e.target.value)}
              />
            )}
          </Field>
        );
      })}
    </div>
  );
}

export default function Resource({ spec }: { spec: ResourceSpec }) {
  const toast = useToast();
  const [page, setPage] = useState(0);
  const { data, error, reload } = useFetch(() => api.get<Row[]>(`/manage/${spec.table}`, { limit: PAGE + 1, offset: page * PAGE }), [spec.table, page]);
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [form, setForm] = useState<Row>(blank(spec.fields));
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const rows = data?.slice(0, PAGE) ?? [];

  const open = (row: Row | null) => {
    setProblem(null);
    if (row) {
      setEditing(Number(row[spec.pk]));
      setForm(Object.fromEntries(spec.fields.map((f) => [f.name, row[f.name] ?? (f.type === "bool" ? false : f.type === "employee" ? null : "")])));
    } else {
      setEditing("new");
      setForm(blank(spec.fields));
    }
  };
  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      const payload = toPayload(spec.fields, form);
      if (editing === "new") await api.post(`/manage/${spec.table}`, payload);
      else await api.put(`/manage/${spec.table}/${editing}`, payload);
      toast.success(editing === "new" ? "Kayıt eklendi" : "Kayıt güncellendi", spec.title);
      setEditing(null);
      reload();
    } catch (err) {
      setProblem(errorText(err));
    } finally {
      setBusy(false);
    }
  };
  const shown = spec.fields.filter((f) => !f.hideInTable);

  return (
    <section className="resource">
      <div className="row spread section-head">
        <h2>{spec.title}</h2>
        {editing === null && <button className="primary" onClick={() => open(null)}>Yeni ekle</button>}
      </div>
      {editing !== null && (
        <Card className="form">
          <form onSubmit={save}>
            <h3>{editing === "new" ? "Yeni kayıt" : `#${editing} düzenleniyor`}</h3>
            <FormFields fields={spec.fields} form={form} set={(n, v) => setForm((f) => ({ ...f, [n]: v }))} />
            {problem && <ErrorBox message={problem} />}
            <div className="row">
              <button className="primary" disabled={busy}>{busy ? "Kaydediliyor…" : "Kaydet"}</button>
              <button type="button" onClick={() => setEditing(null)}>Vazgeç</button>
            </div>
          </form>
        </Card>
      )}
      {error ? <ErrorBox message={error} retry={reload} /> : !data ? <Loading /> : rows.length === 0 ? <Empty>Kayıt yok.</Empty> : (
        <Card className="flush">
          <div className="scroll"><table className="hover">
            <thead><tr><th>No</th>{shown.map((f) => <th key={f.name}>{f.label}</th>)}<th /></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={String(r[spec.pk])}>
                  <td>#{String(r[spec.pk])}</td>
                  {shown.map((f) => <td key={f.name} className={f.type === "number" || f.type === "decimal" ? "num" : ""}>{cell(f, r[f.name])}</td>)}
                  <td className="num nowrap">
                    {spec.rowActions?.(r, reload)}
                    <button className="link" onClick={() => open(r)}>Düzenle</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
      )}
      {(page > 0 || (data?.length ?? 0) > PAGE) && (
        <div className="row pager">
          <button disabled={page === 0} onClick={() => setPage(page - 1)}>← Önceki</button>
          <span className="muted">Sayfa {page + 1}</span>
          <button disabled={!data || data.length <= PAGE} onClick={() => setPage(page + 1)}>Sonraki →</button>
        </div>
      )}
    </section>
  );
}
