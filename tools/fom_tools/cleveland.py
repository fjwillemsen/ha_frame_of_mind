"""Adding works from the Cleveland Museum of Art's open access collection.

Two steps, with a review in between:

``fom cleveland candidates`` reads the museum's open data (a CSV of every work,
which it downloads once into ``library/cleveland/``) and lists the works that
could join the catalogue: CC0, with a full-size image, by an artist who died
long enough ago to be in the public domain in the EU, and in a shape a 16:9
crop suits. Works already in the catalogue or in ``catalog/rejected.yaml`` are
left out, also when they came from another source. The list goes to
``library/cleveland/candidates.yaml``, with a page to look through them,
``candidates.html``. Fill in each ``decision``: a tier (``s``, ``a``, ``b`` or
``c``), or ``reject`` with a ``reason``. Running it again keeps the decisions.

Many of the museum's images show more than the painting: the mount of an
album leaf, the brocade around a scroll, the paper margin of a print. Once a
candidate's image is downloaded (``fom cleveland download``, or ``trim`` for
images downloaded before), the edges of the mount are found and recorded in
``trim``: the share cut off at the left, top, right and bottom. Correct it by
hand where it is wrong; it is kept.

``fom cleveland add`` adds the works with a tier: it downloads the museum's
full-size TIFF if needed, cuts off ``trim``, crops it to 16:9 around ``anchor`` and saves the 4K JPEG in
``library/images/``, saves the whole painting in ``library/images_full/``, and
writes the catalogue file to ``catalog/pending/``, with tags guessed from the
title for review. Rejected works go to ``catalog/rejected.yaml``. Run ``fom
analyze`` afterwards for the colours.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import html
import io
import json
import re
import shutil
import tempfile
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml
from PIL import Image, ImageCms, ImageFilter

from . import catalog, fetch

DATA_URL = "https://media.githubusercontent.com/media/ClevelandMuseumArt/openaccess/master/data.csv"
API_URL = "https://openaccess-api.clevelandart.org/api/artworks/"
WORK_DIR = Path("library/cleveland")
DATA_PATH = WORK_DIR / "data.csv"
CANDIDATES_PATH = WORK_DIR / "candidates.yaml"
PREVIEW_PATH = WORK_DIR / "candidates.html"
MASTER_DIR = WORK_DIR / "whole"  # each candidate's image, at most 7680 by 4320, kept to crop from
INSTITUTION = "Cleveland Museum of Art"
LICENSE_URL = "https://creativecommons.org/publicdomain/zero/1.0/"
TV = (3840, 2160)
QUALITY = 92

# What the candidates are drawn from. Paintings of the departments below, and
# Japanese woodblock prints, which include the landscapes of Hokusai and Hiroshige.
PAINTING_DEPARTMENTS = {
    "European Painting and Sculpture": "Western",
    "Modern European Painting and Sculpture": "Western",
    "American Painting and Sculpture": "Western",
    "Japanese Art": "East Asian",
    "Chinese Art": "East Asian",
    "Korean Art": "East Asian",
}
PRINT_DEPARTMENTS = {"Japanese Art": "East Asian"}
# Width over height of the original: a 16:9 crop keeps enough of these. Prints
# are small originals, so they get a narrower range.
PAINTING_SHAPE = (1.25, 2.45)
PRINT_SHAPE = (1.3, 1.9)
REJECT_REASONS = ("quality", "format", "copyright", "not_painting", "choice")

csv.field_size_limit(1 << 30)


@dataclass
class Creator:
    name: str
    nationality: str | None
    born: int | None
    died: int | None


def parse_creator(text: str) -> Creator | None:
    """The first creator of ``"Ogata Kōrin (Japanese, 1658–1716), artist; ..."``."""
    first = text.split(";")[0].strip()
    if not first or first == "[]":
        return None
    groups = re.findall(r"\(([^()]*)\)", first)
    if not groups:
        return Creator(re.sub(r",\s*\w+$", "", first).strip(), None, None, None)
    name = first.split("(")[0].strip()
    info = groups[-1]  # "Hishikawa Sōri III (Sōji) (Japanese)": the last group holds nationality and dates
    years = re.findall(r"(?<!\d)(\d{3,4})(?!\d)", info)
    born = died = None
    span = re.search(r"(\d{3,4})\??\s*[–-]\s*(?:c\.\s*)?(\d{3,4})", info)
    if span:
        born, died = int(span[1]), int(span[2])
    elif "d." in info and years:
        died = int(years[-1])
    nationality = info.split(",")[0].strip()
    if re.search(r"\d", nationality) or nationality.startswith(("active", "c.", "d.")):
        nationality = None
    return Creator(name, nationality, born, died)


def parse_size(measurements: str) -> tuple[float, float] | None:
    """Height and width in cm, from the first ``"66 x 81.3 cm"`` of the measurements."""
    match = re.search(r"([\d.]+)\s*x\s*([\d.]+)(?:\s*x\s*[\d.]+)?\s*cm", measurements)
    if not match:
        return None
    height, width = float(match[1]), float(match[2])
    return (height, width) if height > 0 and width > 0 else None


def public_domain_in_eu(creator: Creator | None, latest_year: int | None, today: datetime.date) -> bool:
    """Life plus 70 years, to the end of the calendar year; an unknown maker's work, 70 years after it was made."""
    if creator and creator.died:
        return today.year >= creator.died + 71
    return latest_year is not None and today.year >= latest_year + 71


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def make_id(row: dict[str, str], creator: Creator | None) -> str:
    """``korin-chrysanthemums-by-a-stream``: the maker's last name (or the culture) and the title.

    The last name as written, also for Japanese artists, whose art name comes last and is the one
    they are known by: Hokusai, Hiroshige, Kōrin. Chinese and Korean names put the family name first.
    """
    if creator is None:
        maker = slug(row.get("culture", "").split(",")[0]) or "unknown"
    else:
        words = slug(re.sub(r"['’]", "", creator.name)).split("-")  # Kano Tan’yū: kano-tanyu
        if words[-1] in ("school", "workshop", "circle", "follower"):
            maker = "-".join(words)  # tosa-school
        elif creator.nationality in ("Chinese", "Korean"):
            maker = words[0]  # family name first: Shen Zhou
        else:
            maker = words[-1]
    title = re.sub(r"\(.*?\)", "", row["title"])
    title = re.split(r",?\s+from (?:the )?series\b", title, flags=re.IGNORECASE)[0]
    base = f"{maker}-{slug(title)}"
    if len(base) > 72:
        base = base[:72].rsplit("-", 1)[0]
    number = row["accession_number"]
    if number.count(".") >= 2:  # one screen of a pair, or one leaf of an album
        base = f"{base}-{slug(number.rsplit('.', 1)[1])}"
    return base


