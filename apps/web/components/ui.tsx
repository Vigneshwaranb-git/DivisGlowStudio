import Link from "next/link";
import { Reveal } from "./reveal";

type ButtonProps = {
  href: string;
  children: React.ReactNode;
  variant?: "primary" | "outline" | "gold";
  external?: boolean;
};

const variants = {
  primary: "bg-gold text-plum-dark hover:bg-gold-light",
  outline: "border border-gold text-heading hover:bg-surface-hi",
  gold: "bg-gold text-plum-dark hover:bg-gold-light",
};

export function Button({ href, children, variant = "primary", external }: ButtonProps) {
  const cls = `inline-flex min-h-11 items-center justify-center rounded-full px-7 py-2.5 text-sm font-semibold transition ${variant === "outline" ? "" : "btn-shine "}${variants[variant]}`;
  return external ? (
    <a href={href} className={cls} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ) : (
    <Link href={href} className={cls}>
      {children}
    </Link>
  );
}

export function Section({
  title,
  eyebrow,
  intro,
  children,
  tone = "ivory",
  id,
}: {
  title?: string;
  eyebrow?: string;
  intro?: string;
  children: React.ReactNode;
  tone?: "ivory" | "blush";
  id?: string;
}) {
  return (
    <section id={id} className={tone === "blush" ? "bg-section [&_.text-body-muted]:text-body/85" : ""}>
      <div className="mx-auto max-w-6xl px-4 py-16 md:py-24">
        {(title || eyebrow) && (
          <Reveal className="mx-auto mb-12 max-w-2xl text-center">
            {eyebrow && (
              <p className="text-sm font-semibold uppercase tracking-widest text-gold">{eyebrow}</p>
            )}
            {title && <h2 className="mt-2 text-3xl text-heading md:text-5xl">{title}</h2>}
            <div className="mx-auto mt-4 h-px w-16 bg-gold" aria-hidden />
            {intro && <p className="mt-4 text-body-muted">{intro}</p>}
          </Reveal>
        )}
        {children}
      </div>
    </section>
  );
}

export function PageHero({ title, intro, eyebrow }: { title: string; intro?: string; eyebrow?: string }) {
  return (
    <div className="bg-plum text-ivory">
      <div className="mx-auto max-w-6xl px-4 py-16 text-center md:py-24">
        {eyebrow && <p className="text-sm font-semibold uppercase tracking-widest text-gold-light">{eyebrow}</p>}
        <h1 className="mx-auto mt-2 max-w-3xl text-4xl md:text-6xl">{title}</h1>
        {intro && <p className="mx-auto mt-5 max-w-2xl text-lg text-ivory/85">{intro}</p>}
      </div>
    </div>
  );
}

export function Card({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={`rounded-2xl border border-line bg-surface/80 p-6 shadow-sm shadow-black/30 backdrop-blur-sm ${className}`}>
      {children}
    </div>
  );
}

export function Prose({ children }: { children: React.ReactNode }) {
  return <div className="mx-auto max-w-3xl space-y-4 px-4 py-16 text-body">{children}</div>;
}
