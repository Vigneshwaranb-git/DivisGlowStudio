"use client";

import Link from "next/link";
import { useEffect } from "react";

/** Last-resort boundary for anything unexpected: a friendly page instead of a stack trace. */
export default function Error({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return (
    <div className="mx-auto max-w-md px-4 py-24 text-center">
      <h1 className="text-4xl text-plum">Something went wrong</h1>
      <p className="mt-3 text-ink-muted">Sorry about that. Please try again, or head back home.</p>
      <div className="mt-8 flex flex-wrap justify-center gap-3">
        <button onClick={reset} className="min-h-11 rounded-full bg-plum px-8 font-semibold text-ivory">Try again</button>
        <Link href="/" className="inline-flex min-h-11 items-center rounded-full border border-plum px-8 font-semibold text-plum">Home</Link>
      </div>
    </div>
  );
}
