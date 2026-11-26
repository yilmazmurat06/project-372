import { useState } from "react";
import { api } from "../../api";
import { Card, ErrorBox, Field } from "../../components/ui";
import { errorText } from "../../hooks";
import { useToast } from "../../toast";

// Onaylayanı görevden ayrılan ya da yetkisi değişen bekleyen talep için (POST /requests/{id}/reassign).
// Kişi elle seçilmez; güncel onay kuralı ve organizasyon yeniden hesaplanır.
export default function Reassign() {
  const toast = useToast();
  const [id, setId] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const run = async () => {
    setBusy(true);
    setProblem(null);
    try {
      await api.post(`/requests/${id}/reassign`);
      toast.success("Onay yeniden atandı", `Talep #${id}`);
      setId("");
    } catch (err) {
      setProblem(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="form">
      <h2>Takılan onayı yeniden ata</h2>
      <p className="muted">
        Bekleyen onay adımı, onaylayanın pasife alınması veya organizasyon değişikliği yüzünden ilerleyemiyorsa güncel kurallara göre
        yeniden atanır. Kişi elle seçilemez.
      </p>
      <div className="two">
        <Field label="Talep no"><input type="number" min={1} value={id} onChange={(e) => setId(e.target.value)} /></Field>
      </div>
      {problem && <ErrorBox message={problem} />}
      <button className="primary" disabled={!(Number(id) > 0) || busy} onClick={run}>Yeniden ata</button>
    </Card>
  );
}
