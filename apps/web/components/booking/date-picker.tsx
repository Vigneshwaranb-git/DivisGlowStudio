"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import type { DayStatus } from "@/lib/booking-api";

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function monthKey(y: number, m: number) {
  return `${y}-${String(m).padStart(2, "0")}`;
}

const STYLE: Record<DayStatus, string> = {
  available: "bg-surface text-body hover:bg-surface-hi border-line",
  limited: "bg-gold/25 text-body hover:bg-gold hover:text-plum-dark border-gold",
  booked: "bg-white/5 text-body-muted line-through cursor-not-allowed border-transparent",
  blocked: "bg-white/5 text-body-muted cursor-not-allowed border-transparent",
  past: "text-body-muted/50 cursor-not-allowed border-transparent",
};

type Props = {
  year: number;
  month: number; // 1-12
  days: Record<string, DayStatus> | null; // null while loading
  selected: string | null;
  onSelect: (iso: string) => void;
  onMonthChange: (year: number, month: number) => void;
  canGoBack: boolean;
};

export function DatePicker({ year, month, days, selected, onSelect, onMonthChange, canGoBack }: Props) {
  const first = new Date(Date.UTC(year, month - 1, 1));
  const lead = (first.getUTCDay() + 6) % 7; // Monday-first
  const count = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const title = first.toLocaleDateString("en-IN", { month: "long", year: "numeric", timeZone: "UTC" });
  const go = (d: number) => {
    const t = new Date(Date.UTC(year, month - 1 + d, 1));
    onMonthChange(t.getUTCFullYear(), t.getUTCMonth() + 1);
  };

  return (
    <div className="rounded-2xl border border-line bg-surface p-4">
      <div className="mb-3 flex items-center justify-between">
        <button type="button" onClick={() => go(-1)} disabled={!canGoBack} aria-label="Previous month" className="inline-flex size-11 items-center justify-center rounded-full hover:bg-surface-hi disabled:opacity-30">
          <ChevronLeft className="size-5" aria-hidden />
        </button>
        <h3 className="font-serif text-xl text-heading" aria-live="polite">{title}</h3>
        <button type="button" onClick={() => go(1)} aria-label="Next month" className="inline-flex size-11 items-center justify-center rounded-full hover:bg-surface-hi">
          <ChevronRight className="size-5" aria-hidden />
        </button>
      </div>
      <div className="grid grid-cols-7 gap-1 text-center text-xs font-semibold text-body-muted" aria-hidden>
        {WEEKDAYS.map((d) => <div key={d}>{d}</div>)}
      </div>
      <div className={`mt-1 grid grid-cols-7 gap-1 ${days ? "" : "opacity-50"}`}>
        {Array.from({ length: lead }).map((_, i) => <div key={`e${i}`} />)}
        {Array.from({ length: count }).map((_, i) => {
          const iso = `${monthKey(year, month)}-${String(i + 1).padStart(2, "0")}`;
          const status = days?.[iso] ?? "past";
          const pickable = days != null && (status === "available" || status === "limited");
          const label = `${new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-IN", { dateStyle: "full", timeZone: "UTC" })}: ${status}`;
          return (
            <button
              key={iso}
              type="button"
              disabled={!pickable}
              aria-label={label}
              aria-pressed={selected === iso}
              onClick={() => onSelect(iso)}
              className={`aspect-square min-h-11 rounded-xl border text-sm font-medium transition ${STYLE[status]} ${selected === iso ? "!border-gold !bg-plum !text-ivory" : ""}`}
            >
              {i + 1}
            </button>
          );
        })}
      </div>
      <ul className="mt-4 flex flex-wrap gap-x-4 gap-y-1 text-xs text-body-muted">
        <li><span className="mr-1 inline-block size-3 rounded border border-line bg-surface align-middle" />Available</li>
        <li><span className="mr-1 inline-block size-3 rounded border border-gold bg-gold-light/50 align-middle" />Limited</li>
        <li><span className="mr-1 inline-block size-3 rounded bg-white/10 align-middle" />Booked / closed</li>
      </ul>
    </div>
  );
}
