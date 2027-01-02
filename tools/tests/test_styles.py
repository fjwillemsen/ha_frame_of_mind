"""The style table of `fom tag-styles` and the catalogue's styles."""

import ast
from pathlib import Path

from fom_tools import catalog, styles

ROOT = Path(__file__).parents[2]


def integration_styles() -> tuple[str, ...]:
    """STYLES from the integration's selection.py, read without importing Home Assistant."""
    tree = ast.parse((ROOT / "custom_components/frame_of_mind/selection.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "STYLES" for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError("no STYLES in selection.py")


def test_the_tool_and_the_integration_know_the_same_styles():
    assert integration_styles() == styles.STYLES


def test_the_table_uses_known_styles_only():
    for name, found in {**styles.ARTIST_STYLES, **styles.WORK_STYLES}.items():
        assert set(found) <= set(styles.STYLES), name
        assert len(found) <= 2, name


def test_attributions_are_styled_like_the_artist():
    assert styles.artist_key("Circle of Jan van Kessel the Elder") == "Jan van Kessel the Elder"
    assert styles.artist_key("Bernardo Bellotto and Workshop") == "Bernardo Bellotto"
    assert styles.artist_key("after Marco Ricci") == "Marco Ricci"


def test_every_catalogue_work_is_tagged_as_the_table_says(monkeypatch):
    monkeypatch.chdir(ROOT)
    changed, unknown = styles.tag(list(catalog.iter_artworks()), force=True)
    assert not unknown, f"add these artists to fom_tools/styles.py: {unknown}"
    assert not changed, f"run fom tag-styles: {[a.id for a in changed][:10]}"


def test_styles_go_after_the_medium():
    tags = {"subjects": ["nature"], "region": "europe", "medium": "painting", "topical": True}
    assert list(styles.with_styles(tags, ["baroque"])) == ["subjects", "region", "medium", "styles", "topical"]
