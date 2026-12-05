import { PageHero } from "@/components/ui";
import { countTbd, fillTokens, type Policy } from "@/lib/policies";
import { phoneNumber } from "@/lib/settings";
import type { SiteSettings } from "@/lib/types";

/** Highlights `[TBD: ...]` markers so the owner can see what still needs a decision. Never reaches production (build check). */
function Text({ children }: { children: string }) {
  return (
    <>
      {children.split(/(\[TBD[^\]]*\])/).map((part, i) =>
        part.startsWith("[TBD") ? (
          <mark key={i} className="rounded bg-gold-light/70 px-1 text-plum-dark">
            {part}
          </mark>
        ) : (
          part
        ),
      )}
    </>
  );
}

export function PolicyPage({ policy, settings }: { policy: Policy; settings: SiteSettings }) {
  const contact = { email: settings.business?.email, phone: phoneNumber(settings) };
  const fill = (s: string) => fillTokens(s, contact);
  const tbd = countTbd(policy);
  return (
    <>
      <PageHero title={policy.title} intro={`Last updated ${policy.updated}`} />
      <div className="mx-auto max-w-3xl space-y-8 px-4 py-14 text-body">
        {tbd > 0 && (
          <p role="note" className="rounded-2xl border border-gold bg-gold-light/30 p-4 text-sm">
            <strong>Draft for the studio to complete:</strong> {tbd} highlighted item{tbd > 1 ? "s" : ""} need the owner&apos;s decision.
            A production build will not pass until they are filled in (<code>lib/policies.ts</code>).
          </p>
        )}
        <p className="text-lg">
          <Text>{fill(policy.intro)}</Text>
        </p>
        {policy.sections.map((s) => (
          <section key={s.heading} aria-labelledby={`h-${s.heading.replace(/\W+/g, "-").toLowerCase()}`}>
            <h2 id={`h-${s.heading.replace(/\W+/g, "-").toLowerCase()}`} className="mb-3 text-2xl text-heading">
              {s.heading}
            </h2>
            {s.paragraphs?.map((p) => (
              <p key={p} className="mb-3">
                <Text>{fill(p)}</Text>
              </p>
            ))}
            {s.bullets && (
              <ul className="list-disc space-y-2 pl-6">
                {s.bullets.map((b) => (
                  <li key={b}>
                    <Text>{fill(b)}</Text>
                  </li>
                ))}
              </ul>
            )}
          </section>
        ))}
      </div>
    </>
  );
}
