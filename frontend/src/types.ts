export type RequestType = "LEAVE" | "EXPENSE" | "VEHICLE" | "SOFTWARE";
export type Status = "DRAFT" | "PENDING" | "APPROVED" | "REJECTED" | "CANCELLED" | "FULFILLED";

export interface Me {
  employee_id: number;
  dept_id: number;
  roles: string[];
  first_name?: string;
  last_name?: string;
  department_name?: string;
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
  requester_name?: string | null; // detay ve onay kutusu yanıtlarında dolu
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
  approver_name?: string | null;
  approver_role?: string | null;
  decided_by_name?: string | null;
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
  payment?: { amount_try: number | string; paid_at: string; bank_ref: string | null } | null;
  context?: {
    items?: Record<string, { amount_try: number | string | null; category_limit: number | string | null; over_limit: boolean }>;
    total_try?: number | string;
    monthly_try?: number | string;
    year?: number;
    remaining_days?: number;
    remaining_after?: number;
    free_vehicle_ids?: number[];
  };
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
  allergen_names: string[];
  rating: number | null;
  my_rating?: number | null;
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

export interface ApprovalDurationRow { dept_id: number; dept_name: string; request_type: RequestType; decisions: number; avg_hours: number | string; max_hours: number | string }
export interface LicenseCostRow { dept_id: number; dept_name: string; project_id: number; project_code: string; project_name: string; licenses: number; total_cost_try: number | string }

export interface Booking { start_at: string; end_at: string }

export interface MyProject { project_id: number; code: string; name: string; role_in_project: string | null }

export interface EmployeeSummary {
  employee_id: number;
  first_name: string;
  last_name: string;
  dept_id: number;
  department_name: string;
  job_title: string;
  is_active: boolean;
}

export interface EmployeeDetail extends EmployeeSummary {
  job_title_id: number;
  has_account: boolean;
  username: string | null;
  last_login_at: string | null;
  roles: { role_id: number; code: string }[];
  // yalnızca İK'ya döner
  email?: string;
  phone?: string | null;
  hire_date?: string;
  manager_id?: number | null;
  employment_type?: "FULL_TIME" | "PART_TIME" | "INTERN" | "CONTRACTOR";
}

export interface Delegation {
  delegation_id: number;
  delegator_id: number;
  delegate_id: number;
  start_date: string;
  end_date: string;
  request_type: RequestType | null;
  reason: string | null;
}

export interface Project {
  project_id: number;
  code: string;
  name: string;
  dept_id: number;
  department_name: string;
  lead_employee_id: number;
  lead_first_name: string;
  lead_last_name: string;
  start_date: string;
  end_date: string | null;
  status: "ACTIVE" | "ON_HOLD" | "CLOSED";
}

export interface ProjectMember {
  employee_id: number;
  first_name: string;
  last_name: string;
  joined_at: string;
  left_at: string | null;
  role_in_project: string | null;
}

export interface AppRole { role_id: number; code: string; name?: string; description?: string | null }
