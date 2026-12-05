"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { useDialogs } from "./dialogs";
import { Pill, ResourceManager } from "./resource-manager";
import { adminCall, send, uploadMedia } from "@/lib/admin-api";
import { formatDate, formatDateTime, formatRupees } from "@/lib/format";

type R = { id: string } & Record<string, unknown>;
type Svc = R & { name: string; slug: string; category_id: string; base_price_paise: number | null; is_active: boolean; booking_mode: string; booking_count: number; addons: { id: string; name: string; price_paise: number; is_active: boolean }[] };

const GALLERY_CATEGORIES = ["bridal", "reception", "engagement", "party", "saree-draping", "students", "behind-the-scenes"].map((c) => ({ value: c, label: c }));

// ---------------------------------------------------------------- services
export function ServicesScreen() {
  const dialogs = useDialogs();
  const [cats, setCats] = useState<{ value: string; label: string }[]>([]);
  useEffect(() => {
    adminCall<{ id: string; name: string }[]>("/admin/service-categories").then((c) => setCats(c.map((x) => ({ value: x.id, label: x.name })))).catch(() => {});
  }, []);
  return (
    <ResourceManager<Svc>
      title="Services & packages"
      noun="service"
      path="/admin/services"
      defaults={{ booking_mode: "request", booking_unit: "day", advance_percent: 30, max_per_day: 1, is_active: true }}
      columns={[
        { header: "Name", cell: (s) => <><strong>{s.name}</strong><br /><span className="text-body-muted">/{s.slug}</span></> },
        { header: "Price", cell: (s) => (s.base_price_paise == null ? <em>On enquiry</em> : formatRupees(s.base_price_paise)) },
        { header: "Booking", cell: (s) => s.booking_mode === "request" ? "Request first" : "Instant" },
        { header: "Add-ons", cell: (s) => s.addons.length ? s.addons.map((a) => `${a.name} (${formatRupees(a.price_paise)})`).join(", ") : "None" },
        { header: "Status", cell: (s) => <Pill on={s.is_active} /> },
      ]}
      fields={() => [
        { name: "category_id", label: "Category", type: "select", required: true, options: cats },
        { name: "name", label: "Name", required: true },
        { name: "slug", label: "URL slug", required: true, help: "Lowercase letters, numbers and hyphens, e.g. classic-bride" },
        { name: "short_desc", label: "Short description", type: "textarea" },
        { name: "description_md", label: "Full description", type: "textarea", help: "Separate paragraphs with a blank line." },
        { name: "base_price_paise", label: "Starting price", type: "money", help: "Leave empty to show 'price on enquiry' (online booking is then disabled)." },
        { name: "price_label", label: "Price label", placeholder: "From" },
        { name: "duration_minutes", label: "Duration (minutes)", type: "number", min: 5, max: 1440 },
        { name: "booking_mode", label: "Booking mode", type: "select", required: true, options: [{ value: "request", label: "Request first (you approve, then they pay)" }, { value: "instant", label: "Instant (they pay straight away)" }] },
        { name: "booking_unit", label: "Booked by", type: "select", required: true, options: [{ value: "day", label: "Whole day" }, { value: "slot", label: "Time slot" }] },
        { name: "advance_percent", label: "Advance %", type: "number", required: true, min: 1, max: 100 },
        { name: "max_per_day", label: "Bookings per day (or per slot)", type: "number", required: true, min: 1, max: 50 },
        { name: "inclusions", label: "What's included", type: "lines", help: "One per line." },
        { name: "cover_media_id", label: "Cover image", type: "media" },
        { name: "is_featured", label: "Feature on the home page", type: "checkbox" },
        { name: "is_active", label: "Visible on the site", type: "checkbox" },
      ]}
      rowActions={(s, reload) => (
        <>
          <button className="min-h-11 rounded-full px-3 text-sm font-semibold text-heading underline" onClick={async () => {
            const saved = await dialogs.form({ title: `Add-on for ${s.name}`, fields: [{ name: "name", label: "Name", required: true }, { name: "price_paise", label: "Price", type: "money", required: true }], submit: async (v) => { await adminCall(`/admin/services/${s.id}/addons`, send("POST", { ...v, is_active: true })); } });
            if (saved) await reload();
          }}>Add-on +</button>
          {s.addons.length > 0 && (
            <button className="min-h-11 rounded-full px-3 text-sm font-semibold text-danger underline" onClick={async () => {
              const v = await dialogs.form({ title: "Remove an add-on", fields: [{ name: "id", label: "Add-on", type: "select", required: true, options: s.addons.map((a) => ({ value: a.id, label: `${a.name} (${formatRupees(a.price_paise)})` })) }], submitLabel: "Remove", danger: true, submit: async (x) => { await adminCall(`/admin/addons/${x.id}`, send("DELETE")); } });
              if (v) await reload();
            }}>Remove add-on</button>
          )}
        </>
      )}
    />
  );
}

