import type { Metadata } from "next";
import { ReferralForm } from "@/components/referral-form";
import { PageHero } from "@/components/ui";

export const metadata: Metadata = { title: "Refer a friend", description: "Share your code with a friend: they save on their booking and we thank you.", robots: { index: false } };

export default function ReferPage() {
  return (
    <>
      <PageHero title="Refer a friend" intro="Already booked with us? Get your personal code to share with friends and family." />
      <div className="mx-auto max-w-3xl px-4 py-12">
        <ReferralForm />
      </div>
    </>
  );
}
