"""Reading, writing and validating catalogue files."""

from __future__ import annotations

import datetime
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator, FormatChecker

ARTWORKS_DIR = Path("catalog/artworks")
# Works kept for private use while their source or rights are being checked;
# they are validated and analyzed but never published.
PENDING_DIR = Path("catalog/pending")
SCHEMA_PATH = Path("catalog/schema/artwork.schema.json")
REJECTED_PATH = Path("catalog/rejected.yaml")
REJECTED_SCHEMA_PATH = Path("catalog/schema/rejected.schema.json")
IMAGES_DIR = Path("library/images")

# The region of each nationality the catalogue uses; see region_for.
REGIONS = {
    "europe": {
        "Austrian",
        "Belgian",
        "British",
        "Czech",
        "Danish",
        "Dutch",
        "English",
        "Finnish",
        "Flemish",
        "French",
        "German",
        "Greek",
        "Hungarian",
        "Irish",
        "Italian",
        "Netherlandish",
        "Norwegian",
        "Polish",
        "Portuguese",
        "Romanian",
        "Russian",
        "Scottish",
        "Spanish",
        "Swedish",
        "Swiss",
        "Swiss French",
        "Welsh",
    },
    "americas": {"American", "Argentine", "Brazilian", "Canadian", "Mexican"},
    "east_asia": {"Chinese", "Japanese", "Korean"},
}
# The country or culture a museum gives for a work by an unknown maker.
CULTURE_REGIONS = {
    "Japan": "east_asia",
    "China": "east_asia",
    "Korea": "east_asia",
    "America": "americas",
    "United States": "americas",
    "Mexico": "americas",
    "France": "europe",
    "Italy": "europe",
    "Netherlands": "europe",
    "Flanders": "europe",
    "Spain": "europe",
    "Germany": "europe",
    "England": "europe",
    "Britain": "europe",
    "Belgium": "europe",
    "Austria": "europe",
}


def region_for(nationality: str | None, culture: str | None = None) -> str | None:
    """The region of an artist's nationality ("American, born Germany": its first part), or else of a culture."""
    first = (nationality or "").split(",")[0].strip()
    for region, names in REGIONS.items():
        if first in names:
            return region
    for name, region in CULTURE_REGIONS.items():
        if culture and name in culture:
            return region
    return None


# Key order used when writing files, so diffs stay small and readable.
KEY_ORDER = [
    "schema_version",
    "id",
    "title",
    "alternative_titles",
    "artist",
    "date",
    "medium",
    "dimensions_cm",
    "collection",
    "source",
    "rights",
    "image",
    "image_full",
    "colors",
    "tier",
    "tags",
    "content",
    "description",
    "review",
]


@dataclass
class Artwork:
    """One catalogue entry and the file it was read from."""

    path: Path
    data: dict[str, Any]

    @property
    def id(self) -> str:
        return self.data["id"]

    @property
    def image_path(self) -> Path:
        return IMAGES_DIR / self.data["image"]["file"]


class _Dumper(yaml.SafeDumper):
    """YAML dumper that indents lists and writes long text as folded blocks."""

    def increase_indent(self, flow: bool = False, indentless: bool = False) -> None:
        super().increase_indent(flow, False)


def _str_representer(dumper: yaml.SafeDumper, value: str) -> yaml.Node:
    style = ">" if len(value) > 80 and "\n" not in value else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_Dumper.add_representer(str, _str_representer)


def ordered(data: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of an artwork dict with top-level keys in canonical order."""
    known = {key: data[key] for key in KEY_ORDER if key in data}
    extra = {key: value for key, value in data.items() if key not in known}
    return {**known, **extra}


def load(path: Path) -> Artwork:
    with path.open(encoding="utf-8") as handle:
        return Artwork(path=path, data=yaml.safe_load(handle))


def save(artwork: Artwork) -> None:
    text = yaml.dump(
        ordered(artwork.data),
        Dumper=_Dumper,
        sort_keys=False,
        allow_unicode=True,
        width=88,
    )
    artwork.path.write_text(text, encoding="utf-8")


def iter_artworks(pending: bool = True) -> Iterator[Artwork]:
    """Yield every catalogue work, including pending ones unless ``pending`` is false."""
    roots = [ARTWORKS_DIR, PENDING_DIR] if pending else [ARTWORKS_DIR]
    for root in roots:
        for path in sorted(root.glob("*.yaml")):
            yield load(path)


def validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=FormatChecker())


def problems(artwork: Artwork, check: Draft202012Validator) -> list[str]:
    """Return human-readable problems with one artwork; empty when it is valid."""
    found = [
        f"{'/'.join(str(p) for p in error.absolute_path) or '<root>'}: {error.message}"
        for error in check.iter_errors(artwork.data)
    ]
    data = artwork.data
    if data.get("id") and artwork.path.stem != data["id"]:
        found.append(f"file name {artwork.path.name} does not match id {data['id']}")
    image = data.get("image", {})
    if data.get("id") and image.get("file") and image["file"] != f"{data['id']}.jpg":
        found.append(f"image.file should be {data['id']}.jpg")
    if data.get("rights", {}).get("artwork") == "public_domain":
        died = data.get("artist", {}).get("died")
        # EU term: life + 70 years, running to the end of the calendar year.
        if died is not None and datetime.date.today().year < died + 71:
            found.append(f"artist died in {died}; not yet public domain in the EU")
    return found


def rejected_problems(catalogue_ids: set[str]) -> tuple[int, list[str]]:
    """Check the list of rejected works: return how many there are and any problems."""
    if not REJECTED_PATH.exists():
        return 0, []
    entries = yaml.safe_load(REJECTED_PATH.read_text(encoding="utf-8")) or []
    schema = json.loads(REJECTED_SCHEMA_PATH.read_text(encoding="utf-8"))
    check = Draft202012Validator(schema, format_checker=FormatChecker())
    found = [
        f"{'/'.join(str(p) for p in error.absolute_path) or '<root>'}: {error.message}"
        for error in check.iter_errors(entries)
    ]
    seen: set[str] = set()
    for entry in entries if isinstance(entries, list) else []:
        wid = entry.get("id") if isinstance(entry, dict) else None
        if wid in seen:
            found.append(f"{wid}: listed twice")
        seen.add(wid)
        if wid in catalogue_ids:
            found.append(f"{wid}: rejected, but also in the catalogue")
    return len(seen), found
