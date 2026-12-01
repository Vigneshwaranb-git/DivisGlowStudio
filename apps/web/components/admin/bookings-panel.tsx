"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { type AdminBooking, type Summary, adminLogout, adminSummary, bookingAction, listBookings, recordPayment } from "@/lib/admin-api";
import { formatDate, formatRupees } from "@/lib/format";

const STATUSES = ["", "pending_approval", "awaiting_payment", "held", "confirmed", "completed", "cancelled", "no_show"];
const LABEL: Record<string, string> = { "": "All", pending_approval: "Needs approval", awaiting_payment: "Awaiting payment", held: "Held", confirmed: "Confirmed", completed: "Completed", cancelled: "Cancelled", no_show: "No-show" };

export function BookingsPanel() {
  const router = useRouter();
  const [summary, setSummary] = useState<Summary | null>(null);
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

  useEffect(() => {
    void load();
  }, [load]);

  async function act(b: AdminBooking, action: "approve" | "reject" | "cancel" | "complete" | "no-show") {
    const reason = action === "reject" || action === "cancel" ? (window.prompt("Reason (optional, saved on the booking):") ?? undefined) : undefined;
    if (action === "cancel" && b.paid_paise > 0 && !window.confirm(`The customer paid ${formatRupees(b.paid_paise)}. Cancel and flag a refund?`)) return;
    try {
      await bookingAction(b.id, action, reason || undefined);
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function pay(b: AdminBooking) {
    const due = b.status === "confirmed" ? b.total_paise - b.paid_paise : b.advance_paise - b.paid_paise;
    const input = window.prompt(`Amount received in rupees (${formatRupees(due)} due):`, String(due / 100));
    if (!input) return;
    const method = window.prompt("Method: cash, upi, bank or card", "cash") ?? "cash";
    try {
      await recordPayment(b.id, Math.round(Number(input) * 100), method.trim().toLowerCase());
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const btn = "min-h-11 rounded-full px-4 text-sm font-semibold";
  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-3xl text-plum">Bookings</h2>
        <button onClick={async () => { await adminLogout(); router.replace("/admin/login"); }} className={`${btn} border border-plum text-plum`}>Sign out</button>
      </div>

      {summary && (
        <dl className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
          {[
            ["Needs approval", summary.pending_approvals],
            ["Confirmed, next 7 days", summary.upcoming_confirmed_7d],
            ["New enquiries", summary.new_enquiries],
            ["Received this month", formatRupees(summary.revenue_paise)],
          ].map(([k, v]) => (
            <div key={String(k)} className="rounded-2xl border border-gold-light bg-white p-4">
              <dt className="text-sm text-ink-muted">{k}</dt>
              <dd className="font-serif text-2xl font-bold text-plum">{v}</dd>
            </div>
          ))}
        </dl>
      )}

      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Filter by status">
        {STATUSES.map((s) => (
          <button key={s || "all"} aria-pressed={status === s} onClick={() => setStatus(s)} className={`${btn} ${status === s ? "bg-plum text-ivory" : "bg-blush text-plum"}`}>{LABEL[s]}</button>
        ))}
        <label className="sr-only" htmlFor="q">Search</label>
        <input id="q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name, phone or ref" className="min-h-11 flex-1 rounded-full border border-gold-light bg-white px-4" />
      </div>

      {error && <p role="alert" className="mb-4 rounded-xl bg-danger/10 p-3 text-danger">{error}</p>}
      {rows === null ? <p className="text-ink-muted">Loading…</p> : rows.length === 0 ? <p className="text-ink-muted">No bookings here.</p> : (
        <ul className="space-y-3">
          {rows.map((b) => (
            <li key={b.id} className="rounded-2xl border border-gold-light bg-white p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="font-semibold text-plum">{b.title} <span className="font-normal text-ink-muted">· {b.ref_code}</span></p>
                  <p className="text-sm">{b.customer_name} · <a className="underline" href={`tel:${b.customer_phone}`}>{b.customer_phone}</a>{b.event_date && <> · {formatDate(b.event_date)}</>}</p>
                  <p className="text-sm text-ink-muted">Total {formatRupees(b.total_paise)} · Paid {formatRupees(b.paid_paise)} · <strong>{LABEL[b.status] ?? b.status}</strong></p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {(b.status === "pending_approval" || b.status === "awaiting_payment") && <button onClick={() => act(b, "approve")} className={`${btn} bg-plum text-ivory`}>{b.status === "pending_approval" ? "Approve" : "Re-open hold"}</button>}
                  {(b.status === "pending_approval" || b.status === "awaiting_payment") && <button onClick={() => act(b, "reject")} className={`${btn} border border-danger text-danger`}>Reject</button>}
                  {["held", "awaiting_payment", "confirmed"].includes(b.status) && <button onClick={() => pay(b)} className={`${btn} bg-gold text-plum-dark`}>Record payment</button>}
                  {b.status === "confirmed" && <button onClick={() => act(b, "complete")} className={`${btn} bg-success text-ivory`}>Complete</button>}
                  {b.status === "confirmed" && <button onClick={() => act(b, "no-show")} className={`${btn} border border-plum text-plum`}>No-show</button>}
                  {["held", "pending_approval", "awaiting_payment", "confirmed"].includes(b.status) && <button onClick={() => act(b, "cancel")} className={`${btn} border border-danger text-danger`}>Cancel</button>}
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-6 text-sm text-ink-muted"><Link href="/" className="underline">Back to the site</Link></p>
    </div>
  );
}
