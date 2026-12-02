import { PageHero, Prose } from "@/components/ui";

/** Placeholder body until the studio's real policy text is entered (launch blocker, see docs/PROGRESS.md). */
export function PolicyPage({ title }: { title: string }) {
  return (
    <>
      <PageHero title={title} />
      <Prose>
        <p className="text-ink-muted">This policy is being finalised and will be published before launch.</p>
      </Prose>
    </>
  );
}
