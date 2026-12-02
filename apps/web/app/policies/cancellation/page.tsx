import type { Metadata } from "next";
import { PolicyPage } from "@/components/policy-page";

// Not indexed until the real policy text is published (launch blocker).
export const metadata: Metadata = { title: "Cancellation & Refund Policy", robots: { index: false } };

export default function Page() {
  return <PolicyPage title="Cancellation & Refund Policy" />;
}
