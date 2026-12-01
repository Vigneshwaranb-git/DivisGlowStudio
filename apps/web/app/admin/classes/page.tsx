import type { Metadata } from "next";
import { ClassesScreen } from "@/components/admin/screens";

export const metadata: Metadata = { title: "Classes" };

export default function Page() {
  return <ClassesScreen />;
}
