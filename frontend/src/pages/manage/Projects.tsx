import { useState, type FormEvent } from "react";
import { api } from "../../api";
import EmployeePicker from "../../components/EmployeePicker";
import { Card, Empty, ErrorBox, Field, Loading } from "../../components/ui";
import { fmtDate, isoDay } from "../../format";
import { errorText, useFetch } from "../../hooks";
import { useToast } from "../../toast";
import type { EmployeeSummary, Project, ProjectMember } from "../../types";
import { FormFields, type FieldSpec } from "./Resource";

const STATUS: Record<Project["status"], [string, string]> = { ACTIVE: ["Aktif", "s-approved"], ON_HOLD: ["Beklemede", "s-pending"], CLOSED: ["Kapandı", "s-cancelled"] };
const FIELDS: FieldSpec[] = [
  { name: "code", label: "Kod", type: "text", required: true, maxLength: 20 },
  { name: "name", label: "Ad", type: "text", required: true, maxLength: 120 },
  { name: "dept_id", label: "Departman no", type: "number", required: true, min: 1 },
  { name: "lead_employee_id", label: "Proje lideri", type: "employee", required: true },
  { name: "start_date", label: "Başlangıç", type: "date", required: true },
  { name: "end_date", label: "Bitiş", type: "date" },
  { name: "status", label: "Durum", type: "select", required: true, default: "ACTIVE", options: Object.entries(STATUS).map(([k, [l]]) => [k, l]) },
];
type Row = Record<string, unknown>;

