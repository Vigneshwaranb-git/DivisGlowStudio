import type { Metadata } from "next";
import { ReviewsScreen } from "@/components/admin/screens";

export const metadata: Metadata = { title: "Reviews" };

export default function Page() {
  return <ReviewsScreen />;
}
