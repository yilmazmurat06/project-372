import { useState } from "react";
import { api } from "../../api";
import { useAuth } from "../../auth";
import { Card, ErrorBox, Field } from "../../components/ui";
import { TYPE_LABEL, fmtDate } from "../../format";
import { errorText, useFetch } from "../../hooks";
import { useToast } from "../../toast";
import type { MenuRow } from "../../types";
import Resource, { type ResourceSpec } from "./Resource";

type Row = Record<string, unknown>;
const opts = (o: Record<string, string>): [string, string][] => Object.entries(o);
const ROLE_KIND = { PROJECT_LEAD: "Proje lideri", DEPT_HEAD: "Departman başkanı", HR: "İK", FINANCE: "Finans", ADMIN: "Sistem yöneticisi" };

// Her katalog, backend'deki RESOURCES listesinde aynı izinle korunur (admin.py).
export function useCatalogSpecs() {
  const { can } = useAuth();
  const cafeterias = useFetch(() => (can("cafeteria.manage") ? api.get<Row[]>("/catalogs/cafeteria") : Promise.resolve([] as Row[])));
  const caf = (cafeterias.data ?? []).map((c) => [String(c.cafeteria_id), String(c.name)] as [string, string]);

  const all: (ResourceSpec & { permission: string; group: string })[] = [
    { group: "Organizasyon", permission: "organization.manage", table: "department", pk: "dept_id", title: "Departmanlar", fields: [
      { name: "name", label: "Ad", type: "text", required: true, maxLength: 100 },
      { name: "parent_dept_id", label: "Üst departman no", type: "number", min: 1 },
      { name: "head_employee_id", label: "Departman başkanı", type: "employee" },
    ] },
    { group: "Organizasyon", permission: "organization.manage", table: "job_title", pk: "job_title_id", title: "Unvanlar", fields: [
      { name: "name", label: "Ad", type: "text", required: true, maxLength: 100 },
      { name: "level", label: "Seviye (1–10)", type: "number", required: true, min: 1, max: 10 },
    ] },
    { group: "İnsan kaynakları", permission: "leave.manage", table: "leave_type", pk: "leave_type_id", title: "İzin türleri", fields: [
      { name: "name", label: "Ad", type: "text", required: true, maxLength: 50 },
      { name: "annual_quota", label: "Yıllık hak (gün)", type: "number", required: true, min: 0, max: 366 },
      { name: "is_paid", label: "Ücretli", type: "bool" },
    ] },
    { group: "Varlıklar", permission: "asset.manage", table: "vehicle", pk: "vehicle_id", title: "Araçlar", fields: [
      { name: "plate", label: "Plaka", type: "text", required: true, maxLength: 15 },
      { name: "brand", label: "Marka", type: "text", maxLength: 40 },
      { name: "model", label: "Model", type: "text", maxLength: 40 },
      { name: "seats", label: "Koltuk", type: "number", required: true, min: 1, max: 100 },
      { name: "status", label: "Durum", type: "select", required: true, default: "AVAILABLE", options: opts({ AVAILABLE: "Kullanılabilir", MAINTENANCE: "Bakımda", RETIRED: "Kullanım dışı" }) },
    ] },
    { group: "Varlıklar", permission: "asset.manage", table: "software_product", pk: "product_id", title: "Yazılım ürünleri", fields: [
      { name: "vendor", label: "Üretici", type: "text", required: true, maxLength: 80 },
      { name: "name", label: "Ad", type: "text", required: true, maxLength: 120 },
      { name: "license_model", label: "Lisans modeli", type: "text", maxLength: 20 },
      { name: "monthly_cost", label: "Aylık maliyet (₺)", type: "decimal", required: true, min: 0 },
    ] },
    { group: "Kurallar", permission: "config.manage", table: "approval_rule", pk: "rule_id", title: "Onay kuralları", fields: [
      { name: "request_type", label: "Talep türü", type: "select", required: true, options: opts(TYPE_LABEL) },
      { name: "step_no", label: "Adım", type: "number", required: true, min: 1 },
      { name: "approver_kind", label: "Onaylayıcı", type: "select", required: true, options: opts(ROLE_KIND) },
      { name: "min_amount", label: "Alt tutar (₺)", type: "decimal", min: 0, hint: "Boşsa adım her zaman eklenir; doluysa tutar bu eşiği aşınca." },
    ] },
    { group: "Kurallar", permission: "config.manage", table: "expense_category", pk: "category_id", title: "Masraf kategorileri", fields: [
      { name: "name", label: "Ad", type: "text", required: true, maxLength: 50 },
      { name: "max_per_item", label: "Kalem üst sınırı (₺)", type: "decimal", min: 0 },
    ] },
    { group: "Yemekhane", permission: "cafeteria.manage", table: "cafeteria", pk: "cafeteria_id", title: "Yemekhaneler", fields: [
      { name: "name", label: "Ad", type: "text", required: true, maxLength: 80 },
      { name: "location", label: "Konum", type: "text", maxLength: 120 },
    ] },
    { group: "Yemekhane", permission: "cafeteria.manage", table: "dish", pk: "dish_id", title: "Yemekler", fields: [
      { name: "name", label: "Ad", type: "text", required: true, maxLength: 100 },
      { name: "category", label: "Kategori", type: "text", maxLength: 30 },
      { name: "calories", label: "Kalori", type: "number", min: 0 },
      { name: "is_vegetarian", label: "Vejetaryen", type: "bool" },
    ] },
    { group: "Yemekhane", permission: "cafeteria.manage", table: "allergen", pk: "allergen_id", title: "Alerjenler", fields: [
      { name: "name", label: "Ad", type: "text", required: true, maxLength: 50 },
    ] },
    { group: "Yemekhane", permission: "cafeteria.manage", table: "daily_menu", pk: "menu_id", title: "Günlük menüler", fields: [
      { name: "cafeteria_id", label: "Yemekhane", type: "select", required: true, options: caf },
      { name: "menu_date", label: "Tarih", type: "date", required: true },
      { name: "meal_period", label: "Öğün", type: "select", required: true, options: opts({ LUNCH: "Öğle", DINNER: "Akşam" }) },
    ] },
  ];
  return all.filter((s) => can(s.permission));
}

