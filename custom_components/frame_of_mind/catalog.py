"""Fetching the published catalogue and its images."""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import logging
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=120)
TV_WIDTH, TV_HEIGHT = 3840, 2160  # what the TV gets, whatever size the catalogue keeps
WHOLE_MAX_RATIO = 16 / 9 * 1.005  # the widest whole painting sent to the TV: the screen's shape

# What catalogue entries must look like before any of their values names a file on disk, as in
# catalog/schema/artwork.schema.json. The catalogue host is not trusted to keep to that schema.
ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
FILE = re.compile(r"[a-z0-9-]+\.jpg")
SHA256 = re.compile(r"[0-9a-f]{64}")
JPEG = b"\xff\xd8"


class CatalogError(Exception):
    """The catalogue or an image could not be fetched."""


@dataclass(frozen=True)
class Artwork:
    """One published work, as the integration sees it."""

    data: dict[str, Any]

    @property
    def id(self) -> str:
        return self.data["id"]

    @property
    def title(self) -> str:
        return self.data["title"]

    @property
    def artist(self) -> str:
        return self.data["artist"]["name"]

    @property
    def file(self) -> str:
        return self.data["image"]["file"]

    @property
    def sha256(self) -> str | None:
        return self.data["image"].get("sha256")

    @property
    def thumb(self) -> dict[str, Any] | None:
        """The small copy published with the catalogue (``file`` and ``sha256``), if any."""
        thumb = self.data["image"].get("thumb")
        return thumb if isinstance(thumb, dict) and thumb.get("file") else None

    @property
    def full(self) -> dict[str, Any] | None:
        """The whole, uncropped painting published with the catalogue (``image_full``), if any."""
        full = self.data.get("image_full")
        return (
            full if isinstance(full, dict) and full.get("file") and full.get("width") and full.get("height") else None
        )

    @property
    def can_show_whole(self) -> bool:
        """Whether the whole painting may go to the TV: only paintings no wider than the screen.

        A 2022 Frame showed a painting narrower than 16:9 whole inside a matte, but failed with error
        40000, and asked to be restarted, on a 2.5:1 painting with a matte; see docs/catalog.md. Wider
        works keep their whole painting in the catalogue for later, but are shown cropped.
        """
        full = self.full
        return full is not None and full["width"] / full["height"] <= WHOLE_MAX_RATIO

    def description(self, language: str = "en") -> str | None:
        texts = self.data.get("description") or {}
        return texts.get(language) or texts.get("en")

    @property
    def label(self) -> str:
        """Short label for menus."""
        return f"{self.title} — {self.artist}"


class CatalogSource:
    """Reads the catalogue from a web address or a local folder.

    The source holds ``catalog.json``, an ``images/`` folder with one
    file per work and, in newer catalogues, a ``thumbs/`` folder with a small
    copy of each.
    """

    def __init__(self, session: aiohttp.ClientSession, location: str) -> None:
        self._session = session
        self._location = location.rstrip("/")
        self._local = not location.startswith(("http://", "https://"))

    async def _read(self, name: str) -> bytes:
        if self._local:
            path = Path(self._location) / name
            try:
                return await asyncio.to_thread(path.read_bytes)
            except OSError as err:
                raise CatalogError(f"cannot read {path}: {err}") from err
        url = f"{self._location}/{name}"
        try:
            async with self._session.get(url, timeout=TIMEOUT) as response:
                response.raise_for_status()
                return await response.read()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise CatalogError(f"cannot fetch {url}: {err}") from err

    async def load(self) -> list[Artwork]:
        try:
            data = json.loads(await self._read("catalog.json"))
        except ValueError as err:
            raise CatalogError(f"catalog.json is not valid JSON: {err}") from err
        if data.get("schema_version") != 1:
            raise CatalogError(f"unsupported catalogue version {data.get('schema_version')!r}")
        works = []
        for entry in data.get("works") or []:
            problem = unsafe(entry)
            if problem:
                _LOGGER.warning("Leaving out a catalogue entry: %s", problem)
                continue
            works.append(Artwork(entry))
        return works

    async def fetch_image(self, artwork: Artwork, target: Path) -> Path:
        """Download a work's image into ``target`` (a folder) and check it."""
        path = _inside(target, artwork.file)
        if path.exists() and artwork.sha256:
            current = await asyncio.to_thread(_sha256, path)
            if current == artwork.sha256:
                return path
        body = await self._read(f"images/{artwork.file}")
        if artwork.sha256 and hashlib.sha256(body).hexdigest() != artwork.sha256:
            raise CatalogError(_mismatch(f"images/{artwork.file}", body))
        if not body.startswith(JPEG):
            raise CatalogError(_mismatch(f"images/{artwork.file}", body))
        await asyncio.to_thread(_write, path, body)
        return path

    async def fetch_whole(self, artwork: Artwork, folder: Path) -> Path:
        """Download a work's whole painting into ``folder``, shrunk to fit the TV's 3840 by 2160.

        The catalogue keeps it at up to twice that, but the TV shows at most 4K, so it gets 4K. The file
        name carries the start of the checksum, so a new version in the catalogue is fetched again.
        """
        full = artwork.full
        if full is None:
            raise CatalogError(f"{artwork.id} has no whole painting")
        path = _inside(folder, whole_name(artwork))
        if path.exists():
            return path
        body = await self._read(f"images_full/{full['file']}")
        if full.get("sha256") and hashlib.sha256(body).hexdigest() != full["sha256"]:
            raise CatalogError(_mismatch(f"images_full/{full['file']}", body))
        await asyncio.to_thread(_shrink, body, path, TV_WIDTH, TV_HEIGHT)
        return path

    async def fetch_thumb(self, artwork: Artwork, folder: Path) -> bool:
        """Download a work's small copy into ``folder`` as ``<id>.jpg``; False if it has none."""
        thumb = artwork.thumb
        if thumb is None:
            return False
        path = _inside(folder, f"{artwork.id}.jpg")
        body = await self._read(f"thumbs/{thumb['file']}")
        if thumb.get("sha256") and hashlib.sha256(body).hexdigest() != thumb["sha256"]:
            raise CatalogError(_mismatch(f"thumbs/{thumb['file']}", body))
        if not body.startswith(JPEG):
            raise CatalogError(_mismatch(f"thumbs/{thumb['file']}", body))
        await asyncio.to_thread(_write, path, body)
        return True