def _known() -> tuple[set[str], set[str], set[tuple[str, str]]]:
    """What the catalogue already holds: ids, Cleveland accession numbers, and titles by maker."""
    ids: set[str] = set()
    accessions: set[str] = set()
    titles: set[tuple[str, str]] = set()
    for artwork in catalog.iter_artworks():
        data = artwork.data
        ids.add(artwork.id)
        collection = data.get("collection") or {}
        if "cleveland" in (collection.get("institution") or "").lower() and collection.get("accession_number"):
            accessions.add(str(collection["accession_number"]))
        titles.add(_title_key(data["title"], data.get("artist", {}).get("name", "")))
    if catalog.REJECTED_PATH.exists():
        for entry in yaml.safe_load(catalog.REJECTED_PATH.read_text(encoding="utf-8")) or []:
            ids.add(entry["id"])
            titles.add(_title_key(entry["title"], entry.get("artist", "")))
    return ids, accessions, titles


def _title_key(title: str, maker: str) -> tuple[str, str]:
    words = slug(maker).split("-")
    return slug(title), (words[-1] if words else "")


def _maker_keys(creator: Creator | None) -> set[str]:
    """Both ends of the name, since East Asian names put the family name first."""
    if not creator:
        return {""}
    words = slug(creator.name).split("-")
    return {words[0], words[-1]}


def load_rows(refresh: bool = False) -> list[dict[str, str]]:
    if refresh or not DATA_PATH.exists():
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        print(f"downloading {DATA_URL}")
        DATA_PATH.write_bytes(fetch._get(DATA_URL))
    with DATA_PATH.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def image_sizes() -> dict[str, tuple[int, int, int]]:
    """Width, height and file size of each full-size image, from the museum's API; empty if it cannot be reached.

    The open data has no image sizes, and some TIFFs are over a gigabyte.
    """
    sizes: dict[str, tuple[int, int, int]] = {}
    queries = [("Painting", d) for d in PAINTING_DEPARTMENTS] + [("Print", d) for d in PRINT_DEPARTMENTS]
    try:
        for kind, department in queries:
            skip = 0
            while True:
                query = {"cc0": 1, "has_image": 1, "type": kind, "department": department, "limit": 1000, "skip": skip}
                data = json.loads(fetch._get(f"{API_URL}?{urllib.parse.urlencode(query)}"))
                for work in data["data"]:
                    full = (work.get("images") or {}).get("full") or {}
                    try:
                        sizes[work["accession_number"]] = (
                            int(full["width"]),
                            int(full["height"]),
                            int(full["filesize"]),
                        )
                    except (KeyError, TypeError, ValueError):
                        continue
                skip += len(data["data"])
                if not data["data"] or skip >= data["info"]["total"]:
                    break
    except (OSError, ValueError, KeyError) as err:
        print(f"image sizes not available from the museum's API: {err}")
        return {}
    return sizes


