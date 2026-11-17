import { useState } from "react";
import { api } from "../api";
import { errorText } from "../hooks";
import { useToast } from "../toast";

// 1–5 puan. Backend kullanıcının önceki puanını döndürmediği için verilen puan bu oturumda hatırlanır;
// aynı yemeğe tekrar puan vermek öncekinin üzerine yazar (UPSERT).
export default function StarRating({ menuId, dishId, dish }: { menuId: number; dishId: number; dish: string }) {
  const toast = useToast();
  const [value, setValue] = useState(0);
  const [hover, setHover] = useState(0);
  const [busy, setBusy] = useState(false);

  const rate = async (n: number) => {
    setBusy(true);
    try {
      await api.put(`/menus/${menuId}/dishes/${dishId}/rating`, { rating: n, comment: null });
      setValue(n);
      toast.success("Puanın kaydedildi", `${dish}: ${n}/5`);
    } catch (e) {
      toast.error("Puan kaydedilemedi", errorText(e));
    } finally {
      setBusy(false);
    }
  };

  const shown = hover || value;
  return (
    <div className="stars" role="radiogroup" aria-label={`${dish} için puanın`} onMouseLeave={() => setHover(0)}>
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={value === n}
          aria-label={`${n} puan`}
          className={n <= shown ? "on" : ""}
          disabled={busy}
          onMouseEnter={() => setHover(n)}
          onFocus={() => setHover(n)}
          onBlur={() => setHover(0)}
          onClick={() => rate(n)}
        >
          ★
        </button>
      ))}
      {value > 0 && <small className="muted">Puanın: {value}</small>}
    </div>
  );
}
