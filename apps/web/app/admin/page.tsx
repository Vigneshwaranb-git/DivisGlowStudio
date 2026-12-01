import type { Metadata } from "next";
import { BookingsPanel } from "@/components/admin/bookings-panel";
import { PageHero, Section } from "@/components/ui";

export const metadata: Metadata = { title: "Admin", robots: { index: false, follow: false } };

export default function AdminPage() {
  return (
    <>
      <PageHero title="Studio admin" intro="Approve requests, take payments and keep the calendar in order." />
      <Section>
        <BookingsPanel />
      </Section>
    </>
  );
}
