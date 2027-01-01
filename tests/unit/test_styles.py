"""Art styles: the filter in the choice, the catalogue tags, and the tool that sets them."""

import datetime as dt
import json
import os
import random
import sys
from pathlib import Path

import pytest
import yaml

from frame_of_mind.selection import (
    STYLES,
    Preference,
    Settings,
    Work,
    candidates,
    choose,
    everyday_count,
    style_filter,
    too_few_works,
)

ROOT = Path(__file__).parents[2]
TODAY = dt.date(2027, 1, 15)


def ids(pool):
    return {w.id for w in pool.works}


def gallery():
    return [
        Work("mucha-poster", styles=frozenset({"art_nouveau"})),
        Work("monet-lilies", styles=frozenset({"impressionism"})),
        Work("sargent-garden", styles=frozenset({"american", "impressionism"})),
        Work("church-andes", styles=frozenset({"american", "romanticism"})),
        Work("hokusai-wave", styles=frozenset({"japanese_prints"})),
        Work("untagged"),
    ]


def pool(settings):
    return candidates(gallery(), settings, today=TODAY, season="summer")


def test_every_style_on_is_no_filter_and_keeps_untagged_works():
    assert style_filter(Settings()) is None
    assert ids(pool(Settings())) == {w.id for w in gallery()}


def test_a_work_needs_one_style_that_is_on():
    s = Settings()
    s.styles["impressionism"] = False
    # sargent-garden is american and impressionism: american is still on, so it stays.
    assert ids(pool(s)) == {"mucha-poster", "sargent-garden", "church-andes", "hokusai-wave"}


def test_switching_a_style_off_drops_works_without_styles():
    s = Settings()
    s.styles["baroque"] = False
    assert "untagged" not in ids(pool(s))
    assert "monet-lilies" in ids(pool(s))


def test_only_the_chosen_styles_left_on():
    s = Settings(styles={name: name == "art_nouveau" for name in STYLES})
    assert style_filter(s) == frozenset({"art_nouveau"})
    assert ids(pool(s)) == {"mucha-poster"}


def test_two_styles_are_a_union_not_an_intersection():
    s = Settings(styles={name: name in ("art_nouveau", "japanese_prints") for name in STYLES})
    assert ids(pool(s)) == {"mucha-poster", "hokusai-wave"}


def test_only_styles_overrides_the_switches_for_one_choice():
    off = Settings(styles={name: name == "art_nouveau" for name in STYLES})
    only = Settings(styles=off.styles, only_styles=frozenset({"japanese_prints"}))
    assert ids(pool(only)) == {"hokusai-wave"}
    everything = Settings(only_styles=frozenset(STYLES))
    assert ids(pool(everything)) == {w.id for w in gallery()} - {"untagged"}


def test_no_work_in_the_chosen_styles_means_no_choice():
    s = Settings(styles={name: name == "abstract" for name in STYLES})
    assert pool(s) is None
    assert choose(gallery(), s, today=TODAY, season="summer") is None


def test_styles_narrow_an_occasion_like_subjects_do():
    works = [
        Work("nativity", occasions=frozenset({"christmas"}), styles=frozenset({"renaissance"})),
        Work("xmas-poster", occasions=frozenset({"christmas"}), styles=frozenset({"art_nouveau"})),
        Work("plain", styles=frozenset({"art_nouveau"})),
    ]
    s = Settings(styles={name: name == "art_nouveau" for name in STYLES})
    s.occasions["christmas"] = True
    christmas = dt.date(2027, 12, 25)
    assert ids(candidates(works, s, today=christmas, season="winter")) == {"xmas-poster"}
    # Without any festive work in the chosen styles, the day falls back to an everyday choice in those styles.
    s.styles.update({name: name == "baroque" for name in STYLES})
    assert candidates(works, s, today=christmas, season="winter") is None
    s.styles.update({name: name == "renaissance" for name in STYLES})
    assert ids(candidates(works, s, today=christmas, season="winter")) == {"nativity"}


def test_styles_combine_with_seasons_and_never():
    works = [
        Work("a", seasons=frozenset({"summer"}), styles=frozenset({"impressionism"})),
        Work("b", seasons=frozenset({"winter"}), styles=frozenset({"impressionism"})),
        Work("c", seasons=frozenset({"summer"}), styles=frozenset({"baroque"})),
    ]
    s = Settings(styles={name: name == "impressionism" for name in STYLES})
    assert ids(candidates(works, s, today=TODAY, season="winter")) == {"b"}
    s.seasons["winter"] = Preference.NEVER
    assert ids(candidates(works, s, today=TODAY, season="summer")) == {"a"}


def test_choose_only_returns_allowed_styles():
    s = Settings(styles={name: name == "impressionism" for name in STYLES})
    rng = random.Random(3)
    picked = {choose(gallery(), s, today=TODAY, season="summer", rng=rng).id for _ in range(200)}
    assert picked == {"monet-lilies", "sargent-garden"}


