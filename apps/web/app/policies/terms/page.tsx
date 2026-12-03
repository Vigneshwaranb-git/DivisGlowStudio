import type { Metadata } from "next";
import { PolicyPage } from "@/components/policy-page";
import { getSettings } from "@/lib/api";
import { terms } from "@/lib/policies";

export const revalidate = 300;
// Plain-language policy pages need no search ranking of their own
export const metadata: Metadata = { title: terms.title, robots: { index: false } };

export default async function Page() {
  return <PolicyPage policy={terms} settings={await getSettings()} />;
}
