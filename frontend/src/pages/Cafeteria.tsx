import { useMemo, useState } from "react";
import StarRating from "../components/StarRating";
import { api } from "../api";
import { Card, Empty, ErrorBox, Loading, Page } from "../components/ui";
import { fmtDate } from "../format";
import { useFetch } from "../hooks";
import type { MenuRow } from "../types";

function today() {
  const value = new Date();
  value.setMinutes(value.getMinutes() - value.getTimezoneOffset());
  return value.toISOString().slice(0, 10);
}

function addDays(value: string, count: number) {
  const date = new Date(`${value}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + count);
  return date.toISOString().slice(0, 10);
}

export default function Cafeteria() {
  const [start, setStart] = useState(today);
  const { data, error, loading, reload } = useFetch(() => api.get<MenuRow[]>("/menus", { start }), [start]);
  const days = Array.from({ length: 7 }, (_, index) => addDays(start, index));
  // Alerjen listesi menü verisinden çıkarılır (ayrı katalog ucu yok); seçilen alerjeni içeren yemekler gizlenir.
  const [excluded, setExcluded] = useState<string[]>([]);
  const allergens = useMemo(
    () => [...new Set([...(data ?? []).flatMap((row) => allergenList(row)), ...excluded])].sort((a, b) => a.localeCompare(b, "tr")),
    [data, excluded],
  );
  const visible = (data ?? []).filter((row) => !allergenList(row).some((a) => excluded.includes(a)));
  const hidden = (data?.length ?? 0) - visible.length;
  const toggle = (name: string) => setExcluded((cur) => (cur.includes(name) ? cur.filter((a) => a !== name) : [...cur, name]));

  return (
    <Page
      title="Yemek takvimi"
      actions={
        <label className="row">
          <span className="muted">Hafta başlangıcı</span>
          <input type="date" value={start} onChange={(event) => event.target.value && setStart(event.target.value)} />
        </label>
      }
    >
      <p className="muted">Seçilen günden itibaren yemekhanelerin yedi günlük öğle ve akşam menüsü.</p>
      {allergens.length > 0 && (
        <div className="allergen-filter" role="group" aria-label="Alerjen filtresi">
          <span className="tile-label">İçermesin</span>
          {allergens.map((name) => (
            <button key={name} type="button" className={`chip-btn${excluded.includes(name) ? " on" : ""}`} aria-pressed={excluded.includes(name)} onClick={() => toggle(name)}>
              {name}
            </button>
          ))}
          {excluded.length > 0 && (
            <>
              <span className="muted">{hidden} yemek gizlendi</span>
              <button type="button" className="link" onClick={() => setExcluded([])}>Temizle</button>
            </>
          )}
        </div>
      )}
      {error ? <ErrorBox message={error} retry={reload} /> : loading && !data ? <Loading /> : (
        <div className="menu-grid">
          {days.map((day) => {
            const rows = visible.filter((row) => row.menu_date === day);
            return (
              <Card className="menu-day" key={day}>
                <h2>{fmtDate(day)}</h2>
                {rows.length === 0 ? (
                  <Empty>{data?.some((row) => row.menu_date === day) ? "Seçilen alerjenler nedeniyle bütün yemekler gizlendi." : "Menü girilmemiş."}</Empty>
                ) : (
                  <>
                    <Meal title="Öğle" rows={rows.filter((row) => row.meal_period === "LUNCH")} canRate={day <= today()} />
                    <Meal title="Akşam" rows={rows.filter((row) => row.meal_period === "DINNER")} canRate={day <= today()} />
                  </>
                )}
              </Card>
            );
          })}
        </div>
      )}
    </Page>
  );
}

function allergenList(row: MenuRow): string[] {
  return row.allergens ? row.allergens.split(",").map((a) => a.trim()).filter(Boolean) : [];
}

function Meal({ title, rows, canRate }: { title: string; rows: MenuRow[]; canRate: boolean }) {
  if (!rows.length) return null;
  return (
    <section>
      <h3>{title}</h3>
      <ul className="plain menu-dishes">
        {rows.map((row) => (
          <li key={`${row.menu_id}-${row.dish_id}`}>
            <div>
              {row.name} {row.is_vegetarian && <span className="tag t-veg">V</span>}
            </div>
            <small className="muted">
              {row.cafeteria_name}
              {row.calories != null && ` · ${row.calories} kcal`}
              {row.allergens && ` · Alerjen: ${row.allergens}`}
              {row.rating != null && ` · Ortalama: ${Number(row.rating).toFixed(1)}`}
            </small>
            {canRate && <StarRating menuId={row.menu_id} dishId={row.dish_id} dish={row.name} initial={row.my_rating ?? 0} />}
          </li>
        ))}
      </ul>
    </section>
  );
}
