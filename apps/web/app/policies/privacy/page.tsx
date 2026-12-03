import type { Metadata } from "next";
import { PolicyPage } from "@/components/policy-page";
import { getSettings } from "@/lib/api";
import { privacy } from "@/lib/policies";

export const revalidate = 300;
// Plain-language policy pages need no search ranking of their own
export const metadata: Metadata = { title: privacy.title, robots: { index: false } };

export default async function Page() {
  return <PolicyPage policy={privacy} settings={await getSettings()} />;
}
