import type { Metadata } from "next";
import { CouponsScreen } from "@/components/admin/screens";

export const metadata: Metadata = { title: "Coupons" };

export default function Page() {
  return <CouponsScreen />;
}
