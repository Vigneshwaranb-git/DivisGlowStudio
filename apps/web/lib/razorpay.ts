// Razorpay Checkout (hosted by Razorpay; we never see card data). Use test keys (rzp_test_*) outside production.

type CheckoutSuccess = { razorpay_payment_id: string; razorpay_order_id: string; razorpay_signature: string };
type CheckoutOptions = {
  key: string;
  order_id: string;
  amount: number;
  currency: string;
  name: string;
  description: string;
  prefill?: { name?: string; contact?: string; email?: string };
  theme?: { color: string };
  handler: (r: CheckoutSuccess) => void;
  modal?: { ondismiss?: () => void };
};
declare global {
  interface Window {
    Razorpay?: new (o: CheckoutOptions) => { open(): void; on(ev: string, cb: (r: unknown) => void): void };
  }
}

const SRC = "https://checkout.razorpay.com/v1/checkout.js";

export function loadCheckout(): Promise<boolean> {
  if (typeof window === "undefined") return Promise.resolve(false);
  if (window.Razorpay) return Promise.resolve(true);
  return new Promise((resolve) => {
    const s = document.createElement("script");
    s.src = SRC;
    s.async = true;
    s.onload = () => resolve(true);
    s.onerror = () => resolve(false);
    document.body.appendChild(s);
  });
}

export async function openCheckout(opts: Omit<CheckoutOptions, "theme">): Promise<void> {
  if (!(await loadCheckout()) || !window.Razorpay) throw new Error("Could not load the payment window. Check your connection.");
  new window.Razorpay({ ...opts, theme: { color: "#4A1C3B" } }).open();
}
