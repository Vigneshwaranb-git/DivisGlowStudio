import type { Metadata } from "next";
import { LocationsScreen } from "@/components/admin/screens";

export const metadata: Metadata = { title: "Area pages" };

export default function Page() {
  return <LocationsScreen />;
}
