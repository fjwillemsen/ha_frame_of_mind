import datetime
import io
import shutil
from pathlib import Path

import pytest
import yaml
from PIL import Image

from fom_tools import catalog, cleveland, fetch

REPO = Path(__file__).resolve().parents[2]
TODAY = datetime.date(2026, 12, 31)


def row(**changes):
    data = {
        "accession_number": "1958.206.1",
        "share_license_status": "CC0",
        "title": "Chrysanthemums by a Stream",
        "creation_date": "c. 1715–30 or later",
        "creation_date_latest": "1730",
        "creators": "Ogata Kōrin (Japanese, 1658–1716), artist",
        "culture": "Japan, Edo period (1615–1868)",
        "technique": "Pair of six-panel folding screens; ink and color on gold leaf",
        "department": "Japanese Art",
        "type": "Painting",
        "measurements": "Image: 165.1 x 375.3 cm (65 x 147 3/4 in.)",
        "url": "https://clevelandart.org/art/1958.206.1",
        "creditline": "John L. Severance Fund",
        "image_web": "https://openaccess-cdn.clevelandart.org/1958.206.1/1958.206.1_web.jpg",
        "image_full": "https://openaccess-cdn.clevelandart.org/1958.206.1/1958.206.1_full.tif",
    }
    data.update(changes)
    return data


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """An empty catalogue with the real schema, in a folder of its own."""
    (tmp_path / "catalog" / "artworks").mkdir(parents=True)
    shutil.copytree(REPO / "catalog" / "schema", tmp_path / "catalog" / "schema")
    (tmp_path / "catalog" / "rejected.yaml").write_text("# Works considered and not added.\n")
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_creators():
    korin = cleveland.parse_creator("Ogata Kōrin (Japanese, 1658–1716), artist")
    assert (korin.name, korin.nationality, korin.born, korin.died) == ("Ogata Kōrin", "Japanese", 1658, 1716)
    two = cleveland.parse_creator("Kano Shōei (Japanese, 1519–1592), artist; Kano Mitsunobu (Japanese, 1565–1608)")
    assert two.name == "Kano Shōei" and two.died == 1592
    doubtful = cleveland.parse_creator("Unkoku Tōeki (Japanese, 1591–1644?), artist")
    assert doubtful.died == 1644
    died_only = cleveland.parse_creator("Ōhara Donshū (Japanese, d. 1857), artist")
    assert died_only.died == 1857 and died_only.nationality == "Japanese"
    active = cleveland.parse_creator("Xia Kui (Chinese, active c. 1405–1445), artist")
    assert active.nationality == "Chinese"
    nested = cleveland.parse_creator("Hishikawa Sōri III (Sōji) (Japanese), artist")
    assert (nested.name, nested.nationality) == ("Hishikawa Sōri III", "Japanese")
    assert cleveland.parse_creator("[]") is None
    assert cleveland.parse_creator("") is None


def test_public_domain_in_the_eu():
    def creator(died):
        return cleveland.Creator("X", None, None, died)

    assert cleveland.public_domain_in_eu(creator(1955), None, TODAY)
    assert not cleveland.public_domain_in_eu(creator(1956), None, TODAY)
    assert not cleveland.public_domain_in_eu(creator(1965), None, TODAY)  # CC0 in Cleveland, protected here
    assert cleveland.public_domain_in_eu(None, 1600, TODAY)
    assert not cleveland.public_domain_in_eu(None, None, TODAY)


def test_sizes_and_ids():
    assert cleveland.parse_size("Unframed: 66 x 81.3 cm (26 x 32 in.)") == (66.0, 81.3)
    assert cleveland.parse_size("no size") is None
    assert cleveland.make_id(row(), cleveland.parse_creator(row()["creators"])) == "korin-chrysanthemums-by-a-stream-1"
    hiroshige = row(
        accession_number="1985.317",
        title="Evening Snow at Kambara (number sixteen of the series Fifty-three Stations), from the series Tokaido",
        creators="Utagawa Hiroshige (Japanese, 1797–1858), artist",
    )
    assert cleveland.make_id(hiroshige, cleveland.parse_creator(hiroshige["creators"])) == (
        "hiroshige-evening-snow-at-kambara"
    )
    shen = row(
        accession_number="1964.371", title="Twelve Views of Tiger Hill", creators="Shen Zhou (Chinese, 1427–1509)"
    )
    assert cleveland.make_id(shen, cleveland.parse_creator(shen["creators"])).startswith("shen-")
    tanyu = row(accession_number="1992.394", title="The Four Seasons", creators="Kano Tan’yū (Japanese, 1602–1674)")
    assert cleveland.make_id(tanyu, cleveland.parse_creator(tanyu["creators"])) == "tanyu-the-four-seasons"
    unknown = row(accession_number="1984.43", creators="[]", title="Susuki Grass")
    assert cleveland.make_id(unknown, None) == "japan-susuki-grass"


