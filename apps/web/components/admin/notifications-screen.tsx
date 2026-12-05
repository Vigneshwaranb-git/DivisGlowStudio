"use client";

import { useCallback, useEffect, useState } from "react";
import { useDialogs } from "./dialogs";
import { adminCall, send } from "@/lib/admin-api";
import { formatDateTime } from "@/lib/format";

type N = {
  id: string; channel: string; template: string; to_address: string; status: string; attempts: number;
  provider: string | null; error: string | null; sent_at: string | null; next_attempt_at: string | null;
  created_at: string; preview: string | null;
};

const STATUSES = ["", "queued", "retry", "sent", "failed", "skipped"];
const TONE: Record<string, string> = { sent: "bg-success/15 text-success", failed: "bg-danger/15 text-danger", skipped: "bg-white/10 text-body-muted", retry: "bg-gold-light/60 text-plum-dark", queued: "bg-section text-heading", sending: "bg-section text-heading" };

export function NotificationsScreen() {
  const dialogs = useDialogs();
  const [status, setStatus] = useState("");
  const [rows, setRows] = useState<N[] | null>(null);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setError(null);
      const [list, summary] = await Promise.all([
        adminCall<N[]>(`/admin/notifications${status ? `?status=${status}` : ""}`),
        adminCall<Record<string, number>>("/admin/notifications/summary"),
      ]);
      setRows(list);
      setCounts(summary);
    } catch (e) {
      setError((e as Error).message);
    }
  }, [status]);
  useEffect(() => { void load(); }, [load]);

  const btn = "min-h-11 rounded-full px-4 text-sm font-semibold";
  async function dispatchNow() {
    try {
      const r = await adminCall<{ sent: number; retried: number; failed: number }>("/admin/notifications/dispatch", send("POST"));
      await dialogs.confirm({ title: "Sent", message: `${r.sent} sent, ${r.retried} will retry, ${r.failed} failed.`, confirmLabel: "OK" });
      await load();
    } catch (e) { setError((e as Error).message); }
  }
  async function retry(n: N) {
    try { await adminCall(`/admin/notifications/${n.id}/retry`, send("POST")); await load(); } catch (e) { setError((e as Error).message); }
  }

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl text-heading">Notifications</h1>
        <button onClick={dispatchNow} className={`${btn} bg-gold text-plum-dark`}>Send what&apos;s due now</button>
      </div>
      <p className="mb-4 text-sm text-body-muted">Until a WhatsApp and email provider is connected, messages are written to the log and shown here as a preview; nothing is sent to customers.</p>
      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Filter by status">
        {STATUSES.map((s) => (
          <button key={s || "all"} aria-pressed={status === s} onClick={() => setStatus(s)} className={`${btn} ${status === s ? "bg-gold text-plum-dark" : "bg-section text-heading"}`}>
            {s || "All"}{s && counts[s] ? ` (${counts[s]})` : ""}
          </button>
        ))}
      </div>
      {error && <p role="alert" className="mb-4 rounded-xl bg-danger/10 p-3 text-danger">{error}</p>}
      {rows === null ? <p className="text-body-muted">Loading…</p> : rows.length === 0 ? <p className="text-body-muted">Nothing here yet.</p> : (
        <ul className="space-y-2">
          {rows.map((n) => (
            <li key={n.id} className="rounded-2xl border border-line bg-surface p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="font-semibold text-heading">{n.template.replaceAll("_", " ")} <span className="font-normal text-body-muted">· {n.channel} · {n.to_address}</span></p>
                  <p className="text-xs text-body-muted">{formatDateTime(n.created_at)}{n.provider ? ` · ${n.provider}` : ""}{n.attempts ? ` · ${n.attempts} attempt(s)` : ""}{n.status === "retry" && n.next_attempt_at ? ` · next try ${formatDateTime(n.next_attempt_at)}` : ""}</p>
                  {n.error && <p className="mt-1 text-sm text-danger">{n.error}</p>}
                  {n.preview && <details className="mt-1 text-sm"><summary className="cursor-pointer text-heading underline">Preview</summary><pre className="mt-1 whitespace-pre-wrap font-sans text-body-muted">{n.preview}</pre></details>}
                </div>
                <div className="flex items-center gap-2">
                  <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${TONE[n.status] ?? ""}`}>{n.status}</span>
                  {n.status === "failed" && <button onClick={() => retry(n)} className={`${btn} border border-gold text-heading`}>Retry</button>}
                </div>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
