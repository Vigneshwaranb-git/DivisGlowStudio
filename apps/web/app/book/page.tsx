import type { Metadata } from "next";
import { Suspense } from "react";
import { BookingWizard } from "@/components/booking/booking-wizard";
import { PageHero, Section } from "@/components/ui";
import { getClasses, getServices } from "@/lib/api";

export const revalidate = 300;

export const metadata: Metadata = {
  title: "Book Your Date",
  description: "Book bridal makeup, party makeup or a saree class at Divi's Glow Studio.",
  alternates: { canonical: "/book" },
};

export default async function BookPage() {
  const [services, classes] = await Promise.all([getServices(), getClasses()]);
  return (
    <>
      <PageHero eyebrow="Booking" title="Reserve your date" intro="Choose a service, pick a date and secure it with a small advance." />
      <Section>
        <Suspense fallback={<p className="text-center text-body-muted">Loading…</p>}>
          <BookingWizard services={services} classes={classes} />
        </Suspense>
      </Section>
    </>
  );
}