def test_crop_box():
    assert cleveland.crop_box(1600, 900) == (0, 0, 1600, 900)
    assert cleveland.crop_box(3000, 900) == (700, 0, 1600, 900)  # centred
    assert cleveland.crop_box(3000, 900, (0, 0.5)) == (0, 0, 1600, 900)
    assert cleveland.crop_box(1600, 1200, (0.5, 1)) == (0, 300, 1600, 900)


def test_candidates_leave_out_what_does_not_fit_or_is_already_there(repo):
    rows = [
        row(accession_number="1958.206", title="Chrysanthemums by a Stream"),  # the pair, listed whole
        row(),
        row(accession_number="1958.206.2", url="https://clevelandart.org/art/1958.206.2"),
        row(accession_number="2", share_license_status="Copyrighted"),
        row(accession_number="3", image_full=""),
        row(accession_number="4", measurements="Image: 100 x 60 cm"),  # portrait
        row(accession_number="5", creators="Charles Sheeler (American, 1883–1965), artist", title="Church Street El"),
        row(accession_number="6", type="Textile"),
        row(accession_number="1965.233", creators="Frederic Edwin Church (American, 1826–1900)", title="Twilight"),
        row(accession_number="7", creators="Frederic Edwin Church (American, 1826–1900)", title="Cotopaxi"),
    ]
    existing = {
        "id": "church-twilight",
        "title": "Twilight",
        "artist": {"name": "Frederic Edwin Church"},
        "collection": {"institution": "Cleveland Museum of Art", "accession_number": "1965.233"},
    }
    (repo / "catalog/artworks/church-twilight.yaml").write_text(yaml.safe_dump(existing))
    elsewhere = {"id": "church-cotopaxi", "title": "Cotopaxi", "artist": {"name": "Frederic Edwin Church"}}
    (repo / "catalog/artworks/church-cotopaxi.yaml").write_text(yaml.safe_dump(elsewhere))  # from another museum
    sizes = {"1958.206.1": (33832, 15256, 1548455164), "8": (900, 1400, 1)}
    rows.append(row(accession_number="8", title="Measured with its mount"))  # the image itself is portrait
    found = cleveland.select(rows, TODAY, sizes=sizes)
    assert [c["accession"] for c in found] == ["1958.206.1", "1958.206.2"]
    assert found[0]["pixels"] == [33832, 15256] and found[0]["megabytes"] == 1548 and found[0]["sharp"] is True
    assert found[0]["kept"] == round((16 / 9) / (33832 / 15256), 2)
    assert found[1]["pixels"] is None and found[1]["sharp"] is None


def test_merge_keeps_decisions():
    previous = [
        {"accession": "1", "decision": "a", "reason": None, "anchor": [0.2, 0.5], "notes": "lovely"},
        {"accession": "9", "decision": "reject", "reason": "quality", "anchor": [0.5, 0.5], "notes": None},
        {"accession": "8", "decision": None},
    ]
    found = [{"accession": "1", "decision": None, "reason": None, "anchor": [0.5, 0.5], "notes": None}]
    merged = cleveland.merge(found, previous)
    assert merged[0]["decision"] == "a" and merged[0]["anchor"] == [0.2, 0.5] and merged[0]["notes"] == "lovely"
    assert [c["accession"] for c in merged] == ["1", "9"]  # undecided ones that are gone are dropped