def _year(text: str) -> int | None:
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def select(
    rows: list[dict[str, str]],
    today: datetime.date,
    prints: bool = True,
    sizes: dict[str, tuple[int, int, int]] | None = None,
) -> list[dict[str, Any]]:
    """The works that could join the catalogue, as candidate entries."""
    ids, accessions, titles = _known()
    numbers = {row["accession_number"] for row in rows}
    # A pair of screens is listed whole and as its two screens: keep the screens.
    parents = {number.rsplit(".", 1)[0] for number in numbers if number.count(".") >= 2}
    chosen = []
    for row in rows:
        row["title"] = " ".join(row["title"].split())  # some titles end in a line break
        number = row["accession_number"]
        if row["share_license_status"] != "CC0" or not row["image_full"] or number in parents:
            continue
        department = row["department"]
        if row["type"] == "Painting" and department in PAINTING_DEPARTMENTS:
            style, (low, high) = PAINTING_DEPARTMENTS[department], PAINTING_SHAPE
        elif prints and row["type"] == "Print" and department in PRINT_DEPARTMENTS:
            style, (low, high) = PRINT_DEPARTMENTS[department], PRINT_SHAPE
        else:
            continue
        size = parse_size(row["measurements"])
        if not size or not low <= size[1] / size[0] <= high:
            continue
        creator = parse_creator(row["creators"])
        if not public_domain_in_eu(creator, _year(row["creation_date_latest"]), today):
            continue
        if number in accessions:
            continue
        work_id = make_id(row, creator)
        if work_id in ids or any((slug(row["title"]), key) in titles for key in _maker_keys(creator)):
            continue
        ratio = size[1] / size[0]
        pixels = (sizes or {}).get(number)
        if pixels:
            ratio = pixels[0] / pixels[1]  # the image's own shape: the measurements can be of the mount
            if not low <= ratio <= high:
                continue
        chosen.append(
            {
                "accession": number,
                "id": work_id,
                "title": row["title"],
                "artist": creator.name if creator else None,
                "date": row["creation_date"],
                "style": style,
                "type": row["type"],
                "department": department,
                "shape": round(ratio, 2),
                "kept": round(min(ratio, 16 / 9) / max(ratio, 16 / 9), 2),  # share of the painting the crop keeps
                # The TIFF's size; sharp: the 16:9 crop is at least 3840 wide, so the 4K image is not enlarged.
                "pixels": [pixels[0], pixels[1]] if pixels else None,
                "megabytes": round(pixels[2] / 1e6) if pixels else None,
                "sharp": crop_box(pixels[0], pixels[1])[2] >= TV[0] if pixels else None,
                "url": row["url"],
                "preview": row["image_web"],
                "decision": None,
                "reason": None,
                "anchor": [0.5, 0.5],
                "trim": None,
                "notes": None,
            }
        )
    # Two works with the same maker and title: tell them apart by accession number.
    seen: dict[str, int] = {}
    for entry in chosen:
        seen[entry["id"]] = seen.get(entry["id"], 0) + 1
    for entry in chosen:
        if seen[entry["id"]] > 1:
            entry["id"] = f"{entry['id']}-{slug(entry['accession'])}"
    chosen.sort(key=lambda c: (c["style"], c["type"], c["artist"] or "~", c["title"]))
    return chosen