function Members({ project }: { project: Project }) {
  const toast = useToast();
  const { data, error, reload } = useFetch(() => api.get<ProjectMember[]>(`/projects/${project.project_id}/members`, { limit: 200 }), [project.project_id]);
  const today = isoDay();
  const [who, setWho] = useState<EmployeeSummary | null>(null);
  const [joined, setJoined] = useState(today);
  const [role, setRole] = useState("");
  const [problem, setProblem] = useState<string | null>(null);

  const put = async (employeeId: number, body: { joined_at: string; left_at: string | null; role_in_project: string | null }, done: string) => {
    setProblem(null);
    try {
      await api.put(`/manage/projects/${project.project_id}/members/${employeeId}`, body);
      toast.success(done);
      reload();
      return true;
    } catch (err) {
      setProblem(errorText(err));
      return false;
    }
  };
  const add = async (e: FormEvent) => {
    e.preventDefault();
    if (!who) return setProblem("Eklenecek çalışanı seç.");
    if (await put(who.employee_id, { joined_at: joined, left_at: null, role_in_project: role.trim() || null }, `${who.first_name} ${who.last_name} projeye eklendi`)) {
      setWho(null);
      setRole("");
    }
  };

  const current = (data ?? []).filter((m) => !m.left_at || m.left_at > today);
  const past = (data ?? []).filter((m) => m.left_at && m.left_at <= today);
  return (
    <>
      {error ? <ErrorBox message={error} retry={reload} /> : !data ? <Loading /> : (
        <div className="scroll"><table>
          <thead><tr><th>Çalışan</th><th>Rol</th><th>Katılma</th><th>Ayrılma</th><th /></tr></thead>
          <tbody>
            {[...current, ...past].map((m) => (
              <tr key={`${m.employee_id}-${m.joined_at}`} className={m.left_at && m.left_at <= today ? "dim" : ""}>
                <td>{m.first_name} {m.last_name}</td><td>{m.role_in_project ?? "—"}</td>
                <td>{fmtDate(m.joined_at)}</td><td>{m.left_at ? fmtDate(m.left_at) : "—"}</td>
                <td className="num">
                  {!m.left_at && (
                    <button className="link" onClick={() => put(m.employee_id, { joined_at: m.joined_at, left_at: today, role_in_project: m.role_in_project }, `${m.first_name} ${m.last_name} projeden ayrıldı`)}>
                      Bugün ayrıldı say
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {data.length === 0 && <tr><td colSpan={5} className="muted">Üye yok.</td></tr>}
          </tbody>
        </table></div>
      )}
      <form onSubmit={add}>
        <h3>Üye ekle</h3>
        <div className="three">
          <Field label="Çalışan"><EmployeePicker value={who} onChange={setWho} /></Field>
          <Field label="Katılma"><input type="date" value={joined} required onChange={(e) => setJoined(e.target.value)} /></Field>
          <Field label="Projedeki rol (isteğe bağlı)"><input value={role} maxLength={50} placeholder="ör. Backend geliştirici" onChange={(e) => setRole(e.target.value)} /></Field>
        </div>
        <button className="primary">Üyeyi ekle</button>
      </form>
      {problem && <ErrorBox message={problem} />}
    </>
  );
}

export default function Projects() {
  const toast = useToast();
  const { data, error, reload } = useFetch(() => api.get<Project[]>("/projects", { limit: 200 }));
  const [selected, setSelected] = useState<number | null>(null);
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [form, setForm] = useState<Row>({});
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [filter, setFilter] = useState("");
  const project = data?.find((p) => p.project_id === selected) ?? null;

  const open = (p: Project | null) => {
    setProblem(null);
    setEditing(p ? p.project_id : "new");
    setForm(Object.fromEntries(FIELDS.map((f) => [f.name, p ? (p as unknown as Row)[f.name] ?? "" : f.default ?? (f.type === "employee" ? null : "")])));
  };
  const save = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setProblem(null);
    const body = { ...form, dept_id: Number(form.dept_id), lead_employee_id: Number(form.lead_employee_id), end_date: form.end_date || null };
    try {
      if (editing === "new") {
        const r = await api.post<{ project_id: number }>("/manage/project", body);
        setSelected(r.project_id);
      } else await api.put(`/manage/project/${editing}`, body);
      toast.success(editing === "new" ? "Proje eklendi" : "Proje güncellendi", String(form.name));
      setEditing(null);
      reload();
    } catch (err) {
      setProblem(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  const rows = (data ?? []).filter((p) => !filter || `${p.code} ${p.name} ${p.department_name}`.toLocaleLowerCase("tr").includes(filter.toLocaleLowerCase("tr")));
  return (
    <>
      <div className="row spread section-head">
        <input className="grow" placeholder="Proje ara (kod, ad, departman)" value={filter} onChange={(e) => setFilter(e.target.value)} aria-label="Proje ara" />
        {editing === null && <button className="primary" onClick={() => open(null)}>Yeni proje</button>}
      </div>
      {editing !== null && (
        <Card className="form">
          <form onSubmit={save}>
            <h2>{editing === "new" ? "Yeni proje" : "Projeyi düzenle"}</h2>
            <FormFields fields={FIELDS} form={form} set={(n, v) => setForm((f) => ({ ...f, [n]: v }))} />
            {problem && <ErrorBox message={problem} />}
            <div className="row">
              <button className="primary" disabled={busy}>{busy ? "Kaydediliyor…" : "Kaydet"}</button>
              <button type="button" onClick={() => setEditing(null)}>Vazgeç</button>
            </div>
          </form>
        </Card>
      )}
      {error ? <ErrorBox message={error} retry={reload} /> : !data ? <Loading /> : rows.length === 0 ? <Empty>Proje bulunamadı.</Empty> : (
        <Card className="flush">
          <div className="scroll table-tall"><table className="hover">
            <thead><tr><th>Kod</th><th>Ad</th><th>Departman</th><th>Lider</th><th>Tarihler</th><th>Durum</th><th /></tr></thead>
            <tbody>
              {rows.map((p) => (
                <tr key={p.project_id} className={p.project_id === selected ? "selected" : ""}>
                  <td>{p.code}</td>
                  <td><button className="link" onClick={() => setSelected(p.project_id)}>{p.name}</button></td>
                  <td>{p.department_name}</td>
                  <td>{p.lead_first_name} {p.lead_last_name}</td>
                  <td className="nowrap">{fmtDate(p.start_date)} – {p.end_date ? fmtDate(p.end_date) : "…"}</td>
                  <td><span className={`badge ${STATUS[p.status][1]}`}>{STATUS[p.status][0]}</span></td>
                  <td className="num nowrap"><button className="link" onClick={() => open(p)}>Düzenle</button></td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
      )}
      {project && (
        <Card>
          <h2>{project.code} · {project.name} üyeleri</h2>
          <Members key={project.project_id} project={project} />
        </Card>
      )}
    </>
  );
}
