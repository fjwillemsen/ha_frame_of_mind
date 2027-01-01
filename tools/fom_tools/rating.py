"""Rate the Cleveland candidates in the browser: ``fom cleveland rate``.

A small web server on this computer shows every candidate with its mount (``trim``) and its 16:9
crop, and saves each choice to ``library/cleveland/candidates.yaml`` as it is made: the tier or a
rejection with its reason, notes, the crop moved by dragging it, and the mount by dragging its edges.
A choice marks the work ``reviewed``; only reviewed works are added or rejected by ``fom cleveland
add``, so a suggestion is never taken without being looked at.

``candidates.html`` is the same page, to look at without the server; it cannot save.
"""

from __future__ import annotations

import http.server
import json
import re
import threading
import urllib.parse
import webbrowser
from pathlib import Path
from typing import Any

from PIL import Image

from . import cleveland

THUMB_DIR = cleveland.WORK_DIR / "thumbs"
THUMB_SIZE = 1600  # wide enough to judge a crop, small enough for a page of 500
TIERS = ("s", "a", "b", "c")
EDITABLE = ("decision", "reason", "notes", "anchor", "trim")


def thumb_path(candidate: dict[str, Any]) -> Path:
    return THUMB_DIR / cleveland.master_path(candidate).name


def make_thumb(master: Path, target: Path) -> None:
    with Image.open(master) as image:
        image.draft("RGB", (THUMB_SIZE, THUMB_SIZE))
        small = image.convert("RGB")
    small.thumbnail((THUMB_SIZE, THUMB_SIZE))
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")
    small.save(partial, "JPEG", quality=85)
    partial.replace(target)


def picture(candidate: dict[str, Any], live: bool) -> str:
    """Where the page finds the image: a thumbnail of the downloaded image, or the museum's."""
    if cleveland.master_path(candidate).exists():
        name = cleveland.master_path(candidate).name
        if live or thumb_path(candidate).exists():
            return f"{THUMB_DIR.name}/{name}"
        return f"{cleveland.MASTER_DIR.name}/{name}"
    return candidate["preview"]


def _fraction(value: Any) -> float:
    number = float(value)
    if not 0 <= number <= 1:
        raise ValueError(f"{value} is not between 0 and 1")
    return round(number, 3)


def apply_update(entries: list[dict[str, Any]], change: dict[str, Any]) -> dict[str, Any]:
    """Apply one change from the page to its candidate; return the candidate. Raises ValueError."""
    entry = next((c for c in entries if c["accession"] == change.get("accession")), None)
    if entry is None:
        raise ValueError(f"no candidate {change.get('accession')!r}")
    unknown = set(change) - {"accession", "reviewed", *EDITABLE}
    if unknown:
        raise ValueError(f"cannot change {', '.join(sorted(unknown))}")
    if "decision" in change:
        decision = change["decision"]
        if decision not in (*TIERS, "reject", None):
            raise ValueError(f"unknown decision {decision!r}")
        entry["decision"] = decision
        if decision == "reject":
            entry["reason"] = change.get("reason") or entry.get("reason") or "choice"
        else:
            entry["reason"] = None
    if "reason" in change and entry.get("decision") == "reject":
        if change["reason"] not in cleveland.REJECT_REASONS:
            raise ValueError(f"unknown reason {change['reason']!r}")
        entry["reason"] = change["reason"]
    if "notes" in change:
        notes = str(change["notes"] or "").strip()
        entry["notes"] = notes or None
    if "anchor" in change:
        x, y = change["anchor"]
        entry["anchor"] = [_fraction(x), _fraction(y)]
    if "trim" in change:
        left, top, right, bottom = (_fraction(v) for v in change["trim"])
        if left + right > 0.8 or top + bottom > 0.8:
            raise ValueError("the mount cannot take more than 80% of the image")
        entry["trim"] = [left, top, right, bottom]
        if cleveland.master_path(entry).exists():
            cleveland.measure(entry)  # the painting's shape, share kept and sharpness
    entry["reviewed"] = bool(change.get("reviewed", True))
    return entry


def card_data(candidate: dict[str, Any], live: bool) -> dict[str, Any]:
    keys = (
        "accession", "id", "title", "artist", "date", "style", "type", "department", "shape", "kept",
        "pixels", "sharp", "url", "decision", "reason", "notes", "anchor", "trim", "reviewed",
    )  # fmt: skip
    data = {key: candidate.get(key) for key in keys}
    data["date"] = str(data["date"]) if data["date"] is not None else None
    data["picture"] = picture(candidate, live)
    return data


def page(entries: list[dict[str, Any]], live: bool) -> str:
    data = json.dumps([card_data(c, live) for c in entries], ensure_ascii=False).replace("</", "<\\/")
    settings = json.dumps({"live": live, "reasons": list(cleveland.REJECT_REASONS)})
    return PAGE.replace("/*DATA*/[]", data).replace("/*SETTINGS*/{}", settings)


# ----- the server ------------------------------------------------------------------------------

_NAME = re.compile(r"^[\w.-]+\.jpg$")


class Handler(http.server.BaseHTTPRequestHandler):
    lock = threading.Lock()

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - quiet, except for errors
        pass

    def _send(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store" if kind.startswith("text/html") else "max-age=3600")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802 - the name http.server calls
        path = urllib.parse.urlparse(self.path).path
        if path in ("/", "/index.html"):
            with self.lock:
                body = page(cleveland.load_candidates(), live=True).encode()
            return self._send(200, body, "text/html; charset=utf-8")
        folder, _, name = path.strip("/").partition("/")
        if folder in (THUMB_DIR.name, cleveland.MASTER_DIR.name) and _NAME.match(name):
            master = cleveland.MASTER_DIR / name
            target = master if folder == cleveland.MASTER_DIR.name else THUMB_DIR / name
            if folder == THUMB_DIR.name and master.exists() and not target.exists():
                make_thumb(master, target)
            if target.exists():
                return self._send(200, target.read_bytes(), "image/jpeg")
        self._send(404, b"not found", "text/plain")

    def do_POST(self) -> None:  # noqa: N802
        if urllib.parse.urlparse(self.path).path != "/api/update":
            return self._send(404, b"not found", "text/plain")
        if self.headers.get("Origin") not in (None, f"http://{self.headers.get('Host')}"):
            return self._send(403, b"forbidden", "text/plain")  # another site in the browser: refused
        try:
            change = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            with self.lock:
                entries = cleveland.load_candidates()
                entry = apply_update(entries, change)
                cleveland.save_candidates(entries)
        except (ValueError, TypeError, KeyError) as err:
            return self._send(400, json.dumps({"error": str(err)}).encode(), "application/json")
        self._send(200, json.dumps(card_data(entry, live=True)).encode(), "application/json")


def run_rate(port: int, open_browser: bool) -> int:
    if not cleveland.CANDIDATES_PATH.exists():
        print("no candidates: run fom cleveland candidates first")
        return 1
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{server.server_address[1]}/"
    print(f"rating at {url} — every choice is saved to {cleveland.CANDIDATES_PATH}; Ctrl+C to stop")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        cleveland.write_preview(cleveland.load_candidates())
    print(f"stopped; wrote {cleveland.PREVIEW_PATH}. Next: fom cleveland add")
    return 0


PAGE = (Path(__file__).parent / "rate.html").read_text(encoding="utf-8")
