import Image from "next/image";
import type { MediaView } from "@/lib/media";
import { isProduction } from "@/lib/env";

/** Small label on stock/sample media. Never rendered in production builds. */
export function SampleBadge({ credit, text = "Sample image" }: { credit?: string; text?: string }) {
  if (isProduction) return null;
  return (
    <span
      aria-hidden
      title={credit ? `Stock photo: ${credit}` : undefined}
      className="pointer-events-none absolute left-2 top-2 z-10 rounded-full bg-black/75 px-2 py-0.5 text-[11px] font-semibold text-ivory"
    >
      {text}
    </span>
  );
}

type Props = {
  media: MediaView | null;
  sizes: string;
  priority?: boolean;
  /** Fill the parent's box (parent sets the aspect ratio). Otherwise uses the image's own ratio. */
  fill?: boolean;
  className?: string;
  wrapperClassName?: string;
  badgeText?: string;
};

/** next/image with AVIF/WebP, blur placeholder and the sample badge. */
export function MediaImage({ media, sizes, priority, fill, className = "", wrapperClassName = "", badgeText }: Props) {
  if (!media) {
    // No media yet: neutral tile, so layout never collapses.
    return <div className={`bg-section ${wrapperClassName}`} aria-hidden />;
  }
  // `relative` and `absolute` fight in CSS order; callers that position the wrapper themselves win
  const positioned = /(^|\s)(absolute|fixed|sticky)(\s|$)/.test(wrapperClassName);
  const blur = media.blurDataURL ? ({ placeholder: "blur", blurDataURL: media.blurDataURL } as const) : {};
  return (
    <div className={`${positioned ? "" : "relative "}overflow-hidden ${wrapperClassName}`}>
      {fill ? (
        <Image src={media.src} alt={media.alt} fill sizes={sizes} priority={priority} className={`object-cover ${className}`} {...blur} />
      ) : (
        <Image
          src={media.src}
          alt={media.alt}
          width={media.width}
          height={media.height}
          sizes={sizes}
          priority={priority}
          className={`h-auto w-full ${className}`}
          {...blur}
        />
      )}
      {media.isPlaceholder && <SampleBadge credit={media.credit} text={badgeText} />}
    </div>
  );
}
