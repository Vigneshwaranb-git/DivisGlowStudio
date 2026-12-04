# Class videos and student area

Recorded lessons for the classes you teach. Only students enrolled in a class can watch its lessons.

## How it works
- **Owner:** Admin > Class videos > Add lesson (pick the class, a title), then **Upload video (MP4)** on the lesson row, then switch **Live** on. A lesson cannot go live without a video. Max 500 MB, MP4 only.
- **Student:** `/learn`. Sign in with the **booking reference** of a confirmed class booking plus the **phone number** used to book (no password to forget). Sessions last 7 days. A student sees only the classes they are enrolled in (confirmed or completed booking) and only live lessons.
- **Privacy:** videos live in a **private** bucket and are never public. The student's browser gets a signed link that expires in 10 minutes. Set `S3_PRIVATE_BUCKET` to a bucket with **public access turned off** (falls back to `S3_BUCKET`, which is NOT private if it is public). Add a CORS rule on that bucket allowing `POST` from the site, and set `NEXT_PUBLIC_STORAGE_ORIGIN` (the storage origin, e.g. `https://<account>.r2.cloudflarestorage.com`) at build time so the browser may upload to it and play from it (Content-Security-Policy).
- Sharing: a signed link works for anyone who has it until it expires, and students can screen-record. This is a deterrent, not DRM.

## Not built
- Video transcoding/thumbnails/streaming (HLS): files play as uploaded, so keep them small and web-friendly (H.264 MP4).
- Progress tracking, comments, per-batch release dates, downloadable notes.
- Student password accounts and reset flow: access is by booking reference + phone.
