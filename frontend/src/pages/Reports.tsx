import { useMemo, useState } from "react";
import { api } from "../api";
import CountUp from "../components/bits/CountUp";
import { Card, Empty, ErrorBox, Loading, Page } from "../components/ui";
import { TYPE_LABEL, fmtCompactTry, fmtInt, fmtMonth, fmtMoney } from "../format";
import { useFetch } from "../hooks";
import type { ApprovalDurationRow, LicenseCostRow, SpendRow } from "../types";

const MONTHS = 12;

// Uç nokta sayfa başına en çok 200 satır verir; departman × ay satırlarının hepsini toplamak için sayfalar dolaşılır.
async function loadAll(): Promise<SpendRow[]> {
  const out: SpendRow[] = [];
  for (let page = 0; page < 20; page++) {
    const rows = await api.get<SpendRow[]>("/reports/department-spend", { limit: 200, offset: page * 200 });
    out.push(...rows);
    if (rows.length < 200) break;
  }
  return out;
}

const num = (v: number | string | null) => (v == null ? 0 : Number(v));

// Tüm departmanlar seçiliyken talep türü başına karar sayısıyla ağırlıklı ortalama.
function ApprovalDurations({ dept }: { dept: number | "all" }) {
  const { data, error, reload } = useFetch(() => api.get<ApprovalDurationRow[]>("/reports/approval-duration"));
  const rows = (data ?? []).filter((r) => dept === "all" || r.dept_id === dept);
  const byType = (Object.keys(TYPE_LABEL) as (keyof typeof TYPE_LABEL)[]).map((type) => {
    const own = rows.filter((r) => r.request_type === type);
    const decisions = own.reduce((s, r) => s + num(r.decisions), 0);
    const hours = own.reduce((s, r) => s + num(r.avg_hours) * num(r.decisions), 0);
    return { type, decisions, avg: decisions ? hours / decisions : 0, max: Math.max(0, ...own.map((r) => num(r.max_hours))) };
  }).filter((r) => r.decisions > 0);
  const one = (v: number) => v.toLocaleString("tr-TR", { maximumFractionDigits: 1 });
  const fmt = (h: number) => (h < 48 ? `${one(h)} saat` : `${one(h / 24)} gün`);
  return (
    <Card>
      <h2>Onay süreleri (son 12 ay)</h2>
      {error ? <ErrorBox message={error} retry={reload} /> : !data ? <Loading /> : byType.length === 0 ? <Empty>Karar kaydı yok.</Empty> : (
        <div className="scroll"><table>
          <thead><tr><th>Talep türü</th><th className="num">Karar</th><th className="num">Ortalama bekleme</th><th className="num">En uzun</th></tr></thead>
          <tbody>{byType.map((r) => <tr key={r.type}><td>{TYPE_LABEL[r.type]}</td><td className="num">{fmtInt(r.decisions)}</td><td className="num">{fmt(r.avg)}</td><td className="num">{fmt(r.max)}</td></tr>)}</tbody>
        </table></div>
      )}
    </Card>
  );
}

function LicenseCosts({ dept }: { dept: number | "all" }) {
  const { data, error, reload } = useFetch(() => api.get<LicenseCostRow[]>("/reports/license-cost", dept === "all" ? {} : { dept_id: dept }), [dept]);
  const rows = (data ?? []).slice(0, 10);
  return (
    <Card>
      <h2>En yüksek lisans maliyetli projeler</h2>
      {error ? <ErrorBox message={error} retry={reload} /> : !data ? <Loading /> : rows.length === 0 ? <Empty>Projeye bağlı lisans yok.</Empty> : (
        <div className="scroll"><table>
          <thead><tr><th>Proje</th><th>Departman</th><th className="num">Lisans</th><th className="num">Toplam maliyet</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.project_id}><td><b>{r.project_code}</b> {r.project_name}</td><td>{r.dept_name}</td><td className="num">{fmtInt(r.licenses)}</td><td className="num">{fmtMoney(r.total_cost_try)}</td></tr>)}</tbody>
        </table></div>
      )}
    </Card>
  );
}

