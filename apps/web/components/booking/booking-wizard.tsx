"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Turnstile } from "../turnstile";
import { DatePicker, monthKey } from "./date-picker";
import {
  ApiError,
  type BookingRequest,
  type DayStatus,
  type Slot,
  createBooking,
  createPaymentOrder,
  getDaySlots,
  getMonthAvailability,
  validateCoupon,
  verifyPayment,
} from "@/lib/booking-api";
import { formatDateTime, formatRupees } from "@/lib/format";
import { previewTotals } from "@/lib/pricing";
import { track } from "@/lib/analytics";
import { getTracking } from "@/lib/attribution";
import { openCheckout } from "@/lib/razorpay";
import { site } from "@/lib/site";
import type { Batch, ClassItem, Service } from "@/lib/types";

type Selection =
  | { kind: "service"; service: Service }
  | { kind: "class"; klass: ClassItem; batch: Batch };

const STEPS = ["Choose", "Date", "Your details", "Review & pay"] as const;
const EVENT_TYPES = ["Wedding", "Engagement", "Reception", "Haldi / Mehendi", "Pre-wedding shoot", "Party / function", "Other"];

const detailsSchema = z.object({
  name: z.string().trim().min(2, "Please enter your name").max(160),
  phone: z
    .string()
    .transform((v) => v.replace(/\D/g, "").replace(/^(91|0)(?=\d{10}$)/, ""))
    .refine((v) => /^[6-9]\d{9}$/.test(v), "Enter a valid 10-digit mobile number"),
  email: z.union([z.literal(""), z.string().email("Enter a valid email")]),
  whatsapp_opt_in: z.boolean(),
  event_type: z.string().max(80).optional(),
  venue_address: z.string().max(500).optional(),
  people_count: z.coerce.number().int().min(1, "At least 1").max(50, "Up to 50"),
  notes: z.string().max(1000, "Too long").optional(),
});
type DetailsIn = z.input<typeof detailsSchema>;
type Details = z.output<typeof detailsSchema>;

const field = "mt-1 block min-h-11 w-full rounded-xl border border-line bg-surface px-4 py-2 text-body focus:border-gold";
const today = () => new Date(new Date().toLocaleString("en-US", { timeZone: "Asia/Kolkata" }));