def unsafe(entry: Any) -> str | None:
    """Why a catalogue entry cannot be used safely, or None when it can.

    Its id and file names become paths in the cache and its checksums part of a file name, so they
    must match the schema's patterns: nothing in them can point outside the cache folder.
    """
    if not isinstance(entry, dict):
        return "not an object"
    work_id = entry.get("id")
    if not isinstance(work_id, str) or not ID.fullmatch(work_id):
        return f"id {work_id!r} is not a valid id"
    image = entry.get("image")
    if not isinstance(image, dict):
        return f"{work_id} has no image"
    named = [("image", image)]
    if image.get("thumb") is not None:
        named.append(("thumb", image["thumb"]))
    if entry.get("image_full") is not None:
        named.append(("image_full", entry["image_full"]))
    for part, value in named:
        if not isinstance(value, dict):
            return f"{work_id} has an invalid {part}"
        file = value.get("file")
        if not isinstance(file, str) or not FILE.fullmatch(file):
            return f"{work_id} has an invalid {part} file name {file!r}"
        digest = value.get("sha256")
        if digest is not None and not (isinstance(digest, str) and SHA256.fullmatch(digest)):
            return f"{work_id} has an invalid {part} checksum"
    full = entry.get("image_full")
    if full is not None and not all(
        isinstance(full.get(side), int) and not isinstance(full.get(side), bool) and full[side] > 0
        for side in ("width", "height")
    ):
        return f"{work_id} has an invalid image_full size"
    return None


def _inside(folder: Path, name: str) -> Path:
    """``folder / name``, refused unless it stays inside ``folder``."""
    path = folder / name
    if path.resolve().parent != folder.resolve():
        raise CatalogError(f"refusing to write {name!r} outside {folder}")
    return path


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _write(path: Path, body: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".part")
    temporary.write_bytes(body)
    temporary.replace(path)


def _mismatch(name: str, body: bytes) -> str:
    """Why a file failed its checksum: most often the host answered with a page instead of the image."""
    if not body.startswith(JPEG):
        return (
            f"{name} is not an image; the catalogue host answered with something else, often because that "
            "folder is not published there or a redirect sends it elsewhere"
        )
    return f"checksum mismatch for {name}"


def whole_name(artwork: Artwork) -> str:
    """The cached file name of a work's whole painting; the start of its checksum tells versions apart."""
    full = artwork.full or {}
    return f"{artwork.id}-{(full.get('sha256') or '')[:10] or 'full'}.jpg"


def _shrink(body: bytes, path: Path, width: int, height: int) -> None:
    """Save a JPEG to ``path``, scaled down to fit ``width`` by ``height``; never enlarged."""
    from PIL import Image  # noqa: PLC0415  (Pillow ships with Home Assistant; imported only when needed)

    with Image.open(io.BytesIO(body)) as image:
        image.draft("RGB", (width, height))
        image = image.convert("RGB")
        image.thumbnail((width, height), Image.Resampling.LANCZOS)
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        image.save(partial, "JPEG", quality=92, optimize=True)
        partial.replace(path)
