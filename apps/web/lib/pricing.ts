/**
 * Price PREVIEW for the wizard. Mirrors apps/api/app/services/pricing.py (integer paise, advance
 * rounded up). The server recomputes everything on booking; the confirmed amounts come from it.
 */
export function advanceFor(totalPaise: number, percent: number): number {
  if (totalPaise <= 0) return 0;
  const pct = Math.max(1, Math.min(percent, 100));
  return Math.min(totalPaise, Math.floor((totalPaise * pct + 99) / 100));
}

export type Preview = { subtotal: number; discount: number; total: number; advance: number };

export function previewTotals(args: {
  base: number;
  addons: number[];
  discount?: number;
  advancePercent: number;
  fullPayment?: boolean;
}): Preview {
  const subtotal = args.base + args.addons.reduce((a, b) => a + b, 0);
  const discount = Math.max(0, Math.min(args.discount ?? 0, subtotal));
  const total = subtotal - discount;
  return { subtotal, discount, total, advance: args.fullPayment ? total : advanceFor(total, args.advancePercent) };
}
