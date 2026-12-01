import type { Metadata } from "next";
import { Suspense } from "react";
import { LoginForm } from "@/components/admin/login-form";
import { PageHero, Section } from "@/components/ui";

export const metadata: Metadata = { title: "Admin sign in", robots: { index: false, follow: false } };

export default function AdminLoginPage() {
  return (
    <>
      <PageHero title="Studio admin" />
      <Section>
        <Suspense>
          <LoginForm />
        </Suspense>
      </Section>
    </>
  );
}
