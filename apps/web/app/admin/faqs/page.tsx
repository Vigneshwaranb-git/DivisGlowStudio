import type { Metadata } from "next";
import { FaqsScreen } from "@/components/admin/screens";

export const metadata: Metadata = { title: "FAQs" };

export default function Page() {
  return <FaqsScreen />;
}
