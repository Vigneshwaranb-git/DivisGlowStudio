"use client";

import { useCallback, useEffect, useState } from "react";
import { adminCall } from "@/lib/admin-api";
import { formatRupees } from "@/lib/format";

type Row = { source: string; enquiries: number; bookings: number; confirmed: number; revenue_paise: number };
type Sources = { date_from: string; date_to: string; rows: Row[] };
type Funnel = { enquiries: number; bookings_started: number; confirmed: number; completed: number; cancelled: number };

const RANGES = [
  { days: 30, label: "Last 30 days" },
  { days: 90, label: "Last 90 days" },
  { days: 365, label: "Last 12 months" },
];

const iso = (d: Date) => d.toISOString().slice(0, 10);

/** Where bookings and revenue come from (UTM / referrer captured on the site) and how far visitors get. */
export function ReportsScreen() {
  const [days, setDays] = useState(90);
  const [sources, setSources] = useState<Sources | null>(null);
  const [funnel, setFunnel] = useState<Funnel | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setError(null);
      const to = new Date();
      const from = new Date(Date.now() - (days - 1) * 86_400_000);
      const q = `?from=${iso(from)}&to=${iso(to)}`;
      const [s, f] = await Promise.all([adminCall<Sources>(`/admin/reports/sources${q}`), adminCall<Funnel>(`/admin/reports/funnel${q}`)]);
      setSources(s);
      setFunnel(f);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [days]);
  useEffect(() => {
    void load();
  }, [load]);

  const pct = (a: number, b: number) => (b > 0 ? `${Math.round((a / b) * 100)}%` : "–");
  const btn = "min-h-11 rounded-full px-4 text-sm font-semibold";
  const th = "px-3 py-2 text-left text-xs font-semibold uppercase tracking-wide text-ink-muted";
  const td = "px-3 py-2";

  return (
    <div className="mx-auto max-w-6xl">
      <h1 className="mb-2 text-3xl text-plum">Reports</h1>
      <p className="mb-4 text-sm text-ink-muted">
        Source is the campaign (UTM) or website the visitor arrived from; “direct” means we have no source. Visitors who decline cookies are
        still counted by source, but only with the details they type in.
      </p>
      <div className="mb-6 flex flex-wrap gap-2" role="group" aria-label="Date range">
        {RANGES.map((r) => (
          <button key={r.days} aria-pressed={days === r.days} onClick={() => setDays(r.days)} className={`${btn} ${days === r.days ? "bg-plum text-ivory" : "bg-blush text-plum"}`}>
            {r.label}
          </button>
        ))}
      </div>
      {error && (
        <p role="alert" className="mb-4 rounded-xl bg-danger/10 p-3 text-danger">
          {error}
        </p>
      )}

      <h2 className="mb-3 text-2xl text-plum">Booking funnel</h2>
      {funnel === null ? (
        <p className="mb-8 text-ink-muted">Loading…</p>
      ) : (
        <dl className="mb-8 grid grid-cols-2 gap-3 md:grid-cols-5">
          {[
            ["Enquiries", funnel.enquiries, ""],
            ["Bookings started", funnel.bookings_started, ""],
            ["Confirmed", funnel.confirmed, `${pct(funnel.confirmed, funnel.bookings_started)} of started`],
            ["Completed", funnel.completed, `${pct(funnel.completed, funnel.confirmed)} of confirmed`],
            ["Cancelled", funnel.cancelled, `${pct(funnel.cancelled, funnel.bookings_started)} of started`],
          ].map(([k, v, sub]) => (
            <div key={String(k)} className="rounded-2xl border border-gold-light bg-white p-4">
              <dt className="text-sm text-ink-muted">{k}</dt>
              <dd className="font-sans text-2xl font-bold tabular-nums text-plum">{v}</dd>
              {sub && <p className="text-xs text-ink-muted">{sub}</p>}
            </div>
          ))}
        </dl>
      )}

      <h2 className="mb-3 text-2xl text-plum">By source</h2>
      {sources === null ? (
        <p className="text-ink-muted">Loading…</p>
      ) : sources.rows.length === 0 ? (
        <p className="text-ink-muted">No enquiries or bookings in this period yet.</p>
      ) : (
        <div className="overflow-x-auto rounded-2xl border border-gold-light bg-white">
          <table className="w-full text-sm">
            <caption className="sr-only">Enquiries, bookings and revenue by source</caption>
            <thead>
              <tr className="border-b border-gold-light">
                <th scope="col" className={th}>Source</th>
                <th scope="col" className={`${th} text-right`}>Enquiries</th>
                <th scope="col" className={`${th} text-right`}>Bookings</th>
                <th scope="col" className={`${th} text-right`}>Confirmed</th>
                <th scope="col" className={`${th} text-right`}>Revenue received</th>
              </tr>
            </thead>
            <tbody>
              {sources.rows.map((r) => (
                <tr key={r.source} className="border-b border-gold-light/50 last:border-0">
                  <th scope="row" className={`${td} text-left font-semibold text-plum`}>{r.source}</th>
                  <td className={`${td} text-right tabular-nums`}>{r.enquiries}</td>
                  <td className={`${td} text-right tabular-nums`}>{r.bookings}</td>
                  <td className={`${td} text-right tabular-nums`}>{r.confirmed}</td>
                  <td className={`${td} text-right font-semibold tabular-nums`}>{formatRupees(r.revenue_paise)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
