# Location landing pages (Phase 8, spec section 10)

A page per town the studio serves, at `/bridal-makeup-<town>` (for example `/bridal-makeup-namakkal`), so brides searching
"bridal makeup artist in Namakkal" can find the studio. They are managed in **Admin > Area pages** (owner only).

## Why the content must be unique
Search engines ignore (and can penalise) many near-identical pages that only swap the town name. So a page can only be set
**Live** when its text passes these checks; the admin shows what is missing and refuses to publish otherwise:
- intro of at least 60 characters, page text of at least 400 characters and 60 words;
- the text actually mentions the town;
- no placeholder text (`[TBD]`, `[confirm`, `lorem ipsum`, `todo`);
- **not a copy of another live town page**: the town name is masked and the pages are compared phrase by phrase, so
  "copy Namakkal and replace the name with Erode" is rejected.

We do **not** write the town copy. It has to come from the studio, because it must be true (travel, availability, what is
different for weddings in that town). The system only builds and checks the page.

## What a page shows
Heading, the studio's intro and text, an optional "Getting to you" note, up to three real bridal packages (live prices from
the admin), optional town-specific questions (with FAQ structured data), contact buttons (WhatsApp, call, Instagram, book),
and links to the other live town pages. Footer and sitemap list every live page. The page carries `BeautySalon` structured
data with `areaServed` set to the town, a breadcrumb, a canonical URL and its own search title and description.

## How to add a town (studio)
1. Admin > Area pages > New. Enter the town, the web address ending (for example `namakkal`), a short intro and 3 to 5 short
   paragraphs written for that town. Add travel details only if true. Optional questions, one per line: `Question | Answer`.
2. Save as a draft first: the "Needs" column tells you what is still missing.
3. Tick **Live on the site** and save. The page appears within about a minute.
4. Check it in Google Search Console (Request indexing) and add the page to your Google Business Profile posts.

## Decisions for the studio
- **Which towns do you really serve?** The spec suggests Attur, Omalur, Mettur, Namakkal, Rasipuram and Erode, marked
  "confirm service areas". Only publish towns where you will take bookings.
- Travel charges and how far ahead to book for each town (only what you can honour).
- The demo pages for Salem and Namakkal exist only in local development (`[DEMO]` copy). The launch check
  (`python -m app.db.check_launch`) fails while a live page still contains `[DEMO]`.

## Technical notes
- The pretty URL is a rewrite in `next.config.ts` to the internal route `app/areas/[slug]`; `/areas/<slug>` redirects (308) to the pretty URL.
- Data: table `locations` (migration 0007). API: public `GET /api/v1/locations[/slug]` (live pages only), admin `/api/v1/admin/locations`.
- Content rules live in `apps/api/app/services/locations.py`.
