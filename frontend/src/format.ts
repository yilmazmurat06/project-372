import type { RequestType, Status } from "./types";

export const TYPE_LABEL: Record<RequestType, string> = {
  LEAVE: "İzin",
  EXPENSE: "Masraf",
  VEHICLE: "Araç",
  SOFTWARE: "Yazılım",
};
export const STATUS_LABEL: Record<Status, string> = {
  DRAFT: "Taslak",
  PENDING: "Onayda",
  APPROVED: "Onaylandı",
  REJECTED: "Reddedildi",
  CANCELLED: "İptal",
  FULFILLED: "Tamamlandı",
};
export const PRIORITY_LABEL = { LOW: "Düşük", NORMAL: "Normal", HIGH: "Yüksek" } as const;
export const STEP_LABEL = {
  WAITING: "Sırada",
  PENDING: "Karar bekliyor",
  APPROVED: "Onayladı",
  REJECTED: "Reddetti",
  SKIPPED: "Atlandı",
} as const;
export const ROLE_LABEL: Record<string, string> = {
  EMPLOYEE: "Çalışan",
  PROJECT_LEAD: "Proje lideri",
  DEPT_HEAD: "Departman başkanı",
  HR: "İnsan Kaynakları",
  FINANCE: "Finans",
  ADMIN: "Sistem yöneticisi",
  CAFETERIA: "Yemekhane",
};

const date = new Intl.DateTimeFormat("tr-TR", { day: "2-digit", month: "short", year: "numeric" });
const dateTime = new Intl.DateTimeFormat("tr-TR", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
export const fmtDate = (v: string | null | undefined) => (v ? date.format(new Date(v.length === 10 ? v + "T00:00" : v)) : "—");
export const fmtDateTime = (v: string | null | undefined) => (v ? dateTime.format(new Date(v)) : "—");
export const fmtMoney = (v: number | string, currency = "TRY") =>
  new Intl.NumberFormat("tr-TR", { style: "currency", currency }).format(Number(v));
export const fmtBytes = (n: number) => (n < 1024 * 1024 ? (n / 1024).toFixed(0) + " KiB" : (n / 1024 / 1024).toFixed(1) + " MiB");

// Takvim günü farkı (iki uç gün dahil); API day_count bundan büyük olamaz.
export function inclusiveDays(start: string, end: string): number {
  if (!start || !end) return 0;
  const ms = new Date(end + "T00:00Z").getTime() - new Date(start + "T00:00Z").getTime();
  return ms < 0 ? 0 : Math.round(ms / 86400000) + 1;
}
