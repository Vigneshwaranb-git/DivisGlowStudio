import type { Metadata } from "next";
import Link from "next/link";
import { BatchesScreen } from "@/components/admin/screens";

export const metadata: Metadata = { title: "Class batches" };

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return (
    <>
      <p className="mx-auto mb-4 max-w-6xl text-sm"><Link href="/admin/classes" className="text-heading underline">&larr; All classes</Link></p>
      <BatchesScreen classId={id} />
    </>
  );
}