// ---------------------------------------------------------------- classes + batches
type Cls = R & { name: string; slug: string; fee_paise: number; is_active: boolean; batch_count: number };
export function ClassesScreen() {
  return (
    <ResourceManager<Cls>
      title="Classes"
      noun="class"
      path="/admin/classes"
      defaults={{ is_active: true, gives_certificate: false }}
      columns={[
        { header: "Class", cell: (c) => <><strong>{c.name}</strong><br /><span className="text-body-muted">/{c.slug}</span></> },
        { header: "Fee", cell: (c) => formatRupees(c.fee_paise) },
        { header: "Batches", cell: (c) => c.batch_count },
        { header: "Status", cell: (c) => <Pill on={c.is_active} /> },
      ]}
      fields={() => [
        { name: "name", label: "Name", required: true },
        { name: "slug", label: "URL slug", required: true },
        { name: "summary", label: "Summary", type: "textarea" },
        { name: "description_md", label: "Description", type: "textarea" },
        { name: "fee_paise", label: "Fee", type: "money", required: true },
        { name: "duration_text", label: "Duration", placeholder: "1 day" },
        { name: "syllabus", label: "Syllabus", type: "lines", help: "One topic per line." },
        { name: "what_to_bring", label: "What to bring", type: "lines" },
        { name: "gives_certificate", label: "Certificate provided", type: "checkbox" },
        { name: "cover_media_id", label: "Cover image", type: "media" },
        { name: "is_active", label: "Visible on the site", type: "checkbox" },
      ]}
      rowActions={(c) => <Link href={`/admin/classes/${c.id}`} className="inline-flex min-h-11 items-center px-3 text-sm font-semibold text-heading underline">Batches</Link>}
    />
  );
}

type Batch = R & { starts_at: string; ends_at: string; venue: string | null; capacity: number; seats_taken: number; status: string; fee_paise_override: number | null };
export function BatchesScreen({ classId }: { classId: string }) {
  const dialogs = useDialogs();
  return (
    <ResourceManager<Batch>
      title="Batches"
      noun="batch"
      path={`/admin/classes/${classId}/batches`}
      itemPath={(b) => `/admin/batches/${b.id}`}
      updateMethod="PATCH"
      canDelete={false}
      defaults={{ capacity: 8 }}
      columns={[
        { header: "When", cell: (b) => formatDateTime(b.starts_at) },
        { header: "Seats", cell: (b) => `${b.seats_taken} / ${b.capacity}` },
        { header: "Fee", cell: (b) => (b.fee_paise_override == null ? "Class fee" : formatRupees(b.fee_paise_override)) },
        { header: "Venue", cell: (b) => b.venue ?? "" },
        { header: "Status", cell: (b) => <Pill on={b.status === "scheduled"} yes="Open" no={b.status} /> },
      ]}
      fields={() => [
        { name: "starts_at", label: "Starts", type: "datetime", required: true, help: "Studio time (IST)." },
        { name: "ends_at", label: "Ends", type: "datetime", required: true },
        { name: "capacity", label: "Seats", type: "number", required: true, min: 1, max: 500 },
        { name: "venue", label: "Venue" },
        { name: "fee_paise_override", label: "Fee for this batch (optional)", type: "money" },
      ]}
      rowActions={(b, reload) => (
        <>
          <button className="min-h-11 px-3 text-sm font-semibold text-heading underline" onClick={async () => {
            const list = await adminCall<{ name: string; phone: string; status: string; ref_code: string }[]>(`/admin/batches/${b.id}/students`);
            await dialogs.confirm({ title: `Students (${list.length})`, message: list.length ? list.map((s) => `${s.name}, ${s.phone} (${s.status})`).join("; ") : "Nobody has enrolled yet.", confirmLabel: "Close" });
          }}>Students</button>
          {b.status === "scheduled" && (
            <button className="min-h-11 px-3 text-sm font-semibold text-danger underline" onClick={async () => {
              if (!(await dialogs.confirm({ title: "Cancel this batch?", message: "It will disappear from the site. Only possible when nobody is enrolled.", confirmLabel: "Cancel batch", danger: true }))) return;
              try { await adminCall(`/admin/batches/${b.id}/cancel`, send("POST")); await reload(); } catch (e) { await dialogs.confirm({ title: "Couldn't cancel", message: (e as Error).message, confirmLabel: "OK" }); }
            }}>Cancel batch</button>
          )}
        </>
      )}
    />
  );
}

