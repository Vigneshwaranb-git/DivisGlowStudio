import { Button, PageHero, Section } from "@/components/ui";

/** Shown instead of a 500 when the API can't be reached for a detail page. */
export function Unavailable({ what = "this page" }: { what?: string }) {
  return (
    <>
      <PageHero title="Back in a moment" intro={`We couldn't load ${what} right now.`} />
      <Section>
        <div className="mx-auto max-w-md space-y-5 text-center">
          <p className="text-body-muted">Please try again in a minute, or get in touch and we&apos;ll help you directly.</p>
          <div className="flex flex-wrap justify-center gap-3">
            <Button href="/contact">Contact us</Button>
            <Button href="/" variant="outline">Home</Button>
          </div>
        </div>
      </Section>
    </>
  );
}
