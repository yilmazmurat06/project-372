import { useLinkClickHandler, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import Bento from "../components/Bento";
import CountUp from "../components/bits/CountUp";
import { Empty, ErrorBox, Loading, Page } from "../components/ui";
import { STATUS_LABEL, TYPE_LABEL, fmtDateTime } from "../format";
import { useFetch } from "../hooks";
import type { Dashboard as Data, MenuRow, Notification, RequestType, Status } from "../types";

const ORDER: Status[] = ["DRAFT", "PENDING", "APPROVED", "REJECTED", "FULFILLED", "CANCELLED"];
const HINT: Record<RequestType, string> = {
  LEAVE: "Yıllık, mazeret, ücretsiz",
  EXPENSE: "Fişli masraf iadesi",
  VEHICLE: "Şirket aracı",
  SOFTWARE: "Lisans ve abonelik",
};
const Num = ({ v }: { v: number }) => <CountUp to={v} duration={1.2} separator="." trigger="load" />;

export default function Dashboard() {
  const nav = useNavigate();
  const openNotifications = useLinkClickHandler<HTMLElement>("/bildirimler");
  const { canApprove } = useAuth();
  const { data, error, loading, reload } = useFetch(() => api.get<Data>("/dashboard"));
  // Son bildirimler ayrı uçtan gelir; yüklenemezse kart yalnızca okunmamış sayısını gösterir.
  const recent = useFetch(() => api.get<Notification[]>("/notifications", { limit: 5 }));
  if (loading && !data) return <Loading />;
  if (error || !data) return <ErrorBox message={error ?? "Veri alınamadı."} retry={reload} />;

  const waiting = data.pending_approvals.items.length;
  // Gelecek yılın hakkı önceden tanımlanabilir; kart içinde bulunulan yılı gösterir.
  const thisCalendarYear = new Date().getFullYear();
  const year = data.leave_balances.some((b) => b.year === thisCalendarYear)
    ? thisCalendarYear : Math.max(0, ...data.leave_balances.map((b) => b.year));
  const balances = data.leave_balances.filter((b) => b.year === year);

  const items = [
    {
      id: "requests", colSpan: 2,
      content: (
        <div className="tile">
          <span className="tile-label">Taleplerim</span>
          <div className="stats">
            {ORDER.map((s) => (
              <button key={s} className="stat" onClick={() => nav(`/talepler?status=${s}`)}>
                <b><Num v={data.requests_by_status[s] ?? 0} /></b>
                <span className="stat-label">{STATUS_LABEL[s]}</span>
              </button>
            ))}
          </div>
        </div>
      ),
    },
    // Onay kutusu kartı yalnızca onay rolü olan ya da bekleyen işi olan kullanıcıya görünür (Emre'nin kuralı);
    // görünmediğinde bildirim kartı iki sütuna genişler, ızgara düzeni bozulmaz.
    ...(canApprove || waiting > 0
      ? [{
          id: "approvals", title: "Onay kutusu", onClick: () => nav("/onaylar"),
          content: (
            <div className="tile">
              <span className="tile-label">Onayımı bekleyen</span>
              <b className="big"><Num v={waiting} />{data.pending_approvals.next_after ? "+" : ""}</b>
              <span className="muted">Onay kutusuna git →</span>
            </div>
          ),
        }]
      : []),
    {
      id: "notifications", colSpan: canApprove || waiting > 0 ? 1 : 2, href: "/bildirimler", onClick: openNotifications,
      content: (
        <div className="tile">
          <div className="row spread">
            <span className="tile-label">Bildirimler</span>
            <span className="muted"><b><Num v={data.unread_notifications} /></b> okunmamış</span>
          </div>
          {recent.data && recent.data.length > 0 ? (
            <ul className="plain recent-notes" role="list">
              {recent.data.map((n) => (
                <li key={n.notification_id} className={n.is_read ? "" : "unread"} title={n.message}>
                  <span className="note-text">{n.message}</span>
                  <small className="muted">{fmtDateTime(n.created_at)}</small>
                </li>
              ))}
            </ul>
          ) : (
            <span className="muted">Bildirimlere git →</span>
          )}
        </div>
      ),
    },
    {
      id: "leave", colSpan: 2, rowSpan: 2,
      content: (
        <div className="tile">
          <span className="tile-label">İzin bakiyem {year > 0 && `· ${year}`}</span>
          {balances.length === 0 ? <Empty>Bakiye kaydı yok.</Empty> : (
            <ul className="bars">
              {balances.map((b) => {
                const pct = b.entitled_days > 0 ? Math.min(100, (b.used_days / b.entitled_days) * 100) : 0;
                return (
                  <li key={b.leave_type_id}>
                    <div className="row spread"><span>{b.name}</span>
                      <span className={b.remaining_days < 0 ? "neg" : ""}><b>{b.remaining_days}</b> / {b.entitled_days} gün kaldı</span>
                    </div>
                    <div className="bar" role="progressbar" aria-valuenow={b.used_days} aria-valuemax={b.entitled_days} aria-label={`${b.name} kullanılan`}>
                      <span style={{ width: `${pct}%` }} className={b.remaining_days < 0 ? "over" : ""} />
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      ),
    },
    {
      id: "menu", colSpan: 2, rowSpan: 2, title: "Yemek takvimi", onClick: () => nav("/yemekhane"),
      content: (
        <div className="tile">
          <div className="row spread"><span className="tile-label">Bugünün menüsü</span><span className="muted">Haftalık takvim →</span></div>
          {data.today_menu.length === 0 ? <Empty>Bugün için menü yok.</Empty> : (
            <div className="menu-cols">
              <MenuList title="Öğle" rows={data.today_menu.filter((m) => m.meal_period === "LUNCH")} />
              <MenuList title="Akşam" rows={data.today_menu.filter((m) => m.meal_period === "DINNER")} />
            </div>
          )}
        </div>
      ),
    },
    ...(Object.keys(TYPE_LABEL) as RequestType[]).map((t) => ({
      id: `new-${t}`, title: `Yeni ${TYPE_LABEL[t].toLowerCase()} talebi`, onClick: () => nav(`/talepler/yeni?tur=${t}`),
      content: (
        <div className="tile action">
          <span className={`tag t-${t.toLowerCase()}`}>{TYPE_LABEL[t]}</span>
          <b>Yeni talep</b>
          <span className="muted">{HINT[t]}</span>
        </div>
      ),
    })),
  ];

  return (
    <Page title="Ana sayfa">
      <Bento items={items} columns={4} rowHeight={160} />
    </Page>
  );
}

function MenuList({ title, rows }: { title: string; rows: MenuRow[] }) {
  if (!rows.length) return null;
  return (
    <div>
      <h3>{title}</h3>
      <ul className="plain menu">
        {rows.map((r) => (
          <li key={`${r.menu_id}-${r.dish_id}`}>
            <span>{r.name} {r.is_vegetarian && <span className="tag t-veg" title="Vejetaryen">V</span>}</span>
            {r.calories != null && <small className="muted">{r.calories} kcal</small>}
          </li>
        ))}
      </ul>
    </div>
  );
}
