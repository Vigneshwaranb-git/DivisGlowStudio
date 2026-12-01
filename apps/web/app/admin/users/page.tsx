import type { Metadata } from "next";
import { UsersScreen } from "@/components/admin/screens";

export const metadata: Metadata = { title: "Users" };

export default function Page() {
  return <UsersScreen />;
}
