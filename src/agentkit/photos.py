"""A photo that somebody sent: is it one, is it sharp enough to read, and a smaller copy without its hidden data."""
import io
import threading

from PIL import Image, ImageFilter, ImageOps, ImageStat

BIGGEST = 8_000_000              # bytes that we take
PIXELS = 50_000_000              # a small file can unpack into a huge picture
UNPACKED = 24_000_000            # the most we hold of one in memory
SIDE = 2200                      # enough to read small print
KINDS = ("JPEG", "PNG", "WEBP")
SHARP_ENOUGH = 8                 # measured on made-up papers: unreadable ones had 6 or less, readable ones 10 or more


_one_at_a_time = threading.Lock()  # several huge pictures at once would use up the memory


class NoPhoto(ValueError):
    """Not a photo, or too big."""


def clean(raw: bytes) -> bytes:
    """A JPEG, turned the right way up. Where and when it was taken is not copied."""
    if len(raw) > BIGGEST:
        raise NoPhoto("too big")
    try:
        with _one_at_a_time:
            return _copy(raw)
    except NoPhoto:
        raise
    except Exception as e:
        raise NoPhoto(type(e).__name__) from None


def _copy(raw: bytes) -> bytes:
    image = Image.open(io.BytesIO(raw), formats=KINDS)
    if image.size[0] * image.size[1] > PIXELS:
        raise NoPhoto("too big")
    image.draft("RGB", (SIDE, SIDE))        # a JPEG can be unpacked already smaller
    if image.size[0] * image.size[1] > UNPACKED:
        raise NoPhoto("too big")
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((SIDE, SIDE))
    out = io.BytesIO()
    Image.frombytes("RGB", image.size, image.tobytes()).save(out, "JPEG", quality=88)      # only the picture itself
    return out.getvalue()


def logo(raw: bytes, side: int = 600) -> bytes:
    """A small PNG for the head of a page. What is see-through stays so."""
    if len(raw) > BIGGEST:
        raise NoPhoto("too big")
    try:
        with _one_at_a_time:
            image = Image.open(io.BytesIO(raw), formats=KINDS)
            if image.size[0] * image.size[1] > UNPACKED:
                raise NoPhoto("too big")
            image = ImageOps.exif_transpose(image).convert("RGBA")
            image.thumbnail((side, side))
            out = io.BytesIO()
            Image.frombytes("RGBA", image.size, image.tobytes()).save(out, "PNG", optimize=True)
            return out.getvalue()
    except NoPhoto:
        raise
    except Exception as e:
        raise NoPhoto(type(e).__name__) from None


def sharpness(photo: bytes) -> float:
    """How crisp its crispest part is. From a blurred page the reader invents values, and is sure of them."""
    image = Image.open(io.BytesIO(photo)).convert("L")
    scale = 1000 / max(image.size)
    image = image.resize([max(8, round(s * scale)) for s in image.size])
    edges = image.filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], 1, 128))
    edges = edges.crop((2, 2, edges.size[0] - 2, edges.size[1] - 2))
    w, h = max(1, edges.size[0] // 4), max(1, edges.size[1] // 4)
    return max(ImageStat.Stat(edges.crop((x * w, y * h, (x + 1) * w, (y + 1) * h))).var[0] for x in range(4) for y in range(4))