def test_add_makes_the_images_and_a_valid_entry(repo, monkeypatch):
    tiff = io.BytesIO()
    Image.new("RGB", (4400, 1936), (200, 150, 40)).save(tiff, "TIFF")  # 2.27:1, like the screen
    monkeypatch.setattr(cleveland, "download", lambda url, target, progress=None: target.write_bytes(tiff.getvalue()))
    monkeypatch.setattr(fetch, "PAUSE", 0)
    rows = [row(), row(accession_number="1958.206.2", title="Other screen")]
    monkeypatch.setattr(cleveland, "load_rows", lambda refresh=False: rows)
    candidates = cleveland.select(rows, TODAY)
    candidates[0].update(decision="a", reviewed=True, anchor=[0, 0.5])
    candidates[1].update(decision="reject", reviewed=True, reason="quality", notes="Too dark.")
    cleveland.save_candidates(candidates)

    assert cleveland.run_add([], limit=None, force=False) == 0
    work = catalog.load(Path("catalog/pending/korin-chrysanthemums-by-a-stream-1.yaml")).data
    assert work["tier"] == "a"
    assert work["source"] == {
        "provider": "cleveland",
        "page_url": "https://clevelandart.org/art/1958.206.1",
        "file_url": "https://openaccess-cdn.clevelandart.org/1958.206.1/1958.206.1_full.tif",
        "width": 4400,
        "height": 1936,
        "retrieved": datetime.date.today().isoformat(),
    }
    assert work["image"]["crop"] == {"x": 0, "y": 0, "width": 3442, "height": 1936}  # in the TIFF's pixels
    assert work["image"]["upscaled"] is True
    assert work["rights"]["reproduction"] == "cc0" and "1716" in work["rights"]["artwork_basis"]
    assert work["tags"]["subjects"] == ["still_life"]  # chrysanthemums
    assert work["tags"]["region"] == "east_asia" and work["tags"]["medium"] == "painting"
    with Image.open("library/images/korin-chrysanthemums-by-a-stream-1.jpg") as image:
        assert image.size == (3840, 2160)
    assert work["image_full"]["width"] == 4400  # within 7680 by 4320: not scaled
    rejected = yaml.safe_load(Path("catalog/rejected.yaml").read_text())
    assert rejected[0]["reason"] == "quality" and "1958.206.2" in rejected[0]["notes"]

    work["colors"] = {  # fom analyze's part
        "dominant": [{"hex": "#c89628", "share": 1.0}],
        "brightness": 0.5,
        "key": 0.5,
        "shadows": 0.3,
        "warmth": 0.4,
    }
    artwork = catalog.Artwork(Path("catalog/pending/x.yaml"), work)
    assert not [p for p in catalog.problems(artwork, catalog.validator()) if "file name" not in p]

    assert cleveland.run_add([], limit=None, force=False) == 0  # again: nothing new, nothing rejected twice
    assert len(yaml.safe_load(Path("catalog/rejected.yaml").read_text())) == 1


def test_cmyk_and_16_bit_images_become_rgb():
    assert cleveland.to_rgb(Image.new("CMYK", (10, 10))).mode == "RGB"
    assert cleveland.to_rgb(Image.new("I;16", (10, 10))).mode == "RGB"


def test_download_keeps_a_master_to_crop_from_later(repo, monkeypatch, capsys):
    tiff = io.BytesIO()
    Image.new("RGB", (16000, 6000), (10, 90, 160)).save(tiff, "TIFF")
    calls = []

    def fake(url, target, progress=None):
        calls.append(url)
        target.write_bytes(tiff.getvalue())
        if progress:
            progress.advance(len(tiff.getvalue()))

    monkeypatch.setattr(cleveland, "download", fake)
    monkeypatch.setattr(fetch, "PAUSE", 0)
    rows = [row()]
    monkeypatch.setattr(cleveland, "load_rows", lambda refresh=False: rows)
    candidates = cleveland.select(rows, TODAY)
    cleveland.save_candidates(candidates)

    assert cleveland.run_download(skip_rejected=False, limit=None) == 0
    master = Path("library/cleveland/whole/1958-206-1.jpg")
    with Image.open(master) as image:
        assert image.size == (7680, 2880)  # within 7680 by 4320
    assert "1/1 works" in capsys.readouterr().out
    assert cleveland.load_candidates()[0]["pixels"] == [16000, 6000]
    assert "whole/1958-206-1.jpg" in Path("library/cleveland/candidates.html").read_text()

    assert cleveland.run_download(skip_rejected=False, limit=None) == 0  # nothing left to download
    assert len(calls) == 1

    entries = cleveland.load_candidates()
    entries[0].update(decision="b", reviewed=True, anchor=[1, 0.5])
    cleveland.save_candidates(entries)
    assert cleveland.run_add([], limit=None, force=False) == 0
    assert len(calls) == 1  # cropped from the master, without downloading again
    work = catalog.load(Path("catalog/pending/korin-chrysanthemums-by-a-stream-1.yaml")).data
    assert work["source"]["width"] == 16000
    assert work["image"]["crop"] == {"x": 5333, "y": 0, "width": 10667, "height": 6000}
    assert work["image"]["upscaled"] is False
    with Image.open("library/images/korin-chrysanthemums-by-a-stream-1.jpg") as image:
        assert image.size == (3840, 2160)


