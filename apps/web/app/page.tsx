import Link from "next/link";

export default function HomePage() {
  return (
    <section className="mx-auto max-w-6xl px-4 py-24 text-center">
      <p className="text-sm font-semibold uppercase tracking-widest text-gold">Salem, Tamil Nadu</p>
      <h1 className="mx-auto mt-4 max-w-3xl text-4xl text-plum md:text-6xl">
        Bridal makeup &amp; saree artistry in Salem
      </h1>
      <p className="mx-auto mt-6 max-w-xl text-lg text-ink-muted">
        Your day. Your glow. We&apos;ll take care of the rest.
      </p>
      <div className="mt-10 flex flex-wrap justify-center gap-4">
        <Link href="/book" className="rounded-full bg-plum px-8 py-3 font-semibold text-ivory hover:bg-plum-dark">
          Book Bridal Trial
        </Link>
        <Link href="/classes" className="rounded-full border border-plum px-8 py-3 font-semibold text-plum hover:bg-blush">
          Join a Class
        </Link>
      </div>
    </section>
  );
}
