import { Link } from "react-router-dom";
import { api } from "../api";
import { Card, Empty, ErrorBox, Loading, Page } from "../components/ui";
import { fmtDate, fmtMoney, isoDay } from "../format";
import { useFetch } from "../hooks";
import type { License } from "../types";

const state = (l: License, today: string) =>
  l.start_date > today ? { label: "Başlayacak", cls: "s-draft" } :
  l.end_date && l.end_date < today ? { label: "Süresi doldu", cls: "s-cancelled" } :
  { label: "Aktif", cls: "s-approved" };

// Bir yazılım talebi onaylanınca koltuk sayısı kadar lisans satırı açılır ve hepsi talep sahibine atanır
// (db/functions.sql). Aynı talep, ürün ve tarihlere sahip satırlar tek satırda "N koltuk" olarak gösterilir.
type Group = License & { seats: number };
function group(rows: License[]): Group[] {
  const map = new Map<string, Group>();
  for (const l of rows) {
    const key = [l.request_id ?? `l${l.license_id}`, l.product_id, l.start_date, l.end_date, l.unit_monthly_cost].join("|");
    const g = map.get(key);
    if (g) g.seats += 1;
    else map.set(key, { ...l, seats: 1 });
  }
  return [...map.values()];
}

export default function Licenses() {
  const { data: raw, error, reload } = useFetch(() => api.get<License[]>("/licenses"));
  const today = isoDay();
  const data = raw ? group(raw) : null;
  const active = (data ?? []).filter((l) => state(l, today).label === "Aktif");
  const seats = active.reduce((s, l) => s + l.seats, 0);
  const monthly = active.reduce((s, l) => s + Number(l.unit_monthly_cost) * l.seats, 0);

  return (
    <Page title="Lisanslarım" actions={<Link className="button primary" to="/talepler/yeni?tur=SOFTWARE">Yazılım talebi</Link>}>
      {error ? <ErrorBox message={error} retry={reload} /> : !data ? <Loading /> : data.length === 0 ? (
        <Empty>Üzerine atanmış lisans yok. Onaylanan yazılım taleplerinin lisansları burada görünür.</Empty>
      ) : (
        <>
          <div className="grid-auto">
            <Card><span className="tile-label">Aktif lisans</span><b className="big">{new Set(active.map((l) => l.product_id)).size}<small className="muted unit">ürün · {seats} koltuk</small></b></Card>
            <Card><span className="tile-label">Aylık maliyet (aktif)</span><b className="big">{fmtMoney(monthly)}</b></Card>
          </div>
          <Card className="flush">
            <div className="scroll"><table className="hover">
              <thead><tr><th>Ürün</th><th className="num">Koltuk</th><th>Başlangıç</th><th>Bitiş</th><th className="num">Aylık</th><th>Durum</th><th>Talep</th></tr></thead>
              <tbody>
                {data.map((l) => {
                  const s = state(l, today);
                  return (
                    <tr key={`${l.license_id}-${l.seats}`}>
                      <td><b>{l.name}</b><br /><small className="muted">{l.vendor}</small></td>
                      <td className="num">{l.seats}</td>
                      <td>{fmtDate(l.start_date)}</td>
                      <td>{l.end_date ? fmtDate(l.end_date) : "Süresiz"}</td>
                      <td className="num">
                        {fmtMoney(Number(l.unit_monthly_cost) * l.seats)}
                        {l.seats > 1 && <><br /><small className="muted">{fmtMoney(l.unit_monthly_cost)} × {l.seats}</small></>}
                      </td>
                      <td><span className={`badge ${s.cls}`}>{s.label}</span></td>
                      <td>{l.request_id ? <Link to={`/talepler/${l.request_id}`}>#{l.request_id}</Link> : "—"}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table></div>
          </Card>
        </>
      )}
    </Page>
  );
}
