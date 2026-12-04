import type { Metadata } from "next";
import { AgentScreen } from "@/components/admin/agent-screen";

export const metadata: Metadata = { title: "Agents" };

export default function Page() {
  return <AgentScreen />;
}
