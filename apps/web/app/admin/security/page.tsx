import type { Metadata } from "next";
import { SecurityScreen } from "@/components/admin/security-screen";

export const metadata: Metadata = { title: "Security" };

export default function Page() {
  return <SecurityScreen />;
}
