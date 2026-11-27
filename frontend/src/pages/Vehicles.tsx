import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Card, Empty, ErrorBox, Loading, Page } from "../components/ui";
import { addDays, fmtDate, fmtTime, fmtWeekday, isoDay, weekStart } from "../format";
import { useFetch } from "../hooks";
import type { Booking, VehicleRow } from "../types";

const FROM = 7; // takvimde gösterilen saat aralığı
const TO = 21;
const STATUS: Record<string, [string, string]> = {
  AVAILABLE: ["Kullanılabilir", "s-approved"],
  MAINTENANCE: ["Bakımda", "s-pending"],
  RETIRED: ["Kullanım dışı", "s-cancelled"],
};

// Bir rezervasyonun o güne düşen parçası, saat ekseninde yüzde olarak.
function slice(b: Booking, day: string) {
  const dayStart = new Date(`${day}T00:00`).getTime();
  const lo = dayStart + FROM * 3600e3;
  const hi = dayStart + TO * 3600e3;
  const s = Math.max(new Date(b.start_at).getTime(), lo);
  const e = Math.min(new Date(b.end_at).getTime(), hi);
  if (e <= s) return null;
  const span = hi - lo;
  return { top: ((s - lo) / span) * 100, height: ((e - s) / span) * 100 };
}

export default function Vehicles() {
  const vehicles = useFetch(() => api.get<VehicleRow[]>("/catalogs/vehicle", { limit: 200 }));
  const [picked, setPicked] = useState<number | null>(null);
  const [start, setStart] = useState(() => weekStart(isoDay()));
  const list = vehicles.data ?? [];
  const vehicleId = picked ?? list.find((v) => v.status === "AVAILABLE")?.vehicle_id ?? list[0]?.vehicle_id ?? null;
  const vehicle = list.find((v) => v.vehicle_id === vehicleId);
  const end = addDays(start, 6);
  const cal = useFetch(
    () => (vehicleId ? api.get<Booking[]>(`/vehicles/${vehicleId}/calendar`, { start, end }) : Promise.resolve([] as Booking[])),
    [vehicleId, start],
  );
  const days = Array.from({ length: 7 }, (_, i) => addDays(start, i));
  const today = isoDay();
  const hours = Array.from({ length: TO - FROM + 1 }, (_, i) => FROM + i);

  return (
    <Page title="Araç takvimi" actions={<Link className="button primary" to="/talepler/yeni?tur=VEHICLE">Araç talebi</Link>}>
      {vehicles.error ? <ErrorBox message={vehicles.error} retry={vehicles.reload} /> : !vehicles.data ? <Loading /> : list.length === 0 ? (
        <Empty>Kayıtlı araç yok.</Empty>
      ) : (
        <>
          <div className="row spread filters">
            <div className="row">
              <select aria-label="Araç" value={vehicleId ?? ""} onChange={(e) => setPicked(Number(e.target.value))}>
                {list.map((v) => <option key={v.vehicle_id} value={v.vehicle_id}>{v.plate} · {v.brand} {v.model}{v.status !== "AVAILABLE" ? ` (${STATUS[v.status]?.[0] ?? v.status})` : ""}</option>)}
              </select>
              {vehicle && <span className={`badge ${STATUS[vehicle.status]?.[1] ?? ""}`}>{STATUS[vehicle.status]?.[0] ?? vehicle.status}</span>}
            </div>
            <div className="row">
              <button aria-label="Önceki hafta" onClick={() => setStart(addDays(start, -7))}>←</button>
              <button onClick={() => setStart(weekStart(today))}>Bu hafta</button>
              <button aria-label="Sonraki hafta" onClick={() => setStart(addDays(start, 7))}>→</button>
              <span className="muted">{fmtDate(start)} – {fmtDate(end)}</span>
            </div>
          </div>

          {cal.error ? <ErrorBox message={cal.error} retry={cal.reload} /> : (
            <Card className="flush">
              <div className="scroll">
                <div className="week" aria-busy={cal.loading}>
                  <div className="week-hours" aria-hidden="true">
                    <div className="week-head" />
                    <div className="week-track">{hours.map((h) => <span key={h} style={{ top: `${((h - FROM) / (TO - FROM)) * 100}%` }}>{String(h).padStart(2, "0")}:00</span>)}</div>
                  </div>
                  {days.map((day) => {
                    const items = (cal.data ?? []).map((b) => ({ b, s: slice(b, day) })).filter((x) => x.s);
                    // Görünen saat aralığının tamamen dışında kalan rezervasyonlar da belirtilir.
                    const hidden = (cal.data ?? []).filter((b) => !slice(b, day) &&
                      new Date(b.start_at) < new Date(`${addDays(day, 1)}T00:00`) && new Date(b.end_at) > new Date(`${day}T00:00`));
                    return (
                      <div key={day} className={`week-day ${day === today ? "today" : ""}`}>
                        <div className="week-head" title={hidden.map((b) => `${fmtTime(b.start_at)} – ${fmtTime(b.end_at)}`).join(", ")}>
                          {fmtWeekday(day)}{hidden.length > 0 && <small className="muted"> · saat dışı dolu</small>}
                        </div>
                        <div className="week-track">
                          {hours.slice(1, -1).map((h) => <i key={h} style={{ top: `${((h - FROM) / (TO - FROM)) * 100}%` }} />)}
                          {items.map(({ b, s }, i) => (
                            <div key={i} className="booking" style={{ top: `${s!.top}%`, height: `${Math.max(s!.height, 3)}%` }} title={`${fmtTime(b.start_at)} – ${fmtTime(b.end_at)}`}>
                              <b>Dolu</b>
                              <small>{fmtTime(b.start_at)} – {fmtTime(b.end_at)}</small>
                            </div>
                          ))}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </Card>
          )}
          <p className="muted">
            Dolu saatlerde aynı araç ikinci kez atanamaz. Takvim 07:00–21:00 arasını gösterir.
          </p>
        </>
      )}
    </Page>
  );
}
