"use client";

import { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { adminCall, uploadMedia } from "@/lib/admin-api";

export type Field = {
  name: string; // dotted paths build nested objects (e.g. "address.street")
  label: string;
  type?: "text" | "textarea" | "number" | "money" | "select" | "checkbox" | "datetime" | "date" | "lines" | "media" | "password" | "email";
  required?: boolean;
  options?: { value: string; label: string }[];
  help?: string;
  placeholder?: string;
  min?: number;
  max?: number;
};

type FormRequest = {
  kind: "form";
  title: string;
  description?: string;
  fields: Field[];
  initial?: Record<string, unknown>;
  submitLabel?: string;
  danger?: boolean;
  submit?: (values: Record<string, unknown>) => Promise<void>;
  resolve: (v: Record<string, unknown> | null) => void;
};
type ConfirmRequest = { kind: "confirm"; title: string; message: string; confirmLabel?: string; danger?: boolean; resolve: (v: boolean) => void };
type Request = FormRequest | ConfirmRequest;

type Api = {
  confirm: (o: { title: string; message: string; confirmLabel?: string; danger?: boolean }) => Promise<boolean>;
  /** Ask for a single text value (e.g. a reason). Returns null if cancelled. */
  prompt: (o: { title: string; label: string; required?: boolean; submitLabel?: string; danger?: boolean }) => Promise<string | null>;
  form: (o: Omit<FormRequest, "kind" | "resolve">) => Promise<Record<string, unknown> | null>;
};

const Ctx = createContext<Api | null>(null);
export const useDialogs = () => {
  const c = useContext(Ctx);
  if (!c) throw new Error("useDialogs must be used inside <DialogProvider>");
  return c;
};

const get = (obj: unknown, path: string): unknown => path.split(".").reduce<unknown>((o, k) => (o && typeof o === "object" ? (o as Record<string, unknown>)[k] : undefined), obj);
function set(obj: Record<string, unknown>, path: string, value: unknown) {
  const keys = path.split(".");
  let cur = obj;
  keys.slice(0, -1).forEach((k) => {
    cur = (cur[k] ??= {}) as Record<string, unknown>;
  });
  cur[keys[keys.length - 1]] = value;
}

/** Local datetime-local value -> ISO string with the studio's +05:30 offset (the API requires a timezone). */
export const toIso = (local: string) => (local ? `${local.length === 16 ? `${local}:00` : local}+05:30` : null);
export const fromIso = (iso?: string | null) => (iso ? new Date(new Date(iso).getTime() + 5.5 * 3600_000).toISOString().slice(0, 16) : "");

const inputCls = "mt-1 block min-h-11 w-full rounded-xl border border-line bg-surface px-3 py-2 text-body focus:border-gold";

export function DialogProvider({ children }: { children: React.ReactNode }) {
  const [req, setReq] = useState<Request | null>(null);
  const ref = useRef<HTMLDialogElement>(null);

  const confirm: Api["confirm"] = useCallback((o) => new Promise((resolve) => setReq({ kind: "confirm", ...o, resolve })), []);
  const form: Api["form"] = useCallback((o) => new Promise((resolve) => setReq({ kind: "form", ...o, resolve })), []);
  const prompt: Api["prompt"] = useCallback(
    async (o) => {
      const v = await form({ title: o.title, fields: [{ name: "value", label: o.label, type: "textarea", required: o.required }], submitLabel: o.submitLabel, danger: o.danger });
      return v ? String(v.value ?? "") : null;
    },
    [form],
  );

  useEffect(() => {
    const el = ref.current;
    if (req && el && !el.open) el.showModal();
  }, [req]);

  function finish(result: unknown) {
    if (!req) return;
    (req.resolve as (v: unknown) => void)(result);
    ref.current?.close();
    setReq(null);
  }

  return (
    <Ctx.Provider value={{ confirm, prompt, form }}>
      {children}
      <dialog
        ref={ref}
        aria-labelledby="dlg-title"
        onCancel={(e) => {
          e.preventDefault();
          finish(req?.kind === "confirm" ? false : null);
        }}
        className="m-auto w-[min(92vw,34rem)] rounded-2xl bg-page p-0 text-body shadow-2xl backdrop:bg-plum-dark/60"
      >
        {req?.kind === "confirm" && <ConfirmBody req={req} onDone={finish} />}
        {req?.kind === "form" && <FormBody key={req.title} req={req} onDone={finish} />}
      </dialog>
    </Ctx.Provider>
  );
}

function ConfirmBody({ req, onDone }: { req: ConfirmRequest; onDone: (v: boolean) => void }) {
  return (
    <div className="p-6">
      <h2 id="dlg-title" className="text-2xl text-heading">{req.title}</h2>
      <p className="mt-3 text-body-muted">{req.message}</p>
      <div className="mt-6 flex justify-end gap-3">
        <button type="button" onClick={() => onDone(false)} className="min-h-11 rounded-full border border-gold px-6 font-semibold text-heading">Cancel</button>
        <button type="button" autoFocus onClick={() => onDone(true)} className={`min-h-11 rounded-full px-6 font-semibold text-plum-dark ${req.danger ? "bg-danger" : "bg-gold"}`}>{req.confirmLabel ?? "Confirm"}</button>
      </div>
    </div>
  );
}

function FormBody({ req, onDone }: { req: FormRequest; onDone: (v: Record<string, unknown> | null) => void }) {
  const [values, setValues] = useState<Record<string, unknown>>(() => {
    const v: Record<string, unknown> = {};
    req.fields.forEach((f) => {
      const init = get(req.initial, f.name);
      set(v, f.name, f.type === "lines" && Array.isArray(init) ? init.join("\n") : f.type === "money" && typeof init === "number" ? String(init / 100) : f.type === "datetime" ? fromIso(init as string) : (init ?? (f.type === "checkbox" ? false : "")));
    });
    return v;
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [mediaOpts, setMediaOpts] = useState<{ value: string; label: string }[]>([]);
  const needsMedia = req.fields.some((f) => f.type === "media");

  useEffect(() => {
    if (!needsMedia) return;
    adminCall<{ id: string; url: string; alt_text: string | null }[]>("/admin/media?kind=image&limit=200")
      .then((m) => setMediaOpts(m.map((x) => ({ value: x.id, label: x.alt_text || x.url.split("/").slice(-1)[0] }))))
      .catch(() => {});
  }, [needsMedia]);

  function build(): Record<string, unknown> {
    const out: Record<string, unknown> = {};
    for (const f of req.fields) {
      const raw = get(values, f.name);
      let v: unknown = raw;
      if (f.type === "number") v = raw === "" ? null : Number(raw);
      else if (f.type === "money") v = raw === "" ? null : Math.round(Number(raw) * 100);
      else if (f.type === "lines") v = String(raw ?? "").split("\n").map((s) => s.trim()).filter(Boolean);
      else if (f.type === "datetime") v = toIso(String(raw ?? ""));
      else if (f.type === "select" || f.type === "media" || f.type === "text" || f.type === "textarea" || f.type === "email") v = raw === "" ? null : raw;
      set(out, f.name, v);
    }
    return out;
  }

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    const result = build();
    if (!req.submit) return onDone(result);
    setBusy(true);
    setError(null);
    try {
      await req.submit(result);
      onDone(result);
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="max-h-[90svh] overflow-y-auto p-6">
      <h2 id="dlg-title" className="text-2xl text-heading">{req.title}</h2>
      {req.description && <p className="mt-2 text-sm text-body-muted">{req.description}</p>}
      <div className="mt-4 space-y-4">
        {req.fields.map((f) => {
          const id = `f-${f.name}`;
          const val = get(values, f.name);
          const onChange = (v: unknown) => setValues((cur) => {
            const next = structuredClone(cur);
            set(next, f.name, v);
            return next;
          });
          const t = f.type ?? "text";
          return (
            <div key={f.name}>
              {t === "checkbox" ? (
                <label className="flex min-h-11 items-center gap-3 font-semibold"><input type="checkbox" className="size-5" checked={Boolean(val)} onChange={(e) => onChange(e.target.checked)} /> {f.label}</label>
              ) : (
                <>
                  <label htmlFor={id} className="font-semibold">{f.label}{f.required && " *"}</label>
                  {t === "textarea" || t === "lines" ? (
                    <textarea id={id} rows={t === "lines" ? 5 : 3} required={f.required} placeholder={f.placeholder} value={String(val ?? "")} onChange={(e) => onChange(e.target.value)} className={inputCls} />
                  ) : t === "select" ? (
                    <select id={id} required={f.required} value={String(val ?? "")} onChange={(e) => onChange(e.target.value)} className={inputCls}>
                      <option value="">{f.required ? "Select…" : "None"}</option>
                      {f.options?.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                    </select>
                  ) : t === "media" ? (
                    <div className="mt-1 flex flex-wrap items-center gap-2">
                      <select id={id} required={f.required} value={String(val ?? "")} onChange={(e) => onChange(e.target.value)} className={`${inputCls} mt-0 flex-1`}>
                        <option value="">{f.required ? "Choose an image…" : "None"}</option>
                        {mediaOpts.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
                      </select>
                      <label className="inline-flex min-h-11 cursor-pointer items-center rounded-full border border-gold px-4 text-sm font-semibold text-heading">
                        Upload new
                        <input type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" onChange={async (e) => {
                          const file = e.target.files?.[0];
                          if (!file) return;
                          setError(null);
                          try {
                            const m = await uploadMedia(file, file.name.replace(/\.[^.]+$/, ""));
                            setMediaOpts((o) => [{ value: m.id, label: m.alt_text || file.name }, ...o]);
                            onChange(m.id);
                          } catch (err) {
                            setError((err as Error).message);
                          }
                        }} />
                      </label>
                    </div>
                  ) : (
                    <input id={id} type={t === "money" || t === "number" ? "number" : t === "datetime" ? "datetime-local" : t === "date" ? "date" : t === "password" ? "password" : t === "email" ? "email" : "text"} step={t === "money" ? "0.01" : undefined} min={f.min} max={f.max} required={f.required} placeholder={f.placeholder} autoComplete={t === "password" ? "new-password" : "off"} value={String(val ?? "")} onChange={(e) => onChange(e.target.value)} className={inputCls} />
                  )}
                  {t === "money" && <p className="mt-1 text-xs text-body-muted">In rupees. Stored exactly in paise.</p>}
                  {f.help && <p className="mt-1 text-xs text-body-muted">{f.help}</p>}
                </>
              )}
            </div>
          );
        })}
      </div>
      {error && <p role="alert" className="mt-4 rounded-xl bg-danger/10 p-3 text-danger">{error}</p>}
      <div className="mt-6 flex justify-end gap-3">
        <button type="button" onClick={() => onDone(null)} className="min-h-11 rounded-full border border-gold px-6 font-semibold text-heading">Cancel</button>
        <button type="submit" disabled={busy} className={`min-h-11 rounded-full px-6 font-semibold text-plum-dark disabled:opacity-60 ${req.danger ? "bg-danger" : "bg-gold"}`}>{busy ? "Saving…" : (req.submitLabel ?? "Save")}</button>
      </div>
    </form>
  );
}
