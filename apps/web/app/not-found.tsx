import { Button, PageHero, Section } from "@/components/ui";

export default function NotFound() {
  return (
    <>
      <PageHero title="Page not found" intro="The page you're looking for doesn't exist." />
      <Section>
        <div className="text-center"><Button href="/">Back to home</Button></div>
      </Section>
    </>
  );
}
