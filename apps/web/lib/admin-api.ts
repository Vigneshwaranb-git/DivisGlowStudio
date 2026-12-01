// Browser-side admin API client. Auth is the httpOnly cookie set by the API at login.
import { ApiError } from "./booking-api";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API}${path}`, {
      ...init,
      credentials: "include",
      headers: { "Content-Type": "application/json", ...init.headers },
    });
  } catch {
    throw new ApiError(0, "Can't reach the server.");
  }
  if (res.status === 204) return undefined as T;
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    let code: string | undefined;
    try {
      const d = (await res.json())?.detail;
      if (typeof d === "string") message = d;
      else if (d?.message) ({ message, code } = d);
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, message, code);
  }
  return res.json() as Promise<T>;
}

export type AdminBooking = {
  id: string;
  ref_code: string;
  status: string;
  booking_type: string;
  title: string;
  customer_name: string;
  customer_phone: string;
  event_date: string | null;
  total_paise: number;
  advance_paise: number;
  paid_paise: number;
  hold_expires_at: string | null;
  created_at: string;
};
export type Summary = {
  bookings_by_status: Record<string, number>;
  revenue_paise: number;
  pending_approvals: number;
  new_enquiries: number;
  upcoming_confirmed_7d: number;
};

const post = (body?: unknown): RequestInit => ({ method: "POST", body: body ? JSON.stringify(body) : undefined });

export const adminLogin = (email: string, password: string) => call<{ name: string }>("/admin/auth/login", post({ email, password }));
export const adminLogout = () => call<void>("/admin/auth/logout", post());
export const adminMe = () => call<{ name: string; role: string }>("/admin/auth/me");
export const adminSummary = () => call<Summary>("/admin/reports/summary");
export const listBookings = (params: Record<string, string>) =>
  call<{ items: AdminBooking[]; total: number }>(`/admin/bookings?${new URLSearchParams(params)}`);
export const bookingAction = (id: string, action: "approve" | "reject" | "cancel" | "complete" | "no-show", reason?: string) =>
  call<AdminBooking>(`/admin/bookings/${id}/${action}`, post(reason ? { reason } : {}));
export const recordPayment = (id: string, amount_paise: number, method: string) =>
  call<AdminBooking>(`/admin/bookings/${id}/payments`, post({ amount_paise, method }));
