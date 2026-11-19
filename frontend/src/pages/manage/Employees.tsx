import { useEffect, useState, type FormEvent } from "react";
import { api } from "../../api";
import { useAuth } from "../../auth";
import EmployeePicker from "../../components/EmployeePicker";
import { Card, ErrorBox, Field, Loading } from "../../components/ui";
import { ROLE_LABEL, fmtDateTime } from "../../format";
import { errorText, useFetch } from "../../hooks";
import { useToast } from "../../toast";
import type { AppRole, Balance, EmployeeDetail, EmployeeSummary, LeaveType } from "../../types";
import { FormFields, type FieldSpec } from "./Resource";

// admin.py Employee modeli. Departman ve unvan listesi yalnızca organizasyon yetkisiyle okunabildiği için
// İK bu alanlara numara girer; mevcut adlar kartın başlığında görünür.
const EMPLOYEE_FIELDS: FieldSpec[] = [
  { name: "first_name", label: "Ad", type: "text", required: true, maxLength: 50 },
  { name: "last_name", label: "Soyad", type: "text", required: true, maxLength: 50 },
  { name: "email", label: "E-posta", type: "text", required: true, maxLength: 120 },
  { name: "phone", label: "Telefon", type: "text", maxLength: 20 },
  { name: "hire_date", label: "İşe giriş", type: "date", required: true },
  { name: "dept_id", label: "Departman no", type: "number", required: true, min: 1 },
  { name: "job_title_id", label: "Unvan no", type: "number", required: true, min: 1 },
  { name: "manager_id", label: "Yönetici", type: "employee" },
  { name: "employment_type", label: "Çalışma türü", type: "select", required: true, default: "FULL_TIME",
    options: [["FULL_TIME", "Tam zamanlı"], ["PART_TIME", "Yarı zamanlı"], ["INTERN", "Stajyer"], ["CONTRACTOR", "Sözleşmeli"]] },
  { name: "is_active", label: "Aktif", type: "bool", default: true },
];
type Row = Record<string, unknown>;
const pickFields = (d: Row | null): Row =>
  Object.fromEntries(EMPLOYEE_FIELDS.map((f) => [f.name, d?.[f.name] ?? f.default ?? (f.type === "employee" ? null : "")]));
const payload = (form: Row) => ({
  ...form,
  phone: form.phone ? String(form.phone).trim() : null,
  dept_id: Number(form.dept_id),
  job_title_id: Number(form.job_title_id),
  manager_id: form.manager_id == null || form.manager_id === "" ? null : Number(form.manager_id),
  is_active: !!form.is_active,
});

