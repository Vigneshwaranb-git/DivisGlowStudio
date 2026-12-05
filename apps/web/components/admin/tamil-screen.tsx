"use client";

import { useCallback, useEffect, useState } from "react";
import { useDialogs, type Field } from "./dialogs";
import { adminCall, send } from "@/lib/admin-api";

type Entity = "service" | "class" | "faq";
type Row = { id: string; english: Record<string, string>; tamil: Record<string, string> };

const TABS: { entity: Entity; label: string; fields: { name: string; label: string; long?: boolean }[] }[] = [
  { entity: "service", label: "Services", fields: [{ name: "name", label: "Name" }, { name: "short_desc", label: "Short description", long: true }] },
  { entity: "class", label: "Classes", fields: [{ name: "name", label: "Name" }, { name: "summary", label: "Summary", long: true }] },
  { entity: "faq", label: "FAQs", fields: [{ name: "question", label: "Question" }, { name: "answer_md", label: "Answer", long: true }] },
];

/** Type the Tamil for services, classes and FAQs. Anything left empty shows in English on the Tamil pages. */
export function TamilTextScreen() {
  const dialogs = useDialogs();
  const [tab, setTab] = useState<Entity>("service");
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const cfg = TABS.find((t) => t.entity === tab)!;

  const load = useCallback(async () => {
    setRows(null);
    setError(null);
    try {
      setRows(await adminCall<Row[]>(`/admin/translations/${tab}`));
    } catch (e) {
      setError((e as Error).message);
    }
  }, [tab]);
  useEffect(() => {
    void load();
  }, [load]);

  async function edit(r: Row) {
    const fields: Field[] = cfg.fields.map((f) => ({ name: f.name, label: `${f.label} in Tamil`, type: f.long ? "textarea" : "text", help: `English: ${r.english[f.name] || "(empty)"}` }));
    const saved = await dialogs.form({
      title: `Tamil text: ${r.english[cfg.fields[0].name]}`,
      description: "Write it in Tamil script. Leave a box empty to show the English instead.",
      fields,
      initial: r.tamil,
      submit: async (v) => {
        await adminCall(`/admin/translations/${tab}/${r.id}`, send("PUT", { fields: Object.fromEntries(cfg.fields.map((f) => [f.name, String(v[f.name] ?? "")])) }));
      },
    });
    if (saved) await load();
  }

  return (
    <div className="mx-auto max-w-4xl">
      <h1 className="mb-2 text-3xl text-heading">Tamil text</h1>
      <p className="mb-6 text-body-muted">Tamil wording for the pages under /ta. The fixed wording of the site (buttons, headings) is reviewed in <code>docs/TAMIL_COPY_REVIEW.md</code>.</p>
      <div role="tablist" aria-label="What to translate" className="mb-4 flex gap-2">
        {TABS.map((t) => (
          <button key={t.entity} role="tab" type="button" aria-selected={tab === t.entity} onClick={() => setTab(t.entity)} className={`min-h-11 rounded-full px-5 text-sm font-semibold ${tab === t.entity ? "bg-gold text-plum-dark" : "border border-gold text-heading"}`}>
            {t.label}
          </button>
        ))}
      </div>
      {error && <p role="alert" className="mb-4 rounded-xl bg-danger/10 p-3 text-danger">{error}</p>}
      {rows === null ? (
        <p className="text-body-muted">Loading…</p>
      ) : rows.length === 0 ? (
        <p className="text-body-muted">Nothing here yet.</p>
      ) : (
        <ul className="space-y-3">
          {rows.map((r) => {
            const done = cfg.fields.filter((f) => r.tamil[f.name]).length;
            return (
              <li key={r.id} className="flex items-center justify-between gap-3 rounded-2xl border border-line bg-surface p-4">
                <div>
                  <p className="font-semibold">{r.english[cfg.fields[0].name]}</p>
                  <p lang="ta" className="text-sm text-body-muted">{r.tamil[cfg.fields[0].name] || "—"}</p>
                  <p className="text-xs text-body-muted">{done} of {cfg.fields.length} filled</p>
                </div>
                <button type="button" onClick={() => edit(r)} className="min-h-11 rounded-full bg-gold px-5 text-sm font-semibold text-plum-dark">Edit Tamil</button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
