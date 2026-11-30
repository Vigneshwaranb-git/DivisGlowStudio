from fastapi import Response


async def public_cache(response: Response) -> None:
    """Short CDN/browser cache for public read endpoints (Next.js ISR does the real caching)."""
    response.headers["Cache-Control"] = (
        "public, max-age=30, s-maxage=60, stale-while-revalidate=300"
    )