export function BookingWizard({ services, classes }: { services: Service[]; classes: ClassItem[] }) {
  const router = useRouter();
  const params = useSearchParams();
  const [step, setStep] = useState(0);
  const [selection, setSelection] = useState<Selection | null>(null);
  const [ym, setYm] = useState(() => {
    const t = today();
    return { y: t.getFullYear(), m: t.getMonth() + 1 };
  });
  const [days, setDays] = useState<Record<string, DayStatus> | null>(null);
  const [date, setDate] = useState<string | null>(null);
  const [slots, setSlots] = useState<Slot[] | null>(null);
  const [slot, setSlot] = useState<string | null>(null);
  const [details, setDetails] = useState<Details | null>(null);
  const [addonIds, setAddonIds] = useState<string[]>([]);
  const [coupon, setCoupon] = useState<{ code: string; discount: number } | null>(null);
  const [couponInput, setCouponInput] = useState("");
  const [couponMsg, setCouponMsg] = useState<string | null>(null);
  const [accepted, setAccepted] = useState(false);
  const [token, setToken] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [unpaid, setUnpaid] = useState<{ ref: string; phone: string; until: string | null } | null>(null);
  const onToken = useCallback((t: string | null) => setToken(t), []);

  // Preselect from ?service=slug or ?batch=id (links from the service and class pages)
  useEffect(() => {
    const slug = params.get("service");
    const batchId = params.get("batch");
    if (slug) {
      const service = services.find((s) => s.slug === slug && s.base_price_paise != null);
      if (service) {
        setSelection({ kind: "service", service });
        setStep(1);
      }
    } else if (batchId) {
      for (const klass of classes) {
        const batch = klass.batches.find((b) => b.id === batchId && b.seats_left > 0);
        if (batch) {
          setSelection({ kind: "class", klass, batch });
          setStep(2);
        }
      }
    }
  }, [params, services, classes]);

  const service = selection?.kind === "service" ? selection.service : null;

  // Calendar for the visible month
  useEffect(() => {
    if (!service) return;
    let live = true;
    setDays(null);
    getMonthAvailability(service.id, monthKey(ym.y, ym.m))
      .then((r) => live && setDays(r.days))
      .catch((e: Error) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, [service, ym]);

  // Time slots for the chosen day (slot-based services only)
  useEffect(() => {
    if (!service || service.booking_unit !== "slot" || !date) return;
    let live = true;
    setSlots(null);
    setSlot(null);
    getDaySlots(service.id, date)
      .then((r) => live && setSlots(r.slots))
      .catch((e: Error) => live && setError(e.message));
    return () => {
      live = false;
    };
  }, [service, date]);

  const addons = useMemo(() => (service?.addons ?? []).filter((a) => addonIds.includes(a.id)), [service, addonIds]);
  const preview = useMemo(() => {
    if (!selection) return null;
    if (selection.kind === "class") {
      return previewTotals({ base: selection.batch.fee_paise, addons: [], discount: coupon?.discount, advancePercent: 100, fullPayment: true });
    }
    return previewTotals({
      base: selection.service.base_price_paise ?? 0,
      addons: addons.map((a) => a.price_paise),
      discount: coupon?.discount,
      advancePercent: selection.service.advance_percent,
    });
  }, [selection, addons, coupon]);

  const form = useForm<DetailsIn, unknown, Details>({
    resolver: zodResolver(detailsSchema),
    defaultValues: { whatsapp_opt_in: true, people_count: 1, email: "" },
  });

  const title = selection?.kind === "service" ? selection.service.name : selection ? selection.klass.name : "";
  const dateReady = selection?.kind === "class" || (!!date && (service?.booking_unit !== "slot" || !!slot));
  const isRequest = service?.booking_mode === "request";

  function pick(sel: Selection) {
    track("begin_booking", sel.kind === "service" ? { item_id: sel.service.id, item_name: sel.service.name, item_type: "service" } : { item_id: sel.klass.id, item_name: sel.klass.name, item_type: "class" });
    setSelection(sel);
    setDate(null);
    setSlot(null);
    setCoupon(null);
    setAddonIds([]);
    setError(null);
    setStep(sel.kind === "class" ? 2 : 1);
  }

  async function applyCoupon() {
    if (!couponInput.trim() || !selection) return;
    setCouponMsg(null);
    try {
      const r = await validateCoupon({
        code: couponInput.trim(),
        ...(selection.kind === "service" ? { service_id: selection.service.id, addon_ids: addonIds } : { class_batch_id: selection.batch.id }),
      });
      if (r.valid) setCoupon({ code: couponInput.trim().toUpperCase(), discount: r.discount_paise });
      else setCoupon(null);
      setCouponMsg(r.valid ? `${r.message}: you save ${formatRupees(r.discount_paise)}` : r.message);
    } catch (e) {
      setCouponMsg((e as Error).message);
    }
  }

  async function pay(ref: string, phone: string, d: Details) {
    track("add_payment_info", { transaction_id: ref, item_name: title });
    const order = await createPaymentOrder(ref, phone);
    await openCheckout({
      key: order.key_id,
      order_id: order.order_id,
      amount: order.amount_paise,
      currency: order.currency,
      name: site.name,
      description: title,
      prefill: { name: d.name, contact: phone, email: d.email || undefined },
      handler: async (r) => {
        // The signature check is informational: the webhook is what confirms the booking.
        await verifyPayment(r).catch(() => {});
        router.push(`/booking/${ref}`);
      },
      modal: { ondismiss: () => setUnpaid((u) => u ?? { ref, phone, until: null }) },
    });
  }

  async function submit() {
    if (!selection || !details || !preview) return;
    setBusy(true);
    setError(null);
    const body: BookingRequest = {
      booking_type: selection.kind,
      ...(selection.kind === "service"
        ? { service_id: selection.service.id, event_date: date!, start_at: slot ?? undefined, addon_ids: addonIds }
        : { class_batch_id: selection.batch.id, addon_ids: [] }),
      coupon_code: coupon?.code,
      customer: { name: details.name, phone: details.phone, email: details.email || undefined, whatsapp_opt_in: details.whatsapp_opt_in },
      event_type: details.event_type || undefined,
      venue_address: details.venue_address || undefined,
      people_count: selection.kind === "service" ? details.people_count : 1,
      notes: details.notes || undefined,
      tracking: getTracking(),
      accept_policies: true,
      turnstile_token: token,
    };
    try {
      const b = await createBooking(body);
      sessionStorage.setItem(`dgs:phone:${b.ref_code}`, details.phone);
      if (b.status === "pending_approval") {
        router.push(`/booking/${b.ref_code}`);
        return;
      }
      setUnpaid({ ref: b.ref_code, phone: details.phone, until: b.hold_expires_at });
      await pay(b.ref_code, details.phone, details);
    } catch (e) {
      const err = e as ApiError;
      setError(err.message);
      if (["slot_taken", "batch_full", "already_booked", "date_blocked", "invalid_slot"].includes(err.code ?? "")) {
        setStep(selection.kind === "service" ? 1 : 0);
        setDate(null);
        setSlot(null);
        setYm((v) => ({ ...v })); // refresh the calendar
      }
    } finally {
      setBusy(false);
    }
  }

  async function retryPayment() {
    if (!unpaid || !details) return;
    setBusy(true);
    setError(null);
    try {
      await pay(unpaid.ref, unpaid.phone, details);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const err = (m?: string) => m && <p className="mt-1 text-sm text-danger" role="alert">{m}</p>;
  const nowYm = today();
  const canGoBack = ym.y > nowYm.getFullYear() || ym.m > nowYm.getMonth() + 1;

  return (
    <div className="mx-auto max-w-3xl">
      <ol className="mb-8 grid grid-cols-4 gap-2 text-center text-xs font-semibold" aria-label="Booking progress">
        {STEPS.map((s, i) => (
          <li key={s} aria-current={i === step ? "step" : undefined} className={`rounded-full px-2 py-2 ${i === step ? "bg-gold text-plum-dark" : i < step ? "bg-section text-heading" : "bg-white/5 text-body"}`}>
            {i + 1}. {s}
          </li>
        ))}
      </ol>

      {selection && step > 0 && (
        <p className="mb-6 rounded-2xl bg-section p-4 text-sm">
          <span className="font-semibold text-heading">{title}</span>
          {date && <> · {new Date(`${date}T00:00:00Z`).toLocaleDateString("en-IN", { dateStyle: "long", timeZone: "UTC" })}</>}
          {selection.kind === "class" && <> · {formatDateTime(selection.batch.starts_at)}</>}
          {slot && <> · {new Date(slot).toLocaleTimeString("en-IN", { timeStyle: "short", timeZone: "Asia/Kolkata" })}</>}
        </p>
      )}

      {error && <p role="alert" className="mb-6 rounded-2xl border border-danger/40 bg-danger/5 p-4 text-danger">{error}</p>}

      {unpaid && (
        <div role="status" className="mb-6 rounded-2xl border border-gold bg-gold-light/40 p-4">
          <p className="font-semibold text-heading">Your booking {unpaid.ref} is reserved but not paid yet.</p>
          <p className="text-sm">Complete the payment soon: held dates are released after 10 minutes.</p>
          <button type="button" disabled={busy} onClick={retryPayment} className="mt-3 min-h-11 rounded-full bg-gold px-6 font-semibold text-plum-dark disabled:opacity-60">
            {busy ? "Opening…" : "Pay now"}
          </button>
        </div>
      )}

      {/* STEP 1: choose */}
      {step === 0 && (
        <section aria-labelledby="s1">
          <h2 id="s1" className="mb-4 text-2xl text-heading">What would you like to book?</h2>
          {services.length === 0 && classes.length === 0 && <p className="text-body-muted">Online booking opens soon. Please <Link className="underline" href="/contact">contact us</Link>.</p>}
          <div className="space-y-3">
            {services.map((s) => (
              <button key={s.id} type="button" disabled={s.base_price_paise == null} onClick={() => pick({ kind: "service", service: s })} className="block w-full rounded-2xl border border-line bg-surface p-4 text-left hover:border-gold disabled:opacity-60">
                <span className="font-serif text-xl text-heading">{s.name}</span>
                <span className="mt-1 block text-sm text-body-muted">
                  {s.base_price_paise != null ? `${s.price_label ?? "From"} ${formatRupees(s.base_price_paise)}` : "Price on enquiry. Please contact us."}
                  {s.booking_mode === "request" && s.base_price_paise != null ? " · Request your date (we confirm availability)" : ""}
                </span>
              </button>
            ))}
            {classes.flatMap((k) =>
              k.batches.map((b) => (
                <button key={b.id} type="button" disabled={b.seats_left <= 0} onClick={() => pick({ kind: "class", klass: k, batch: b })} className="block w-full rounded-2xl border border-line bg-surface p-4 text-left hover:border-gold disabled:opacity-60">
                  <span className="font-serif text-xl text-heading">{k.name}</span>
                  <span className="mt-1 block text-sm text-body-muted">
                    {formatDateTime(b.starts_at)} · {formatRupees(b.fee_paise)} · {b.seats_left > 0 ? `${b.seats_left} seats left` : "Full"}
                  </span>
                </button>
              )),
            )}
          </div>
        </section>
      )}

      {/* STEP 2: date (services) */}
      {step === 1 && service && (
        <section aria-labelledby="s2">
          <h2 id="s2" className="mb-4 text-2xl text-heading">{service.booking_unit === "slot" ? "Pick a date and time" : "Pick your date"}</h2>
          <DatePicker year={ym.y} month={ym.m} days={days} selected={date} canGoBack={canGoBack} onSelect={(d) => {
            setDate(d);
            track("select_date", { date: d });
          }} onMonthChange={(y, m) => setYm({ y, m })} />
          {service.booking_unit === "slot" && date && (
            <div className="mt-6">
              <h3 className="mb-2 font-semibold">Available times</h3>
              {slots === null ? <p className="text-body-muted">Loading…</p> : slots.length === 0 ? <p className="text-body-muted">No times on this day.</p> : (
                <div className="flex flex-wrap gap-2" role="radiogroup" aria-label="Time slots">
                  {slots.map((s) => (
                    <button key={s.start_at} type="button" role="radio" aria-checked={slot === s.start_at} disabled={!s.available} onClick={() => setSlot(s.start_at)} className={`min-h-11 rounded-full px-5 text-sm font-semibold ${slot === s.start_at ? "bg-gold text-plum-dark" : "bg-surface text-heading ring-1 ring-line"} disabled:line-through disabled:opacity-40`}>
                      {new Date(s.start_at).toLocaleTimeString("en-IN", { timeStyle: "short", timeZone: "Asia/Kolkata" })}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}
          <Nav back={() => setStep(0)} next={() => setStep(2)} disabled={!dateReady} />
        </section>
      )}

      {/* STEP 2/3: details */}
      {step === 2 && selection && (
        <section aria-labelledby="s3">
          <h2 id="s3" className="mb-4 text-2xl text-heading">Your details</h2>
          <form
            noValidate
            onSubmit={form.handleSubmit((d) => {
              setDetails(d);
              setStep(3);
            })}
            className="space-y-5"
          >
            <div>
              <label htmlFor="name" className="font-semibold">Full name *</label>
              <input id="name" autoComplete="name" className={field} aria-invalid={!!form.formState.errors.name} {...form.register("name")} />
              {err(form.formState.errors.name?.message)}
            </div>
            <div>
              <label htmlFor="phone" className="font-semibold">Mobile number *</label>
              <input id="phone" type="tel" inputMode="tel" autoComplete="tel" className={field} aria-invalid={!!form.formState.errors.phone} {...form.register("phone")} />
              {err(form.formState.errors.phone?.message)}
              <label className="mt-2 flex items-center gap-2 text-sm"><input type="checkbox" className="size-5" {...form.register("whatsapp_opt_in")} /> Send updates on WhatsApp</label>
            </div>
            <div>
              <label htmlFor="email" className="font-semibold">Email</label>
              <input id="email" type="email" autoComplete="email" className={field} {...form.register("email")} />
              {err(form.formState.errors.email?.message)}
            </div>
            {selection.kind === "service" && (
              <>
                <div className="grid gap-5 sm:grid-cols-2">
                  <div>
                    <label htmlFor="event_type" className="font-semibold">Event</label>
                    <select id="event_type" className={field} {...form.register("event_type")}>
                      <option value="">Select…</option>
                      {EVENT_TYPES.map((t) => <option key={t}>{t}</option>)}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="people_count" className="font-semibold">Number of people</label>
                    <input id="people_count" type="number" min={1} max={50} className={field} {...form.register("people_count")} />
                    {err(form.formState.errors.people_count?.message)}
                  </div>
                </div>
                <div>
                  <label htmlFor="venue" className="font-semibold">Venue / location</label>
                  <textarea id="venue" rows={2} className={field} {...form.register("venue_address")} />
                </div>
                {selection.service.addons.length > 0 && (
                  <fieldset>
                    <legend className="font-semibold">Add-ons</legend>
                    {selection.service.addons.map((a) => (
                      <label key={a.id} className="mt-2 flex min-h-11 items-center gap-3">
                        <input type="checkbox" className="size-5" checked={addonIds.includes(a.id)} onChange={(e) => setAddonIds((cur) => (e.target.checked ? [...cur, a.id] : cur.filter((x) => x !== a.id)))} />
                        <span>{a.name} <span className="text-body-muted">(+{formatRupees(a.price_paise)})</span></span>
                      </label>
                    ))}
                  </fieldset>
                )}
              </>
            )}
            <div>
              <label htmlFor="notes" className="font-semibold">Notes</label>
              <textarea id="notes" rows={3} className={field} {...form.register("notes")} />
              {err(form.formState.errors.notes?.message)}
            </div>
            <Nav back={() => setStep(selection.kind === "service" ? 1 : 0)} submit />
          </form>
        </section>
      )}

      {/* STEP 4: review & pay */}
      {step === 3 && selection && preview && details && (
        <section aria-labelledby="s4">
          <h2 id="s4" className="mb-4 text-2xl text-heading">Review &amp; {isRequest ? "send request" : "pay"}</h2>
          <dl className="space-y-2 rounded-2xl border border-line bg-surface p-5">
            <Row label={title} value={formatRupees(preview.subtotal - addons.reduce((a, b) => a + b.price_paise, 0))} />
            {addons.map((a) => <Row key={a.id} label={`+ ${a.name}`} value={formatRupees(a.price_paise)} />)}
            {preview.discount > 0 && <Row label={`Coupon ${coupon?.code}`} value={`- ${formatRupees(preview.discount)}`} />}
            <Row label="Total" value={formatRupees(preview.total)} strong />
            {!isRequest && <Row label={selection.kind === "class" ? "Pay now (full fee)" : `Advance to pay now (${service?.advance_percent}%)`} value={formatRupees(preview.advance)} strong />}
          </dl>
          <p className="mt-2 text-xs text-body-muted">Final amounts are confirmed by our server when you continue.</p>

          <div className="mt-5 flex gap-2">
            <label htmlFor="coupon" className="sr-only">Coupon code</label>
            <input id="coupon" value={couponInput} onChange={(e) => setCouponInput(e.target.value)} placeholder="Coupon code" className={`${field} mt-0 flex-1`} />
            <button type="button" onClick={applyCoupon} className="min-h-11 rounded-full border border-gold px-5 font-semibold text-heading">Apply</button>
          </div>
          {couponMsg && <p className={`mt-1 text-sm ${coupon ? "text-success" : "text-danger"}`} role="status">{couponMsg}</p>}

          {isRequest && <p className="mt-5 rounded-2xl bg-section p-4 text-sm">This date is confirmed by the studio first. After you send the request we&apos;ll check availability and share a payment link.</p>}

          <label className="mt-5 flex items-start gap-3 text-sm">
            <input type="checkbox" className="mt-0.5 size-5" checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
            <span>
              I agree to the <Link href="/policies/terms" target="_blank" className="underline">terms</Link>, <Link href="/policies/cancellation" target="_blank" className="underline">cancellation &amp; refund policy</Link> and <Link href="/policies/privacy" target="_blank" className="underline">privacy policy</Link>.
            </span>
          </label>
          <div className="mt-4"><Turnstile onToken={onToken} /></div>

          <div className="mt-6 flex flex-wrap gap-3">
            <button type="button" onClick={() => setStep(2)} className="min-h-11 rounded-full border border-gold px-6 font-semibold text-heading">Back</button>
            <button type="button" disabled={!accepted || busy} onClick={submit} className="min-h-11 flex-1 rounded-full bg-gold px-8 font-semibold text-plum-dark hover:bg-gold-light disabled:opacity-50">
              {busy ? "Please wait…" : isRequest ? "Send request" : `Pay ${formatRupees(preview.advance)}`}
            </button>
          </div>
        </section>
      )}
    </div>
  );
}

function Nav({ back, next, disabled, submit }: { back: () => void; next?: () => void; disabled?: boolean; submit?: boolean }) {
  return (
    <div className="mt-8 flex gap-3">
      <button type="button" onClick={back} className="min-h-11 rounded-full border border-gold px-6 font-semibold text-heading">Back</button>
      <button type={submit ? "submit" : "button"} onClick={next} disabled={disabled} className="min-h-11 flex-1 rounded-full bg-gold px-8 font-semibold text-plum-dark hover:bg-gold-light disabled:opacity-50">Continue</button>
    </div>
  );
}

function Row({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={`flex justify-between gap-4 ${strong ? "border-t border-line pt-2 font-semibold text-heading" : ""}`}>
      <dt>{label}</dt>
      <dd>{value}</dd>
    </div>
  );
}
