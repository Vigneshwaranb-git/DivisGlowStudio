import io

import pytest
from PIL import Image

from app.services.images import ImageRejectedError, process_image


def make_jpeg(size=(2400, 1600), color=(200, 120, 140), exif_gps=True) -> bytes:
    img = Image.new("RGB", size, color)
    exif = Image.Exif()
    exif[0x010F] = "TestCam"  # Make
    if exif_gps:
        exif[0x8825] = {1: "N", 2: (11.0, 39.0, 0.0)}  # GPSInfo IFD
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    return buf.getvalue()


def decode(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    img.load()
    return img


def test_produces_webp_variants_without_upscaling():
    out = process_image(make_jpeg((2400, 1600)))
    assert [v.width for v in out.variants] == [480, 960, 1600]
    for v in out.variants:
        img = decode(v.data)
        assert img.format == "WEBP"
        assert img.size == (v.width, v.height)
    assert out.variants[-1].height == round(1600 * 1600 / 2400)  # aspect ratio kept


def test_small_image_is_not_upscaled():
    out = process_image(make_jpeg((600, 400)))
    assert [v.width for v in out.variants] == [480, 600]
    assert out.width == 600


def test_metadata_and_gps_are_stripped():
    src = make_jpeg()
    assert Image.open(io.BytesIO(src)).getexif().get(0x8825) is not None  # sanity: input has GPS
    for v in process_image(src).variants:
        img = decode(v.data)
        assert not img.getexif()
        assert "exif" not in img.info


def test_watermark_changes_pixels_in_bottom_right_only():
    src = make_jpeg((1600, 1000), color=(40, 40, 40))
    plain = decode(process_image(src).variants[-1].data).convert("RGB")
    marked = decode(process_image(src, watermark=True).variants[-1].data).convert("RGB")
    w, h = plain.size
    assert plain.crop((0, 0, w // 2, h // 2)).tobytes() == marked.crop((0, 0, w // 2, h // 2)).tobytes()
    assert plain.crop((w // 2, h // 2, w, h)).tobytes() != marked.crop((w // 2, h // 2, w, h)).tobytes()


def test_png_with_alpha_is_supported():
    buf = io.BytesIO()
    Image.new("RGBA", (800, 800), (255, 0, 0, 128)).save(buf, format="PNG")
    out = process_image(buf.getvalue())
    assert decode(out.variants[-1].data).mode in ("RGBA", "RGB")


@pytest.mark.parametrize(
    "payload",
    [b"", b"not an image at all", b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"GIF89a" + b"\x00" * 20],
)
def test_rejects_non_images_and_unsupported_formats(payload):
    with pytest.raises(ImageRejectedError):
        process_image(payload)


def test_rejects_truncated_image():
    with pytest.raises(ImageRejectedError):
        process_image(make_jpeg()[:200])


def test_rejects_decompression_bomb():
    buf = io.BytesIO()
    Image.new("1", (20000, 20000)).save(buf, format="PNG")  # tiny file, 400M pixels
    with pytest.raises(ImageRejectedError):
        process_image(buf.getvalue())


def test_brand_watermark_is_15_percent_wide_bottom_right_at_70_percent():
    from app.services.images import WATERMARK_OPACITY, WATERMARK_PATH, _prepare_mark

    assert WATERMARK_PATH.exists(), "run scripts/generate-brand-assets.mjs"
    assert WATERMARK_OPACITY == 0.70
    mark = _prepare_mark(1600)
    assert abs(mark.width - 240) <= 1  # 15% of 1600
    assert mark.getchannel("A").getextrema()[1] <= round(255 * 0.70)  # never more opaque than 70%

    src = make_jpeg((1600, 1000), color=(225, 225, 225))  # light ground so the plum strokes show
    plain = decode(process_image(src).variants[-1].data).convert("RGB")
    marked = decode(process_image(src, watermark=True).variants[-1].data).convert("RGB")
    from PIL import ImageChops

    bbox = ImageChops.difference(plain, marked).convert("L").point(lambda v: 255 if v > 30 else 0).getbbox()
    left, top, right, bottom = bbox
    assert right > 1600 * 0.9 and bottom > 1000 * 0.9  # bottom-right corner
    assert left > 1600 * 0.8 and top > 1000 * 0.8
    assert 0.13 <= (right - left) / 1600 <= 0.16
