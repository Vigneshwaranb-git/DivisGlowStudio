import type { Metadata } from "next";
import { BookingStatusView } from "@/components/booking/booking-status";
import { PageHero, Section } from "@/components/ui";

export const metadata: Metadata = {
  title: "Your Booking",
  robots: { index: false, follow: false }, // private: never indexed
};

export default async function BookingPage({ params }: { params: Promise<{ ref: string }> }) {
  const { ref } = await params;
  return (
    <>
      <PageHero eyebrow="Booking" title="Your booking" />
      <Section>
        <BookingStatusView reference={ref} />
      </Section>
    </>
  );
}
