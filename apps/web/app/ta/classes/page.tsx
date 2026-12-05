import { MediaImage } from "@/components/media-image";
import { TamilPage, tamilMeta } from "@/components/tamil";
import { Button, Card, PageHero, Section } from "@/components/ui";
import { getClasses, getTamil } from "@/lib/api";
import { formatDate, priceFrom } from "@/lib/format";
import { pick, ta } from "@/lib/i18n";
import { classCover } from "@/lib/slots";

export const revalidate = 300;
export const metadata = tamilMeta("/ta/classes", ta("classes.title"), ta("classes.intro"));

export default async function TamilClasses() {
  const [classes, tr] = await Promise.all([getClasses(), getTamil()]);
  return (
    <TamilPage>
      <PageHero eyebrow={ta("classes.eyebrow")} title={ta("classes.title")} intro={ta("classes.intro")} />
      <Section>
        {classes.length === 0 ? (
          <p className="text-center text-body-muted">{ta("classes.empty")}</p>
        ) : (
          <div className="grid gap-6 md:grid-cols-2">
            {classes.map((c) => {
              const next = c.batches[0];
              const summary = pick(tr, "class", c.id, "summary", c.summary);
              return (
                <Card key={c.id} className="overflow-hidden p-0">
                  <MediaImage media={classCover(c)} fill sizes="(min-width: 768px) 50vw, 100vw" wrapperClassName="aspect-[16/9]" />
                  <div className="p-6">
                    <h2 className="text-2xl text-heading">{pick(tr, "class", c.id, "name", c.name)}</h2>
                    {summary && <p className="mt-2 text-body-muted">{summary}</p>}
                    {c.duration_text && <p className="mt-3 text-sm">{ta("classes.duration")}: {c.duration_text}</p>}
                    <p className="text-sm font-semibold">{priceFrom(c.fee_paise, ta("price.fee"))}</p>
                    <p className="mt-3 text-sm text-body-muted">
                      {next
                        ? `${ta("classes.next_batch")}: ${formatDate(next.starts_at)} (${next.seats_left > 0 ? `${next.seats_left} ${ta("classes.seats_left")}` : ta("classes.full")})`
                        : ta("classes.no_batch")}
                    </p>
                    <div className="mt-5"><Button href={`/classes/${c.slug}`}>{ta("btn.view_details")}</Button></div>
                  </div>
                </Card>
              );
            })}
          </div>
        )}
      </Section>
    </TamilPage>
  );
}
