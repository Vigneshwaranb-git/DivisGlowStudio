import type { Metadata } from "next";
import { EnquiriesScreen } from "@/components/admin/screens";

export const metadata: Metadata = { title: "Enquiries" };

export default function Page() {
  return <EnquiriesScreen />;
}