export default function Reports() {
  const { data, error, reload } = useFetch(loadAll);
  const [dept, setDept] = useState<number | "all">("all");
  const [tip, setTip] = useState<{ x: number; y: number; text: string } | null>(null);

  const depts = useMemo(() => {
    const m = new Map<number, string>();
    (data ?? []).forEach((r) => m.set(r.dept_id, r.dept_name));
    return [...m].sort((a, b) => a[1].localeCompare(b[1], "tr"));
  }, [data]);

  const months = useMemo(() => {
    const all = [...new Set((data ?? []).map((r) => r.month.slice(0, 10)))].sort();
    return all.slice(-MONTHS);
  }, [data]);

  const scoped = (data ?? []).filter((r) => (dept === "all" || r.dept_id === dept) && months.includes(r.month.slice(0, 10)));
  const byMonth = months.map((m) => {
    const rows = scoped.filter((r) => r.month.slice(0, 10) === m);
    return { month: m, total: rows.reduce((s, r) => s + num(r.total_try), 0), requests: rows.reduce((s, r) => s + num(r.request_count), 0) };
  });
  const byDept = depts
    .map(([id, name]) => ({ id, name, total: (data ?? []).filter((r) => r.dept_id === id && months.includes(r.month.slice(0, 10))).reduce((s, r) => s + num(r.total_try), 0) }))
    .sort((a, b) => b.total - a.total);

  const total = byMonth.reduce((s, m) => s + m.total, 0);
  const requests = byMonth.reduce((s, m) => s + m.requests, 0);
  const missing = scoped.reduce((s, r) => s + num(r.missing_rate_items), 0);
  const max = Math.max(1, ...byMonth.map((m) => m.total));
  const maxDept = Math.max(1, ...byDept.map((d) => d.total));

  // Eksen için yuvarlak üst sınır ve 4 ara çizgi.
  const step = (() => { const raw = max / 4; const p = 10 ** Math.floor(Math.log10(raw)); return Math.ceil(raw / p) * p; })();
  const top = step * 4;

  const show = (e: React.MouseEvent, text: string) => {
    const box = (e.currentTarget.closest(".chart") as HTMLElement).getBoundingClientRect();
    setTip({ x: e.clientX - box.left, y: e.clientY - box.top, text });
  };

  return (
    <Page title="Raporlar">
      {error ? <ErrorBox message={error} retry={reload} /> : !data ? <Loading label="Rapor hazırlanıyor" /> : data.length === 0 ? (
        <>
          <Empty>Görüntüleyebileceğin onaylı masraf yok.</Empty>
          <ApprovalDurations dept="all" />
          <LicenseCosts dept="all" />
        </>
      ) : (
        <>
          <div className="row filters">
            <select aria-label="Departman" value={dept} onChange={(e) => setDept(e.target.value === "all" ? "all" : Number(e.target.value))}>
              {depts.length > 1 && <option value="all">Tüm departmanlar</option>}
              {depts.map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
            <span className="muted">Son {months.length} ay · onaylı ve ödenmiş masraflar, TL karşılığı</span>
          </div>

          <div className="grid-auto">
            <Card><span className="tile-label">Toplam masraf</span><b className="big">{fmtCompactTry(total)}</b></Card>
            <Card><span className="tile-label" title="İki aya yayılan masraf her iki ayda sayılır.">Aylık talep toplamı</span><b className="big"><CountUp to={requests} separator="." duration={1} trigger="load" /></b></Card>
            <Card><span className="tile-label">Talep başına ortalama</span><b className="big">{fmtMoney(Math.round(requests ? total / requests : 0)).replace(/,00$/, "")}</b></Card>
          </div>

          <Card>
            <h2>Aylık masraf {dept !== "all" && `· ${depts.find(([id]) => id === dept)?.[1]}`}</h2>
            <div className="chart" onMouseLeave={() => setTip(null)}>
              <div className="chart-plot">
                {[0, 1, 2, 3, 4].map((i) => (
                  <div key={i} className="gridline" style={{ bottom: `${(i / 4) * 100}%` }}><span>{fmtCompactTry(step * i)}</span></div>
                ))}
                <div className="columns">
                  {byMonth.map((m) => (
                    <div key={m.month} className="col" onMouseMove={(e) => show(e, `${fmtMonth(m.month)}: ${fmtMoney(m.total)} · ${m.requests} talep`)}>
                      <span className="colbar" style={{ height: `${(m.total / top) * 100}%` }} />
                    </div>
                  ))}
                </div>
              </div>
              <div className="col-labels">{byMonth.map((m) => <span key={m.month}>{fmtMonth(m.month)}</span>)}</div>
              {tip && <div className="chart-tip" style={{ left: tip.x, top: tip.y }}>{tip.text}</div>}
            </div>
            {missing > 0 && <small className="muted">{missing} kalemin o güne ait kuru bulunmadığı için TL toplamına girmedi.</small>}
          </Card>

          {dept === "all" && byDept.length > 1 && (
            <Card>
              <h2>Departmanlara göre (son {months.length} ay)</h2>
              <ul className="plain hbars">
                {byDept.map((d) => (
                  <li key={d.id}>
                    <button className="link" onClick={() => setDept(d.id)}>{d.name}</button>
                    <div className="hbar"><span style={{ width: `${(d.total / maxDept) * 100}%` }} /></div>
                    <span className="num">{fmtCompactTry(d.total)}</span>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          <ApprovalDurations dept={dept} />
          <LicenseCosts dept={dept} />

          <details className="card table-view">
            <summary>Tablo görünümü</summary>
            <div className="scroll"><table>
              <thead><tr><th>Ay</th><th className="num">Talep</th><th className="num">Toplam</th></tr></thead>
              <tbody>{[...byMonth].reverse().map((m) => <tr key={m.month}><td>{fmtMonth(m.month)}</td><td className="num">{fmtInt(m.requests)}</td><td className="num">{fmtMoney(m.total)}</td></tr>)}</tbody>
            </table></div>
          </details>
        </>
      )}
    </Page>
  );
}
