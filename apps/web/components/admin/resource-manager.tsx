"use client";

import { useCallback, useEffect, useState } from "react";
import { useDialogs, type Field } from "./dialogs";
import { adminCall, send } from "@/lib/admin-api";

type Row = { id: string } & Record<string, unknown>;

export type Column<T> = { header: string; cell: (row: T) => React.ReactNode };

type Props<T extends Row> = {
  title: string;
  noun: string; // "service"
  path: string; // "/admin/services"
  columns: Column<T>[];
  fields: Field[] | ((row: T | null) => Field[]);
  /** Defaults used when creating. */
  defaults?: Record<string, unknown>;
  /** Method for updates: PATCH for partial APIs, PUT for full replacement. */
  updateMethod?: "PATCH" | "PUT";
  canDelete?: boolean;
  canCreate?: boolean;
  /** Where one row lives (defaults to `${path}/${id}`); batches are listed under a class but edited at /admin/batches/:id. */
  itemPath?: (row: T) => string;
  /** Reshape the form values before sending (e.g. drop unchanged password). */
  toPayload?: (values: Record<string, unknown>, existing: T | null) => Record<string, unknown>;
  /** Extra per-row buttons. */
  rowActions?: (row: T, reload: () => Promise<void>) => React.ReactNode;
  headerExtra?: React.ReactNode;
  emptyText?: string;
};

export function ResourceManager<T extends Row>({
  title, noun, path, columns, fields, defaults, updateMethod = "PATCH", canDelete = true, canCreate = true, itemPath, toPayload, rowActions, headerExtra, emptyText,
}: Props<T>) {
  const dialogs = useDialogs();
  const [rows, setRows] = useState<T[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setError(null);
      setRows(await adminCall<T[]>(path));
    } catch (e) {
      setError((e as Error).message);
    }
  }, [path]);
  useEffect(() => { void load(); }, [load]);

  async function edit(row: T | null) {
    const f = typeof fields === "function" ? fields(row) : fields;
    await dialogs.form({
      title: row ? `Edit ${noun}` : `New ${noun}`,
      fields: f,
      initial: row ?? defaults,
      submit: async (values) => {
        const body = toPayload ? toPayload(values, row) : values;
        await adminCall(row ? (itemPath ? itemPath(row) : `${path}/${row.id}`) : path, send(row ? updateMethod : "POST", body));
      },
    }).then((saved) => saved && load());
  }

  async function remove(row: T) {
    const ok = await dialogs.confirm({ title: `Delete this ${noun}?`, message: "This can't be undone. If it has been used you will be asked to deactivate it instead.", confirmLabel: "Delete", danger: true });
    if (!ok) return;
    try {
      await adminCall(itemPath ? itemPath(row) : `${path}/${row.id}`, send("DELETE"));
      await load();
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const btn = "min-h-11 rounded-full px-4 text-sm font-semibold";
  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl text-heading">{title}</h1>
        <div className="flex gap-2">
          {headerExtra}
          {canCreate && <button onClick={() => edit(null)} className={`${btn} bg-gold text-plum-dark`}>Add {noun}</button>}
        </div>
      </div>
      {error && <p role="alert" className="mb-4 rounded-xl bg-danger/10 p-3 text-danger">{error}</p>}
      {rows === null ? <p className="text-body-muted">Loading…</p> : rows.length === 0 ? <p className="text-body-muted">{emptyText ?? `No ${noun}s yet.`}</p> : (
        <div className="overflow-x-auto rounded-2xl border border-line bg-surface">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="bg-section text-heading">
              <tr>{columns.map((c) => <th key={c.header} className="px-4 py-3 font-semibold">{c.header}</th>)}<th className="px-4 py-3"><span className="sr-only">Actions</span></th></tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className="border-t border-line align-top">
                  {columns.map((c) => <td key={c.header} className="px-4 py-3">{c.cell(r)}</td>)}
                  <td className="whitespace-nowrap px-4 py-3 text-right">
                    {rowActions?.(r, load)}
                    <button onClick={() => edit(r)} className={`${btn} text-heading underline`}>Edit</button>
                    {canDelete && <button onClick={() => remove(r)} className={`${btn} text-danger underline`}>Delete</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export const Pill = ({ on, yes = "Live", no = "Hidden" }: { on: boolean; yes?: string; no?: string }) => (
  <span className={`rounded-full px-2 py-0.5 text-xs font-semibold ${on ? "bg-success/15 text-success" : "bg-white/10 text-body-muted"}`}>{on ? yes : no}</span>
);
