import json
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from PIL import Image
from test_cleveland import TODAY, row

from fom_tools import cleveland, rating


@pytest.fixture
def candidates(repo, monkeypatch):
    rows = [row(), row(accession_number="1958.206.2", title="Other screen")]
    monkeypatch.setattr(cleveland, "load_rows", lambda refresh=False: rows)
    entries = cleveland.select(rows, TODAY)
    entries[0].update(decision="a", notes="Suggested: lovely.")
    cleveland.save_candidates(entries)
    return entries


def test_a_choice_is_saved_and_marks_the_work_reviewed(candidates):
    entries = cleveland.load_candidates()
    assert entries[0]["reviewed"] is False
    entry = rating.apply_update(entries, {"accession": "1958.206.1", "decision": "reject", "reviewed": True})
    assert (entry["decision"], entry["reason"], entry["reviewed"]) == ("reject", "choice", True)
    rating.apply_update(entries, {"accession": "1958.206.1", "reason": "quality"})
    rating.apply_update(entries, {"accession": "1958.206.1", "decision": "b", "notes": "  Lovely.  "})
    assert (entry["decision"], entry["reason"], entry["notes"]) == ("b", None, "Lovely.")
    rating.apply_update(entries, {"accession": "1958.206.2", "anchor": [0.25, 1], "reviewed": False})
    assert entries[1]["anchor"] == [0.25, 1.0] and entries[1]["reviewed"] is False


@pytest.mark.parametrize(
    "change",
    [
        {"accession": "nope", "decision": "a"},
        {"accession": "1958.206.1", "decision": "z"},
        {"accession": "1958.206.1", "anchor": [2, 0]},
        {"accession": "1958.206.1", "trim": [0.5, 0, 0.4, 0]},
        {"accession": "1958.206.1", "title": "Something else"},
    ],
)
def test_a_wrong_change_is_refused(candidates, change):
    with pytest.raises(ValueError):
        rating.apply_update(cleveland.load_candidates(), change)


def test_only_reviewed_suggestions_are_added(candidates, monkeypatch, capsys):
    monkeypatch.setattr(cleveland, "fetch_master", lambda c, url, progress=None: pytest.fail("not reviewed"))
    assert cleveland.run_add([], limit=None, force=False) == 0
    assert "1 suggestions not reviewed yet" in capsys.readouterr().out


def test_the_page_saves_through_the_server(candidates):
    master = cleveland.master_path(candidates[0])
    master.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (2400, 1000), (200, 150, 40)).save(master)
    server = rating.http.server.ThreadingHTTPServer(("127.0.0.1", 0), rating.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        page = urllib.request.urlopen(base + "/").read().decode()
        assert '"live": true' in page and "Chrysanthemums by a Stream" in page and "thumbs/1958-206-1.jpg" in page
        with urllib.request.urlopen(base + "/thumbs/1958-206-1.jpg") as response:
            assert response.headers["Content-Type"] == "image/jpeg"
        assert Path("library/cleveland/thumbs/1958-206-1.jpg").exists()

        def post(change, origin=None):
            request = urllib.request.Request(base + "/api/update", data=json.dumps(change).encode(), method="POST")
            request.add_header("Content-Type", "application/json")
            if origin:
                request.add_header("Origin", origin)
            return urllib.request.urlopen(request)

        body = json.loads(post({"accession": "1958.206.1", "trim": [0.1, 0, 0.1, 0], "reviewed": True}).read())
        assert body["shape"] == 1.92 and body["reviewed"] is True  # 1920 by 1000, without the mount
        assert cleveland.load_candidates()[0]["trim"] == [0.1, 0.0, 0.1, 0.0]
        with pytest.raises(urllib.error.HTTPError) as refused:
            post({"accession": "1958.206.1", "decision": "s"}, origin="https://example.com")
        assert refused.value.code == 403
        with pytest.raises(urllib.error.HTTPError) as wrong:
            post({"accession": "1958.206.1", "decision": "z"})
        assert wrong.value.code == 400
        with pytest.raises(urllib.error.HTTPError):
            urllib.request.urlopen(base + "/thumbs/..%2Fcandidates.yaml")
    finally:
        server.shutdown()
        server.server_close()
    assert cleveland.load_candidates()[0]["decision"] == "a"
