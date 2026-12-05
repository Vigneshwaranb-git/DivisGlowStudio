"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { useDialogs } from "./dialogs";
import { type AdminBooking, type Summary, adminMe, adminSummary, bookingAction, getBooking, listBookings, recordPayment, refundPayment } from "@/lib/admin-api";
import { formatDate, formatRupees } from "@/lib/format";

const STATUSES = ["", "pending_approval", "awaiting_payment", "held", "confirmed", "completed", "cancelled", "no_show"];
const LABEL: Record<string, string> = { "": "All", pending_approval: "Needs approval", awaiting_payment: "Awaiting payment", held: "Held", confirmed: "Confirmed", completed: "Completed", cancelled: "Cancelled", no_show: "No-show" };
const METHODS = [{ value: "cash", label: "Cash" }, { value: "upi", label: "UPI" }, { value: "bank", label: "Bank transfer" }, { value: "card", label: "Card" }];

export function BookingsPanel() {
  const router = useRouter();
  const dialogs = useDialogs();
  const [summary, setSummary] = useState<Summary | null>(null);
  const [role, setRole] = useState<string>("");
  const [status, setStatus] = useState("pending_approval");
  const [q, setQ] = useState("");
  const [rows, setRows] = useState<AdminBooking[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setError(null);
      const [s, list] = await Promise.all([adminSummary(), listBookings({ ...(status && { status }), ...(q && { q }), page_size: "50" })]);
      setSummary(s);
      setRows(list.items);
    } catch (e) {
      if ((e as { status?: number }).status === 401) router.replace("/admin/login?next=/admin");
      else setError((e as Error).message);
    }
  }, [status, q, router]);

  useEffect(() => { void load(); }, [load]);
  useEffect(() => { adminMe().then((m) => setRole(m.role)).catch(() => {}); }, []);

  async function run(fn: () => Promise<unknown>) {
    try {
      await fn();
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function approve(b: AdminBooking) {
    const ok = await dialogs.confirm({
      title: b.status === "pending_approval" ? "Approve this request?" : "Re-open the payment window?",
      message: `${b.customer_name} will be able to pay the advance (${formatRupees(b.advance_paise - b.paid_paise)}) for ${b.title}${b.event_date ? ` on ${formatDate(b.event_date)}` : ""}. The date is held for 24 hours.`,
      confirmLabel: "Approve",
    });
    if (ok) await run(() => bookingAction(b.id, "approve"));
  }

  async function withReason(b: AdminBooking, action: "reject" | "cancel") {
    const paid = action === "cancel" && b.paid_paise > 0;
    const reason = await dialogs.prompt({
      title: action === "reject" ? "Reject this request" : "Cancel this booking",
      label: paid ? `Reason (saved on the booking). The customer paid ${formatRupees(b.paid_paise)}; the booking will be flagged "REFUND DUE".` : "Reason (saved on the booking)",
      submitLabel: action === "reject" ? "Reject request" : "Cancel booking",
      danger: true,
    });
    if (reason !== null) await run(() => bookingAction(b.id, action, reason || undefined));
  }

  async function takePayment(b: AdminBooking) {
    const due = b.status === "confirmed" ? b.total_paise - b.paid_paise : b.advance_paise - b.paid_paise;
    const v = await dialogs.form({
      title: "Record a payment",
      description: `Money received in person for ${b.ref_code}. ${formatRupees(due)} is due.`,
      fields: [
        { name: "amount", label: "Amount received", type: "money", required: true },
        { name: "method", label: "Method", type: "select", required: true, options: METHODS },
        { name: "note", label: "Note (optional)" },
      ],
      initial: { amount: due, method: "cash" },
      submitLabel: "Record payment",
      submit: async (x) => { await recordPayment(b.id, Number(x.amount), String(x.method), x.note ? String(x.note) : undefined); },
    });
    if (v) await load();
  }

  async function refund(b: AdminBooking) {
    const detail = await getBooking(b.id);
    const payments = (detail.payments ?? []).filter((p) => p.status === "paid" || p.status === "partial_refund");
    if (!payments.length) {
      await dialogs.confirm({ title: "Nothing to refund", message: "This booking has no refundable payments.", confirmLabel: "OK" });
      return;
    }
    const v = await dialogs.form({
      title: "Refund a payment",
      description: "Online payments are refunded to the customer's original method through Razorpay. Cash payments are recorded as handed back.",
      fields: [
        { name: "payment_id", label: "Payment", type: "select", required: true, options: payments.map((p) => ({ value: p.id, label: `${formatRupees(p.amount_paise)} · ${p.provider === "razorpay" ? "Razorpay" : (p.method ?? "offline")}` })) },
        { name: "amount", label: "Amount to refund", type: "money", required: true },
        { name: "reason", label: "Reason" },
      ],
      initial: { payment_id: payments[0].id, amount: Math.min(payments[0].amount_paise, b.paid_paise) },
      submitLabel: "Refund",
      danger: true,
      submit: async (x) => { await refundPayment(b.id, String(x.payment_id), Number(x.amount), x.reason ? String(x.reason) : undefined); },
    });
    if (v) await load();
  }

  const btn = "min-h-11 rounded-full px-4 text-sm font-semibold";
  const open = (s: string) => ["pending_approval", "awaiting_payment", "held", "confirmed"].includes(s);
  return (
    <div className="mx-auto max-w-6xl">
      <h1 className="mb-6 text-3xl text-heading">Bookings</h1>

      {summary && (
        <dl className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
          {[["Needs approval", summary.pending_approvals], ["Confirmed, next 7 days", summary.upcoming_confirmed_7d], ["New enquiries", summary.new_enquiries], ["Received this month", formatRupees(summary.revenue_paise)]].map(([k, v]) => (
            <div key={String(k)} className="rounded-2xl border border-line bg-surface p-4">
              <dt className="text-sm text-body-muted">{k}</dt>
              <dd className="font-sans text-2xl font-bold tabular-nums text-heading">{v}</dd>
            </div>
          ))}
        </dl>
      )}

      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Filter by status">
        {STATUSES.map((s) => <button key={s || "all"} aria-pressed={status === s} onClick={() => setStatus(s)} className={`${btn} ${status === s ? "bg-gold text-plum-dark" : "bg-section text-heading"}`}>{LABEL[s]}</button>)}
        <label className="sr-only" htmlFor="q">Search</label>
        <input id="q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name, phone or ref" className="min-h-11 flex-1 rounded-full border border-line bg-surface px-4" />
      </div>

      {error && <p role="alert" className="mb-4 rounded-xl bg-danger/10 p-3 text-danger">{error}</p>}
      {rows === null ? <p className="text-body-muted">Loading…</p> : rows.length === 0 ? <p className="text-body-muted">No bookings here.</p> : (
        <ul className="space-y-3">
          {rows.map((b) => (
            <li key={b.id} className="rounded-2xl border border-line bg-surface p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="font-semibold text-heading">{b.title} <span className="font-normal text-body-muted">· {b.ref_code}</span></p>
                  <p className="text-sm">{b.customer_name} · <a className="underline" href={`tel:${b.customer_phone}`}>{b.customer_phone}</a>{b.event_date && <> · {formatDate(b.event_date)}</>}</p>
                  <p className="text-sm text-body-muted">Total {formatRupees(b.total_paise)} · Paid {formatRupees(b.paid_paise)} · <strong>{LABEL[b.status] ?? b.status}</strong></p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {(b.status === "pending_approval" || b.status === "awaiting_payment") && <button onClick={() => approve(b)} className={`${btn} bg-gold text-plum-dark`}>{b.status === "pending_approval" ? "Approve" : "Re-open hold"}</button>}
                  {(b.status === "pending_approval" || b.status === "awaiting_payment") && <button onClick={() => withReason(b, "reject")} className={`${btn} border border-danger text-danger`}>Reject</button>}
                  {["held", "awaiting_payment", "confirmed"].includes(b.status) && <button onClick={() => takePayment(b)} className={`${btn} bg-gold text-plum-dark`}>Record payment</button>}
                  {b.status === "confirmed" && <button onClick={() => run(() => bookingAction(b.id, "complete"))} className={`${btn} bg-success text-ivory`}>Complete</button>}
                  {b.status === "confirmed" && <button onClick={() => run(() => bookingAction(b.id, "no-show"))} className={`${btn} border border-gold text-heading`}>No-show</button>}
                  {role === "owner" && b.paid_paise > 0 && <button onClick={() => refund(b)} className={`${btn} border border-gold text-heading`}>Refund</button>}
                  {open(b.status) && <button onClick={() => withReason(b, "cancel")} className={`${btn} border border-danger text-danger`}>Cancel</button>}
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