def test_regions():
    assert catalog.region_for("American, born Germany") == "americas"
    assert catalog.region_for("Swiss French") == "europe"
    assert catalog.region_for("Japanese") == "east_asia"
    assert catalog.region_for(None, "Japan, Edo period (1615–1868)") == "east_asia"
    assert catalog.region_for(None, "possibly France") == "europe"
    assert catalog.region_for("Unknown") is None
    assert cleveland.guess_tags("Dragon and Tiger")[0] == ["animals"]
    assert cleveland.guess_tags("Lions and Tigers in Peony and Bamboo")[0] == ["animals"]


def mounted(mount=(236, 230, 214), border=(50, 55, 60), brocade=False):
    """A painting full of brushwork on a mount, inside a dark scanner border."""
    import numpy as np

    rng = np.random.default_rng(1)
    a = np.empty((1000, 1600, 3), np.float32)
    a[:] = mount
    if brocade:  # an even pattern, like damask
        yy, xx = np.mgrid[0:1000, 0:1600]
        a += (np.sin(xx / 6) * np.sin(yy / 6) * 4)[..., None]
    painting = rng.integers(60, 200, (600, 1200, 1)).repeat(3, axis=2).astype(np.float32)
    painting = np.asarray(Image.fromarray(painting.astype(np.uint8)).resize((1200, 600)), np.float32)
    a[150:750, 200:1400] = painting  # top 15%, left 12.5%, bottom 25%, right 12.5%
    a[:10], a[-10:], a[:, :10], a[:, -10:] = border, border, border, border
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


@pytest.mark.parametrize("brocade", [False, True])
def test_find_trim_finds_the_mount(brocade):
    left, top, right, bottom = cleveland.find_trim(mounted(brocade=brocade))
    assert left == pytest.approx(0.125, abs=0.01) and right == pytest.approx(0.125, abs=0.01)
    assert top == pytest.approx(0.15, abs=0.01) and bottom == pytest.approx(0.25, abs=0.01)


def test_find_trim_keeps_left_and_right_alike():
    image = mounted()
    blank = Image.new("RGB", (500, 1000), (236, 230, 214))  # a blank panel at the right, like a screen's
    wide = Image.new("RGB", (2100, 1000))
    wide.paste(image, (0, 0))
    wide.paste(blank, (1600, 0))
    left, _, right, _ = cleveland.find_trim(wide)
    assert left == right


def test_find_trim_leaves_a_painting_without_mount_alone():
    import numpy as np

    rng = np.random.default_rng(2)
    brushwork = Image.fromarray(rng.integers(0, 255, (450, 800, 3), dtype=np.uint8)).resize((1600, 900))
    assert cleveland.find_trim(brushwork) == [0.0, 0.0, 0.0, 0.0]
    assert cleveland.find_trim(Image.new("RGB", (1600, 900), (200, 150, 40))) == [0.0, 0.0, 0.0, 0.0]


def test_add_cuts_off_the_mount(repo, monkeypatch):
    tiff = io.BytesIO()
    mounted().resize((3200, 2000)).save(tiff, "TIFF")
    monkeypatch.setattr(cleveland, "download", lambda url, target, progress=None: target.write_bytes(tiff.getvalue()))
    monkeypatch.setattr(fetch, "PAUSE", 0)
    rows = [row()]
    monkeypatch.setattr(cleveland, "load_rows", lambda refresh=False: rows)
    cleveland.save_candidates(cleveland.select(rows, TODAY))
    assert cleveland.run_download(skip_rejected=False, limit=None) == 0
    entry = cleveland.load_candidates()[0]
    assert entry["trim"][1] == pytest.approx(0.15, abs=0.01)
    assert entry["shape"] == pytest.approx(2.0, abs=0.02)  # the painting's, inside the mount
    assert '"trim": [0.1' in Path("library/cleveland/candidates.html").read_text()

    entry.update(decision="a", reviewed=True, trim=[0.125, 0.15, 0.125, 0.25])  # corrected by hand: kept as it is
    cleveland.save_candidates([entry])
    assert cleveland.run_trim(redo=False) == 0
    assert cleveland.load_candidates()[0]["trim"] == [0.125, 0.15, 0.125, 0.25]
    assert cleveland.run_add([], limit=None, force=False) == 0
    work = catalog.load(Path("catalog/pending/korin-chrysanthemums-by-a-stream-1.yaml")).data
    assert work["image"]["crop"] == {"x": 534, "y": 300, "width": 2133, "height": 1200}
    assert (work["image_full"]["width"], work["image_full"]["height"]) == (2400, 1200)
