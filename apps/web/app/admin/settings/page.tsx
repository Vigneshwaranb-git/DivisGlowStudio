import type { Metadata } from "next";
import { SettingsScreen } from "@/components/admin/screens";

export const metadata: Metadata = { title: "Site content" };

export default function Page() {
  return <SettingsScreen />;
}
