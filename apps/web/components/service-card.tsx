import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { MediaImage } from "./media-image";
import type { MediaView } from "@/lib/media";

type Props = {
  title: string;
  short?: string | null;
  href: string;
  price?: string | null;
  /** Pass null for "no image yet" (renders a neutral tile); omit to hide the image area. */
  image?: MediaView | null;
};

export function ServiceCard({ title, short, href, price, image }: Props) {
  return (
    <article className="group relative flex h-full flex-col overflow-hidden rounded-2xl border border-gold-light/60 bg-white shadow-sm shadow-plum/5 transition duration-300 hover:-translate-y-1.5 hover:shadow-xl hover:shadow-plum/15">
      {image !== undefined && (
        <MediaImage
          media={image}
          fill
          sizes="(min-width: 1024px) 25vw, (min-width: 640px) 50vw, 100vw"
          wrapperClassName="aspect-[4/3]"
          className="transition duration-500 group-hover:scale-105"
        />
      )}
      <div className="flex flex-1 flex-col p-6">
        <h3 className="text-2xl text-plum">{title}</h3>
        {short && <p className="mt-2 flex-1 text-ink-muted">{short}</p>}
        {price && <p className="mt-4 font-semibold text-plum">{price}</p>}
        <Link href={href} className="mt-5 inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-plum hover:text-plum-dark">
          Learn more <ArrowRight className="size-4 text-gold transition-transform duration-300 group-hover:translate-x-1.5" aria-hidden />
          <span className="absolute inset-0" aria-hidden />
        </Link>
      </div>
    </article>
  );
}
