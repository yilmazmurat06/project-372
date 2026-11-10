import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { Empty, ErrorBox, Loading, Page } from "../components/ui";
import { STATUS_LABEL } from "../format";
import { useFetch } from "../hooks";
import type { Dashboard as Data, Status } from "../types";

const ORDER: Status[] = ["DRAFT", "PENDING", "APPROVED", "REJECTED", "FULFILLED", "CANCELLED"];

export default function Dashboard() {
  const { canApprove } = useAuth();
  const { data, error, loading, reload } = useFetch(() => api.get<Data>("/dashboard"));
  if (loading && !data) return <Loading />;
  if (error || !data) return <ErrorBox message={error ?? "Veri alınamadı."} retry={reload} />;

  const waiting = data.pending_approvals.items.length;
  const lunch = data.today_menu.filter((m) => m.meal_period === "LUNCH");
  const dinner = data.today_menu.filter((m) => m.meal_period === "DINNER");

  return (
    <Page title="Ana sayfa" actions={<Link className="button primary" to="/talepler/yeni">Yeni talep</Link>}>
      <div className="grid">
        <div className="card">
          <h2>Taleplerim</h2>
          <div className="stats">
            {ORDER.map((s) => (
              <Link key={s} to={`/talepler?status=${s}`} className="stat">
                <b>{data.requests_by_status[s] ?? 0}</b>
                <span>{STATUS_LABEL[s]}</span>
              </Link>
            ))}
          </div>
        </div>

        {canApprove || waiting > 0 ? (
          <div className="card">
            <h2>Onay bekleyen</h2>
            <p className="big">{waiting}{data.pending_approvals.next_after ? "+" : ""}</p>
            <Link to="/onaylar">Onay kutusuna git →</Link>
            <p className="muted">Okunmamış bildirim: {data.unread_notifications}</p>
          </div>
        ) : (
          <div className="card">
            <h2>Bildirimlerim</h2>
            <p className="big">{data.unread_notifications}</p>
            <p className="muted">Okunmamış bildirim</p>
          </div>
        )}

        <div className="card">
          <h2>İzin bakiyem</h2>
          {data.leave_balances.length === 0 ? (
            <Empty>Bakiye kaydı yok.</Empty>
          ) : (
            <table>
              <thead><tr><th>Tür</th><th>Yıl</th><th className="num">Hak</th><th className="num">Kullanılan</th><th className="num">Kalan</th></tr></thead>
              <tbody>
                {data.leave_balances.slice(0, 6).map((b) => (
                  <tr key={`${b.leave_type_id}-${b.year}`}>
                    <td>{b.name}</td><td>{b.year}</td>
                    <td className="num">{b.entitled_days}</td><td className="num">{b.used_days}</td>
                    <td className={`num ${b.remaining_days < 0 ? "neg" : ""}`}>{b.remaining_days}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        <div className="card">
          <div className="row spread">
            <h2>Bugünün menüsü</h2>
            <Link to="/yemekhane">Haftalık takvim →</Link>
          </div>
          {data.today_menu.length === 0 ? (
            <Empty>Bugün için menü yok.</Empty>
          ) : (
            <>
              <MenuList title="Öğle" rows={lunch} />
              <MenuList title="Akşam" rows={dinner} />
            </>
          )}
        </div>
      </div>
    </Page>
  );
}

function MenuList({ title, rows }: { title: string; rows: Data["today_menu"] }) {
  if (!rows.length) return null;
  return (
    <div>
      <h3>{title}</h3>
      <ul className="plain">
        {rows.map((r) => (
          <li key={`${r.menu_id}-${r.dish_id}`}>
            {r.name} {r.is_vegetarian && <span className="tag t-veg">V</span>}
            {r.calories != null && <small className="muted"> {r.calories} kcal</small>}
          </li>
        ))}
      </ul>
    </div>
  );
}
