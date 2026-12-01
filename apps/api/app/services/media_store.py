"""Turn raw image bytes into a stored, published Media record (WebP variants in object storage)."""

import asyncio
import uuid

from app.db.models import Media
from app.services.images import process_image
from app.services.storage import Storage


async def store_image(
    storage: Storage, data: bytes, *, watermark: bool, alt_text: str | None = None
) -> Media:
    """Validate, strip metadata, resize, upload variants. Raises ImageRejectedError on bad input.

    Does not touch the database session: the caller adds the returned Media and commits.
    """
    processed = await asyncio.to_thread(process_image, data, watermark=watermark)
    media_id = uuid.uuid4()
    variants: dict[str, dict] = {}
    for v in processed.variants:
        key = f"media/{media_id}/w{v.width}.webp"
        await storage.put(key, v.data, "image/webp")
        variants[str(v.width)] = {
            "key": key,
            "url": storage.public_url(key),
            "width": v.width,
            "height": v.height,
        }
    largest = variants[str(processed.variants[-1].width)]
    return Media(
        id=media_id,
        kind="image",
        storage_key=largest["key"],
        url=largest["url"],
        width=processed.width,
        height=processed.height,
        alt_text=alt_text,
        variants=variants,
        blur_data_url=processed.blur_data_url,
        status="published",
    )


async def delete_media_files(storage: Storage, media: Media) -> None:
    if media.kind == "video":
        keys = [media.storage_key]
    else:
        keys = [v["key"] for v in (media.variants or {}).values()]
    for key in keys:
        await storage.delete(key)
