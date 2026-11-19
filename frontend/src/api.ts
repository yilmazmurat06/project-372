// Backend istemcisi. Giriş form-encoded (OAuth2 password), diğer her şey JSON; belirteç Bearer başlığıyla gider.
const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "http://127.0.0.1:8000";
const KEY = "workdesk.token";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

let token: string | null = null;
try {
  token = localStorage.getItem(KEY);
} catch {
  /* depolama kapalıysa oturum yalnızca sekme boyunca yaşar */
}
let onUnauthorized: () => void = () => {};

export const getToken = () => token;
export const setUnauthorizedHandler = (fn: () => void) => (onUnauthorized = fn);
export function setToken(value: string | null) {
  token = value;
  try {
    if (value) localStorage.setItem(KEY, value);
    else localStorage.removeItem(KEY);
  } catch {
    /* yoksay */
  }
}

// Pydantic alan adları → formdaki etiketler.
const FIELD: Record<string, string> = {
  title: "Başlık", description: "Açıklama", priority: "Öncelik", project_id: "Proje",
  leave_type_id: "İzin türü", start_date: "Başlangıç tarihi", end_date: "Bitiş tarihi", day_count: "Gün sayısı",
  business_purpose: "Görev amacı", trip_start: "Seyahat başlangıcı", trip_end: "Seyahat bitişi",
  category_id: "Kategori", spent_on: "Harcama tarihi", merchant: "İşyeri", amount: "Tutar", currency_code: "Para birimi",
  start_at: "Alış zamanı", end_at: "Dönüş zamanı", destination: "Varış yeri", purpose: "Amaç",
  product_id: "Ürün", seat_count: "Koltuk sayısı", duration_months: "Süre (ay)", justification: "Gerekçe",
  comment: "Yorum", vehicle_id: "Araç", delegate_id: "Vekil", reason: "Gerekçe", bank_ref: "Banka referansı",
  rating: "Puan", message: "Mesaj", username: "Kullanıcı adı", password: "Parola",
  first_name: "Ad", last_name: "Soyad", email: "E-posta", phone: "Telefon", hire_date: "İşe giriş tarihi",
  dept_id: "Departman", manager_id: "Yönetici", job_title_id: "Unvan", employment_type: "Çalışma türü",
  entitled_days: "İzin hakkı", code: "Kod", name: "Ad", lead_employee_id: "Proje lideri", status: "Durum",
  joined_at: "Katılma tarihi", left_at: "Ayrılma tarihi", role_in_project: "Projedeki rol", rate_to_try: "TL kuru",
  symbol: "Sembol", plate: "Plaka", brand: "Marka", model: "Model", seats: "Koltuk", vendor: "Üretici",
  license_model: "Lisans modeli", monthly_cost: "Aylık maliyet", max_per_item: "Kalem üst sınırı", step_no: "Adım",
  approver_kind: "Onaylayıcı", min_amount: "Alt tutar", request_type: "Talep türü", annual_quota: "Yıllık hak",
  is_paid: "Ücretli", level: "Seviye", parent_dept_id: "Üst departman", head_employee_id: "Departman başkanı",
  location: "Konum", calories: "Kalori", is_vegetarian: "Vejetaryen", category: "Kategori", menu_date: "Menü tarihi",
  meal_period: "Öğün", cafeteria_id: "Yemekhane", version: "Sürüm", effective_date: "Yürürlük tarihi", file: "Dosya",
};
const ID_FIELDS = new Set([
  "leave_type_id", "category_id", "product_id", "vehicle_id", "delegate_id", "project_id", "dept_id", "job_title_id",
  "manager_id", "lead_employee_id", "cafeteria_id", "parent_dept_id", "head_employee_id",
]);

interface Issue { loc?: (string | number)[]; msg?: string; type?: string; ctx?: Record<string, unknown> }

