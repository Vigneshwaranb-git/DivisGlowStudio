// Browser-side admin API client. Auth is the httpOnly cookie set by the API at login.
import { ApiError } from "./booking-api";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export async function adminCall<T>(path: string, init: RequestInit = {}): Promise<T> {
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
      else if (Array.isArray(d)) message = d.map((e: { loc?: unknown[]; msg?: string }) => `${(e.loc ?? []).filter((x) => x !== "body").join(".")}: ${e.msg}`).join("; ");
    } catch {
      /* ignore */
    }
    if (res.status === 403) message = "Only the owner can do that.";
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
  notes?: string | null;
  payments?: { id: string; provider: string; status: string; method: string | null; amount_paise: number; paid_at: string | null }[];
};
export type Summary = {
  bookings_by_status: Record<string, number>;
  revenue_paise: number;
  pending_approvals: number;
  new_enquiries: number;
  upcoming_confirmed_7d: number;
};

const post = (body?: unknown): RequestInit => ({ method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });
export const send = (method: "POST" | "PUT" | "PATCH" | "DELETE", body?: unknown): RequestInit => ({ method, body: body === undefined ? undefined : JSON.stringify(body) });

export type LoginResult = { mfa_required: boolean; mfa_token?: string | null; name?: string | null; role?: string | null };
export const adminLogin = (email: string, password: string) => adminCall<LoginResult>("/admin/auth/login", post({ email, password }));
export const adminLogin2fa = (mfa_token: string, code: string) =>
  adminCall<{ name: string; role: string }>("/admin/auth/login/2fa", post({ mfa_token, code }));
export const adminLogout = () => adminCall<void>("/admin/auth/logout", post());
export const adminMe = () => adminCall<{ name: string; role: string }>("/admin/auth/me");
export const adminSummary = () => adminCall<Summary>("/admin/reports/summary");
export const listBookings = (params: Record<string, string>) =>
  adminCall<{ items: AdminBooking[]; total: number }>(`/admin/bookings?${new URLSearchParams(params)}`);
export const getBooking = (id: string) => adminCall<AdminBooking>(`/admin/bookings/${id}`);
export const bookingAction = (id: string, action: "approve" | "reject" | "cancel" | "complete" | "no-show", reason?: string) =>
  adminCall<AdminBooking>(`/admin/bookings/${id}/${action}`, post(reason ? { reason } : {}));
export const recordPayment = (id: string, amount_paise: number, method: string, note?: string) =>
  adminCall<AdminBooking>(`/admin/bookings/${id}/payments`, post({ amount_paise, method, note }));
export const refundPayment = (id: string, payment_id: string, amount_paise: number, reason?: string) =>
  adminCall<AdminBooking>(`/admin/bookings/${id}/refunds`, post({ payment_id, amount_paise, reason }));

/** Upload an image: presigned POST straight to object storage, then the API processes it (WebP, EXIF stripped). */
export async function uploadMedia(file: File, alt?: string, watermark = true) {
  const pre = await adminCall<{ key: string; upload_url: string; fields: Record<string, string> }>(
    "/admin/media/presign",
    post({ content_type: file.type, size: file.size }),
  );
  const form = new FormData();
  Object.entries(pre.fields).forEach(([k, v]) => form.append(k, v));
  form.append("file", file); // must be last
  const up = await fetch(pre.upload_url, { method: "POST", body: form });
  if (!up.ok) throw new ApiError(up.status, "The upload to storage failed. Please try again.");
  return adminCall<{ id: string; url: string; alt_text: string | null }>("/admin/media/complete", post({ key: pre.key, alt_text: alt, watermark }));
}
