"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, type BookingStatus, createPaymentOrder, downloadCalendar, getBooking, verifyPayment } from "@/lib/booking-api";
import { formatDate, formatDateTime, formatRupees } from "@/lib/format";
import { track } from "@/lib/analytics";
import { openCheckout } from "@/lib/razorpay";
import { site } from "@/lib/site";

const MESSAGES: Record<string, { title: string; text: string; tone: string }> = {
  confirmed: { title: "You're booked!", text: "Your booking is confirmed. We can't wait to see you.", tone: "text-success" },
  held: { title: "Waiting for payment", text: "Your date is held for 10 minutes while we wait for payment.", tone: "text-heading" },
  awaiting_payment: { title: "Awaiting payment", text: "The studio approved your request. Pay the advance to confirm.", tone: "text-heading" },
  pending_approval: { title: "Request received", text: "We'll check availability for your date and share a payment link. No payment is needed yet.", tone: "text-heading" },
  cancelled: { title: "Booking cancelled", text: "This booking is cancelled. If you paid, contact us about your refund.", tone: "text-danger" },
  completed: { title: "Completed", text: "Thank you for choosing us.", tone: "text-success" },
  no_show: { title: "Marked as missed", text: "Please contact the studio.", tone: "text-danger" },
};

const POLL_MS = 3000;
const POLL_FOR_MS = 90_000; // the payment webhook normally lands within seconds

export function BookingStatusView({ reference }: { reference: string }) {
  const [phone, setPhone] = useState<string | null>(null);
  const [phoneInput, setPhoneInput] = useState("");
  const [booking, setBooking] = useState<BookingStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const started = useRef(Date.now());

  useEffect(() => {
    try {
      setPhone(sessionStorage.getItem(`dgs:phone:${reference}`));
    } catch {
      setPhone(null);
    }
  }, [reference]);

  const load = useCallback(async () => {
    if (!phone) return;
    try {
      setBooking(await getBooking(reference, phone));
      setError(null);
    } catch (e) {
      const err = e as ApiError;
      setError(err.status === 404 ? "We couldn't find a booking with that reference and phone number." : err.message);
      if (err.status === 404) setPhone(null);
    }
  }, [phone, reference]);

  useEffect(() => {
    void load();
  }, [load]);

  // Conversion: reported once per booking, with the same event id the server uses for the Conversions API
  useEffect(() => {
    if (!booking || booking.status !== "confirmed") return;
    try {
      const key = `dgs:tracked:${booking.ref_code}`;
      if (localStorage.getItem(key)) return;
      localStorage.setItem(key, "1");
    } catch {
      /* private mode: may report twice, GA and Meta deduplicate by id */
    }
    const params = { transaction_id: booking.ref_code, value: booking.paid_paise / 100, currency: "INR", item_type: booking.booking_type };
    track("booking_confirmed", params, `booking_confirmed:${booking.ref_code}`);
    if (booking.booking_type === "class") track("class_enrol", params);
  }, [booking]);

  // Poll while payment is still being confirmed
  useEffect(() => {
    if (!booking || !["held", "awaiting_payment"].includes(booking.status)) return;
    if (Date.now() - started.current > POLL_FOR_MS) return;
    const t = setTimeout(load, POLL_MS);
    return () => clearTimeout(t);
  }, [booking, load]);

  async function payNow() {
    if (!booking || !phone) return;
    setBusy(true);
    setError(null);
    try {
      const order = await createPaymentOrder(reference, phone);
      await openCheckout({
        key: order.key_id,
        order_id: order.order_id,
        amount: order.amount_paise,
        currency: order.currency,
        name: site.name,
        description: booking.title,
        prefill: { name: booking.customer_name, contact: phone },
        handler: async (r) => {
          await verifyPayment(r).catch(() => {});
          started.current = Date.now();
          void load();
        },
      });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (!phone) {
    return (
      <form
        className="mx-auto max-w-md space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          const digits = phoneInput.replace(/\D/g, "");
          if (digits.length >= 10) setPhone(digits);
        }}
      >
        <p className="text-body-muted">To protect your privacy, enter the mobile number you booked with to see booking <strong>{reference}</strong>.</p>
        <label htmlFor="p" className="font-semibold">Mobile number</label>
        <input id="p" type="tel" inputMode="tel" value={phoneInput} onChange={(e) => setPhoneInput(e.target.value)} className="block min-h-11 w-full rounded-xl border border-line bg-surface px-4" />
        {error && <p role="alert" className="text-danger">{error}</p>}
        <button type="submit" className="min-h-11 rounded-full bg-gold px-8 font-semibold text-plum-dark">View booking</button>
      </form>
    );
  }

  if (!booking) return <p className="text-center text-body-muted" role="status">{error ?? "Loading your booking…"}</p>;

  const m = MESSAGES[booking.status] ?? MESSAGES.held;
  const balance = booking.total_paise - booking.paid_paise;
  const canPay = ["held", "awaiting_payment"].includes(booking.status);
  return (
    <div className="mx-auto max-w-xl">
      <div className="rounded-3xl border border-line bg-surface p-6 text-center shadow-sm md:p-8">
        <p className="text-sm font-semibold uppercase tracking-widest text-body-muted">Booking {booking.ref_code}</p>
        <h2 className={`mt-2 text-3xl ${m.tone}`}>{m.title}</h2>
        <p className="mt-2 text-body-muted" role="status">{m.text}</p>

        <dl className="mt-6 space-y-2 text-left">
          <Item label="Service" value={booking.title} />
          {booking.start_at ? <Item label="When" value={formatDateTime(booking.start_at)} /> : booking.event_date && <Item label="Date" value={formatDate(booking.event_date)} />}
          <Item label="Total" value={formatRupees(booking.total_paise)} />
          <Item label="Paid" value={formatRupees(booking.paid_paise)} />
          {booking.status !== "cancelled" && balance > 0 && booking.paid_paise > 0 && <Item label="Balance due at the studio" value={formatRupees(balance)} />}
        </dl>

        <div className="mt-6 flex flex-wrap justify-center gap-3">
          {booking.status === "confirmed" && (
            <button type="button" onClick={() => downloadCalendar(reference, phone).catch((e: Error) => setError(e.message))} className="min-h-11 rounded-full bg-gold px-6 font-semibold text-plum-dark">
              Add to calendar
            </button>
          )}
          {canPay && (
            <button type="button" disabled={busy} onClick={payNow} className="min-h-11 rounded-full bg-gold px-6 font-semibold text-plum-dark disabled:opacity-60">
              {busy ? "Opening…" : "Pay now"}
            </button>
          )}
          <Link href="/" className="inline-flex min-h-11 items-center rounded-full border border-gold px-6 font-semibold text-heading">Back to home</Link>
        </div>
        {error && <p role="alert" className="mt-4 text-danger">{error}</p>}
      </div>
      <p className="mt-4 text-center text-xs text-body-muted">Keep your reference number. Need to change something? Contact the studio and quote it.</p>
    </div>
  );
}

function Item({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between gap-4 border-b border-line py-1">
      <dt className="text-body-muted">{label}</dt>
      <dd className="font-semibold">{value}</dd>
    </div>
  );
}
