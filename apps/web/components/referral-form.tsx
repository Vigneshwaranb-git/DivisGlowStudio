"use client";

import { useState } from "react";


/** A returning customer asks for the code to share with friends. */
export function ReferralForm() {
  const [result, setResult] = useState<{ code: string; friend_percent: number } | null>(null);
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
      if (r.status === 404) throw new Error("We could not find a confirmed booking for that number yet. Referral codes are for returning customers.");
      if (!r.ok) throw new Error("Please check the phone number.");
      setResult(await r.json());
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (result) {
    return (
      <div className="rounded-2xl border border-gold bg-white p-6 text-center" role="status">
        <p>Your code to share:</p>
        <p className="my-3 text-4xl font-semibold tracking-widest text-plum">{result.code}</p>
        <p>Friends get {result.friend_percent}% off when they enter it while booking. We will thank you with a credit once their booking is confirmed.</p>
      </div>
    );
  }
  return (
    <form onSubmit={onSubmit} className="mx-auto max-w-sm space-y-4 rounded-2xl bg-white p-6">
      <div>
        <label htmlFor="ref-phone" className="font-semibold">Phone number you booked with</label>
        <input id="ref-phone" name="phone" type="tel" inputMode="tel" autoComplete="tel" required className="mt-1 block min-h-11 w-full rounded-xl border border-gold-light bg-white px-4" />
      </div>
      {error && <p role="alert" className="text-danger">{error}</p>}
      <button type="submit" disabled={busy} className="min-h-11 w-full rounded-full bg-plum font-semibold text-ivory disabled:opacity-60">{busy ? "Checking…" : "Get my code"}</button>
    </form>
  );
}