// Menü içeriği ve alerjen eşleştirmesi: /manage/menu_item ve /manage/dish_allergen ilişki uçları.
export function MenuContents() {
  const toast = useToast();
  const dishes = useFetch(() => api.get<Row[]>("/manage/dish", { limit: 200 }));
  const allergens = useFetch(() => api.get<Row[]>("/manage/allergen", { limit: 200 }));
  const [menuDate, setMenuDate] = useState("");
  const [menuId, setMenuId] = useState("");
  const [dishId, setDishId] = useState("");
  const [allergenDish, setAllergenDish] = useState("");
  const [allergenId, setAllergenId] = useState("");
  const [problem, setProblem] = useState<string | null>(null);
  const week = useFetch(() => (menuDate ? api.get<MenuRow[]>("/menus", { start: menuDate }) : Promise.resolve([] as MenuRow[])), [menuDate]);
  const menus = [...new Map((week.data ?? []).filter((m) => m.menu_date === menuDate).map((m) => [m.menu_id, m])).values()];
  const inMenu = (week.data ?? []).filter((m) => String(m.menu_id) === menuId);

  const change = async (path: string, remove: boolean, done: string) => {
    setProblem(null);
    try {
      if (remove) await api.del(path);
      else await api.put(path);
      toast.success(done);
      week.reload();
    } catch (e) {
      setProblem(errorText(e));
    }
  };
  const dishName = (id: string) => String((dishes.data ?? []).find((d) => String(d.dish_id) === id)?.name ?? `#${id}`);

  return (
    <div className="two">
      <Card>
        <h2>Menü içeriği</h2>
        <div className="two">
          <Field label="Tarih"><input type="date" value={menuDate} onChange={(e) => { setMenuDate(e.target.value); setMenuId(""); }} /></Field>
          <Field label="Menü">
            <select value={menuId} onChange={(e) => setMenuId(e.target.value)} disabled={!menus.length}>
              <option value="">{menuDate ? (menus.length ? "Seç…" : "Bu tarihte menü yok") : "Önce tarih seç"}</option>
              {menus.map((m) => <option key={m.menu_id} value={m.menu_id}>#{m.menu_id} · {m.cafeteria_name} · {m.meal_period === "LUNCH" ? "Öğle" : "Akşam"}</option>)}
            </select>
          </Field>
        </div>
        {menuId && (
          <>
            <ul className="plain chips">
              {inMenu.map((m) => (
                <li key={m.dish_id} className="file-chip">
                  <span className="grow">{m.name}</span>
                  <button className="icon-btn" aria-label={`${m.name} yemeğini menüden çıkar`} onClick={() => change(`/manage/menu_item/${menuId}/${m.dish_id}`, true, "Yemek menüden çıkarıldı")}>×</button>
                </li>
              ))}
              {inMenu.length === 0 && <li className="muted">Menüde yemek yok.</li>}
            </ul>
            <div className="row">
              <select aria-label="Eklenecek yemek" value={dishId} onChange={(e) => setDishId(e.target.value)}>
                <option value="">Yemek seç…</option>
                {(dishes.data ?? []).map((d) => <option key={String(d.dish_id)} value={String(d.dish_id)}>{String(d.name)}</option>)}
              </select>
              <button disabled={!dishId} onClick={() => change(`/manage/menu_item/${menuId}/${dishId}`, false, `${dishName(dishId)} menüye eklendi`)}>Menüye ekle</button>
            </div>
          </>
        )}
        <small className="muted">Menü kaydı “Günlük menüler” tablosundan eklenir; {menuDate && `${fmtDate(menuDate)} için `}yemekleri buradan seçilir.</small>
      </Card>
      <Card>
        <h2>Yemek alerjenleri</h2>
        <Field label="Yemek">
          <select value={allergenDish} onChange={(e) => setAllergenDish(e.target.value)}>
            <option value="">Seç…</option>
            {(dishes.data ?? []).map((d) => <option key={String(d.dish_id)} value={String(d.dish_id)}>{String(d.name)}</option>)}
          </select>
        </Field>
        <Field label="Alerjen">
          <select value={allergenId} onChange={(e) => setAllergenId(e.target.value)}>
            <option value="">Seç…</option>
            {(allergens.data ?? []).map((a) => <option key={String(a.allergen_id)} value={String(a.allergen_id)}>{String(a.name)}</option>)}
          </select>
        </Field>
        <div className="row">
          <button disabled={!allergenDish || !allergenId} onClick={() => change(`/manage/dish_allergen/${allergenDish}/${allergenId}`, false, "Alerjen eklendi")}>Ekle</button>
          <button disabled={!allergenDish || !allergenId} onClick={() => change(`/manage/dish_allergen/${allergenDish}/${allergenId}`, true, "Alerjen kaldırıldı")}>Kaldır</button>
        </div>
        <small className="muted">Yemeğin alerjenleri yemek takviminde görünür.</small>
      </Card>
      {problem && <ErrorBox message={problem} />}
    </div>
  );
}

export default function Catalogs() {
  const specs = useCatalogSpecs();
  const { can } = useAuth();
  const [table, setTable] = useState<string | null>(null);
  const current = specs.find((s) => s.table === table) ?? specs[0];
  if (!current) return <p className="muted">Yönetebileceğin bir katalog yok.</p>;
  const groups = [...new Set(specs.map((s) => s.group))];
  return (
    <>
      <div className="subnav">
        {groups.map((g) => (
          <div key={g} className="row">
            <span className="tile-label">{g}</span>
            {specs.filter((s) => s.group === g).map((s) => (
              <button key={s.table} className={`chip-btn ${s.table === current.table ? "on" : ""}`} onClick={() => setTable(s.table)}>{s.title}</button>
            ))}
          </div>
        ))}
      </div>
      <Resource key={current.table} spec={current} />
      {can("cafeteria.manage") && current.group === "Yemekhane" && <MenuContents />}
    </>
  );
}