def test_few_works_warning_counts_the_style_filter():
    works = [Work(f"w{i}", styles=frozenset({"impressionism"})) for i in range(80)]
    works += [Work("poster", styles=frozenset({"art_nouveau"}))]
    s = Settings()
    assert everyday_count(works, s) == 81
    assert not too_few_works(everyday_count(works, s), s)
    s.styles.update({name: name == "art_nouveau" for name in STYLES})
    assert everyday_count(works, s) == 1
    assert too_few_works(everyday_count(works, s), s)


def test_from_catalog_reads_the_styles_and_tolerates_their_absence():
    entry = {"id": "x", "tags": {"styles": ["baroque", "american"]}}
    assert Work.from_catalog(entry).styles == frozenset({"baroque", "american"})
    assert Work.from_catalog({"id": "old", "tags": {}}).styles == frozenset()
    assert Work.from_catalog({"id": "older"}).styles == frozenset()


# ----- the catalogue and the tool ---------------------------------------------------------------


def test_schema_and_code_agree_on_the_styles():
    schema = json.loads((ROOT / "catalog" / "schema" / "artwork.schema.json").read_text(encoding="utf-8"))
    enum = schema["properties"]["tags"]["properties"]["styles"]["items"]["enum"]
    assert tuple(enum) == STYLES
    assert (
        "styles" not in schema["properties"]["tags"]["required"]
    )  # optional; the test below keeps the catalogue tagged


def catalog_files():
    folders = [ROOT / "catalog" / "artworks", ROOT / "catalog" / "pending"]
    return [path for folder in folders for path in sorted(folder.glob("*.yaml"))]


def test_every_catalogue_work_has_one_or_two_known_styles():
    files = catalog_files()
    assert files
    for path in files:
        styles = yaml.safe_load(path.read_text(encoding="utf-8"))["tags"].get("styles")
        assert styles and 1 <= len(styles) <= 2, path.name
        assert set(styles) <= set(STYLES), path.name
        assert len(set(styles)) == len(styles), path.name


@pytest.fixture
def tools():
    pytest.importorskip("jsonschema")
    sys.path.insert(0, str(ROOT / "tools"))
    try:
        from fom_tools import catalog, styles

        yield catalog, styles
    finally:
        sys.path.remove(str(ROOT / "tools"))
        for name in [n for n in sys.modules if n.startswith("fom_tools")]:
            del sys.modules[name]


def artwork(catalog, id_, name, styles=None):
    tags = {"seasons": [], "weather": [], "occasions": [], "subjects": ["nature"]}
    if styles:
        tags["styles"] = styles
    return catalog.Artwork(path=Path(f"{id_}.yaml"), data={"id": id_, "artist": {"name": name}, "tags": tags})


def test_the_tool_and_the_integration_list_the_same_styles(tools):
    _, styles = tools
    assert styles.STYLES == STYLES
    assert all(set(found) <= set(STYLES) for found in styles.ARTIST_STYLES.values())
    assert all(set(found) <= set(STYLES) for found in styles.WORK_STYLES.values())
    assert all(1 <= len(found) <= 2 for found in styles.ARTIST_STYLES.values())


def test_attribution_prefixes_do_not_change_the_style(tools):
    _, styles = tools
    assert styles.artist_key("Follower of Francesco Guardi") == "Francesco Guardi"
    assert styles.artist_key("after Marco Ricci") == "Marco Ricci"
    assert styles.styles_for("x", "Attributed to Paul Huet") == ("romanticism",)
    assert styles.styles_for("x", "Circle of Jan van Kessel the Elder") == ("baroque",)
    assert styles.styles_for("x", "Nobody Known") is None


def test_a_work_exception_beats_the_artist(tools):
    _, styles = tools
    assert styles.styles_for("american-new-england-farm-in-winter", "American 19th Century") == ("american", "folk")


def test_tag_sets_missing_styles_only_and_reports_unknown_artists(tools):
    catalog, styles = tools
    works = [
        artwork(catalog, "monet-a", "Claude Monet"),
        artwork(catalog, "monet-b", "Claude Monet", ["modern"]),
        artwork(catalog, "nobody-c", "Nobody Known"),
    ]
    changed, unknown = styles.tag(works)
    assert [a.id for a in changed] == ["monet-a"]
    assert unknown == ["nobody-c"]
    assert works[0].data["tags"]["styles"] == ["impressionism"]
    assert list(works[0].data["tags"]) == ["seasons", "weather", "occasions", "subjects", "styles"]
    assert works[1].data["tags"]["styles"] == ["modern"]  # hand-set, kept
    changed, _ = styles.tag(works, force=True)
    assert [a.id for a in changed] == ["monet-b"]
    assert works[1].data["tags"]["styles"] == ["impressionism"]


def test_every_catalogue_artist_is_in_the_table(tools):
    catalog, styles = tools
    root = Path.cwd()
    try:
        os.chdir(ROOT)
        works = list(catalog.iter_artworks())
    finally:
        os.chdir(root)
    unknown = [w.id for w in works if styles.styles_for(w.id, w.data["artist"]["name"]) is None]
    assert unknown == []