function EmployeeForm({ initial, id, onSaved, onCancel }: { initial: Row | null; id: number | null; onSaved: (id: number) => void; onCancel?: () => void }) {
  const toast = useToast();
  const [form, setForm] = useState<Row>(pickFields(initial));
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      if (id == null) {
        const r = await api.post<{ employee_id: number }>("/manage/employee", payload(form));
        toast.success("Çalışan eklendi", `${form.first_name} ${form.last_name}`);
        onSaved(r.employee_id);
      } else {
        await api.put(`/manage/employee/${id}`, payload(form));
        toast.success("Çalışan bilgileri güncellendi");
        onSaved(id);
      }
    } catch (err) {
      setProblem(errorText(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <form onSubmit={save}>
      <FormFields fields={EMPLOYEE_FIELDS} form={form} set={(n, v) => setForm((f) => ({ ...f, [n]: v }))} />
      {problem && <ErrorBox message={problem} />}
      <div className="row">
        <button className="primary" disabled={busy}>{busy ? "Kaydediliyor…" : id == null ? "Çalışanı ekle" : "Bilgileri kaydet"}</button>
        {onCancel && <button type="button" onClick={onCancel}>Vazgeç</button>}
      </div>
    </form>
  );
}

function AccountForm({ emp, onSaved }: { emp: EmployeeDetail; onSaved: () => void }) {
  const toast = useToast();
  const [username, setUsername] = useState(emp.username ?? "");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setProblem(null);
    try {
      await api.put(`/manage/employees/${emp.employee_id}/account`, { username: username.trim(), password });
      toast.success(emp.has_account ? "Hesap güncellendi" : "Hesap açıldı", username);
      setPassword("");
      onSaved();
    } catch (err) {
      setProblem(errorText(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <form onSubmit={save}>
      <p className="muted">
        {emp.has_account ? <>Kullanıcı adı <b>{emp.username}</b> · son giriş {emp.last_login_at ? fmtDateTime(emp.last_login_at) : "hiç"}</> : "Bu çalışanın henüz hesabı yok."}
      </p>
      <div className="two">
        <Field label="Kullanıcı adı"><input value={username} maxLength={50} required onChange={(e) => setUsername(e.target.value)} autoComplete="off" /></Field>
        <Field label={emp.has_account ? "Yeni parola" : "Parola"} hint="En az 12 karakter. Çalışana güvenli bir kanaldan iletilmeli.">
          <input type="password" value={password} minLength={12} maxLength={72} required onChange={(e) => setPassword(e.target.value)} autoComplete="new-password" />
        </Field>
      </div>
      {problem && <ErrorBox message={problem} />}
      <button className="primary" disabled={busy}>{busy ? "Kaydediliyor…" : emp.has_account ? "Kullanıcı adı ve parolayı güncelle" : "Hesap aç"}</button>
    </form>
  );
}

function Balances({ employeeId }: { employeeId: number }) {
  const toast = useToast();
  const balances = useFetch(() => api.get<Balance[]>(`/employees/${employeeId}/leave-balances`), [employeeId]);
  const types = useFetch(() => api.get<LeaveType[]>("/catalogs/leave_type"));
  const [edit, setEdit] = useState<Record<string, string>>({});
  const [newRow, setNewRow] = useState({ leave_type_id: "", year: String(new Date().getFullYear()), entitled_days: "" });
  const [problem, setProblem] = useState<string | null>(null);

  const put = async (typeId: number | string, year: number | string, days: number | string, done: () => void) => {
    setProblem(null);
    try {
      await api.put(`/manage/leave-balances/${employeeId}/${typeId}/${year}`, { entitled_days: Number(days) });
      toast.success("İzin hakkı güncellendi");
      done();
      balances.reload();
    } catch (err) {
      setProblem(errorText(err));
    }
  };

  if (balances.error) return <ErrorBox message={balances.error} retry={balances.reload} />;
  if (!balances.data) return <Loading />;
  return (
    <>
      <div className="scroll"><table>
        <thead><tr><th>Yıl</th><th>Tür</th><th className="num">Hak</th><th className="num">Kullanılan</th><th className="num">Kalan</th><th /></tr></thead>
        <tbody>
          {balances.data.map((b) => {
            const key = `${b.year}-${b.leave_type_id}`;
            const editing = key in edit;
            return (
              <tr key={key}>
                <td>{b.year}</td><td>{b.name}</td>
                <td className="num">
                  {editing ? <input className="num-input" type="number" min={0} value={edit[key]} aria-label={`${b.year} ${b.name} hakkı`} onChange={(e) => setEdit({ ...edit, [key]: e.target.value })} /> : b.entitled_days}
                </td>
                <td className="num">{b.used_days}</td>
                <td className={`num ${b.remaining_days < 0 ? "neg" : ""}`}>{b.remaining_days}</td>
                <td className="num nowrap">
                  {editing ? (
                    <>
                      <button className="link" onClick={() => put(b.leave_type_id, b.year, edit[key], () => setEdit(({ [key]: _, ...rest }) => rest))}>Kaydet</button>{" "}
                      <button className="link" onClick={() => setEdit(({ [key]: _, ...rest }) => rest)}>Vazgeç</button>
                    </>
                  ) : <button className="link" onClick={() => setEdit({ ...edit, [key]: String(b.entitled_days) })}>Düzenle</button>}
                </td>
              </tr>
            );
          })}
          {balances.data.length === 0 && <tr><td colSpan={6} className="muted">Bakiye kaydı yok.</td></tr>}
        </tbody>
      </table></div>
      <form className="row add-row" onSubmit={(e) => { e.preventDefault(); put(newRow.leave_type_id, newRow.year, newRow.entitled_days, () => setNewRow({ ...newRow, entitled_days: "" })); }}>
        <select aria-label="İzin türü" required value={newRow.leave_type_id} onChange={(e) => setNewRow({ ...newRow, leave_type_id: e.target.value })}>
          <option value="">İzin türü…</option>
          {(types.data ?? []).map((t) => <option key={t.leave_type_id} value={t.leave_type_id}>{t.name}</option>)}
        </select>
        <input aria-label="Yıl" type="number" min={1900} max={9999} required value={newRow.year} onChange={(e) => setNewRow({ ...newRow, year: e.target.value })} />
        <input aria-label="Hak (gün)" placeholder="Hak (gün)" type="number" min={0} required value={newRow.entitled_days} onChange={(e) => setNewRow({ ...newRow, entitled_days: e.target.value })} />
        <button>Hak tanımla</button>
      </form>
      <small className="muted">Kullanılan gün onaylı izinlerden hesaplanır; burada yalnızca yıllık hak değiştirilir.</small>
      {problem && <ErrorBox message={problem} />}
    </>
  );
}

function Roles({ emp, onChanged }: { emp: EmployeeDetail; onChanged: () => void }) {
  const toast = useToast();
  const { me } = useAuth();
  const roles = useFetch(() => api.get<AppRole[]>("/catalogs/app_role"));
  const [busy, setBusy] = useState<number | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const has = new Set(emp.roles.map((r) => r.role_id));
  const toggle = async (r: AppRole) => {
    setBusy(r.role_id);
    setProblem(null);
    try {
      if (has.has(r.role_id)) await api.del(`/manage/employees/${emp.employee_id}/roles/${r.role_id}`);
      else await api.put(`/manage/employees/${emp.employee_id}/roles/${r.role_id}`);
      toast.success(has.has(r.role_id) ? "Rol kaldırıldı" : "Rol verildi", ROLE_LABEL[r.code] ?? r.code);
      onChanged();
    } catch (err) {
      setProblem(errorText(err));
    } finally {
      setBusy(null);
    }
  };
  if (!roles.data) return roles.error ? <ErrorBox message={roles.error} /> : <Loading />;
  return (
    <>
      <div className="role-grid">
        {roles.data.map((r) => (
          <label key={r.role_id} className={`role-toggle ${has.has(r.role_id) ? "on" : ""}`}>
            <input type="checkbox" checked={has.has(r.role_id)} disabled={busy !== null} onChange={() => toggle(r)} />
            <span><b>{ROLE_LABEL[r.code] ?? r.code}</b><small className="muted">{r.code}</small></span>
          </label>
        ))}
      </div>
      {emp.employee_id === me?.employee_id && <small className="muted">Kendi rollerini değiştiriyorsun; ADMIN rolünü kaldırırsan bu paneli göremezsin.</small>}
      {problem && <ErrorBox message={problem} />}
    </>
  );
}

export default function Employees() {
  const { can } = useAuth();
  const hr = can("employee.manage");
  const [picked, setPicked] = useState<EmployeeSummary | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState(false);
  const detail = useFetch(() => (selectedId ? api.get<EmployeeDetail>(`/employees/${selectedId}`) : Promise.resolve(null)), [selectedId]);
  useEffect(() => setEditing(false), [selectedId]);
  const emp = detail.data;

  return (
    <>
      <div className="row spread section-head">
        <div className="grow picker-wrap">
          <EmployeePicker
            value={picked}
            includeInactive
            placeholder="Çalışan ara (ad, soyad, kullanıcı adı)"
            onChange={(e) => { setPicked(e); setSelectedId(e?.employee_id ?? null); setCreating(false); }}
          />
        </div>
        {hr && !creating && <button className="primary" onClick={() => { setCreating(true); setPicked(null); setSelectedId(null); }}>Yeni çalışan</button>}
      </div>

      {creating && (
        <Card className="form">
          <h2>Yeni çalışan</h2>
          <EmployeeForm initial={null} id={null} onCancel={() => setCreating(false)} onSaved={(id) => { setCreating(false); setSelectedId(id); }} />
        </Card>
      )}

      {!creating && !selectedId && <p className="muted">Bir çalışanı aratıp seç{hr ? " ya da yeni çalışan ekle" : ""}.</p>}

      {selectedId && (detail.error ? <ErrorBox message={detail.error} retry={detail.reload} /> : !emp ? <Loading /> : (
        <>
          <Card>
            <div className="row spread">
              <div>
                <h2 className="flat">{emp.first_name} {emp.last_name} {!emp.is_active && <span className="badge s-cancelled">Pasif</span>}</h2>
                <span className="muted">#{emp.employee_id} · {emp.department_name} · {emp.job_title}</span>
              </div>
              {hr && !editing && <button onClick={() => setEditing(true)}>Bilgileri düzenle</button>}
            </div>
            {hr && !editing && (
              <dl className="kv">
                <dt>E-posta</dt><dd>{emp.email ?? "—"}</dd>
                <dt>Telefon</dt><dd>{emp.phone ?? "—"}</dd>
                <dt>İşe giriş</dt><dd>{emp.hire_date ?? "—"}</dd>
                <dt>Yönetici</dt><dd>{emp.manager_id ? `#${emp.manager_id}` : "—"}</dd>
                <dt>Roller</dt><dd>{emp.roles.map((r) => ROLE_LABEL[r.code] ?? r.code).join(", ") || "—"}</dd>
              </dl>
            )}
            {hr && editing && (
              <div className="form"><EmployeeForm initial={emp as unknown as Row} id={emp.employee_id} onCancel={() => setEditing(false)} onSaved={() => { setEditing(false); detail.reload(); }} /></div>
            )}
          </Card>
          <div className="two align-start">
            {hr && <Card><h2>Hesap</h2><AccountForm key={emp.employee_id} emp={emp} onSaved={detail.reload} /></Card>}
            {can("role.assign") && <Card><h2>Roller</h2><Roles emp={emp} onChanged={detail.reload} /></Card>}
          </div>
          {can("leave.manage") && <Card><h2>İzin hakları</h2><Balances employeeId={emp.employee_id} /></Card>}
        </>
      ))}
    </>
  );
}
