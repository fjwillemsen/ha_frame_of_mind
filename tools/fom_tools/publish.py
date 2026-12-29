"""Build the published catalogue and upload it with its images.

The published form is a folder (or bucket) holding ``catalog.json``, an
``images/`` folder and a ``thumbs/`` folder with a small copy of each image for
the dashboard cards. Works with a whole, uncropped painting (``image_full``,
from ``fom fetch-full``) also get it in ``images_full/``, with its small copy
in ``thumbs_full/``. Only works in ``catalog/artworks`` are included; pending
works are left out unless asked for, and then only for a local folder.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Any

from PIL import Image

from . import catalog

THUMBS_DIR = Path("library/thumbs")
FULL_DIR = Path("library/images_full")
FULL_THUMBS_DIR = Path("library/thumbs_full")
THUMB_WIDTH = 480  # the dashboard cards show them at most about this wide

PUBLIC_KEYS = (
    "id",
    "title",
    "alternative_titles",
    "artist",
    "date",
    "medium",
    "dimensions_cm",
    "collection",
    "colors",
    "tier",
    "tags",
    "content",
    "description",
)


def entry(artwork: catalog.Artwork) -> dict[str, Any]:
    """The public part of one catalogue file."""
    data = artwork.data
    out = {key: data[key] for key in PUBLIC_KEYS if data.get(key) is not None}
    rights = data["rights"]
    out["rights"] = {k: rights.get(k) for k in ("artwork", "reproduction", "license_url", "credit")}
    if data.get("source"):
        out["source"] = {k: data["source"].get(k) for k in ("provider", "page_url")}
    image = data["image"]
    out["image"] = {k: image[k] for k in ("file", "width", "height", "bytes", "sha256") if k in image}
    full = data.get("image_full")
    if full and (FULL_DIR / full["file"]).exists():
        out["image_full"] = {k: full[k] for k in ("file", "width", "height", "bytes", "sha256")}
    return out


def thumbnail(file: str, images: Path = catalog.IMAGES_DIR, thumbs: Path = THUMBS_DIR) -> Path:
    """Make the small copy of an image in ``thumbs`` if it is missing or older than the image."""
    source = images / file
    target = thumbs / file
    if target.exists() and target.stat().st_mtime >= source.stat().st_mtime:
        return target
    thumbs.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as image:
        image.thumbnail((THUMB_WIDTH, THUMB_WIDTH), Image.Resampling.LANCZOS)
        image.convert("RGB").save(target, "JPEG", quality=82, optimize=True, progressive=True)
    return target


def build(include_pending: bool = False) -> dict[str, Any]:
    works = [entry(a) for a in catalog.iter_artworks(pending=include_pending)]
    missing = [w["id"] for w in works if "sha256" not in w["image"]]
    if missing:
        raise SystemExit(f"run `fom analyze` first; no checksum for: {', '.join(missing)}")
    for work in works:
        sources = (("image", catalog.IMAGES_DIR, THUMBS_DIR), ("image_full", FULL_DIR, FULL_THUMBS_DIR))
        for key, images, thumbs in sources:
            if key not in work:
                continue
            path = thumbnail(work[key]["file"], images, thumbs)
            body = path.read_bytes()
            work[key]["thumb"] = {
                "file": work[key]["file"],
                "bytes": len(body),
                "sha256": hashlib.sha256(body).hexdigest(),
            }
    return {
        "schema_version": 1,
        "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),  # noqa: UP017
        "works": works,
    }


def _files(work: dict[str, Any]) -> list[tuple[str, Path, dict[str, Any]]]:
    """Each file of a work to publish: its folder there, the folder it comes from, and its entry."""
    files = [
        ("images", catalog.IMAGES_DIR, work["image"]),
        ("thumbs", THUMBS_DIR, work["image"]["thumb"]),
    ]
    if "image_full" in work:
        files += [
            ("images_full", FULL_DIR, work["image_full"]),
            ("thumbs_full", FULL_THUMBS_DIR, work["image_full"]["thumb"]),
        ]
    return files


def to_folder(index: dict[str, Any], target: Path) -> None:
    """Write the catalogue and copy the images into a local folder."""
    for work in index["works"]:
        for folder, source_dir, info in _files(work):
            source = source_dir / info["file"]
            destination = target / folder / info["file"]
            destination.parent.mkdir(parents=True, exist_ok=True)
            if not destination.exists() or destination.stat().st_size != info["bytes"]:
                shutil.copy2(source, destination)
    (target / "catalog.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(index['works'])} works to {target}")


def to_r2(index: dict[str, Any], dry_run: bool = False) -> None:
    """Upload new or changed images, then the catalogue, to a Cloudflare R2 bucket.

    Credentials come from the environment: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID,
    R2_SECRET_ACCESS_KEY and R2_BUCKET.
    """
    try:
        import boto3
        from botocore.exceptions import ClientError
    except ImportError as err:
        raise SystemExit("install the publish extra: uv run --project tools --extra publish fom publish") from err

    names = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")
    missing = [n for n in names if not os.environ.get(n)]
    if missing:
        raise SystemExit(f"set {', '.join(missing)} in the environment")
    bucket = os.environ["R2_BUCKET"]
    s3 = boto3.client(
        "s3",
        endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )

    uploaded = thumbs = 0
    for work in index["works"]:
        for folder, source_dir, info in _files(work):
            key = f"{folder}/{info['file']}"
            try:
                head = s3.head_object(Bucket=bucket, Key=key)
                if head.get("Metadata", {}).get("sha256") == info["sha256"]:
                    continue
            except ClientError as err:
                if err.response["Error"]["Code"] not in ("404", "NoSuchKey", "NotFound"):
                    raise
            if folder.startswith("images"):
                print(f"upload {key}")
                uploaded += 1
            else:
                thumbs += 1
            if not dry_run:
                s3.upload_file(
                    str(source_dir / info["file"]),
                    bucket,
                    key,
                    ExtraArgs={
                        "ContentType": "image/jpeg",
                        "CacheControl": "public, max-age=604800",
                        "Metadata": {"sha256": info["sha256"]},
                    },
                )
    body = json.dumps(index, ensure_ascii=False).encode("utf-8")
    if not dry_run:
        s3.put_object(
            Bucket=bucket,
            Key="catalog.json",
            Body=body,
            ContentType="application/json",
            CacheControl="public, max-age=3600",
        )
    note = " (dry run)" if dry_run else ""
    print(f"{uploaded} images and {thumbs} small copies uploaded, catalog.json with {len(index['works'])} works{note}")