// ---------------------------------------------------------------- gallery
function Thumb({ url }: { url: string | null }) {
  if (!url) return null;
  // Admin previews load straight from the media CDN; no need for the image optimiser here.
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={url} alt="" className="h-16 w-12 rounded object-cover" />;
}
type G = R & { url: string | null; before_url: string | null; category: string; caption: string | null; look_name: string | null; is_published: boolean; is_featured: boolean };
/** Pick many photos at once: each is uploaded and processed, then they are added to the gallery in order. */
function BulkUpload({ onDone }: { onDone: () => void }) {
  const dialogs = useDialogs();
  const [category, setCategory] = useState("bridal");
  const [progress, setProgress] = useState<string | null>(null);

  async function onFiles(e: React.ChangeEvent<HTMLInputElement>) {
    const files = Array.from(e.target.files ?? []);
    e.target.value = "";
    if (!files.length) return;
    const ids: string[] = [];
    const failed: string[] = [];
    for (const [i, f] of files.entries()) {
      setProgress(`Uploading ${i + 1} of ${files.length}…`);
      try {
        ids.push((await uploadMedia(f)).id);
      } catch (err) {
        failed.push(`${f.name}: ${(err as Error).message}`);
      }
    }
    try {
      for (let i = 0; i < ids.length; i += 50) await adminCall("/admin/gallery/bulk", send("POST", { category, media_ids: ids.slice(i, i + 50) }));
    } catch (err) {
      failed.push((err as Error).message);
    }
    setProgress(null);
    await dialogs.confirm({
      title: failed.length ? "Some photos were not added" : "Photos added",
      message: `${ids.length} of ${files.length} added to "${category}".${failed.length ? ` Problems: ${failed.slice(0, 3).join("; ")}` : ""}`,
      confirmLabel: "OK",
    });
    onDone();
  }

  return (
    <div className="mb-4 flex flex-wrap items-end gap-3 rounded-2xl border border-line bg-surface p-4">
      <div>
        <label htmlFor="bulk-cat" className="block text-sm font-semibold">Add many photos to</label>
        <select id="bulk-cat" value={category} onChange={(e) => setCategory(e.target.value)} className="mt-1 min-h-11 rounded-xl border border-line bg-surface px-3">
          {GALLERY_CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
        </select>
      </div>
      <div>
        <label htmlFor="bulk-files" className="inline-flex min-h-11 cursor-pointer items-center rounded-full bg-gold px-5 text-sm font-semibold text-plum-dark focus-within:outline focus-within:outline-2">
          {progress ?? "Choose photos"}
          <input id="bulk-files" type="file" accept="image/jpeg,image/png,image/webp" multiple disabled={!!progress} onChange={onFiles} className="sr-only" />
        </label>
      </div>
      <p className="text-sm text-body-muted">Each photo is resized, stripped of location data and watermarked. You can then reorder them below.</p>
    </div>
  );
}

export function GalleryScreen() {
  const dialogs = useDialogs();
  const [version, setVersion] = useState(0);
  async function move(g: G, dir: -1 | 1, reload: () => Promise<void>) {
    try {
      const list = await adminCall<G[]>("/admin/gallery");
      const i = list.findIndex((x) => x.id === g.id);
      const j = i + dir;
      if (i < 0 || j < 0 || j >= list.length) return;
      [list[i], list[j]] = [list[j], list[i]];
      await adminCall("/admin/gallery/reorder", send("POST", { ids: list.map((x) => x.id) }));
      await reload();
    } catch (e) {
      await dialogs.confirm({ title: "Could not reorder", message: (e as Error).message, confirmLabel: "OK" });
    }
  }
  const arrow = "min-h-11 min-w-11 rounded-full border border-gold px-3 text-heading";
  return (
    <ResourceManager<G>
      key={version}
      rowActions={(g, reload) => (
        <span className="inline-flex gap-1">
          <button type="button" aria-label={`Move ${g.caption ?? g.category} photo earlier`} className={arrow} onClick={() => move(g, -1, reload)}>↑</button>
          <button type="button" aria-label={`Move ${g.caption ?? g.category} photo later`} className={arrow} onClick={() => move(g, 1, reload)}>↓</button>
        </span>
      )}
      headerExtra={<BulkUpload onDone={() => setVersion((v) => v + 1)} />}
      title="Gallery"
      noun="photo"
      path="/admin/gallery"
      updateMethod="PUT"
      defaults={{ category: "bridal", is_published: true, sort_order: 0 }}
      columns={[
        { header: "Photo", cell: (g) => <Thumb url={g.url} /> },
        { header: "Category", cell: (g) => g.category },
        { header: "Caption", cell: (g) => g.caption ?? g.look_name ?? "" },
        { header: "", cell: (g) => <>{g.before_url ? "Before/after · " : ""}{g.is_featured ? "Featured · " : ""}<Pill on={g.is_published} /></> },
      ]}
      fields={() => [
        { name: "media_id", label: "Photo", type: "media", required: true, help: "Uploads are resized, stripped of location data and watermarked." },
        { name: "before_media_id", label: "'Before' photo (optional, for the slider)", type: "media" },
        { name: "category", label: "Category", type: "select", required: true, options: GALLERY_CATEGORIES },
        { name: "caption", label: "Caption" },
        { name: "look_name", label: "Look name" },
        { name: "sort_order", label: "Order (lowest first)", type: "number", min: 0 },
        { name: "is_featured", label: "Feature on the home page", type: "checkbox" },
        { name: "is_published", label: "Visible on the site", type: "checkbox" },
      ]}
      toPayload={(v) => ({ ...v, sort_order: Number(v.sort_order ?? 0) })}
    />
  );
}

// ---------------------------------------------------------------- reviews / FAQs / coupons / users / enquiries
type Rev = R & { customer_name: string; rating: number; body: string; is_published: boolean };
export const ReviewsScreen = () => (
  <ResourceManager<Rev>
    title="Reviews" noun="review" path="/admin/reviews" updateMethod="PUT" defaults={{ rating: 5, is_published: false, sort_order: 0 }}
    columns={[
      { header: "Client", cell: (r) => <><strong>{r.customer_name}</strong> · {"★".repeat(r.rating)}</> },
      { header: "Review", cell: (r) => <span className="line-clamp-2">{r.body}</span> },
      { header: "Status", cell: (r) => <Pill on={r.is_published} yes="Published" no="Awaiting approval" /> },
    ]}
    fields={() => [
      { name: "customer_name", label: "Client name", required: true },
      { name: "rating", label: "Rating (1-5)", type: "number", required: true, min: 1, max: 5 },
      { name: "body", label: "Review", type: "textarea", required: true },
      { name: "source", label: "Source", placeholder: "Google, Instagram…" },
      { name: "is_published", label: "Show on the site (get the client's permission first)", type: "checkbox" },
      { name: "sort_order", label: "Order", type: "number", min: 0 },
    ]}
    toPayload={(v) => ({ ...v, rating: Number(v.rating), sort_order: Number(v.sort_order ?? 0) })}
  />
);

type Loc = R & { slug: string; town: string; is_published: boolean; problems: string[]; intro: string; body: string };
/** Town landing pages (/bridal-makeup-<slug>). The page can only be published once its text is long enough, about the town, and not a copy of another town's page. */
export const LocationsScreen = () => (
  <ResourceManager<Loc>
    title="Area pages" noun="area page" path="/admin/locations" updateMethod="PUT" defaults={{ is_published: false, sort_order: 0 }}
    columns={[
      { header: "Town", cell: (l) => l.town },
      { header: "Address", cell: (l) => `/bridal-makeup-${l.slug}` },
      { header: "Status", cell: (l) => <Pill on={l.is_published} /> },
      { header: "Needs", cell: (l) => (l.is_published || l.problems.length === 0 ? "Ready" : `${l.problems.length} thing(s) to fix`) },
    ]}
    fields={() => [
      { name: "town", label: "Town", required: true, help: "e.g. Namakkal" },
      { name: "slug", label: "Web address ending", required: true, help: "Lower-case letters, numbers and dashes. The page will be at /bridal-makeup-<this>." },
      { name: "headline", label: "Page heading (optional)", help: "Leave empty for \"Bridal makeup artist in <town>\"." },
      { name: "intro", label: "Short intro", type: "textarea", required: true, help: "At least 60 characters. Shown under the heading and used for search results." },
      { name: "body", label: "Page text", type: "textarea", required: true, help: "Write 3 to 5 short paragraphs specifically for brides and families in this town (at least 400 characters). Separate paragraphs with a blank line. Copying another town's page and changing the name is rejected, because search engines ignore repeated pages." },
      { name: "travel_note", label: "Travel and availability (optional)", type: "textarea", help: "How you reach this town, travel charges, how far ahead to book. Only what is true." },
      { name: "faqs_text", label: "Questions for this town (optional)", type: "textarea", help: "One per line: Question | Answer. Up to 6." },
      { name: "seo_title", label: "Search title (optional)", help: "Up to 60 characters. Empty = \"Bridal Makeup Artist in <town>\"." },
      { name: "seo_description", label: "Search description (optional)", help: "Up to 155 characters. Empty = the intro." },
      { name: "sort_order", label: "Order", type: "number", min: 0 },
      { name: "is_published", label: "Live on the site", type: "checkbox" },
    ]}
    toPayload={(v) => ({ ...v, sort_order: Number(v.sort_order ?? 0) })}
  />
);

type Post = R & { slug: string; lang: string; title: string; is_published: boolean; problems: string[]; published_at: string | null };
/** Blog posts in English or Tamil. A post can go live only when it is finished and written in its own language. */
export const BlogScreen = () => (
  <ResourceManager<Post>
    title="Blog" noun="post" path="/admin/blog" updateMethod="PUT" defaults={{ lang: "en", is_published: false }}
    columns={[
      { header: "Title", cell: (p) => p.title },
      { header: "Language", cell: (p) => (p.lang === "ta" ? "Tamil" : "English") },
      { header: "Status", cell: (p) => <Pill on={p.is_published} /> },
      { header: "Needs", cell: (p) => (p.is_published || p.problems.length === 0 ? "Ready" : `${p.problems.length} thing(s) to fix`) },
    ]}
    fields={() => [
      { name: "lang", label: "Language", type: "select", required: true, options: [{ value: "en", label: "English" }, { value: "ta", label: "Tamil (தமிழ்)" }] },
      { name: "title", label: "Title", required: true },
      { name: "slug", label: "Web address ending", required: true, help: "English letters, numbers and dashes only, even for Tamil posts (e.g. bridal-trial-guide-tamil). The post will be at /blog/<this>." },
      { name: "excerpt", label: "Short summary", type: "textarea", required: true, help: "At least 40 characters. Shown on the blog list and in search results." },
      { name: "body", label: "Article", type: "textarea", required: true, help: "At least 50 words. Blank line between paragraphs. Use '## ' before a line for a heading, '- ' for a bullet list, **bold**, and [link text](https://...)." },
      { name: "cover_media_id", label: "Cover image", type: "media" },
      { name: "author", label: "Author (optional)" },
      { name: "translation_slug", label: "Same article in the other language (optional)", help: "The web address ending of the English/Tamil twin, so visitors and Google can switch language. Link both posts to each other." },
      { name: "seo_title", label: "Search title (optional)", help: "Up to 60 characters. Empty = the title." },
      { name: "seo_description", label: "Search description (optional)", help: "Up to 155 characters. Empty = the summary." },
      { name: "is_published", label: "Live on the site", type: "checkbox" },
    ]}
  />
);

type Faq = R & { group_name: string; question: string; is_published: boolean };
export const FaqsScreen = () => (
  <ResourceManager<Faq>
    title="FAQs" noun="question" path="/admin/faqs" updateMethod="PUT" defaults={{ group_name: "Bridal", is_published: true, sort_order: 0 }}
    columns={[{ header: "Group", cell: (f) => f.group_name }, { header: "Question", cell: (f) => f.question }, { header: "Status", cell: (f) => <Pill on={f.is_published} /> }]}
    fields={() => [
      { name: "group_name", label: "Group", required: true, help: "e.g. Bridal, Classes, Payments, Travel" },
      { name: "question", label: "Question", required: true },
      { name: "answer_md", label: "Answer", type: "textarea", required: true },
      { name: "sort_order", label: "Order", type: "number", min: 0 },
      { name: "is_published", label: "Visible on the site", type: "checkbox" },
    ]}
    toPayload={(v) => ({ ...v, sort_order: Number(v.sort_order ?? 0) })}
  />
);

type Cp = R & { category?: string; note?: string | null; code: string; kind: string; value: number; used_count: number; max_uses: number | null; is_active: boolean };
const CATEGORY_LABEL: Record<string, string> = { coupon: "Coupon", voucher: "Gift voucher", referral: "Referral code", reward: "Referral reward" };

/** Sell or give a gift voucher in person: creates a one-use code worth the chosen amount. */
function VoucherMaker({ onDone }: { onDone: () => void }) {
  const dialogs = useDialogs();
  async function make() {
    let code = "";
    const saved = await dialogs.form({
      title: "New gift voucher",
      description: "Take payment first (cash, UPI), then create the voucher. The code works once, at booking, for this amount off.",
      submitLabel: "Create voucher",
      fields: [
        { name: "amount_rupees", label: "Amount (rupees)", type: "number", required: true, min: 1 },
        { name: "recipient_name", label: "For (optional)" },
      ],
      submit: async (v) => {
        const r = await adminCall<{ code: string }>("/admin/vouchers", send("POST", { amount_paise: Math.round(Number(v.amount_rupees) * 100), recipient_name: v.recipient_name || undefined }));
        code = r.code;
      },
    });
    if (saved && code) await dialogs.confirm({ title: "Voucher created", message: `Code: ${code}

Give this code to the recipient. It works once and expires in a year.`, confirmLabel: "OK" });
    onDone();
  }
  return <button type="button" onClick={make} className="mb-4 min-h-11 rounded-full border border-gold px-5 text-sm font-semibold text-heading">New gift voucher</button>;
}

export function CouponsScreen() {
  const [version, setVersion] = useState(0);
  return (
  <ResourceManager<Cp>
    key={version}
    headerExtra={<VoucherMaker onDone={() => setVersion((v) => v + 1)} />}
    title="Coupons" noun="coupon" path="/admin/coupons" updateMethod="PUT" defaults={{ kind: "percent", is_active: true }}
    columns={[
      { header: "Code", cell: (c) => <><strong>{c.code}</strong><br /><span className="text-body-muted">{CATEGORY_LABEL[String(c.category)] ?? "Coupon"}{c.note ? `: ${String(c.note)}` : ""}</span></> },
      { header: "Discount", cell: (c) => (c.kind === "percent" ? `${c.value}%` : formatRupees(c.value)) },
      { header: "Used", cell: (c) => `${c.used_count}${c.max_uses ? ` / ${c.max_uses}` : ""}` },
      { header: "Status", cell: (c) => <Pill on={c.is_active} yes="Active" no="Off" /> },
    ]}
    fields={(row) => [
      { name: "code", label: "Code", required: true, help: "Letters, numbers, - and _ (saved in capitals)." },
      { name: "kind", label: "Type", type: "select", required: true, options: [{ value: "percent", label: "Percent off" }, { value: "flat", label: "Flat amount off" }] },
      // percent is entered as a plain number; flat as rupees
      { name: "value", label: "Value", type: "number", required: true, min: 1, help: "Percent (1-100), or paise for a flat amount (e.g. 50000 = ₹500)." },
      { name: "max_uses", label: "Max uses (optional)", type: "number", min: 1 },
      { name: "valid_from", label: "Valid from", type: "datetime" },
      { name: "valid_to", label: "Valid until", type: "datetime" },
      { name: "is_active", label: "Active", type: "checkbox" },
      ...(row ? [] : []),
    ]}
    toPayload={(v) => ({ ...v, value: Number(v.value) })}
  />
  );
}

type U = R & { two_factor?: boolean; name: string; email: string; role: string; is_active: boolean; last_login_at: string | null };
export const UsersScreen = () => {
  const dialogs = useDialogs();
  return (
  <ResourceManager<U>
    rowActions={(u, reload) =>
      u.two_factor ? (
        <button
          type="button"
          className="min-h-11 rounded-full border border-gold px-4 text-sm font-semibold text-heading"
          onClick={async () => {
            if (!(await dialogs.confirm({ title: "Reset two-step sign-in?", message: `${u.name} will be able to sign in with just their password until they set it up again. Only do this if they lost their phone and recovery codes.`, confirmLabel: "Reset", danger: true }))) return;
            try { await adminCall(`/admin/users/${u.id}/2fa/reset`, send("POST")); await reload(); } catch (e) { await dialogs.confirm({ title: "Could not reset", message: (e as Error).message, confirmLabel: "OK" }); }
          }}
        >
          Reset two-step
        </button>
      ) : null
    }
    title="Users" noun="user" path="/admin/users" canDelete={false} defaults={{ role: "staff" }}
    columns={[
      { header: "Name", cell: (u) => <><strong>{u.name}</strong><br /><span className="text-body-muted">{u.email}</span></> },
      { header: "Role", cell: (u) => u.role },
      { header: "Two-step", cell: (u) => (u.two_factor ? "On" : "Off") },
      { header: "Two-step", cell: (u) => (u.two_factor ? "On" : "Off") },
      { header: "Last sign-in", cell: (u) => (u.last_login_at ? formatDateTime(u.last_login_at) : "Never") },
      { header: "Status", cell: (u) => <Pill on={u.is_active} yes="Active" no="Deactivated" /> },
    ]}
    fields={(row) => [
      { name: "name", label: "Name", required: true },
      ...(row ? [] : [{ name: "email", label: "Email", type: "email" as const, required: true }]),
      { name: "role", label: "Role", type: "select", required: true, options: [{ value: "staff", label: "Staff (bookings, enquiries, gallery, reviews, FAQs)" }, { value: "owner", label: "Owner (everything)" }] },
      ...(row ? [{ name: "is_active", label: "Can sign in", type: "checkbox" as const }] : []),
      { name: "password", label: row ? "New password (leave empty to keep)" : "Password", type: "password", required: !row, help: "At least 12 characters." },
    ]}
    toPayload={(v, existing) => {
      const out: Record<string, unknown> = { ...v };
      if (!out.password) delete out.password;
      if (existing) delete out.email;
      return out;
    }}
  />
  );
};

type Enq = R & { name: string; phone: string; message: string | null; service_interest: string | null; event_date: string | null; status: string; created_at: string };
type PubService = { id: string; name: string; booking_mode: string };
type PubClass = { name: string; batches: { id: string; starts_at: string; seats_left: number }[] };

export const EnquiriesScreen = () => {
  const dialogs = useDialogs();
  async function createBooking(e: Enq, reload: () => Promise<void>) {
    let services: PubService[] = [];
    let classes: PubClass[] = [];
    try {
      [services, classes] = await Promise.all([adminCall<PubService[]>("/services"), adminCall<PubClass[]>("/classes")]);
    } catch (err) {
      await dialogs.confirm({ title: "Could not load services", message: (err as Error).message, confirmLabel: "OK" });
      return;
    }
    const batches = classes.flatMap((c) => c.batches.map((b) => ({ value: b.id, label: `${c.name} · ${formatDateTime(b.starts_at)} (${b.seats_left} seats left)` })));
    await dialogs.form({
      title: `Create a booking for ${e.name}`,
      description: "Uses the normal booking rules (availability, capacity). Choose a service and date, or a class batch.",
      submitLabel: "Create booking",
      initial: { booking_type: "service", event_date: e.event_date ?? "" },
      fields: [
        { name: "booking_type", label: "Type", type: "select", required: true, options: [{ value: "service", label: "Service (needs a date)" }, { value: "class", label: "Class (needs a batch)" }] },
        { name: "service_id", label: "Service", type: "select", options: [{ value: "", label: "(not a service)" }, ...services.map((s) => ({ value: s.id, label: `${s.name}${s.booking_mode === "request" ? " (request)" : ""}` }))] },
        { name: "event_date", label: "Event date", type: "date" },
        { name: "class_batch_id", label: "Class batch", type: "select", options: [{ value: "", label: "(not a class)" }, ...batches] },
        { name: "notes", label: "Notes (optional)", type: "textarea", help: "Empty = the enquiry message is used." },
      ],
      submit: async (v) => {
        const body: Record<string, unknown> = { booking_type: v.booking_type };
        if (v.booking_type === "service") { body.service_id = v.service_id || undefined; body.event_date = v.event_date || undefined; }
        else body.class_batch_id = v.class_batch_id || undefined;
        if (v.notes) body.notes = v.notes;
        const r = await adminCall<{ ref_code: string; status: string }>(`/admin/enquiries/${e.id}/convert`, send("POST", body));
        await dialogs.confirm({ title: "Booking created", message: `Reference ${r.ref_code} (${r.status.replaceAll("_", " ")}). Find it under Bookings.`, confirmLabel: "OK" });
      },
    });
    await reload();
  }
  return (
  <ResourceManager<Enq>
    rowActions={(e, reload) =>
      e.status !== "converted" && e.status !== "closed" ? (
        <button type="button" className="min-h-11 rounded-full bg-gold px-4 text-sm font-semibold text-plum-dark" onClick={() => createBooking(e, reload)}>
          Create booking
        </button>
      ) : null
    }
    title="Enquiries" noun="enquiry" path="/admin/enquiries" canDelete={false} canCreate={false} emptyText="No enquiries yet."
    columns={[
      { header: "From", cell: (e) => <><strong>{e.name}</strong><br /><a className="underline" href={`tel:${e.phone}`}>{e.phone}</a></> },
      { header: "About", cell: (e) => <>{e.service_interest ?? ""}{e.event_date ? ` · ${formatDate(e.event_date)}` : ""}<br /><span className="line-clamp-2 text-body-muted">{e.message}</span></> },
      { header: "Status", cell: (e) => e.status },
      { header: "Received", cell: (e) => formatDateTime(e.created_at) },
    ]}
    fields={() => [{ name: "status", label: "Status", type: "select", required: true, options: ["new", "contacted", "converted", "closed"].map((s) => ({ value: s, label: s })) }]}
  />
  );
};

// ---------------------------------------------------------------- site content
export function SettingsScreen() {
  const dialogs = useDialogs();
  const [data, setData] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(() => adminCall<Record<string, unknown>>("/admin/settings").then(setData).catch((e) => setError(e.message)), []);
  useEffect(() => { void load(); }, [load]);

  async function edit(key: string, title: string, fields: Parameters<typeof dialogs.form>[0]["fields"], toValue: (v: Record<string, unknown>) => unknown, initial: Record<string, unknown>) {
    const saved = await dialogs.form({ title, fields, initial, submit: async (v) => { await adminCall(`/admin/settings/${key}`, send("PUT", { value: toValue(v) })); } });
    if (saved) await load();
  }
  const biz = (data?.business ?? {}) as Record<string, unknown>;
  const hours = (data?.hours ?? []) as { days: string; opens: string; closes: string }[];
  const stats = (data?.stats ?? []) as { label: string; value: string }[];
  const clean = (o: Record<string, unknown>): Record<string, unknown> => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== null && v !== "" && !(typeof v === "object" && v !== null && !Array.isArray(v) && !Object.keys(clean(v as Record<string, unknown>)).length)).map(([k, v]) => [k, v && typeof v === "object" && !Array.isArray(v) ? clean(v as Record<string, unknown>) : v]));

  const Card = ({ title, children, onEdit }: { title: string; children: React.ReactNode; onEdit: () => void }) => (
    <section className="rounded-2xl border border-line bg-surface p-5">
      <div className="flex items-start justify-between gap-3"><h2 className="text-xl text-heading">{title}</h2><button onClick={onEdit} className="min-h-11 rounded-full bg-gold px-5 text-sm font-semibold text-plum-dark">Edit</button></div>
      <div className="mt-2 text-sm text-body-muted">{children}</div>
    </section>
  );
  return (
    <div className="mx-auto max-w-4xl">
      <h1 className="mb-2 text-3xl text-heading">Site content</h1>
      <p className="mb-6 text-body-muted">Business details shown in the footer, contact page and Google listing data. Changes appear on the site within seconds.</p>
      {error && <p role="alert" className="mb-4 rounded-xl bg-danger/10 p-3 text-danger">{error}</p>}
      <div className="space-y-4">
        <Card title="Business details" onEdit={() => edit("business", "Business details", [
          { name: "phone", label: "Phone" }, { name: "whatsapp", label: "WhatsApp number" }, { name: "email", label: "Email", type: "email" },
          { name: "address.street", label: "Street" }, { name: "address.locality", label: "Town / area" }, { name: "address.region", label: "State" }, { name: "address.postal_code", label: "PIN code" },
          { name: "map_url", label: "Google Maps link" }, { name: "geo.lat", label: "Latitude", type: "number" }, { name: "geo.lng", label: "Longitude", type: "number" },
          { name: "price_range", label: "Price range", placeholder: "₹₹" },
          { name: "social.instagram", label: "Instagram handle" }, { name: "social.facebook", label: "Facebook link" }, { name: "social.youtube", label: "YouTube link" }, { name: "social.google_reviews", label: "Google reviews link" },
        ], (v) => clean(v), biz)}>
          {Object.keys(biz).length ? <pre className="whitespace-pre-wrap font-sans">{JSON.stringify(biz, null, 2)}</pre> : "Nothing entered yet."}
        </Card>
        <Card title="Opening hours" onEdit={() => edit("hours", "Opening hours", [{ name: "text", label: "One line per rule", type: "textarea", help: "Example: Mon-Sat 09:00-19:00" }],
          (v) => String(v.text ?? "").split("\n").map((l) => l.trim()).filter(Boolean).map((l) => { const m = l.match(/^(.+?)\s+(\d{1,2}:\d{2})\s*-\s*(\d{1,2}:\d{2})$/); return m ? { days: m[1], opens: m[2].padStart(5, "0"), closes: m[3].padStart(5, "0") } : { days: l, opens: "", closes: "" }; }),
          { text: hours.map((h) => `${h.days} ${h.opens}-${h.closes}`).join("\n") })}>
          {hours.length ? hours.map((h) => <div key={h.days}>{h.days}: {h.opens} to {h.closes}</div>) : "Nothing entered yet."}
        </Card>
        <Card title="Home page numbers" onEdit={() => edit("stats", "Home page numbers", [{ name: "text", label: "One per line", type: "textarea", help: "Only real, verifiable numbers. Example: Brides served: 250" }],
          (v) => String(v.text ?? "").split("\n").map((l) => l.trim()).filter(Boolean).map((l) => { const i = l.lastIndexOf(":"); return { label: l.slice(0, i).trim(), value: l.slice(i + 1).trim() }; }),
          { text: stats.map((s) => `${s.label}: ${s.value}`).join("\n") })}>
          {stats.length ? stats.map((s) => <div key={s.label}>{s.label}: {s.value}</div>) : "Hidden until you add some."}
        </Card>
        <Card title="Announcement banner" onEdit={() => edit("announcement", "Announcement banner", [{ name: "text", label: "Text (empty to remove)" }, { name: "href", label: "Link (optional)", placeholder: "/book" }], (v) => clean(v), (data?.announcement ?? {}) as Record<string, unknown>)}>
          {(data?.announcement as { text?: string } | undefined)?.text ?? "No banner."}
        </Card>
        <Card title="Home page hero" onEdit={() => edit("hero", "Home page hero", [{ name: "headline", label: "Headline" }, { name: "subheadline", label: "Sub-headline" }, { name: "video_url", label: "Video link", help: "Portrait, 720p, 10-15 s, under 3 MB." }, { name: "poster_url", label: "Poster image link" }], (v) => clean(v), (data?.hero ?? {}) as Record<string, unknown>)}>
          {JSON.stringify(data?.hero ?? {}) === "{}" ? "Using the default (sample) hero." : <pre className="whitespace-pre-wrap font-sans">{JSON.stringify(data?.hero, null, 2)}</pre>}
        </Card>
        <Card title="Default advance %" onEdit={() => edit("advance_percent_default", "Default advance %", [{ name: "v", label: "Percent", type: "number", required: true, min: 1, max: 100 }], (v) => Number(v.v), { v: data?.advance_percent_default })}>
          {data?.advance_percent_default != null ? `${data.advance_percent_default}%` : "Not set (each service has its own)."}
        </Card>
        <Card title="Referral programme" onEdit={() => edit("referral", "Referral programme", [
          { name: "friend_percent", label: "Discount for the friend (%)", type: "number", required: true, min: 1, max: 90 },
          { name: "reward_rupees", label: "Thank-you credit for the referrer (rupees)", type: "number", required: true, min: 1 },
        ], (v) => ({ friend_percent: Number(v.friend_percent), reward_paise: Math.round(Number(v.reward_rupees) * 100) }), { friend_percent: (data?.referral as { friend_percent?: number } | undefined)?.friend_percent, reward_rupees: ((data?.referral as { reward_paise?: number } | undefined)?.reward_paise ?? 0) / 100 || undefined })}>
          {data?.referral ? `Friend gets ${(data.referral as { friend_percent: number }).friend_percent}% off; the referrer gets ${formatRupees((data.referral as { reward_paise: number }).reward_paise)} credit once the friend's booking is confirmed.` : "Off. Set the two amounts to turn it on; customers can then ask for their code at /refer."}
        </Card>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- calendar
type Day = { blocked: boolean; reason: string | null; bookings: { id: string; ref_code: string; status: string; title: string; customer_name: string; start_at: string | null }[] };
export function CalendarScreen() {
  const dialogs = useDialogs();
  const now = new Date();
  const [ym, setYm] = useState({ y: now.getFullYear(), m: now.getMonth() + 1 });
  const [days, setDays] = useState<Record<string, Day> | null>(null);
  const [picked, setPicked] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const key = `${ym.y}-${String(ym.m).padStart(2, "0")}`;
  const load = useCallback(async () => { try { setError(null); setDays((await adminCall<{ days: Record<string, Day> }>(`/admin/calendar?month=${key}`)).days); } catch (e) { setError((e as Error).message); } }, [key]);
  useEffect(() => { void load(); }, [load]);

  const first = new Date(Date.UTC(ym.y, ym.m - 1, 1));
  const lead = (first.getUTCDay() + 6) % 7;
  const count = new Date(Date.UTC(ym.y, ym.m, 0)).getUTCDate();
  const shift = (d: number) => { const t = new Date(Date.UTC(ym.y, ym.m - 1 + d, 1)); setYm({ y: t.getUTCFullYear(), m: t.getUTCMonth() + 1 }); setPicked(null); };
  const day = picked && days ? days[picked] : null;

  async function block(iso: string) {
    const v = await dialogs.form({ title: `Block ${formatDate(iso)}`, description: "Customers won't be able to book this date. Existing bookings are not cancelled.", fields: [{ name: "reason", label: "Reason (private)" }], submitLabel: "Block date", submit: async (x) => { await adminCall("/admin/blocked-dates", send("POST", { date: iso, reason: x.reason })); } });
    if (v) await load();
  }
  async function unblock(iso: string) {
    if (!(await dialogs.confirm({ title: `Unblock ${formatDate(iso)}?`, message: "Customers will be able to book this date again.", confirmLabel: "Unblock" }))) return;
    const list = await adminCall<{ id: string; date: string }[]>(`/admin/blocked-dates?from=${iso}`);
    const b = list.find((x) => x.date === iso);
    if (b) { await adminCall(`/admin/blocked-dates/${b.id}`, send("DELETE")); await load(); }
  }
  return (
    <div className="mx-auto max-w-5xl">
      <h1 className="mb-4 text-3xl text-heading">Calendar</h1>
      {error && <p role="alert" className="mb-4 rounded-xl bg-danger/10 p-3 text-danger">{error}</p>}
      <div className="mb-3 flex items-center justify-between">
        <button onClick={() => shift(-1)} className="min-h-11 rounded-full border border-gold px-4 font-semibold text-heading">‹ Prev</button>
        <h2 className="font-serif text-2xl text-heading">{first.toLocaleDateString("en-IN", { month: "long", year: "numeric", timeZone: "UTC" })}</h2>
        <button onClick={() => shift(1)} className="min-h-11 rounded-full border border-gold px-4 font-semibold text-heading">Next ›</button>
      </div>
      <div className="grid grid-cols-7 gap-1 text-center text-xs font-semibold text-body-muted" aria-hidden>{["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((d) => <div key={d}>{d}</div>)}</div>
      <div className="mt-1 grid grid-cols-7 gap-1">
        {Array.from({ length: lead }).map((_, i) => <div key={`e${i}`} />)}
        {Array.from({ length: count }).map((_, i) => {
          const iso = `${key}-${String(i + 1).padStart(2, "0")}`;
          const d = days?.[iso];
          return (
            <button key={iso} onClick={() => setPicked(iso)} aria-pressed={picked === iso} aria-label={`${formatDate(iso)}: ${d?.bookings.length ?? 0} bookings${d?.blocked ? ", blocked" : ""}`} className={`min-h-16 rounded-xl border p-1 text-left text-sm ${picked === iso ? "border-gold bg-section" : "border-line bg-surface hover:bg-surface-hi"} ${d?.blocked ? "bg-white/10" : ""}`}>
              <span className="font-semibold">{i + 1}</span>
              {d && d.bookings.length > 0 && <span className="mt-1 block rounded-full bg-gold px-1.5 text-center text-xs font-semibold text-plum-dark">{d.bookings.length}</span>}
              {d?.blocked && <span className="block text-[10px] text-body-muted">Blocked</span>}
            </button>
          );
        })}
      </div>
      {picked && day && (
        <section className="mt-6 rounded-2xl border border-line bg-surface p-5" aria-live="polite">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-xl text-heading">{formatDate(picked)}</h3>
            {day.blocked ? <button onClick={() => unblock(picked)} className="min-h-11 rounded-full border border-gold px-4 text-sm font-semibold text-heading">Unblock{day.reason ? ` (${day.reason})` : ""}</button> : <button onClick={() => block(picked)} className="min-h-11 rounded-full bg-gold px-4 text-sm font-semibold text-plum-dark">Block this date</button>}
          </div>
          {day.bookings.length === 0 ? <p className="mt-2 text-body-muted">No bookings.</p> : (
            <ul className="mt-3 space-y-2">{day.bookings.map((b) => <li key={b.id} className="flex flex-wrap justify-between gap-2 rounded-xl bg-section p-3 text-sm"><span><strong>{b.title}</strong> · {b.customer_name}</span><span>{b.ref_code} · {b.status}</span></li>)}</ul>
          )}
        </section>
      )}
    </div>
  );
}
