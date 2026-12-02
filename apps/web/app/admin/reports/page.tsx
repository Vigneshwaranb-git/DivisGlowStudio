import type { Metadata } from "next";
import { ReportsScreen } from "@/components/admin/reports-screen";

export const metadata: Metadata = { title: "Reports" };

export default function Page() {
  return <ReportsScreen />;
}
