import hashlib
import json

import pytest

from frame_of_mind.catalog import CatalogError, CatalogSource, unsafe

SHA = "a" * 64


def entry(**changes):
    work = {"id": "monet-harbour", "image": {"file": "monet-harbour.jpg", "sha256": SHA}}
    work.update(changes)
    return work


def test_a_valid_entry_is_safe():
    full = {"file": "monet-harbour.jpg", "width": 4000, "height": 3000, "sha256": SHA}
    thumbed = entry(image={"file": "monet-harbour.jpg", "thumb": {"file": "monet-harbour.jpg"}})
    assert unsafe(entry()) is None
    assert unsafe(entry(image_full=full)) is None
    assert unsafe(thumbed) is None


@pytest.mark.parametrize(
    "bad",
    [
        entry(id="../../custom_components/x"),
        entry(id="Monet"),
        entry(id=7),
        entry(image={"file": "../../custom_components/x/__init__.py"}),
        entry(image={"file": "monet.png"}),
        entry(image={"file": "/config/configuration.yaml"}),
        entry(image={"file": "monet-harbour.jpg", "thumb": {"file": "../x.jpg"}}),
        entry(image_full={"file": "../x.jpg", "width": 1, "height": 1}),
        entry(image_full={"file": "x.jpg", "width": 1, "height": 1, "sha256": "../../../../x"}),
        entry(image_full={"file": "x.jpg", "width": 0, "height": 1}),
        entry(image={"file": "x.jpg", "sha256": "not-a-checksum"}),
        entry(image=None),
        "not an object",
    ],
)
def test_entries_that_could_name_a_file_outside_the_cache_are_refused(bad):
    assert unsafe(bad)


async def test_load_leaves_out_unsafe_entries(tmp_path):
    works = [entry(), entry(id="evil", image={"file": "../../evil.jpg"})]
    (tmp_path / "catalog.json").write_text(json.dumps({"schema_version": 1, "works": works}))
    loaded = await CatalogSource(None, str(tmp_path)).load()
    assert [w.id for w in loaded] == ["monet-harbour"]


async def test_only_jpeg_images_are_saved(tmp_path):
    source, cache = tmp_path / "source", tmp_path / "cache"
    (source / "images").mkdir(parents=True)
    body = b"import os  # not an image"
    (source / "images" / "monet-harbour.jpg").write_bytes(body)
    work = entry(image={"file": "monet-harbour.jpg", "sha256": hashlib.sha256(body).hexdigest()})
    (source / "catalog.json").write_text(json.dumps({"schema_version": 1, "works": [work]}))
    catalog = CatalogSource(None, str(source))
    [artwork] = await catalog.load()
    with pytest.raises(CatalogError):
        await catalog.fetch_image(artwork, cache)
    assert not (cache / "monet-harbour.jpg").exists()
