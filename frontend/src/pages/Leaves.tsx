import { Link } from "react-router-dom";
import { api } from "../api";
import CountUp from "../components/bits/CountUp";
import { Card, Empty, ErrorBox, Loading, Page, StatusBadge } from "../components/ui";
import { fmtDate } from "../format";
import { useFetch } from "../hooks";
import type { Balance, RequestDetail, RequestRow } from "../types";

export default function Leaves() {
  const balances = useFetch(() => api.get<Balance[]>("/leave-balances"));
  // Liste uç noktası alt tür alanlarını döndürmez; son 10 iznin tarihleri için detaylar paralel çekilir.
  const requests = useFetch(async () => {
    const rows = await api.get<RequestRow[]>("/requests", { request_type: "LEAVE", limit: 10 });
    return Promise.all(rows.map((r) => api.get<RequestDetail>(`/requests/${r.request_id}`).then((d) => ({ ...r, detail: d.detail })).catch(() => ({ ...r, detail: {} as RequestDetail["detail"] }))));
  });

  const years = [...new Set((balances.data ?? []).map((b) => b.year))].sort((a, b) => b - a);
  const thisCalendarYear = new Date().getFullYear();
  const current = years.includes(thisCalendarYear) ? thisCalendarYear : years[0];
  const thisYear = (balances.data ?? []).filter((b) => b.year === current);
  const remaining = thisYear.reduce((s, b) => s + b.remaining_days, 0);

  return (
    <Page title="İzinlerim" actions={<Link className="button primary" to="/talepler/yeni?tur=LEAVE">Yeni izin talebi</Link>}>
      {balances.error ? <ErrorBox message={balances.error} retry={balances.reload} /> : !balances.data ? <Loading /> : thisYear.length === 0 ? (
        <Empty>İzin bakiyesi kaydı yok.</Empty>
      ) : (
        <div className="grid-auto">
          <Card className="summary">
            <span className="tile-label">{current} · toplam kalan</span>
            <b className="big"><CountUp to={remaining} duration={1} trigger="load" /><small className="muted unit">gün</small></b>
            <small className="muted">Bakiye yetmezse en fazla 5 gün avans izin kullanılabilir.</small>
          </Card>
          {thisYear.map((b) => {
            const pct = b.entitled_days > 0 ? Math.min(100, (b.used_days / b.entitled_days) * 100) : b.used_days > 0 ? 100 : 0;
            return (
              <Card key={b.leave_type_id}>
                <span className="tile-label">{b.name}</span>
                <div className="row spread baseline">
                  <b className={`big ${b.remaining_days < 0 ? "neg" : ""}`}>{b.remaining_days}</b>
                  <span className="muted">{b.used_days} / {b.entitled_days} gün kullanıldı</span>
                </div>
                <div className="bar" role="progressbar" aria-label={`${b.name} kullanılan`} aria-valuenow={b.used_days} aria-valuemax={b.entitled_days}>
                  <span style={{ width: `${pct}%` }} className={b.remaining_days < 0 ? "over" : ""} />
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {years.length > 1 && balances.data && (
        <Card className="flush">
          <h2 className="pad">Diğer yıllar</h2>
          <div className="scroll"><table>
            <thead><tr><th>Yıl</th><th>Tür</th><th className="num">Hak</th><th className="num">Kullanılan</th><th className="num">Kalan</th></tr></thead>
            <tbody>
              {balances.data.filter((b) => b.year !== current).map((b) => (
                <tr key={`${b.year}-${b.leave_type_id}`}>
                  <td>{b.year}</td><td>{b.name}</td><td className="num">{b.entitled_days}</td><td className="num">{b.used_days}</td>
                  <td className={`num ${b.remaining_days < 0 ? "neg" : ""}`}>{b.remaining_days}</td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
      )}

      <div className="row spread section-head"><h2>Son izin taleplerim</h2><Link to="/talepler?tur=LEAVE">Tümü →</Link></div>
      {requests.error ? <ErrorBox message={requests.error} retry={requests.reload} /> : !requests.data ? <Loading /> : requests.data.length === 0 ? (
        <Empty>Henüz izin talebin yok.</Empty>
      ) : (
        <Card className="flush">
          <div className="scroll"><table className="hover">
            <thead><tr><th>No</th><th>Başlık</th><th>Tarihler</th><th className="num">Gün</th><th>Durum</th></tr></thead>
            <tbody>
              {requests.data.map((r) => (
                <tr key={r.request_id}>
                  <td>#{r.request_id}</td>
                  <td><Link to={`/talepler/${r.request_id}`}>{r.title}</Link></td>
                  <td>{r.detail?.start_date ? `${fmtDate(String(r.detail.start_date))} – ${fmtDate(String(r.detail.end_date))}` : "—"}</td>
                  <td className="num">{r.detail?.day_count ?? "—"}</td>
                  <td><StatusBadge status={r.status} /></td>
                </tr>
              ))}
            </tbody>
          </table></div>
        </Card>
      )}
    </Page>
  );
}
