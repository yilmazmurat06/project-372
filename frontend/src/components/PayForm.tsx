import { useState, type FormEvent } from "react";
import { api } from "../api";
import { fmtMoney } from "../format";
import { errorText } from "../hooks";
import { useToast } from "../toast";

// Onaylanmış masrafın ödemesini kaydeder. Tutarı backend hesaplar (kalem toplamı, harcama günündeki kurla TL).
export default function PayForm({ requestId, onPaid, compact }: { requestId: number; onPaid: () => void; compact?: boolean }) {
  const toast = useToast();
  const [ref, setRef] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api.post<{ payment_id: number; amount_try: number | string }>(`/requests/${requestId}/payment`, { bank_ref: ref.trim() });
      toast.success("Ödeme kaydedildi", `#${requestId} · ${fmtMoney(r.amount_try)} · talep tamamlandı`);
      onPaid();
    } catch (err) {
      toast.error("Ödeme kaydedilemedi", errorText(err));
    } finally {
      setBusy(false);
    }
  };
  return (
    <form className={`row pay-form ${compact ? "compact" : ""}`} onSubmit={submit}>
      <input aria-label="Banka referansı" placeholder="Banka referansı (ör. EFT-2026-001)" value={ref} maxLength={60} required onChange={(e) => setRef(e.target.value)} />
      <button className="primary" disabled={busy || !ref.trim()}>{busy ? "Kaydediliyor…" : "Ödendi olarak kaydet"}</button>
    </form>
  );
}
