import type { Metadata } from "next";
import { GalleryScreen } from "@/components/admin/screens";

export const metadata: Metadata = { title: "Gallery" };

export default function Page() {
  return <GalleryScreen />;
}
