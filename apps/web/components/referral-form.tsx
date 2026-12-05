"use client";

import { useState } from "react";


/** A returning customer asks for the code to share with friends. */
export function ReferralForm() {
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const phone = String(new FormData(e.currentTarget).get("phone"));
    setBusy(true);
    setError(null);
    try {
      const r = await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1"}/referrals/code`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ phone }) });
      if (r.status === 429) throw new Error("Too many tries. Please wait a minute.");
      if (!r.ok) throw new Error("Please check the phone number.");
      setSent(true);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (sent) {
    return (
      <div className="rounded-2xl border border-gold bg-surface p-6 text-center" role="status">
        <p className="text-lg">If that number has a confirmed booking with us, we have sent your referral code to it by WhatsApp or email.</p>
        <p className="mt-3 text-sm text-body-muted">Nothing arrived? WhatsApp is only used if you agreed to it when booking. Message us and we will help.</p>
      </div>
    );
  }
  return (
    <form onSubmit={onSubmit} className="mx-auto max-w-sm space-y-4 rounded-2xl bg-surface p-6">
      <div>
        <label htmlFor="ref-phone" className="font-semibold">Phone number you booked with</label>
        <input id="ref-phone" name="phone" type="tel" inputMode="tel" autoComplete="tel" required className="mt-1 block min-h-11 w-full rounded-xl border border-line bg-surface px-4" />
      </div>
      {error && <p role="alert" className="text-danger">{error}</p>}
      <button type="submit" disabled={busy} className="min-h-11 w-full rounded-full bg-gold font-semibold text-plum-dark disabled:opacity-60">{busy ? "Sending…" : "Send me my code"}</button>
    </form>
  );
}
