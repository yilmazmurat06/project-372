import { useState } from "react";
import { api } from "../../api";
import { Card, ErrorBox, Field, HoldToConfirm } from "../../components/ui";
import { errorText } from "../../hooks";
import { useToast } from "../../toast";

// İK'nın onaylı bir izni gerekçeyle iptal etmesi (POST /manage/leave-requests/{id}/cancel).
// Başlamış izinleri de kapsar; kullanılan günler bakiyeye iade edilir ve çalışana bildirim gider.
export default function LeaveCorrection() {
  const toast = useToast();
  const [id, setId] = useState("");
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const valid = Number(id) > 0 && reason.trim().length >= 5;

  const run = async () => {
    setBusy(true);
    setProblem(null);
    try {
      await api.post(`/manage/leave-requests/${id}/cancel`, { reason: reason.trim() });
      toast.success("İzin düzeltmesi yapıldı", `Talep #${id} iptal edildi, günler bakiyeye iade edildi`);
      setId("");
      setReason("");
    } catch (err) {
      setProblem(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="form">
      <h2>Gerekçeli izin düzeltmesi</h2>
      <p className="muted">
        Onaylanmış bir izni, başlamış olsa bile iptal eder. Kullanılan günler çalışanın bakiyesine iade edilir, çalışana bildirim gider ve
        gerekçe denetim kaydına yazılır. Kendi iznini düzeltemezsin; bunu başka bir İK çalışanı yapmalı.
      </p>
      <div className="two">
        <Field label="Talep no"><input type="number" min={1} value={id} onChange={(e) => setId(e.target.value)} placeholder="ör. 284311" /></Field>
      </div>
      <Field label="Gerekçe" hint="En az 5 karakter.">
        <textarea rows={3} maxLength={1000} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="ör. Çalışan raporlu olduğu için izin günleri iade edildi." />
      </Field>
      {problem && <ErrorBox message={problem} />}
      <HoldToConfirm disabled={!valid || busy} onConfirm={run}>İptal için basılı tut</HoldToConfirm>
    </Card>
  );
}
