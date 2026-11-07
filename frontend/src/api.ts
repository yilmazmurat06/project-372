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

// FastAPI 422'si {detail:[{loc,msg}]}, kendi hataları {detail:"..."} döner.
function message(status: number, body: unknown): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail))
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg ?? ""}`)
      .join("\n");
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