def merge(found: list[dict[str, Any]], previous: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the decisions, anchors and notes already made; keep decided works that are no longer found."""
    old = {c["accession"]: c for c in previous}
    merged = []
    for entry in found:
        before = old.pop(entry["accession"], None)
        if before:
            for key in ("decision", "reason", "anchor", "trim", "notes"):
                entry[key] = before.get(key, entry.get(key))
            if before.get("trim"):  # measured on the painting inside its mount
                for key in ("shape", "kept", "sharp"):
                    entry[key] = before.get(key, entry.get(key))
        merged.append(entry)
    merged.extend(c for c in old.values() if c.get("decision"))  # added or rejected since
    return merged


def load_candidates() -> list[dict[str, Any]]:
    if not CANDIDATES_PATH.exists():
        return []
    return yaml.safe_load(CANDIDATES_PATH.read_text(encoding="utf-8")) or []


def save_candidates(entries: list[dict[str, Any]]) -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    header = (
        "# Works from the Cleveland Museum of Art that could join the catalogue.\n"
        "# Set decision to s, a, b or c to add a work with that tier, or to reject with a reason\n"
        f"# ({', '.join(REJECT_REASONS)}). anchor is where the 16:9 crop sits, from 0 to 1\n"
        "# across and down. trim is the mount or margin around the painting, cut off first: the share\n"
        "# at the left, top, right and bottom, found once the image is downloaded; correct it by hand\n"
        "# where it is wrong. Then run: fom cleveland add\n"
    )
    body = yaml.safe_dump(entries, sort_keys=False, allow_unicode=True, width=100)
    CANDIDATES_PATH.write_text(header + body, encoding="utf-8")


def painting_box(width: int, height: int, trim: list[float] | None) -> tuple[int, int, int, int]:
    """The painting inside its mount: ``trim`` cut off the left, top, right and bottom."""
    left, top, right, bottom = trim or (0.0, 0.0, 0.0, 0.0)
    x, y = round(width * left), round(height * top)
    return x, y, max(1, round(width * (1 - right)) - x), max(1, round(height * (1 - bottom)) - y)


def crop_box(width: int, height: int, anchor: tuple[float, float] = (0.5, 0.5)) -> tuple[int, int, int, int]:
    """The largest 16:9 box in the image, placed at ``anchor`` (0 to 1 across and down)."""
    if width * 9 > height * 16:  # wider than 16:9
        crop_w, crop_h = round(height * 16 / 9), height
    else:
        crop_w, crop_h = width, round(width * 9 / 16)
    x = round((width - crop_w) * min(1.0, max(0.0, anchor[0])))
    y = round((height - crop_h) * min(1.0, max(0.0, anchor[1])))
    return x, y, crop_w, crop_h


def _percent(left: float, top: float, width: float, height: float) -> str:
    return f"left:{left * 100:.1f}%;top:{top * 100:.1f}%;width:{width * 100:.1f}%;height:{height * 100:.1f}%"


def write_preview(entries: list[dict[str, Any]]) -> None:
    """A page with every candidate, its mount, and the part the 16:9 crop would keep."""
    cards = []
    for c in entries:
        left, top, right, bottom = c.get("trim") or (0.0, 0.0, 0.0, 0.0)
        pw, ph = 1 - left - right, 1 - top - bottom  # the painting, as a share of the image
        ratio = c["shape"]  # the painting's
        image_ratio = ratio * ph / pw
        if ratio > 16 / 9:
            w, h = 16 / 9 / ratio, 1.0
        else:
            w, h = 1.0, ratio / (16 / 9)
        ax, ay = c.get("anchor") or [0.5, 0.5]
        box = _percent(left + (1 - w) * ax * pw, top + (1 - h) * ay * ph, w * pw, h * ph)
        mount = f'<div class="trim" style="{_percent(left, top, pw, ph)}"></div>' if c.get("trim") else ""
        e = html.escape
        decided = f" · {e(str(c['decision']))}" if c.get("decision") else ""
        soft = " · <b>not sharp enough for 4K</b>" if c.get("sharp") is False else ""
        local = master_path(c)  # downloaded: shown from the disk, without the museum's server
        picture = f"{MASTER_DIR.name}/{local.name}" if local.exists() else c["preview"]
        cards.append(
            f'<figure id="{e(c["accession"])}"><div class="img" style="aspect-ratio:{image_ratio:.4f}">'
            f'<img loading="lazy" src="{e(picture)}" alt="">{mount}<div class="crop" style="{box}"></div></div>'
            f"<figcaption><b>{e(c['title'])}</b><br>{e(c['artist'] or 'Unknown')}, {e(c['date'])}<br>"
            f'<a href="{e(c["url"])}">{e(c["accession"])}</a> · {e(c["style"])} {e(c["type"].lower())} · '
            f"{int(c['kept'] * 100)}% kept{soft}{decided}</figcaption></figure>"
        )
    PREVIEW_PATH.write_text(
        "<!DOCTYPE html><meta charset=utf-8><title>Cleveland candidates</title><style>"
        "body{font:14px system-ui;margin:16px;background:#222;color:#ddd}a{color:#9cf}"
        "main{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px}"
        "figure{margin:0}.img{position:relative;width:100%;background:#111;overflow:hidden}"
        ".img img{position:absolute;inset:0;width:100%;height:100%;object-fit:fill}"
        ".crop{position:absolute;outline:2px solid #fc3;box-shadow:0 0 0 9999px rgba(0,0,0,.45)}"
        ".trim{position:absolute;outline:2px dashed #3cf}"
        "figcaption{padding:6px 0}</style>"
        f"<h1>{len(entries)} candidates from the Cleveland Museum of Art</h1>"
        "<p>The yellow box is the 16:9 crop at the entry's anchor; the dashed blue box is the painting "
        "inside its mount, from trim.</p><main>" + "".join(cards) + "</main>",
        encoding="utf-8",
    )


def run_candidates(refresh: bool, prints: bool) -> int:
    today = datetime.date.today()
    found = select(load_rows(refresh), today, prints=prints, sizes=image_sizes())
    entries = merge(found, load_candidates())
    save_candidates(entries)
    write_preview(entries)
    counts: dict[str, int] = {}
    for c in found:
        counts[f"{c['style']} {c['type'].lower()}s"] = counts.get(f"{c['style']} {c['type'].lower()}s", 0) + 1
    print(", ".join(f"{n} {k}" for k, n in sorted(counts.items())) or "no new candidates")
    print(f"wrote {CANDIDATES_PATH} and {PREVIEW_PATH}")
    return 0


# ----- adding ---------------------------------------------------------------------------------

KEYWORDS = {
    "animals": r"\b(horses?|cattle|cows?|oxen|sheep|goats?|deer|tigers?|lions?|leopards?|boars?|monkeys?|dragon|geese|"
    r"ducks?|herons?|cranes?|falcons?|hawks?|pheasants?|peacocks?|phoenix(?:es)?|roosters?|hens?|fish|carp|turtles?|"
    r"water buffalo|birds?|cormorants?|insects|butterflies|crows?)\b",
    "still_life": r"\b(flowers?|fruits?|still life|vase|roses|peonies|chrysanthemums?|irises|bouquet)\b",
    "cityscape": r"\b(city|street|bridge|harbou?r|port|town|village|square|canal|venice|paris|pavilions?|station)\b",
    "people": r"\b(portrait|woman|women|man|men|girl|boy|children|lady|bathers?|dancers?|sages|scholars?|family)\b",
}
RELIGIOUS = r"\b(madonna|virgin|christ|saint|st\.|holy|annunciation|nativity|crucifixion|buddha|bodhisattva|arhat)\b"
NUDITY = r"\b(nude|bathers?|venus|bathing)\b"
SEASONS = {
    "winter": r"\b(winter|snow|frost|ice)\b",
    "spring": r"\b(spring|blossoms?|plum)\b",
    "summer": r"\b(summer)\b",
    "autumn": r"\b(autumn|fall|maple)\b",
}


def guess_tags(title: str) -> tuple[list[str], list[str], dict[str, bool]]:
    """Subjects, seasons and content flags guessed from the title, for review."""
    text = title.lower()
    subjects = [s for s, pattern in KEYWORDS.items() if re.search(pattern, text)] or ["nature"]
    seasons = [s for s, pattern in SEASONS.items() if re.search(pattern, text)]
    if len(seasons) > 2:  # "the four seasons": suits any time of year
        seasons = []
    content = {
        "nudity": bool(re.search(NUDITY, text)),
        "violence": False,
        "religious": bool(re.search(RELIGIOUS, text)),
        "mythology": False,
    }
    return subjects, seasons, content


def entry_for(row: dict[str, str], candidate: dict[str, Any], today: datetime.date) -> dict[str, Any]:
    """The catalogue file of a work, before its images are made."""
    creator = parse_creator(row["creators"])
    size = parse_size(row["measurements"])
    subjects, seasons, content = guess_tags(row["title"])
    nationality = creator.nationality if creator else None
    region = catalog.region_for(nationality, row.get("culture")) or "other"
    if creator and creator.died:
        basis = (
            f"The artist died in {creator.died}; the work is out of copyright in the EU (life plus 70 years) "
            "and was released as CC0 by the museum."
        )
    else:
        basis = (
            f"Made by an unknown artist by {row['creation_date_latest']}; out of copyright in the EU "
            "(70 years after it was made) and released as CC0 by the museum."
        )
    credit = "The Cleveland Museum of Art" + (f", {row['creditline']}" if row.get("creditline") else "")
    return {
        "schema_version": 1,
        "id": candidate["id"],
        "title": row["title"],
        "artist": {
            "name": creator.name if creator else "Unknown artist",
            "born": creator.born if creator else None,
            "died": creator.died if creator else None,
            "nationality": creator.nationality if creator else (row.get("culture") or "").split(",")[0] or None,
        },
        "date": {"display": row["creation_date"], "year": _year(row["creation_date_latest"])},
        "medium": row["technique"] or None,
        "dimensions_cm": {"height": size[0], "width": size[1]} if size else None,
        "collection": {"institution": INSTITUTION, "accession_number": row["accession_number"], "url": row["url"]},
        "source": {
            "provider": "cleveland",
            "page_url": row["url"],
            "file_url": row["image_full"],
            "width": None,
            "height": None,
            "retrieved": today.isoformat(),
        },
        "rights": {
            "artwork": "public_domain",
            "artwork_basis": basis,
            "reproduction": "cc0",
            "license_url": LICENSE_URL,
            "credit": credit,
        },
        "image": {"file": f"{candidate['id']}.jpg", "crop": None, "upscaled": False},
        "tier": candidate["decision"],
        "tags": {
            "seasons": seasons,
            "weather": [],
            "occasions": [],
            "subjects": subjects,
            "region": region,
            "medium": "print" if row["type"] == "Print" else "painting",
        },
        "content": {**content, "notes": None},
        "review": {
            "identity": "verified",
            "source": "verified",
            "notes": "Added from the Cleveland Museum of Art's open data; subjects, seasons and content guessed "
            "from the title, and no description yet: check before publishing.",
        },
    }


def to_rgb(image: Image.Image) -> Image.Image:
    """8-bit sRGB, whatever the TIFF holds: an ICC profile, 16 bits or CMYK."""
    profile = image.info.get("icc_profile")
    if profile:
        try:
            source = ImageCms.ImageCmsProfile(io.BytesIO(profile))
            target = ImageCms.createProfile("sRGB")
            mode = image.mode if image.mode in ("RGB", "CMYK") else "RGB"
            return ImageCms.profileToProfile(image.convert(mode), source, target, outputMode="RGB")
        except (ImageCms.PyCMSError, OSError, ValueError):
            pass
    return image.convert("RGB")


# ----- mounts and margins ------------------------------------------------------------------------


def _plain(band: np.ndarray) -> bool:
    """Whether a strip between two edges is mount or margin: one colour, or an even pattern like brocade,
    the same all along, and without the sharp marks of writing or brushwork."""
    if band.shape[0] < 2:
        return True
    across = band.mean(axis=1).std(axis=0).max()  # from the outside in
    m = band.shape[1] // 10 * 10
    along = band[:, :m].reshape(band.shape[0], 10, -1, 3).mean(axis=(0, 2)).std(axis=0).max()
    marks = np.percentile(np.abs(np.diff(band, axis=1)).max(axis=2), 99)
    return bool(across < 8 and along < 6 and marks < 20)


def _mount(a: np.ndarray, max_share: float = 0.35, strong: float = 8.0) -> int:
    """How many rows from the top of ``a`` are mount: up to the innermost edge, running right across,
    that only plain strips lie outside of. Edges further in are part of the picture."""
    n, m = a.shape[:2]
    span = slice(int(m * 0.15), int(m * 0.85))
    change = np.abs(a[2:, span] - a[:-2, span]).max(axis=2)  # change[i]: the change across row i + 1
    line = np.percentile(change, 25, axis=1)  # high only where an edge runs right across
    edges = [
        i + 1 for i in range(int(n * max_share)) if line[i] >= strong and line[i] == line[max(0, i - 3) : i + 4].max()
    ]
    inner = 0
    for edge in edges:
        if not _plain(a[inner + 3 : edge - 2, span]):
            break
        inner = edge + 2
    return inner


def find_trim(image: Image.Image, size: int = 600, max_share: float = 0.35) -> list[float]:
    """The share of the image that is mount or margin at the left, top, right and bottom.

    A mount is about as wide at the left as at the right, so where one side would lose far more, the
    edge found there is in the picture: a blank panel of a screen, or a plain sky. Both sides then keep
    the smaller trim. (Top and bottom can differ: a scroll's mount is wider above.)"""
    small = image.convert("RGB")
    small.thumbnail((size, size))
    rows = np.asarray(small.filter(ImageFilter.GaussianBlur(1)), dtype=np.float32)
    cols = rows.transpose(1, 0, 2)
    w, h = cols.shape[0], rows.shape[0]
    left, top, right, bottom = (
        _mount(cols, max_share) / w,
        _mount(rows, max_share) / h,
        _mount(cols[::-1], max_share) / w,
        _mount(rows[::-1], max_share) / h,
    )
    if abs(left - right) > 0.05:
        left = right = min(left, right)
    return [round(s, 3) if s >= 0.005 else 0.0 for s in (left, top, right, bottom)]


def measure(candidate: dict[str, Any], redo: bool = False) -> None:
    """Find a downloaded candidate's mount, if not done yet, and its painting's shape and crop."""
    with Image.open(master_path(candidate)) as master:
        if candidate.get("trim") is None or redo:
            # A Western painting is photographed without its frame: at most a strip of canvas or scan is left.
            western = PAINTING_DEPARTMENTS.get(candidate.get("department")) == "Western"
            candidate["trim"] = find_trim(master, max_share=0.06 if western else 0.35)
        width, height = master.size
    _, _, w, h = painting_box(width, height, candidate["trim"])
    ratio = w / h
    candidate["shape"] = round(ratio, 2)
    candidate["kept"] = round(min(ratio, 16 / 9) / max(ratio, 16 / 9), 2)
    if candidate.get("pixels"):
        scale = candidate["pixels"][0] / width
        candidate["sharp"] = crop_box(round(w * scale), round(h * scale))[2] >= TV[0]


def run_trim(redo: bool) -> int:
    """Find the mount of every downloaded candidate that has none yet, or of all with ``redo``."""
    entries = load_candidates()
    done = 0
    for c in entries:
        if master_path(c).exists() and (redo or c.get("trim") is None):
            measure(c, redo=redo)
            done += 1
            if any(c["trim"]):
                print(f"{c['id']}: trim {c['trim']}")
    save_candidates(entries)
    write_preview(entries)
    print(f"looked for the mount of {done} paintings; wrote {CANDIDATES_PATH} and {PREVIEW_PATH}")
    return 0


def master_path(candidate: dict[str, Any]) -> Path:
    return MASTER_DIR / f"{slug(candidate['accession'])}.jpg"


def make_master(tiff: Path, target: Path) -> tuple[int, int]:
    """Keep a TIFF as a JPEG of at most 7680 by 4320, in sRGB; return the TIFF's size.

    That is the whole painting the catalogue keeps, and still large enough to crop 4K from,
    so the crop can be moved later without downloading the TIFF again.
    """
    with Image.open(tiff) as original:
        size = original.size
        image = to_rgb(original)
    whole_size = fetch.target_size(*image.size)
    if whole_size != image.size:
        image = image.resize(whole_size, Image.Resampling.LANCZOS)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    image.save(partial, "JPEG", quality=fetch.QUALITY, optimize=True, progressive=True)
    partial.replace(target)
    return size


def make_images(
    master: Path,
    work_id: str,
    anchor: tuple[float, float],
    source: tuple[int, int],
    trim: list[float] | None = None,
) -> tuple[dict, dict]:
    """Save the 4K crop and the whole painting, without its mount; return the crop, in the TIFF's pixels,
    and ``image_full``."""
    with Image.open(master) as opened:
        image = opened.convert("RGB")
    scale = source[0] / image.width  # the crop as the catalogue records it: in the TIFF's pixels
    px, py, pw, ph = painting_box(*image.size, trim)
    painting = image.crop((px, py, px + pw, py + ph))
    x, y, w, h = crop_box(pw, ph, anchor)
    crop = painting.crop((x, y, x + w, y + h)).resize(TV, Image.Resampling.LANCZOS)
    catalog.IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    crop.save(catalog.IMAGES_DIR / f"{work_id}.jpg", "JPEG", quality=QUALITY, optimize=True, progressive=True)
    fetch.FULL_DIR.mkdir(parents=True, exist_ok=True)
    path = fetch.FULL_DIR / f"{work_id}.jpg"
    if painting.size == image.size:
        shutil.copyfile(master, path)
    else:
        painting.save(path, "JPEG", quality=fetch.QUALITY, optimize=True, progressive=True)
    body = path.read_bytes()
    full = {
        "file": path.name,
        "width": painting.width,
        "height": painting.height,
        "bytes": len(body),
        "sha256": hashlib.sha256(body).hexdigest(),
    }
    record = {
        "x": round((px + x) * scale),
        "y": round((py + y) * scale),
        "width": round(w * scale),
        "height": round(h * scale),
    }
    return record, full


class Progress:
    """One line that shows how far a long download run is: works, gigabytes, speed and time left."""

    def __init__(self, works: int, total_bytes: int) -> None:
        self.works, self.total = works, max(total_bytes, 1)
        self.done_works = 0
        self.done_bytes = 0
        self.current = 0
        self.started = time.monotonic()
        self.label = ""

    def start(self, label: str) -> None:
        self.label, self.current = label, 0
        self.show()

    def advance(self, chunk: int) -> None:
        self.current += chunk
        self.show()

    def finish(self, expected: int) -> None:
        self.done_works += 1
        self.done_bytes += max(self.current, expected)
        self.current = 0
        self.show()

    def show(self) -> None:
        got = self.done_bytes + self.current
        share = min(1.0, got / self.total)
        speed = got / max(time.monotonic() - self.started, 1e-6)
        left = (self.total - got) / speed if speed > 0 and got else 0
        bar = "█" * round(share * 30) + "░" * (30 - round(share * 30))
        eta = f"{int(left // 3600)}:{int(left % 3600 // 60):02d}" if got else "–"
        line = (
            f"\r{bar} {share:5.1%}  {self.done_works}/{self.works} works  {got / 1e9:.1f}/{self.total / 1e9:.1f} GB  "
            f"{speed / 1e6:.1f} MB/s  {eta} left  {self.label[:40]:<40}"
        )
        print(line, end="", flush=True)


def download(url: str, target: Path, progress: Progress | None = None) -> None:
    """Save a URL to a file in pieces, and try again a few times: the largest TIFFs are over a gigabyte."""
    request = urllib.request.Request(url, headers={"User-Agent": fetch.USER_AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=600) as response, target.open("wb") as handle:
                while chunk := response.read(1 << 22):
                    handle.write(chunk)
                    if progress:
                        progress.advance(len(chunk))
            return
        except (OSError, urllib.error.URLError):
            if attempt == 3:
                raise
            if progress:
                progress.current = 0
            time.sleep(30 * (attempt + 1))


def fetch_master(candidate: dict[str, Any], url: str, progress: Progress | None = None) -> tuple[int, int]:
    """Download a work's TIFF into a master JPEG, then delete the TIFF; return the TIFF's size."""
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK_DIR) as folder:
        tiff = Path(folder) / "full.tif"
        download(url, tiff, progress)
        return make_master(tiff, master_path(candidate))


def add_rejected(entries: list[dict[str, Any]], today: datetime.date) -> int:
    """Record the rejected candidates in ``catalog/rejected.yaml``, once each."""
    path = catalog.REJECTED_PATH
    existing = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else []
    known = {e["id"] for e in existing or []}
    lines = []
    for c in entries:
        if c.get("decision") != "reject" or c["id"] in known:
            continue
        reason = c.get("reason") if c.get("reason") in REJECT_REASONS else "choice"
        note = f"Cleveland Museum of Art {c['accession']}." + (f" {c['notes']}" if c.get("notes") else "")
        record = {
            "id": c["id"],
            "title": c["title"],
            "artist": c["artist"] or "Unknown artist",
            "date": str(c["date"]),
            "reason": reason,
            "revisit": False,
            "decided": today.isoformat(),
            "notes": note,
        }
        lines.append("\n" + yaml.safe_dump([record], sort_keys=False, allow_unicode=True, width=88))
        known.add(c["id"])
    if lines:
        with catalog.REJECTED_PATH.open("a", encoding="utf-8") as handle:
            handle.writelines(lines)
    return len(lines)


def run_download(skip_rejected: bool, limit: int | None) -> int:
    """Download every candidate's image into ``library/cleveland/whole``, before they are rated."""
    entries = load_candidates()
    if not entries:
        print("no candidates: run fom cleveland candidates first")
        return 1
    rows = {row["accession_number"]: row for row in load_rows()}
    todo = [
        c
        for c in entries
        if not master_path(c).exists()
        and c["accession"] in rows
        and not (skip_rejected and c.get("decision") == "reject")
    ][:limit]
    if not todo:
        print("every candidate's image is already downloaded")
        return 0
    progress = Progress(len(todo), sum((c.get("megabytes") or 100) * 1_000_000 for c in todo))
    failed: list[str] = []
    for c in todo:
        progress.start(c["id"])
        try:
            size = fetch_master(c, rows[c["accession"]]["image_full"], progress)
            c["pixels"] = list(size)
            measure(c)
        except (OSError, ValueError, urllib.error.URLError) as err:
            failed.append(f"{c['id']}: {err}")
        progress.finish((c.get("megabytes") or 0) * 1_000_000)
        save_candidates(entries)  # the real sizes, kept as it goes
        time.sleep(fetch.PAUSE)
    print()
    write_preview(entries)
    for line in failed:
        print(f"failed {line}")
    print(f"{len(todo) - len(failed)} downloaded into {MASTER_DIR}, {len(failed)} failed; running it again tries those")
    return 1 if failed else 0


def run_add(only: list[str], limit: int | None, force: bool) -> int:
    today = datetime.date.today()
    entries = load_candidates()
    if not entries:
        print(f"no candidates: run fom cleveland candidates first, and fill in the decisions in {CANDIDATES_PATH}")
        return 1
    rejected = add_rejected(entries, today)
    rows = {row["accession_number"]: {**row, "title": " ".join(row["title"].split())} for row in load_rows()}
    present = {a.id for a in catalog.iter_artworks()}
    added = failed = 0
    for c in entries:
        if c.get("decision") not in ("s", "a", "b", "c"):
            continue
        if only and c["id"] not in only and c["accession"] not in only:
            continue
        if c["id"] in present and not force:
            continue
        if limit is not None and added >= limit:
            break
        row = rows.get(c["accession"])
        if row is None:
            print(f"skip {c['id']}: {c['accession']} is no longer in the museum's data")
            failed += 1
            continue
        print(f"add {c['id']} ({c['accession']})")
        data = entry_for(row, c, today)
        try:
            if not master_path(c).exists():
                if c.get("megabytes"):
                    print(f"  downloading {c['megabytes']} MB")
                c["pixels"] = list(fetch_master(c, row["image_full"]))
            if c.get("trim") is None:
                measure(c)
            with Image.open(master_path(c)) as master:
                source = tuple(c.get("pixels") or master.size)
                master_width = master.width
            anchor = tuple(c.get("anchor") or (0.5, 0.5))
            crop, full = make_images(master_path(c), c["id"], anchor, source, c.get("trim"))
        except (OSError, ValueError, urllib.error.URLError) as err:
            print(f"  failed: {err}")
            failed += 1
            continue
        data["source"]["width"], data["source"]["height"] = source
        data["image"]["crop"] = crop
        data["image"]["upscaled"] = crop["width"] * master_width / source[0] < TV[0]
        data["image_full"] = full
        catalog.PENDING_DIR.mkdir(parents=True, exist_ok=True)
        catalog.save(catalog.Artwork(path=catalog.PENDING_DIR / f"{c['id']}.yaml", data=data))
        added += 1
        print(f"  {source[0]}x{source[1]}, crop {crop['width']}x{crop['height']}")
    print(f"{added} added to {catalog.PENDING_DIR}, {rejected} added to {catalog.REJECTED_PATH}, {failed} failed")
    if added:
        print("next: fom analyze, then check the tags and write a description before moving them to catalog/artworks")
    return 1 if failed else 0
