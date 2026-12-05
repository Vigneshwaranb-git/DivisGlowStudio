"use client";

import { useCallback, useEffect, useState } from "react";
import { adminCall, send } from "@/lib/admin-api";

type Status = { enabled: boolean; recovery_codes_left: number };
type Setup = { secret: string; otpauth_uri: string };

const field = "mt-1 block min-h-11 w-full max-w-xs rounded-xl border border-line bg-surface px-4";
const btn = "min-h-11 rounded-full px-5 text-sm font-semibold";

/** Two-factor sign-in (authenticator app). Any signed-in user manages their own. */
export function SecurityScreen() {
  const [status, setStatus] = useState<Status | null>(null);
  const [setup, setSetup] = useState<Setup | null>(null);
  const [codes, setCodes] = useState<string[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setStatus(await adminCall<Status>("/admin/auth/2fa"));
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const start = () =>
    run(async () => setSetup(await adminCall<Setup>("/admin/auth/2fa/setup", send("POST"))));

  const enable = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const code = String(new FormData(e.currentTarget).get("code"));
    return run(async () => {
      const r = await adminCall<{ recovery_codes: string[] }>("/admin/auth/2fa/enable", send("POST", { code }));
      setCodes(r.recovery_codes);
      setSetup(null);
      await load();
    });
  };

  const disable = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    return run(async () => {
      await adminCall("/admin/auth/2fa/disable", send("POST", { password: String(f.get("password")), code: String(f.get("code")) }));
      await load();
    });
  };

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="mb-2 text-3xl text-heading">Security</h1>
      <p className="mb-6 text-body-muted">
        Two-step sign-in asks for a 6-digit code from an authenticator app (Google Authenticator, Microsoft Authenticator, Authy, 1Password)
        after your password, so a stolen password alone cannot open the admin. Recommended for everyone, especially the owner.
      </p>
      {error && <p role="alert" className="mb-4 rounded-xl bg-danger/10 p-3 text-danger">{error}</p>}

      {codes && (
        <section aria-labelledby="rc" className="mb-6 rounded-2xl border border-gold bg-gold-light/30 p-5">
          <h2 id="rc" className="text-xl text-heading">Save your recovery codes</h2>
          <p className="mt-1 text-sm">Each code works once if you lose your phone. They are shown only now: keep them somewhere safe (not on the same phone).</p>
          <ul className="mt-3 grid grid-cols-2 gap-2 font-mono text-lg" aria-label="Recovery codes">
            {codes.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
          <div className="mt-4 flex flex-wrap gap-3">
            <button type="button" onClick={() => void navigator.clipboard?.writeText(codes.join("\n"))} className={`${btn} border border-gold text-heading`}>Copy</button>
            <button type="button" onClick={() => window.print()} className={`${btn} border border-gold text-heading`}>Print</button>
            <button type="button" onClick={() => setCodes(null)} className={`${btn} bg-gold text-plum-dark`}>I have saved them</button>
          </div>
        </section>
      )}

      {status === null ? (
        <p className="text-body-muted">Loading…</p>
      ) : status.enabled ? (
        <section aria-labelledby="on" className="rounded-2xl border border-line bg-surface p-5">
          <h2 id="on" className="text-xl text-heading">Two-step sign-in is on</h2>
          <p className="mt-1 text-sm text-body-muted">Recovery codes left: {status.recovery_codes_left}.</p>
          <form onSubmit={disable} className="mt-5 space-y-3">
            <h3 className="font-semibold">Turn it off</h3>
            <div>
              <label htmlFor="pw" className="text-sm font-semibold">Your password</label>
              <input id="pw" name="password" type="password" autoComplete="current-password" required className={field} />
            </div>
            <div>
              <label htmlFor="dc" className="text-sm font-semibold">Authenticator or recovery code</label>
              <input id="dc" name="code" autoComplete="one-time-code" required className={field} />
            </div>
            <button type="submit" disabled={busy} className={`${btn} bg-danger text-plum-dark disabled:opacity-60`}>Turn off two-step sign-in</button>
          </form>
        </section>
      ) : setup ? (
        <section aria-labelledby="set" className="rounded-2xl border border-line bg-surface p-5">
          <h2 id="set" className="text-xl text-heading">Set up your authenticator</h2>
          <ol className="mt-3 list-decimal space-y-3 pl-5">
            <li>
              In your authenticator app choose &ldquo;add account&rdquo; and enter this key (or on your phone,{" "}
              <a className="underline" href={setup.otpauth_uri}>open it in your authenticator</a>):
              <p className="mt-2 break-all rounded-xl bg-section p-3 font-mono text-lg tracking-wider" aria-label="Setup key">
                {setup.secret.match(/.{1,4}/g)?.join(" ")}
              </p>
            </li>
            <li>
              Type the 6-digit code it shows:
              <form onSubmit={enable} className="mt-2 flex flex-wrap items-end gap-3">
                <div>
                  <label htmlFor="ec" className="sr-only">6-digit code</label>
                  <input id="ec" name="code" inputMode="numeric" autoComplete="one-time-code" required minLength={6} maxLength={10} className={field} />
                </div>
                <button type="submit" disabled={busy} className={`${btn} bg-gold text-plum-dark disabled:opacity-60`}>Turn on</button>
              </form>
            </li>
          </ol>
        </section>
      ) : (
        <section className="rounded-2xl border border-line bg-surface p-5">
          <h2 className="text-xl text-heading">Two-step sign-in is off</h2>
          <button type="button" onClick={start} disabled={busy} className={`${btn} mt-3 bg-gold text-plum-dark disabled:opacity-60`}>Set up two-step sign-in</button>
        </section>
      )}
    </div>
  );
}
