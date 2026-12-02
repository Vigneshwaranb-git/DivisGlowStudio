// Browser-side calls to the public booking API. The server is the source of truth for every
// price, availability and payment decision; nothing here is trusted by the backend.

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public code?: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API}${path}`, { ...init, headers: { "Content-Type": "application/json", ...init?.headers } });
  } catch {
    throw new ApiError(0, "Can't reach the server. Check your connection and try again.");
  }
  if (!res.ok) {
    let message = `Something went wrong (${res.status}). Please try again.`;
    let code: string | undefined;
    try {
      const body = await res.json();
      const d = body?.detail;
      if (typeof d === "string") message = d;
      else if (d?.message) ({ message, code } = d);
      else if (Array.isArray(d)) message = d.map((e: { msg?: string }) => e.msg).filter(Boolean).join("; ");
    } catch {
      /* non-JSON error body */
    }
    if (res.status === 429) message = "Too many attempts. Please wait a minute and try again.";
    throw new ApiError(res.status, message, code);
  }
  return res.json() as Promise<T>;
}

export type DayStatus = "available" | "limited" | "booked" | "blocked" | "past";
export type Slot = { start_at: string; available: boolean };

export type BookingTotals = {
  ref_code: string;
  status: string;
  subtotal_paise: number;
  discount_paise: number;
  travel_fee_paise: number;
  total_paise: number;
  advance_paise: number;
  paid_paise: number;
  hold_expires_at: string | null;
};
export type BookingStatus = BookingTotals & {
  booking_type: "service" | "class";
  title: string;
  customer_name: string;
  event_date: string | null;
  start_at: string | null;
};
export type PaymentOrder = { order_id: string; amount_paise: number; currency: string; key_id: string; ref_code: string };

export type BookingRequest = {
  booking_type: "service" | "class";
  service_id?: string;
  class_batch_id?: string;
  event_date?: string;
  start_at?: string;
  addon_ids: string[];
  coupon_code?: string;
  customer: { name: string; phone: string; email?: string; whatsapp_opt_in: boolean };
  event_type?: string;
  venue_address?: string;
  people_count: number;
  notes?: string;
  source?: string;
  tracking?: Record<string, unknown>;
  accept_policies: true;
  turnstile_token?: string | null;
};

const json = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

export const getMonthAvailability = (serviceId: string, month: string) =>
  request<{ month: string; days: Record<string, DayStatus> }>(`/availability?service_id=${serviceId}&month=${month}`);
export const getDaySlots = (serviceId: string, day: string) =>
  request<{ day: string; slots: Slot[] }>(`/availability?service_id=${serviceId}&day=${day}`);
export const validateCoupon = (body: { code: string; service_id?: string; addon_ids?: string[]; class_batch_id?: string }) =>
  request<{ valid: boolean; discount_paise: number; message: string }>("/coupons/validate", json(body));
export const createBooking = (body: BookingRequest) => request<BookingTotals>("/bookings", json(body));
export const createPaymentOrder = (ref: string, phone: string) =>
  request<PaymentOrder>(`/bookings/${encodeURIComponent(ref)}/payment-order?phone=${encodeURIComponent(phone)}`, { method: "POST" });
export const verifyPayment = (body: { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string }) =>
  request<{ status: string }>("/payments/razorpay/verify", json(body));
export const getBooking = (ref: string, phone: string) =>
  request<BookingStatus>(`/bookings/${encodeURIComponent(ref)}?phone=${encodeURIComponent(phone)}`);

export async function downloadCalendar(ref: string, phone: string) {
  const res = await fetch(`${API}/bookings/${encodeURIComponent(ref)}/calendar.ics?phone=${encodeURIComponent(phone)}`);
  if (!res.ok) throw new ApiError(res.status, "Calendar file is available once your booking is confirmed.");
  const url = URL.createObjectURL(await res.blob());
  const a = document.createElement("a");
  a.href = url;
  a.download = `${ref}.ics`;
  a.click();
  URL.revokeObjectURL(url);
}
