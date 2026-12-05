"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useRef, useState } from "react";
import { adminLogin, adminLogin2fa } from "@/lib/admin-api";

const field = "mt-1 block min-h-11 w-full rounded-xl border border-line bg-surface px-4";

export function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [mfaToken, setMfaToken] = useState<string | null>(null);
  const codeRef = useRef<HTMLInputElement>(null);

  function done() {
    const next = params.get("next");
    router.replace(next && next.startsWith("/admin") ? next : "/admin");
  }

  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true);
    setError(null);
    try {
      if (mfaToken) {
        await adminLogin2fa(mfaToken, String(f.get("code")));
        done();
        return;
      }
      const r = await adminLogin(String(f.get("email")), String(f.get("password")));
      if (r.mfa_required && r.mfa_token) {
        setMfaToken(r.mfa_token);
        setTimeout(() => codeRef.current?.focus(), 0);
      } else done();
    } catch (err) {
      const raw = (err as Error).message;
      const msg = raw.includes("(429)") ? "Too many attempts. Please wait a minute and try again." : raw;
      setError(msg === "Invalid credentials" ? "Wrong email or password." : msg === "Sign in again" ? "That took too long. Please sign in again." : msg);
      if (msg === "Sign in again") setMfaToken(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="mx-auto max-w-sm space-y-5 rounded-2xl bg-surface p-6">
      {mfaToken ? (
        <div>
          <label htmlFor="code" className="font-semibold">Authenticator code</label>
          <p id="code-help" className="mt-1 text-sm text-body-muted">
            Open your authenticator app and enter the 6-digit code for Divi&apos;s Glow Studio. Lost your phone? Enter one of your recovery codes instead.
          </p>
          <input
            id="code"
            name="code"
            ref={codeRef}
            inputMode="text"
            autoComplete="one-time-code"
            required
            aria-describedby="code-help"
            className={field}
          />
        </div>
      ) : (
        <>
          <div>
            <label htmlFor="email" className="font-semibold">Email</label>
            <input id="email" name="email" type="email" autoComplete="username" required className={field} />
          </div>
          <div>
            <label htmlFor="password" className="font-semibold">Password</label>
            <input id="password" name="password" type="password" autoComplete="current-password" required className={field} />
          </div>
        </>
      )}
      {error && <p role="alert" className="text-danger">{error}</p>}
      <button type="submit" disabled={busy} className="min-h-11 w-full rounded-full bg-gold font-semibold text-plum-dark disabled:opacity-60">
        {busy ? "Signing in…" : mfaToken ? "Verify" : "Sign in"}
      </button>
      {mfaToken && (
        <button type="button" onClick={() => { setMfaToken(null); setError(null); }} className="min-h-11 w-full text-sm underline">
          Back
        </button>
      )}
    </form>
  );
}
