import type { Metadata } from "next";
import { TamilTextScreen } from "@/components/admin/tamil-screen";

export const metadata: Metadata = { title: "Tamil text" };

export default function Page() {
  return <TamilTextScreen />;
}
