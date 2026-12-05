"use client";

import { useCallback, useEffect, useState } from "react";
import { useDialogs } from "./dialogs";
import { adminCall, send } from "@/lib/admin-api";
import { formatDateTime } from "@/lib/format";

type Key = { id: string; name: string; key_prefix: string; scopes: string[]; is_active: boolean; last_used_at: string | null };
type Draft = { id: string; kind: string; url: string; alt_text: string | null };

const PRESETS: Record<string, { label: string; scopes: string[] }> = {
  voice: { label: "Voice booking agent", scopes: ["catalogue:read", "availability:read", "bookings:create"] },
  video: { label: "Video-ad agent", scopes: ["catalogue:read", "promotions:read", "media:write"] },
  readonly: { label: "Read-only (catalogue and offers)", scopes: ["catalogue:read", "availability:read", "promotions:read"] },
};
const btn = "min-h-11 rounded-full px-5 text-sm font-semibold";

/** Keys for the voice and video-ad agents (/agent/v1), and the drafts those agents upload. */
export function AgentScreen() {
  const dialogs = useDialogs();
  const [keys, setKeys] = useState<Key[] | null>(null);
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setKeys(await adminCall<Key[]>("/admin/api-keys"));
      const media = await adminCall<(Draft & { status: string })[]>("/admin/media?limit=200");
      setDrafts(media.filter((m) => m.status === "draft"));
    } catch (e) {
      setError((e as Error).message);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  async function create() {
    let secret = "";
    const saved = await dialogs.form({
      title: "New agent key",
      description: "Pick what the agent may do. The key is shown once, so copy it straight away.",
      submitLabel: "Create key",
      initial: { preset: "voice" },
      fields: [
        { name: "name", label: "Name", required: true, help: "e.g. Voice agent (Exotel)" },
        { name: "preset", label: "Permissions", type: "select", required: true, options: Object.entries(PRESETS).map(([value, p]) => ({ value, label: `${p.label}: ${p.scopes.join(", ")}` })) },
      ],
      submit: async (v) => {
        const r = await adminCall<{ key: string }>("/admin/api-keys", send("POST", { name: v.name, scopes: PRESETS[String(v.preset)].scopes }));
        secret = r.key;
      },
    });
    if (saved && secret) {
      await dialogs.confirm({ title: "Copy your key now", message: `${secret}\n\nIt will not be shown again. Send it to the agent as "Authorization: Bearer <key>".`, confirmLabel: "I have copied it" });
    }
    await load();
  }

  async function revoke(k: Key) {
    if (!(await dialogs.confirm({ title: `Revoke "${k.name}"?`, message: "The agent using this key stops working immediately.", confirmLabel: "Revoke", danger: true }))) return;
    await adminCall(`/admin/api-keys/${k.id}/revoke`, send("POST"));
    await load();
  }

  async function approve(d: Draft) {
    await adminCall(`/admin/media/${d.id}/approve`, send("POST"));
    await load();
  }
  async function discard(d: Draft) {
    if (!(await dialogs.confirm({ title: "Delete this upload?", message: "It will be removed for good.", confirmLabel: "Delete", danger: true }))) return;
    await adminCall(`/admin/media/${d.id}`, send("DELETE"));
    await load();
  }

  return (
    <div className="mx-auto max-w-4xl">
      <h1 className="mb-2 text-3xl text-heading">Agents</h1>
      <p className="mb-6 text-body-muted">
        Keys let a voice agent book calls and a video-ad agent read offers and upload drafts. Documentation: <code>/docs</code> on the API, under &ldquo;agent&rdquo;.
      </p>
      {error && <p role="alert" className="mb-4 rounded-xl bg-danger/10 p-3 text-danger">{error}</p>}
      <button type="button" onClick={create} className={`${btn} mb-4 bg-gold text-plum-dark`}>Add agent key</button>
      {keys === null ? (
        <p className="text-body-muted">Loading…</p>
      ) : keys.length === 0 ? (
        <p className="text-body-muted">No agent keys yet.</p>
      ) : (
        <table className="w-full text-left">
          <caption className="sr-only">Agent keys</caption>
          <thead>
            <tr><th className="p-2">Name</th><th className="p-2">Key</th><th className="p-2">Can do</th><th className="p-2">Last used</th><th className="p-2"><span className="sr-only">Actions</span></th></tr>
          </thead>
          <tbody>
            {keys.map((k) => (
              <tr key={k.id} className="border-t border-line">
                <td className="p-2">{k.name}{!k.is_active && " (revoked)"}</td>
                <td className="p-2 font-mono text-sm">{k.key_prefix}…</td>
                <td className="p-2 text-sm">{k.scopes.join(", ")}</td>
                <td className="p-2 text-sm">{k.last_used_at ? formatDateTime(k.last_used_at) : "Never"}</td>
                <td className="p-2">{k.is_active && <button type="button" onClick={() => revoke(k)} className={`${btn} border border-danger text-danger`}>Revoke</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h2 className="mb-2 mt-10 text-2xl text-heading">Uploads waiting for approval</h2>
      {drafts.length === 0 ? (
        <p className="text-body-muted">Nothing waiting.</p>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2">
          {drafts.map((d) => (
            <li key={d.id} className="rounded-2xl border border-line bg-surface p-3">
              {d.kind === "video" ? (
                <video src={d.url} controls className="w-full rounded-xl" />
              ) : (
                // eslint-disable-next-line @next/next/no-img-element
                <img src={d.url} alt={d.alt_text ?? "Agent upload"} className="w-full rounded-xl" />
              )}
              <div className="mt-3 flex gap-3">
                <button type="button" onClick={() => approve(d)} className={`${btn} bg-gold text-plum-dark`}>Approve</button>
                <button type="button" onClick={() => discard(d)} className={`${btn} border border-danger text-danger`}>Delete</button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
