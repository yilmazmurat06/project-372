export type RequestType = "LEAVE" | "EXPENSE" | "VEHICLE" | "SOFTWARE";
export type Status = "DRAFT" | "PENDING" | "APPROVED" | "REJECTED" | "CANCELLED" | "FULFILLED";

export interface Me {
  employee_id: number;
  dept_id: number;
  roles: string[];
}

export interface RequestRow {
  request_id: number;
  requester_id: number;
  project_id: number | null;
  request_type: RequestType;
  title: string;
  description: string | null;
  priority: "LOW" | "NORMAL" | "HIGH";
  status: Status;
  created_at: string;
  updated_at: string;
  closed_at: string | null;
}

export interface Step {
  step_no: number;
  status: "WAITING" | "PENDING" | "APPROVED" | "REJECTED" | "SKIPPED";
  approver_id: number | null;
  approver_role_id: number | null;
  decided_by_id: number | null;
  delegation_id: number | null;
  decided_at: string | null;
  comment: string | null;
}

export interface ExpenseItem {
  item_no: number;
  category_id: number;
  spent_on: string;
  merchant: string | null;
  amount: number;
  currency_code: string;
  description: string | null;
}

export interface RequestDetail extends RequestRow {
  can_decide: boolean;
  detail: Record<string, string | number | boolean | null>;
  steps: Step[];
  items?: ExpenseItem[];
  receipts?: { file_id: number; item_no: number; mime_type: string; size_bytes: number }[];
}

export interface Balance {
  leave_type_id: number;
  year: number;
  name: string;
  entitled_days: number;
  used_days: number;
  remaining_days: number;
}

export interface MenuRow {
  menu_id: number;
  menu_date: string;
  meal_period: "LUNCH" | "DINNER";
  cafeteria_name: string;
  dish_id: number;
  name: string;
  category: string | null;
  calories: number | null;
  is_vegetarian: boolean;
  allergens: string | null;
  rating: number | null;
}

export interface Dashboard {
  requests_by_status: Partial<Record<Status, number>>;
  unread_notifications: number;
  leave_balances: Balance[];
  pending_approvals: { items: RequestRow[]; next_after: number | null };
  today_menu: MenuRow[];
}

export interface LeaveType { leave_type_id: number; name: string; annual_quota: number; is_paid: boolean }
export interface Category { category_id: number; name: string; max_per_item: number | null }
export interface Currency { currency_code: string; name: string; symbol: string | null }
export interface Product { product_id: number; vendor: string; name: string; monthly_cost: number }
export interface VehicleRow { vehicle_id: number; plate: string; brand: string | null; model: string | null; status: string }

export interface ChatSession {
  session_id: number;
  employee_id: number;
  started_at: string;
  last_message_at: string | null;
}

export interface ChatSource {
  doc_id: number;
  chunk_no: number;
  title?: string;
  version?: string;
}

export interface ChatMessage {
  message_id: number;
  session_id?: number;
  sender: "USER" | "ASSISTANT";
  content: string;
  intent: "MENU" | "POLICY" | "LEAVE_BALANCE" | "OTHER" | null;
  latency_ms: number | null;
  created_at?: string;
  sources: ChatSource[];
}

export interface PolicyChunk extends ChatSource {
  title: string;
  version: string;
  content: string;
}

export interface License {
  license_id: number;
  product_id: number;
  employee_id: number;
  request_id: number | null;
  start_date: string;
  end_date: string | null;
  unit_monthly_cost: number | string;
  vendor: string;
  name: string;
}

export interface Notification {
  notification_id: number;
  recipient_id: number;
  request_id: number | null;
  message: string;
  is_read: boolean;
  created_at: string;
}

export interface PendingPayment { request_id: number; requester_id: number; title: string; created_at: string }

export interface SpendRow {
  dept_id: number;
  dept_name: string;
  month: string;
  request_count: number;
  item_count: number;
  missing_rate_items: number;
  total_try: number | string | null;
}

export interface Booking { start_at: string; end_at: string }
