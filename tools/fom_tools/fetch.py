"""Fetch the whole paintings, uncropped, for ``library/images_full``.

The catalogue's main images are cropped to the TV's 16:9. Each work also records
its source file, so the whole painting can be fetched again from the museum:
at most 7680 by 4320 pixels, twice the TV's 4K in each direction, and never
enlarged. The integration shows the whole painting inside a matte; see
``docs/catalog.md`` for when it does and why wider works are kept but not used.

Sources:

- NGA (``api.nga.gov/iiif``): its IIIF server returns at most 4096 pixels a
  side per request, so a larger image is fetched in pieces and put together.
- Wikimedia Commons: its thumbnails come only in fixed widths, so the original
  is downloaded and scaled down here. JPEG originals are decoded at a reduced
  scale, so even a gigapixel file needs little memory.
- Anything else: the file at ``source.file_url`` is downloaded as it is.

A work with no ``file_url`` can be put in ``library/images_full/<id>.jpg`` by
hand; the next run records it.
"""

from __future__ import annotations

import hashlib
import io
import math
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image

from . import catalog

FULL_DIR = Path("library/images_full")
MAX_WIDTH, MAX_HEIGHT = 7680, 4320
IIIF_PIECE = 4000  # pixels a side per request, under the NGA server's 4096
USER_AGENT = "FrameOfMind/0.3 (https://github.com/fjwillemsen/ha_frame_of_mind)"
PAUSE = 1.0  # seconds between works, to be kind to the museums' servers
QUALITY = 92

# The sources are museum images we chose; some are a gigapixel or more.
Image.MAX_IMAGE_PIXELS = 2_000_000_000


def target_size(width: int, height: int) -> tuple[int, int]:
    """The size of the whole painting: within 7680 by 4320, keeping its shape, never enlarged."""
    scale = min(1.0, MAX_WIDTH / width, MAX_HEIGHT / height)
    return max(1, round(width * scale)), max(1, round(height * scale))


def _get(url: str, *, tries: int = 5) -> bytes:
    """Download a URL, waiting and trying again when the server says it is busy."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                return response.read()
        except urllib.error.HTTPError as err:
            if err.code not in (429, 502, 503, 504) or attempt == tries - 1:
                raise
            wait = float(err.headers.get("Retry-After") or 0) or 10 * 2**attempt
            print(f"  busy ({err.code}); waiting {wait:.0f} s")
            time.sleep(wait)
    raise AssertionError("unreachable")


def _iiif_base(file_url: str) -> str | None:
    """The IIIF image address of an NGA ``.../full/max/0/default.jpg`` URL."""
    marker = "/full/"
    if "api.nga.gov/iiif/" in file_url and marker in file_url:
        return file_url.split(marker, 1)[0]
    return None


def _from_iiif(base: str, width: int, height: int) -> Image.Image:
    """The whole image at ``target_size``, put together from pieces the server can give."""
    out_w, out_h = target_size(width, height)
    cols, rows = math.ceil(out_w / IIIF_PIECE), math.ceil(out_h / IIIF_PIECE)
    image = Image.new("RGB", (out_w, out_h))
    for row in range(rows):
        for col in range(cols):
            x0, x1 = width * col // cols, width * (col + 1) // cols
            y0, y1 = height * row // rows, height * (row + 1) // rows
            px0, px1 = out_w * col // cols, out_w * (col + 1) // cols
            py0, py1 = out_h * row // rows, out_h * (row + 1) // rows
            url = f"{base}/{x0},{y0},{x1 - x0},{y1 - y0}/{px1 - px0},{py1 - py0}/0/default.jpg"
            with Image.open(io.BytesIO(_get(url))) as piece:
                piece = piece.convert("RGB")
                if piece.size != (px1 - px0, py1 - py0):  # rounding on the server's side
                    piece = piece.resize((px1 - px0, py1 - py0), Image.Resampling.LANCZOS)
                image.paste(piece, (px0, py0))
    return image


def _from_file(body: bytes) -> Image.Image:
    """A downloaded original, scaled down to ``target_size``."""
    with Image.open(io.BytesIO(body)) as original:
        size = target_size(*original.size)
        original.draft("RGB", size)  # JPEG: decode at the smallest scale that is still large enough
        image = original.convert("RGB")
    if image.size != size:
        image = image.resize(size, Image.Resampling.LANCZOS)
    return image


def fetch(artwork: catalog.Artwork) -> Image.Image:
    source = artwork.data.get("source") or {}
    file_url = source.get("file_url")
    if not file_url:
        raise LookupError("no source.file_url; put the image in library/images_full by hand")
    base = _iiif_base(file_url)
    if base and source.get("width") and source.get("height"):
        return _from_iiif(base, source["width"], source["height"])
    return _from_file(_get(file_url))


def record(artwork: catalog.Artwork, path: Path) -> None:
    """Write ``image_full`` for a file in ``library/images_full``."""
    body = path.read_bytes()
    with Image.open(path) as image:
        width, height = image.size
    artwork.data["image_full"] = {
        "file": path.name,
        "width": width,
        "height": height,
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
    }
    catalog.save(artwork)


def run(only: list[str], force: bool, limit: int | None) -> int:
    FULL_DIR.mkdir(parents=True, exist_ok=True)
    fetched = recorded = failed = 0
    for artwork in catalog.iter_artworks():
        if only and artwork.id not in only:
            continue
        path = FULL_DIR / f"{artwork.id}.jpg"
        if path.exists() and not force:
            current = artwork.data.get("image_full") or {}
            if current.get("bytes") != path.stat().st_size:
                record(artwork, path)
                recorded += 1
            continue
        if limit is not None and fetched >= limit:
            break
        print(f"fetch {artwork.id}")
        try:
            image = fetch(artwork)
        except (LookupError, OSError, urllib.error.URLError) as err:
            print(f"  failed: {err}")
            failed += 1
            continue
        image.save(path, "JPEG", quality=QUALITY, optimize=True, progressive=True)
        record(artwork, path)
        fetched += 1
        print(f"  {image.width}x{image.height}, {path.stat().st_size / 1e6:.1f} MB")
        time.sleep(PAUSE)
    print(f"{fetched} fetched, {recorded} recorded from files already there, {failed} failed")
    return 1 if failed else 0