// FastAPI 422'si {detail:[{loc,msg,type,ctx}]} döner; teknik metni ("String should have at least 1 character")
// kullanıcının anlayacağı tek satıra çevirir.
function describe(d: Issue): string {
  const key = [...(d.loc ?? [])].reverse().find((x): x is string => typeof x === "string" && x !== "body");
  const name = key ? FIELD[key] ?? key : "Form";
  const ctx = d.ctx ?? {};
  switch (d.type) {
    case "missing": return `${name} zorunlu.`;
    case "string_too_short": return Number(ctx.min_length) <= 1 ? `${name} boş bırakılamaz.` : `${name} en az ${ctx.min_length} karakter olmalı.`;
    case "string_too_long": return `${name} en fazla ${ctx.max_length} karakter olabilir.`;
    case "greater_than": case "greater_than_equal":
      return key && ID_FIELDS.has(key) ? `${name} seçilmeli.` : `${name} ${ctx.gt ?? ctx.ge} değerinden büyük olmalı.`;
    case "less_than": case "less_than_equal": return `${name} en fazla ${ctx.lt ?? ctx.le} olabilir.`;
    case "int_parsing": case "float_parsing": case "decimal_parsing": case "int_type": return `${name} bir sayı olmalı.`;
    case "date_parsing": case "date_from_datetime_parsing": case "date_type": return `${name} geçerli bir tarih olmalı.`;
    case "datetime_parsing": case "datetime_type": case "timezone_aware": return `${name} geçerli bir tarih ve saat olmalı.`;
    case "string_pattern_mismatch": return `${name} biçimi geçersiz.`;
    case "decimal_max_places": return `${name} en fazla ${ctx.decimal_places} ondalık basamak içerebilir.`;
    case "literal_error": case "enum": return `${name} için geçersiz bir seçim yapıldı.`;
    case "value_error": return (d.msg ?? "").replace(/^Value error, /, "");
    default: return `${name}: ${d.msg ?? "geçersiz değer"}`;
  }
}

function message(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const lines = [...new Set((detail as Issue[]).map(describe))];
    return lines.length === 1 ? lines[0] : "Lütfen şu alanları kontrol et:\n" + lines.map((l) => "• " + l).join("\n");
  }
  if (status === 403) return "Bu işlem için yetkiniz yok.";
  if (status === 404) return "Kayıt bulunamadı.";
  if (status === 503) return "Sunucu veya veritabanı şu an hazır değil.";
  return "İşlem tamamlanamadı.";
}

type Options = { method?: string; json?: unknown; form?: URLSearchParams; body?: FormData; query?: Record<string, unknown> };

async function send(path: string, o: Options = {}): Promise<Response> {
  const url = new URL(BASE + path);
  for (const [k, v] of Object.entries(o.query ?? {})) if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  let body: BodyInit | undefined;
  if (o.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(o.json);
  } else if (o.form) body = o.form;
  else if (o.body) body = o.body;
  let res: Response;
  try {
    res = await fetch(url, { method: o.method ?? "GET", headers, body });
  } catch {
    throw new ApiError(0, "Sunucuya ulaşılamıyor. Backend çalışıyor mu? (" + BASE + ")");
  }
  if (!res.ok) {
    const parsed = await res.json().catch(() => null);
    if (res.status === 401 && token) onUnauthorized();
    throw new ApiError(res.status, message(res.status, parsed));
  }
  return res;
}

async function call<T>(path: string, o?: Options): Promise<T> {
  return (await send(path, o)).json() as Promise<T>;
}

export const api = {
  get: <T,>(path: string, query?: Record<string, unknown>) => call<T>(path, { query }),
  post: <T,>(path: string, json?: unknown) => call<T>(path, { method: "POST", json }),
  put: <T,>(path: string, json?: unknown) => call<T>(path, { method: "PUT", json }),
  del: <T,>(path: string) => call<T>(path, { method: "DELETE" }),
  postForm: <T,>(path: string, body: FormData) => call<T>(path, { method: "POST", body }),
  upload: <T,>(path: string, file: File) => {
    const body = new FormData();
    body.append("file", file);
    return call<T>(path, { method: "PUT", body });
  },
  login: (username: string, password: string) =>
    call<{ access_token: string }>("/auth/token", { method: "POST", form: new URLSearchParams({ username, password }) }),
  // Fişler yetkili istektir: <a href> belirteç taşıyamaz, bu yüzden blob olarak çekilir.
  blob: async (path: string) => (await send(path)).blob(),
};
