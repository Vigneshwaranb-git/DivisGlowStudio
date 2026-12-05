"use client";

import { useCallback, useEffect, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
type Course = { class_id: string; name: string; lessons: { id: string; title: string; description: string | null; has_video: boolean }[] };

async function call<T>(path: string, init?: RequestInit): Promise<{ status: number; data: T | null }> {
  const res = await fetch(`${API}/student${path}`, { credentials: "include", ...init });
  return { status: res.status, data: res.status === 204 || !res.ok ? null : ((await res.json()) as T) };
}

const field = "mt-1 block min-h-11 w-full rounded-xl border border-line bg-surface px-4";

/** Student area: sign in with the booking reference and phone number, then watch the lessons of your classes. */
export function LearnApp() {
  const [name, setName] = useState<string | null | undefined>(undefined); // undefined = checking
  const [courses, setCourses] = useState<Course[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [playing, setPlaying] = useState<{ title: string; url: string } | null>(null);

  const load = useCallback(async () => {
    const me = await call<{ name: string }>("/me");
    if (me.status !== 200 || !me.data) return setName(null);
    setName(me.data.name);
    setCourses((await call<Course[]>("/classes")).data ?? []);
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  async function signIn(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setBusy(true);
    setError(null);
    const r = await call<{ name: string }>("/login", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ ref_code: f.get("ref"), phone: f.get("phone") }) });
    setBusy(false);
    if (r.status === 200) return void load();
    setError(r.status === 429 ? "Too many tries. Please wait a minute." : r.status === 422 ? "Please check the phone number." : "We could not find a confirmed class booking with those details.");
  }

  async function watch(id: string, title: string) {
    setError(null);
    const r = await call<{ url: string }>(`/lessons/${id}/video`);
    if (r.status === 200 && r.data) setPlaying({ title, url: r.data.url });
    else if (r.status === 401) setName(null);
    else setError("This video is not available right now.");
  }

  async function signOut() {
    await call("/logout", { method: "POST" });
    setPlaying(null);
    setName(null);
  }

  if (name === undefined) return <p className="text-center text-body-muted">Loading…</p>;

  if (name === null) {
    return (
      <form onSubmit={signIn} className="mx-auto max-w-sm space-y-4 rounded-2xl bg-surface p-6">
        <p className="text-sm text-body-muted">Sign in with the reference from your class booking confirmation and the phone number you booked with.</p>
        <div>
          <label htmlFor="ref" className="font-semibold">Booking reference</label>
          <input id="ref" name="ref" required autoCapitalize="characters" autoComplete="off" placeholder="DGS-XXXXXX" className={field} />
        </div>
        <div>
          <label htmlFor="phone" className="font-semibold">Phone number</label>
          <input id="phone" name="phone" type="tel" inputMode="tel" autoComplete="tel" required className={field} />
        </div>
        {error && <p role="alert" className="text-danger">{error}</p>}
        <button type="submit" disabled={busy} className="min-h-11 w-full rounded-full bg-gold font-semibold text-plum-dark disabled:opacity-60">{busy ? "Checking…" : "Sign in"}</button>
      </form>
    );
  }

  return (
    <div className="mx-auto max-w-3xl">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <p className="text-lg">Welcome, <strong>{name}</strong></p>
        <button type="button" onClick={signOut} className="min-h-11 rounded-full border border-gold px-5 text-sm font-semibold text-heading">Sign out</button>
      </div>
      {error && <p role="alert" className="mb-4 rounded-xl bg-danger/10 p-3 text-danger">{error}</p>}
      {playing && (
        <section aria-label={playing.title} className="mb-8">
          <h2 className="mb-2 text-2xl text-heading">{playing.title}</h2>
          <video key={playing.url} src={playing.url} controls controlsList="nodownload" playsInline autoPlay className="w-full rounded-2xl bg-black" />
        </section>
      )}
      {courses.length === 0 ? (
        <p className="text-body-muted">No class videos yet. Lessons appear here once they are added to your class.</p>
      ) : (
        courses.map((c) => (
          <section key={c.class_id} className="mb-8">
            <h2 className="mb-3 text-2xl text-heading">{c.name}</h2>
            {c.lessons.length === 0 ? (
              <p className="text-body-muted">Lessons for this class are coming soon.</p>
            ) : (
              <ul className="space-y-3">
                {c.lessons.map((l) => (
                  <li key={l.id} className="flex items-center justify-between gap-3 rounded-2xl border border-line bg-surface p-4">
                    <div>
                      <p className="font-semibold">{l.title}</p>
                      {l.description && <p className="text-sm text-body-muted">{l.description}</p>}
                    </div>
                    {l.has_video && <button type="button" onClick={() => watch(l.id, l.title)} className="min-h-11 shrink-0 rounded-full bg-gold px-5 text-sm font-semibold text-plum-dark">Watch</button>}
                  </li>
                ))}
              </ul>
            )}
          </section>
        ))
      )}
    </div>
  );
}
