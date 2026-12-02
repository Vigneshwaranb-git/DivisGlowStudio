"use client";

import { analyticsConfigured } from "@/lib/analytics";
import { openConsentSettings } from "@/lib/consent";

/** Footer link to change the cookie choice. Only shown when analytics is configured. */
export function CookieSettingsButton() {
  if (!analyticsConfigured) return null;
  return (
    <li>
      <button type="button" onClick={openConsentSettings} className="text-left hover:underline">
        Cookie settings
      </button>
    </li>
  );
}
