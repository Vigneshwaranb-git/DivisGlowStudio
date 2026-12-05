"use client";

import { track } from "@/lib/analytics";
import { getTracking } from "@/lib/attribution";
import { useCallback, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Turnstile } from "./turnstile";

const schema = z.object({
  name: z.string().trim().min(2, "Please enter your name").max(160),
  phone: z
    .string()
    .transform((v) => v.replace(/\D/g, "").replace(/^(91|0)(?=\d{10}$)/, ""))
    .refine((v) => /^[6-9]\d{9}$/.test(v), "Enter a valid 10-digit mobile number"),
  email: z.union([z.literal(""), z.string().email("Enter a valid email")]),
  service_interest: z.string().max(120).optional(),
  event_date: z
    .string()
    .optional()
    .refine((v) => !v || v >= new Date().toISOString().slice(0, 10), "Date cannot be in the past"),
  message: z.string().max(2000, "Message is too long").optional(),
  website: z.string().optional(), // honeypot
});

type FormIn = z.input<typeof schema>;
type FormOut = z.output<typeof schema>;

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

const field =
  "mt-1 block min-h-11 w-full rounded-xl border border-line bg-surface px-4 py-2 text-body focus:border-gold";

export function EnquiryForm() {
  const [token, setToken] = useState<string | null>(null);
  const [state, setState] = useState<"idle" | "sent" | "error">("idle");
  const [serverError, setServerError] = useState("");
  const onToken = useCallback((t: string | null) => setToken(t), []);
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<FormIn, unknown, FormOut>({ resolver: zodResolver(schema) });

  async function onSubmit(v: FormOut) {
    setState("idle");
    const eventId = crypto.randomUUID(); // shared with the server-side Lead event so Meta counts it once
    try {
      const res = await fetch(`${API}/enquiries`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          ...v,
          email: v.email || null,
          event_date: v.event_date || null,
          service_interest: v.service_interest || null,
          message: v.message || null,
          website: v.website || null,
          turnstile_token: token,
          tracking: getTracking(eventId),
        }),
      });
      if (res.status === 429) throw new Error("Too many attempts. Please wait a minute and try again.");
      if (!res.ok) throw new Error("Something went wrong. Please try again or message us on WhatsApp.");
      track("enquiry_submitted", { item_name: v.service_interest || undefined }, eventId);
      reset();
      setState("sent");
    } catch (e) {
      setServerError(e instanceof Error ? e.message : "Network error. Please try again.");
      setState("error");
    }
  }

  if (state === "sent") {
    return (
      <div role="status" className="rounded-2xl bg-surface p-8 text-center">
        <h2 className="text-2xl text-heading">Thank you!</h2>
        <p className="mt-2 text-body-muted">We&apos;ve received your enquiry and will get back to you soon.</p>
      </div>
    );
  }

  const err = (m?: string) => m && <p className="mt-1 text-sm text-danger" role="alert">{m}</p>;

  return (
    <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-5 rounded-2xl bg-surface p-6 md:p-8">
      <div>
        <label htmlFor="name" className="font-semibold">Name *</label>
        <input id="name" autoComplete="name" className={field} aria-invalid={!!errors.name} {...register("name")} />
        {err(errors.name?.message)}
      </div>
      <div>
        <label htmlFor="phone" className="font-semibold">Mobile number *</label>
        <input id="phone" type="tel" inputMode="tel" autoComplete="tel" className={field} aria-invalid={!!errors.phone} {...register("phone")} />
        {err(errors.phone?.message)}
      </div>
      <div>
        <label htmlFor="email" className="font-semibold">Email</label>
        <input id="email" type="email" autoComplete="email" className={field} aria-invalid={!!errors.email} {...register("email")} />
        {err(errors.email?.message)}
      </div>
      <div className="grid gap-5 sm:grid-cols-2">
        <div>
          <label htmlFor="service_interest" className="font-semibold">Interested in</label>
          <select id="service_interest" className={field} {...register("service_interest")}>
            <option value="">Select…</option>
            <option>Bridal makeup</option>
            <option>Party / occasion makeup</option>
            <option>Saree draping</option>
            <option>Saree pleating class</option>
          </select>
        </div>
        <div>
          <label htmlFor="event_date" className="font-semibold">Event date</label>
          <input id="event_date" type="date" className={field} aria-invalid={!!errors.event_date} {...register("event_date")} />
          {err(errors.event_date?.message)}
        </div>
      </div>
      <div>
        <label htmlFor="message" className="font-semibold">Message</label>
        <textarea id="message" rows={4} className={field} aria-invalid={!!errors.message} {...register("message")} />
        {err(errors.message?.message)}
      </div>
      {/* Honeypot: hidden from people and assistive tech */}
      <div className="absolute -left-[9999px]" aria-hidden>
        <label htmlFor="website">Leave this empty</label>
        <input id="website" tabIndex={-1} autoComplete="off" {...register("website")} />
      </div>
      <Turnstile onToken={onToken} />
      {state === "error" && <p role="alert" className="text-danger">{serverError}</p>}
      <button
        type="submit"
        disabled={isSubmitting}
        className="inline-flex min-h-11 items-center rounded-full bg-gold px-8 font-semibold text-plum-dark hover:bg-gold-light disabled:opacity-60"
      >
        {isSubmitting ? "Sending…" : "Send enquiry"}
      </button>
    </form>
  );
}
