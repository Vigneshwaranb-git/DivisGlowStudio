import type { Metadata } from "next";
import { BookingsPanel } from "@/components/admin/bookings-panel";

export const metadata: Metadata = { title: "Bookings" };

export default function AdminPage() {
  return <BookingsPanel />;
}
