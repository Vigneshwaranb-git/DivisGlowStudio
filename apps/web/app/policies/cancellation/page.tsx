import type { Metadata } from "next";
import { PolicyPage } from "@/components/policy-page";
import { getSettings } from "@/lib/api";
import { cancellation } from "@/lib/policies";

export const revalidate = 300;
// Plain-language policy pages need no search ranking of their own
export const metadata: Metadata = { title: cancellation.title, robots: { index: false } };

export default async function Page() {
  return <PolicyPage policy={cancellation} settings={await getSettings()} />;
}
