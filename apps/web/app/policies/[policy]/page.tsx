import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { PageHero, Prose } from "@/components/ui";

const policies: Record<string, string> = {
  cancellation: "Cancellation & Refund Policy",
  privacy: "Privacy Policy",
  terms: "Terms of Service",
};

type Props = { params: Promise<{ policy: string }> };

export const dynamicParams = false;
export function generateStaticParams() {
  return Object.keys(policies).map((policy) => ({ policy }));
}

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { policy } = await params;
  // Not indexed until the real policy text is published (launch blocker).
  return { title: policies[policy] ?? "Policy", robots: { index: false } };
}

export default async function PolicyPage({ params }: Props) {
  const { policy } = await params;
  const title = policies[policy];
  if (!title) notFound();
  return (
    <>
      <PageHero title={title} />
      <Prose>
        <p className="text-ink-muted">
          This policy is being finalised and will be published before launch.
        </p>
      </Prose>
    </>
  );
}
