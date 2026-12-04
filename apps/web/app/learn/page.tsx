import type { Metadata } from "next";
import { LearnApp } from "@/components/learn-app";
import { PageHero } from "@/components/ui";

export const metadata: Metadata = { title: "Student area", description: "Watch your class lessons.", robots: { index: false } };

export default function LearnPage() {
  return (
    <>
      <PageHero eyebrow="Students" title="Your class lessons" intro="Recorded lessons for the classes you have joined." />
      <div className="mx-auto max-w-5xl px-4 py-12">
        <LearnApp />
      </div>
    </>
  );
}
