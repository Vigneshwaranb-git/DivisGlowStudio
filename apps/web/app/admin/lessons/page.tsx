import type { Metadata } from "next";
import { LessonsScreen } from "@/components/admin/lessons-screen";

export const metadata: Metadata = { title: "Class videos" };

export default function Page() {
  return <LessonsScreen />;
}
