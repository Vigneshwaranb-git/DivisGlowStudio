"""Tell the Next.js site to refresh cached (ISR) pages after content changes (spec 5.1).

Call `await revalidate("services", "classes")` after admin mutations. It never raises: a failed
notification must not fail the admin's save. ISR's time-based revalidation is the safety net.
"""

import logging
import os

import httpx

log = logging.getLogger(__name__)

VALID_TAGS = frozenset(
    {
        "services",
        "classes",
        "gallery",
        "testimonials",
        "faqs",
        "settings",
        "instagram",
        "locations",
        "blog",
        "translations",
    }
)


async def revalidate(*tags: str, transport: httpx.AsyncBaseTransport | None = None) -> bool:
    url = os.environ.get("FRONTEND_REVALIDATE_URL", "")
    secret = os.environ.get("REVALIDATE_SECRET", "")
    chosen = sorted({t for t in tags if t in VALID_TAGS})
    if not (url and secret and chosen):
        return False
    try:
        async with httpx.AsyncClient(timeout=5, transport=transport) as client:
            r = await client.post(
                url, json={"tags": chosen}, headers={"x-revalidate-secret": secret}
            )
        r.raise_for_status()
        return True
    except httpx.HTTPError as exc:
        log.warning("revalidate failed for %s: %s", chosen, exc)
        return False
