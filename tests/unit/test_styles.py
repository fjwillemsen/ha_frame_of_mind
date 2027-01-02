"""Art styles in the choice: a work is left out only when all of its styles are switched off."""

import datetime as dt

from frame_of_mind.selection import STYLES, Settings, Work, candidates, collection

TODAY = dt.date(2027, 1, 15)


def gallery():
    return [
        Work("monet-lilies", styles=frozenset({"impressionism"})),
        Work("corot-lake", styles=frozenset({"romanticism", "realism"})),
        Work("rembrandt-mill", styles=frozenset({"baroque"})),
        Work("hokusai-wave", region="east_asia"),  # no style: always allowed
    ]


def ids(settings):
    pool = candidates(gallery(), settings, today=TODAY, season="summer")
    return {w.id for w in pool.works} if pool else set()


def only(*names):
    return Settings(styles={name: name in names for name in STYLES})


def test_every_style_on_allows_everything():
    assert ids(Settings()) == {w.id for w in gallery()}


def test_a_work_is_left_out_when_all_its_styles_are_off():
    s = Settings()
    s.styles["romanticism"] = False
    assert "corot-lake" in ids(s)  # still realism
    s.styles["realism"] = False
    assert ids(s) == {"monet-lilies", "rembrandt-mill", "hokusai-wave"}


def test_works_without_a_style_always_stay():
    assert ids(only()) == {"hokusai-wave"}
    assert ids(only("baroque")) == {"rembrandt-mill", "hokusai-wave"}


def test_styles_for_one_choice_replace_the_switches_and_need_a_style():
    s = Settings(only_styles=frozenset({"impressionism", "realism"}))
    assert ids(s) == {"monet-lilies", "corot-lake"}
    s = only("baroque")
    s.only_styles = frozenset({"impressionism"})
    assert ids(s) == {"monet-lilies"}


def test_an_occasion_work_follows_the_styles_too():
    works = [
        Work("nativity", occasions=frozenset({"christmas"}), styles=frozenset({"renaissance"})),
        Work("plain", styles=frozenset({"impressionism"})),
    ]
    s = only("impressionism")
    s.occasions["christmas"] = True
    pool = candidates(works, s, today=dt.date(2027, 12, 25), season="winter")
    assert {w.id for w in pool.works} == {"plain"}


def test_collection_counts_the_styles():
    stats = collection(gallery(), Settings(), season="summer")
    assert stats["styles"] == {"impressionism": 1, "romanticism": 1, "realism": 1, "baroque": 1}
    assert stats["no_style"] == 1
