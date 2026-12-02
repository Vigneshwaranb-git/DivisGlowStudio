"use client";

import { useEffect } from "react";
import { type AnalyticsEvent, track } from "@/lib/analytics";

/** Fires one analytics event when a page is shown (e.g. view_package on a package page). Renders nothing. */
export function TrackView({ event, params }: { event: AnalyticsEvent; params?: Record<string, string | number | undefined> }) {
  useEffect(() => {
    track(event, params);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [event]);
  return null;
}
