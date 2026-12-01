"""Image processing: validate, strip metadata, resize to WebP variants, optional watermark.

Pure functions on bytes (CPU-bound; call via asyncio.to_thread from request handlers).
"""

import base64
import io
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

# Reject absurd dimensions before decoding (decompression-bomb guard).
Image.MAX_IMAGE_PIXELS = 60_000_000

VARIANT_WIDTHS = (480, 960, 1600)
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
WATERMARK_TEXT = "Divi's Glow Studio"  # fallback if the brand PNG is missing
WATERMARK_PATH = Path(__file__).resolve().parents[1] / "assets" / "watermark.png"
WATERMARK_WIDTH_RATIO = 0.15  # of the image width
WATERMARK_OPACITY = 0.70


class ImageRejectedError(ValueError):
    pass


@dataclass(frozen=True)
class Variant:
    width: int
    height: int
    data: bytes


@dataclass(frozen=True)
class ProcessedImage:
    width: int  # of the largest variant
    height: int
    variants: list[Variant]
    blur_data_url: str  # tiny inline preview for next/image placeholder="blur"


def _open(data: bytes) -> Image.Image:
    try:
        img = Image.open(io.BytesIO(data))
        if img.format not in ALLOWED_FORMATS:
            raise ImageRejectedError(f"Unsupported image format: {img.format}")
        img.load()
    except ImageRejectedError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as e:
        raise ImageRejectedError("File is not a valid image") from e
    return img


@lru_cache(maxsize=1)
def _load_mark() -> Image.Image | None:
    try:
        return Image.open(WATERMARK_PATH).convert("RGBA")
    except (FileNotFoundError, OSError):
        return None


def _prepare_mark(target_width: int) -> Image.Image | None:
    """Brand watermark scaled to ~15% of the photo width, at 70% opacity."""
    mark = _load_mark()
    if mark is None:
        return None
    w = max(24, round(target_width * WATERMARK_WIDTH_RATIO))
    h = max(1, round(mark.height * w / mark.width))
    mark = mark.resize((w, h), Image.Resampling.LANCZOS)
    alpha = mark.getchannel("A").point(lambda a: round(a * WATERMARK_OPACITY))
    mark.putalpha(alpha)
    return mark


def _watermark(img: Image.Image) -> Image.Image:
    base = img.convert("RGBA")
    mark = _prepare_mark(base.width)
    if mark is not None:
        margin = max(8, base.width // 60)
        layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
        pos = (base.width - mark.width - margin, base.height - mark.height - margin)
        layer.paste(mark, pos, mark)
        return Image.alpha_composite(base, layer)
    return _text_watermark(base)


def _text_watermark(base: Image.Image) -> Image.Image:
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    size = max(14, base.width // 28)
    try:
        font = ImageFont.load_default(size=size)
    except TypeError:  # very old Pillow without sized default font
        font = ImageFont.load_default()
    left, top, right, bottom = draw.textbbox((0, 0), WATERMARK_TEXT, font=font)
    margin = max(8, base.width // 60)
    x = base.width - (right - left) - margin
    y = base.height - (bottom - top) - margin
    draw.text((x + 1, y + 1), WATERMARK_TEXT, font=font, fill=(0, 0, 0, 90))  # soft shadow
    draw.text((x, y), WATERMARK_TEXT, font=font, fill=(255, 255, 255, 170))
    return Image.alpha_composite(base, layer)


def _blur_data_url(img: Image.Image) -> str:
    tiny = img.convert("RGB")
    tiny.thumbnail((16, 16), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    tiny.save(buf, format="WEBP", quality=40)
    return "data:image/webp;base64," + base64.b64encode(buf.getvalue()).decode()


def process_image(data: bytes, *, watermark: bool = False, quality: int = 82) -> ProcessedImage:
    """Return WebP variants (never upscaled). EXIF/GPS and other metadata are dropped."""
    img = _open(data)
    img = ImageOps.exif_transpose(img)  # bake in orientation, then metadata is discarded below
    img = img.convert("RGBA" if "A" in img.getbands() else "RGB")
    blur = _blur_data_url(img)
    if watermark:
        img = _watermark(img)

    variants: list[Variant] = []
    largest_width = min(img.width, VARIANT_WIDTHS[-1])
    widths = sorted({w for w in VARIANT_WIDTHS if w < img.width} | {largest_width})
    for w in widths:
        h = max(1, round(img.height * w / img.width))
        resized = img if w == img.width else img.resize((w, h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        # Saving without exif=/icc_profile= keeps output free of source metadata.
        resized.save(buf, format="WEBP", quality=quality, method=4)
        variants.append(Variant(width=resized.width, height=resized.height, data=buf.getvalue()))
    largest = variants[-1]
    return ProcessedImage(
        width=largest.width, height=largest.height, variants=variants, blur_data_url=blur
    )
