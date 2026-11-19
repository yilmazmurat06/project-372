import { useState, type FormEvent } from "react";
import { api } from "../../api";
import { Card, ErrorBox, Field } from "../../components/ui";
import { fmtBytes, isoDay } from "../../format";
import { errorText } from "../../hooks";
import { useToast } from "../../toast";

const MAX = 10 * 1024 * 1024; // 10 MiB = 10.485.760 bayt (backend sınırı)

// Mevzuat yükleme (POST /policies, multipart). Backend metni parçalara ayırır ve her parça için Ollama ile
// embedding üretir; hepsi başarılı olursa doküman ve parçalar tek transaction'da yazılır.
export default function Policies() {
  const toast = useToast();
  const [file, setFile] = useState<File | null>(null);
  const [form, setForm] = useState({ title: "", version: "1.0", category: "", effective_date: isoDay() });
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) return setProblem("Dosya seçmelisin.");
    if (file.size > MAX) return setProblem(`Dosya ${fmtBytes(file.size)}; en fazla 10 MiB olabilir.`);
    const body = new FormData();
    body.append("file", file);
    Object.entries(form).forEach(([k, v]) => body.append(k, v.trim()));
    setBusy(true);
    setProblem(null);
    try {
      await api.postForm("/policies", body);
      toast.success("Mevzuat yüklendi", `${form.title} v${form.version} · BEM Asistan artık bu belgeden yanıt verebilir`);
      setFile(null);
      setForm({ ...form, title: "", category: "" });
    } catch (err) {
      setProblem(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="form">
      <h2>Mevzuat yükle</h2>
      <p className="muted">
        UTF-8 metin veya metin katmanlı PDF (en çok 100 sayfa, 10 MiB). Belge parçalara ayrılır ve BEM Asistan'ın kaynak gösterebilmesi için
        her parçanın embedding'i üretilir; Ollama çalışmıyorsa yükleme yapılamaz. Büyük belgelerde birkaç dakika sürebilir.
      </p>
      <form onSubmit={submit}>
        <Field label="Dosya">
          {file ? (
            <div className="file-chip">
              <span className="grow">{file.name}</span><small className="muted">{fmtBytes(file.size)}</small>
              <button type="button" className="icon-btn" aria-label="Dosyayı kaldır" onClick={() => setFile(null)}>×</button>
            </div>
          ) : <input type="file" accept=".txt,.md,text/plain,application/pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />}
        </Field>
        <div className="two">
          <Field label="Başlık"><input required maxLength={200} value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="ör. Masraf Politikası" /></Field>
          <Field label="Kategori"><input maxLength={50} value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} placeholder="ör. Finans" /></Field>
        </div>
        <div className="two">
          <Field label="Sürüm"><input required maxLength={10} value={form.version} onChange={(e) => setForm({ ...form, version: e.target.value })} /></Field>
          <Field label="Yürürlük tarihi"><input type="date" required value={form.effective_date} onChange={(e) => setForm({ ...form, effective_date: e.target.value })} /></Field>
        </div>
        {problem && <ErrorBox message={problem} />}
        <button className="primary" disabled={busy}>{busy ? "Yükleniyor, embedding üretiliyor…" : "Yükle"}</button>
      </form>
    </Card>
  );
}
