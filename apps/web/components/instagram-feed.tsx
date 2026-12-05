import { Instagram, Play } from "lucide-react";
import { MediaImage } from "./media-image";
import { Section } from "./ui";
import { fromApiMedia } from "@/lib/media";
import { instagramHandle, instagramUrl } from "@/lib/settings";
import type { InstagramFeed as Feed, SiteSettings } from "@/lib/types";

/** Latest posts from Instagram (synced by the worker). Real posts only: hidden when there are none. */
export function InstagramFeed({ feed, settings, limit = 6 }: { feed: Feed; settings: SiteSettings; limit?: number }) {
  const posts = feed.items.slice(0, limit);
  if (!posts.length) return null;
  const handle = feed.username ?? instagramHandle(settings);
  return (
    <Section eyebrow="Follow along" title={`@${handle} on Instagram`} intro="Fresh looks and behind-the-scenes from the studio.">
      <ul className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
        {posts.map((p) => (
          <li key={p.id}>
            <a
              href={p.permalink}
              target="_blank"
              rel="noopener noreferrer"
              className="group relative block overflow-hidden rounded-2xl"
            >
              <MediaImage
                media={fromApiMedia(p.media, p.caption?.slice(0, 120) ?? "Instagram post")}
                fill
                sizes="(min-width: 1024px) 16vw, (min-width: 768px) 33vw, 50vw"
                wrapperClassName="aspect-square"
                className="transition duration-500 group-hover:scale-105"
              />
              <span className="sr-only">View on Instagram (opens in a new tab)</span>
              {p.media_type === "VIDEO" && (
                <span className="absolute right-2 top-2 rounded-full bg-black/60 p-1.5 text-ivory">
                  <Play className="size-3.5" aria-hidden />
                </span>
              )}
            </a>
          </li>
        ))}
      </ul>
      <div className="mt-8 text-center">
        <a
          href={instagramUrl(settings)}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex min-h-11 items-center gap-2 rounded-full border border-gold px-6 text-sm font-semibold text-heading hover:bg-surface-hi"
        >
          <Instagram className="size-4" aria-hidden /> Follow @{handle}
        </a>
      </div>
    </Section>
  );
}
