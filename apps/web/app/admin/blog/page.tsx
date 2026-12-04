import type { Metadata } from "next";
import { BlogScreen } from "@/components/admin/screens";

export const metadata: Metadata = { title: "Blog" };

export default function Page() {
  return <BlogScreen />;
}
