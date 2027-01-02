"""Set up the integration against a fake TV, a fake forecast and a local catalogue."""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import shutil
from pathlib import Path

import pytest
import voluptuous as vol
from homeassistant.components.device_automation import DeviceAutomationType
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from PIL import Image
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    async_get_device_automations,
    async_mock_service,
)

from custom_components.frame_of_mind.catalog import Artwork
from custom_components.frame_of_mind.const import CONF_CATALOG_URL, CONF_CHANGE_TIME, CONF_TV, CONF_WEATHER, DOMAIN
from custom_components.frame_of_mind.manager import matched_matte_color, matched_matte_colour_from_palette

TV = "media_player.frame"
WEATHER = "weather.home"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    return


@pytest.fixture(autouse=True)
def empty_image_cache(hass: HomeAssistant):
    """The test config folder is shared between tests: start each without cached images."""
    shutil.rmtree(hass.config.path("www", DOMAIN), ignore_errors=True)


def _jpeg(shade: int) -> bytes:
    """A small real JPEG, so the integration can make its small copies for the cards."""
    buffer = io.BytesIO()
    Image.new("RGB", (1600, 900), (40 * shade, 80, 120)).save(buffer, "JPEG")
    return buffer.getvalue()


@pytest.fixture
def catalog(tmp_path: Path) -> Path:
    (tmp_path / "images").mkdir()
    works = []
    styles_of = {
        "avercamp-skaters": ["baroque"],
        "monet-harbour": ["impressionism"],
        "van-gogh-wheat": ["post_impressionism"],
        "cabanel-venus": ["realism"],
        "bierstadt-yosemite": [],  # no style: always allowed
    }
    for wid, seasons, weather, nudity in [
        ("avercamp-skaters", ["winter"], ["freezing"], False),
        ("monet-harbour", [], [], False),
        ("van-gogh-wheat", ["summer"], ["sunny", "hot"], False),
        ("cabanel-venus", [], [], True),
        ("bierstadt-yosemite", [], [], False),
    ]:
        body = _jpeg(len(works))
        (tmp_path / "images" / f"{wid}.jpg").write_bytes(body)
        works.append(
            {
                "id": wid,
                "title": wid.split("-", 1)[1].title(),
                "artist": {"name": wid.split("-")[0].title(), "born": 1800, "died": 1880},
                "date": {"display": "1870"},
                "image": {"file": f"{wid}.jpg", "sha256": hashlib.sha256(body).hexdigest()},
                "tags": {"seasons": seasons, "weather": weather, "styles": styles_of[wid]},
                "tier": "s" if wid.startswith("bierstadt") else "a",
                "content": {"nudity": nudity, "violence": False},
                "description": {"en": f"About {wid}."},
                # Two dark works, so a dark one is left when the other is on screen.
                "colors": {"key": 0.1 if wid in ("monet-harbour", "bierstadt-yosemite") else 0.6},
            }
        )
    # Whole paintings: the harbour narrower than the screen, and larger than 4K; the Yosemite much wider.
    (tmp_path / "images_full").mkdir()
    for work, size in ((works[1], (5200, 3900)), (works[4], (5000, 2000))):
        buffer = io.BytesIO()
        Image.new("RGB", size, (90, 60, 30)).save(buffer, "JPEG")
        body = buffer.getvalue()
        (tmp_path / "images_full" / work["image"]["file"]).write_bytes(body)
        work["image_full"] = {
            "file": work["image"]["file"],
            "width": size[0],
            "height": size[1],
            "sha256": hashlib.sha256(body).hexdigest(),
        }
    (tmp_path / "catalog.json").write_text(json.dumps({"schema_version": 1, "works": works}))
    return tmp_path


@pytest.fixture
def tv(hass: HomeAssistant) -> list[ServiceCall]:
    calls: list[ServiceCall] = []
    counter = iter(range(1, 1000))

    async def handle(call: ServiceCall):
        calls.append(call)
        if call.service == "art_upload":
            return {TV: {"content_id": f"MY_F{next(counter):04d}"}}
        return {TV: {}}

    for service in ("art_upload", "art_select_image", "art_delete", "art_change_matte"):
        hass.services.async_register("samsungtv_smart", service, handle, supports_response=SupportsResponse.OPTIONAL)
    hass.states.async_set(TV, "on")
    return calls


@pytest.fixture
def forecast(hass: HomeAssistant) -> dict:
    today = {"condition": "sunny", "temperature": 30, "templow": 18, "wind_speed": 5}

    async def handle(call: ServiceCall):
        return {WEATHER: {"forecast": [today]}}

    hass.services.async_register("weather", "get_forecasts", handle, supports_response=SupportsResponse.ONLY)
    hass.states.async_set(WEATHER, "sunny", {"temperature_unit": "°C", "wind_speed_unit": "km/h"})
    return today


async def setup(hass: HomeAssistant, catalog: Path) -> MockConfigEntry:
    hass.config.latitude = 52.0
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Frame of Mind",
        data={CONF_TV: TV, CONF_WEATHER: WEATHER, CONF_CATALOG_URL: str(catalog), CONF_CHANGE_TIME: "07:00:00"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def sensor(hass: HomeAssistant, entry: MockConfigEntry):
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_artwork")
    return hass.states.get(entity_id)


async def test_setup_shows_a_work(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    state = sensor(hass, entry)
    assert state.attributes["artwork_id"] in {
        "avercamp-skaters",
        "monet-harbour",
        "van-gogh-wheat",
        "bierstadt-yosemite",
    }
    assert state.attributes["description"].startswith("About")
    assert "hot" in state.attributes["forecast"]
    upload = next(c for c in tv if c.service == "art_upload")
    assert upload.data["matte_id"] == "none"
    assert Path(upload.data["file_path"]).exists()


async def test_recent_works_and_small_copies(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    first = manager.state.current
    await manager.async_show("monet-harbour" if first != "monet-harbour" else "bierstadt-yosemite")
    await hass.async_block_till_done()
    recent = sensor(hass, entry).attributes["recent"]
    assert {item["id"] for item in recent} == {first, manager.state.current}
    other = next(item for item in recent if item["id"] != manager.state.current)
    assert other["favorite"] is (other["id"] == "bierstadt-yosemite")  # tier S works start as favourites
    service = "unfavorite" if other["favorite"] else "favorite"
    await hass.services.async_call(
        DOMAIN, service, {"artwork_id": other["id"], "config_entry_id": entry.entry_id}, blocking=True
    )
    recent = sensor(hass, entry).attributes["recent"]
    assert next(item for item in recent if item["id"] == other["id"])["favorite"] is (service == "favorite")
    for item in recent:
        assert item["picture"] == f"/local/frame_of_mind/thumbs/{item['id']}.jpg"
        thumb = Path(hass.config.path("www", "frame_of_mind", "thumbs", f"{item['id']}.jpg"))
        with Image.open(thumb) as image:
            assert image.size == (480, 270)
    works = hass.states.get(
        er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_candidates")
    ).attributes["works"]
    assert all({"id", "title", "artist", "colors", "chance", "picture"} <= set(work) for work in works)


async def test_small_copies_from_the_catalogue(hass, catalog, tv, forecast):
    data = json.loads((catalog / "catalog.json").read_text())
    (catalog / "thumbs").mkdir()
    body = _jpeg(5)
    for work in data["works"]:
        (catalog / "thumbs" / work["image"]["file"]).write_bytes(body)
        work["image"]["thumb"] = {"file": work["image"]["file"], "sha256": hashlib.sha256(body).hexdigest()}
    # One copy is damaged: its work keeps its colours on the cards, unless it is shown and a copy is made here.
    (catalog / "thumbs" / "monet-harbour.jpg").write_bytes(b"damaged")
    (catalog / "catalog.json").write_text(json.dumps(data))
    entry = await setup(hass, catalog)
    await hass.async_block_till_done()
    works = hass.states.get(
        er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_candidates")
    ).attributes["works"]
    pictures = {work["id"]: work["picture"] for work in works}
    assert pictures
    for work_id, picture in pictures.items():
        if work_id == "monet-harbour" and entry.runtime_data.state.current != work_id:
            assert picture is None
        elif work_id == "monet-harbour":
            assert picture is not None
        else:
            assert picture == f"/local/frame_of_mind/thumbs/{work_id}.jpg"
            assert Path(hass.config.path("www", "frame_of_mind", "thumbs", f"{work_id}.jpg")).read_bytes() == body


async def test_picking_a_work_the_tv_has_restores_its_cached_image(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    first = manager.state.current
    other = next(work_id for work_id in manager.works if work_id not in (first, "cabanel-venus"))
    await manager.async_show(other)
    await hass.async_block_till_done()
    assert manager.state.uploads.get(first)  # the TV still has the first work
    cached = Path(hass.config.path("www", DOMAIN, manager.works[first].file))
    cached.unlink()
    await manager.async_show(first)
    await hass.async_block_till_done()
    assert cached.exists()
    assert tv[-1].service == "art_select_image"  # shown from the TV's copy, not uploaded again


async def test_forget_recent_lets_shown_works_be_chosen_again(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    await manager.async_update_settings(season_mode=False, weather_mode=False, repeat_days=30)
    for work_id in ("monet-harbour", "avercamp-skaters", "bierstadt-yosemite"):
        await manager.async_show(work_id)
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    candidates = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_candidates")
    before = {work["id"] for work in hass.states.get(candidates).attributes["works"]}
    assert "monet-harbour" not in before
    button = registry.async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_forget_recent")
    await hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
    after = {work["id"] for work in hass.states.get(candidates).attributes["works"]}
    assert {"monet-harbour", "avercamp-skaters"} <= after
    assert "bierstadt-yosemite" not in after  # on screen now
    recent = {item["id"] for item in sensor(hass, entry).attributes["recent"]}
    assert {"monet-harbour", "avercamp-skaters", "bierstadt-yosemite"} <= recent  # still listed as shown


async def test_a_work_chosen_for_next_is_shown_at_the_next_change(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    wanted = next(work_id for work_id in ("monet-harbour", "bierstadt-yosemite") if work_id != manager.state.current)
    await hass.services.async_call(DOMAIN, "show_next", {"artwork_id": wanted}, blocking=True)
    assert sensor(hass, entry).attributes["next"]["id"] == wanted
    assert manager.state.current != wanted  # not shown yet
    await manager.async_next()
    await hass.async_block_till_done()
    assert manager.state.current == wanted
    assert manager.state.reason == "chosen in advance"
    assert sensor(hass, entry).attributes["next"] is None
    await hass.services.async_call(DOMAIN, "show_next", {"artwork_id": "avercamp-skaters"}, blocking=True)
    await hass.services.async_call(DOMAIN, "clear_next", {}, blocking=True)
    assert manager.state.queued is None


async def test_recent_works_are_newest_first_within_a_day(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    for work_id in ("monet-harbour", "avercamp-skaters", "bierstadt-yosemite", "monet-harbour"):
        await manager.async_show(work_id)
    await hass.async_block_till_done()
    recent = [item["id"] for item in sensor(hass, entry).attributes["recent"]]
    assert recent[:3] == ["monet-harbour", "bierstadt-yosemite", "avercamp-skaters"]


async def test_matte(hass, catalog, tv, forecast, monkeypatch):
    monkeypatch.setattr("custom_components.frame_of_mind.manager.MATTE_SETTLE", 0)
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    first = manager.state.current
    assert next(c for c in tv if c.service == "art_upload").data["matte_id"] == "none"  # no matte by default

    registry = er.async_get(hass)
    style = registry.async_get_entity_id("select", DOMAIN, f"{entry.entry_id}_matte_style")
    color = registry.async_get_entity_id("select", DOMAIN, f"{entry.entry_id}_matte_color")
    assert hass.states.get(color).state == "match_white"
    await hass.services.async_call(
        "select", "select_option", {"entity_id": style, "option": "modernthin"}, blocking=True
    )
    change, again = tv[-2:]
    assert change.service == "art_change_matte"  # the work on screen gets it at once
    assert change.data["content_id"] == manager.state.uploads[first]
    assert change.data["matte_id"] == f"modernthin_{matched_matte_color(manager.works[first])}"
    assert change.data["wake"] is False
    assert again.service == "art_select_image"  # shown again, or the TV keeps the old frame
    assert again.data == {
        "content_id": manager.state.uploads[first],
        "show": True,
        "wake": False,
        "entity_id": [TV],
    } or (again.data["content_id"] == manager.state.uploads[first] and again.data["wake"] is False)

    await hass.services.async_call("select", "select_option", {"entity_id": color, "option": "navy"}, blocking=True)
    assert tv[-2].data["matte_id"] == "modernthin_navy"
    await hass.async_block_till_done()
    assert sensor(hass, entry).attributes["matte"] == "modernthin_navy"  # for the card
    other = next(work_id for work_id in manager.works if work_id not in (first, "cabanel-venus"))
    await manager.async_show(other)
    await hass.async_block_till_done()
    assert next(c for c in reversed(tv) if c.service == "art_upload").data["matte_id"] == "modernthin_navy"
    calls = len(tv)
    await manager.async_show(other)  # already has this matte: nothing to change
    await hass.async_block_till_done()
    assert [c.service for c in tv[calls:]] == ["art_select_image"]


async def test_matched_matte_colour():
    def work(warmth):
        return Artwork({"id": "x", "image": {"file": "x.jpg"}, "colors": {"warmth": warmth}})

    assert [matched_matte_color(work(w)) for w in (-0.2, 0.45, 0.8)] == ["polar", "neutral", "warm"]


async def test_matched_matte_colour_from_palette():
    def work(*colors):
        dominant = [{"hex": hex_color, "share": share} for hex_color, share in colors]
        return Artwork({"id": "x", "image": {"file": "x.jpg"}, "colors": {"dominant": dominant, "warmth": 0.8}})

    assert matched_matte_colour_from_palette(work(("#202020", 0.6), ("#9fad91", 0.3))) == "sage"
    # Of the close mattes the most colourful wins: sky blue over the sage that is closer.
    assert matched_matte_colour_from_palette(work(("#9da794", 0.5), ("#8fb5d8", 0.2))) == "skyblue"
    assert matched_matte_colour_from_palette(work(("#3ea0a4", 0.05), ("#ffffff", 0.9))) == "warm"  # too small; a white
    assert matched_matte_colour_from_palette(work(("#ff00ff", 1.0))) == "warm"  # nothing close; a white


async def test_hot_day_never_shows_skaters(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    await manager.async_update_settings(season_mode=False, repeat_days=0)
    for _ in range(10):
        await manager.async_next()
        assert manager.state.current != "avercamp-skaters"


async def test_manual_pick_and_reselect(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    await manager.async_show("monet-harbour")
    await manager.async_show("van-gogh-wheat")
    tv.clear()
    await manager.async_show("monet-harbour")
    assert [c.service for c in tv] == ["art_select_image"]
    assert sensor(hass, entry).attributes["manual"] is True


async def test_hide(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    await manager.async_show("monet-harbour")
    await hass.services.async_call(DOMAIN, "hide", {"artwork_id": "monet-harbour"}, blocking=True)
    assert manager.state.current != "monet-harbour"
    assert "monet-harbour" in manager.state.hidden
    recent = sensor(hass, entry).attributes["recent"]
    assert next(item for item in recent if item["id"] == "monet-harbour")["hidden"] is True  # for the dialog

    await hass.services.async_call(DOMAIN, "unhide", {"artwork_id": "monet-harbour"}, blocking=True)
    assert "monet-harbour" not in manager.state.hidden

    others = [work_id for work_id in manager.works if work_id != manager.state.current][:2]
    for work_id in others:
        await manager.async_hide(work_id)
    registry = er.async_get(hass)
    button = registry.async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_unhide_all")
    await hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
    assert manager.state.hidden == []


async def test_tv_off_waits_then_retries(hass, catalog, tv, forecast):
    hass.states.async_set(TV, "unavailable")
    entry = await setup(hass, catalog)
    assert entry.runtime_data.state.pending
    assert not tv
    hass.states.async_set(TV, "on")
    await hass.async_block_till_done()
    assert not entry.runtime_data.state.pending
    assert any(c.service == "art_upload" for c in tv)


async def test_settings_entities(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    registry = er.async_get(hass)
    select = registry.async_get_entity_id("select", DOMAIN, f"{entry.entry_id}_season_winter")
    await hass.services.async_call("select", "select_option", {"entity_id": select, "option": "never"}, blocking=True)
    assert entry.runtime_data.settings.seasons["winter"].value == "never"
    switch = registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_weather_mode")
    await hass.services.async_call("switch", "turn_off", {"entity_id": switch}, blocking=True)
    assert entry.runtime_data.settings.weather_mode is False
    button = registry.async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_next")
    before = entry.runtime_data.state.current
    await hass.services.async_call("button", "press", {"entity_id": button}, blocking=True)
    assert entry.runtime_data.state.current != before


async def test_settings_are_grouped_in_linked_devices(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    main = devices.async_get_device(identifiers={(DOMAIN, entry.entry_id)})
    assert main.configuration_url == "homeassistant://frame-of-mind"

    def device_of(platform: str, key: str):
        entity_id = entities.async_get_entity_id(platform, DOMAIN, f"{entry.entry_id}_{key}")
        return devices.async_get(entities.async_get(entity_id).device_id)

    for platform, key, group, name in [
        ("switch", "occasion_christmas", "occasions", "Frame of Mind occasions"),
        ("switch", "occasion_nudity", "occasions", "Frame of Mind occasions"),
        ("switch", "season_mode", "seasons", "Frame of Mind seasons"),
        ("select", "season_winter", "seasons", "Frame of Mind seasons"),
        ("switch", "weather_mode", "weather", "Frame of Mind weather"),
        ("select", "weather_rain", "weather", "Frame of Mind weather"),
    ]:
        device = device_of(platform, key)
        assert device.identifiers == {(DOMAIN, f"{entry.entry_id}_{group}")}
        assert device.via_device_id == main.id
        assert device.name == name
    for platform, key in [
        ("select", "selection"),
        ("switch", "allow_nudity"),
        ("number", "repeat_days"),
        ("switch", "subject_nature"),
    ]:
        assert device_of(platform, key).id == main.id
    assert hass.states.get(entities.async_get_entity_id("select", DOMAIN, f"{entry.entry_id}_season_winter")).name == (
        "Frame of Mind seasons Winter"
    )


async def test_bad_catalog_retries(hass, tmp_path, tv, forecast):
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_TV: TV, CONF_CATALOG_URL: str(tmp_path / "missing")})
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state.name == "SETUP_RETRY"


async def test_failed_upload_is_retried(hass, catalog, tv, forecast):
    from homeassistant.util import dt as dt_util

    async def no_answer(call: ServiceCall):
        return {TV: {}}

    hass.services.async_register(
        "samsungtv_smart", "art_upload", no_answer, supports_response=SupportsResponse.OPTIONAL
    )
    entry = await setup(hass, catalog)
    assert entry.runtime_data.state.pending
    assert "may not be answering" in sensor(hass, entry).attributes["error"]

    async def refused(call: ServiceCall):
        return {TV: {"error": "Upload failed - no content_id returned"}}

    hass.services.async_register("samsungtv_smart", "art_upload", refused, supports_response=SupportsResponse.OPTIONAL)
    await entry.runtime_data._retry(dt_util.utcnow())
    assert "SamsungTV Smart says: Upload failed - no content_id returned" in sensor(hass, entry).attributes["error"]

    async def answer(call: ServiceCall):
        return {TV: {"content_id": "MY_F0042"}}

    hass.services.async_register("samsungtv_smart", "art_upload", answer, supports_response=SupportsResponse.OPTIONAL)
    await entry.runtime_data._retry(dt_util.utcnow())
    assert not entry.runtime_data.state.pending
    assert sensor(hass, entry).attributes["error"] is None


async def test_artist_and_description_sensors(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    await entry.runtime_data.async_show("monet-harbour")
    registry = er.async_get(hass)
    artist = hass.states.get(registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_artist"))
    description = hass.states.get(registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_description"))
    assert artist.state == "Monet"
    assert artist.attributes["life"] == "1800–1880"
    assert description.state == "About monet-harbour."


async def test_candidates_sensor(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    await manager.async_show("monet-harbour")
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_candidates")
    state = hass.states.get(entity_id)
    works = state.attributes["works"]
    assert int(state.state) == len(works) >= 1
    assert "monet-harbour" not in {w["id"] for w in works}  # the work on screen is never a candidate
    assert round(sum(w["chance"] for w in works)) == 100

    await manager.async_hide(works[0]["id"])
    hidden = works[0]["id"]
    assert hidden not in {w["id"] for w in hass.states.get(entity_id).attributes["works"]}


async def test_collection_sensor(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_collection")
    state = hass.states.get(entity_id)
    count = int(state.state)
    assert count == manager.everyday_count >= 1
    assert sum(state.attributes["tiers"].values()) == count
    assert set(state.attributes["seasons"]) == {"spring", "summer", "autumn", "winter"}
    assert state.attributes["catalogue_size"] == len(manager.works)

    await manager.async_hide(next(iter(manager.pool.works)).id)
    assert int(hass.states.get(entity_id).state) == count - 1  # a hidden work no longer counts


async def test_nudity_switch(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    assert manager.settings.allow_nudity is False  # off by default
    assert "cabanel-venus" not in {w.id for w in manager.pool.works}

    registry = er.async_get(hass)
    switch = registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_allow_nudity")
    assert hass.states.get(switch).state == "off"
    await hass.services.async_call("switch", "turn_on", {"entity_id": switch}, blocking=True)
    assert manager.settings.allow_nudity is True
    assert manager.state.settings["allow_nudity"] is True  # stored, so it survives a restart
    if manager.state.current != "cabanel-venus":
        assert "cabanel-venus" in {w.id for w in manager.pool.works}
    assert registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_allow_violence")


async def test_occasion_switches(hass, catalog, tv, forecast):
    hass.config.country = "NL"
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    registry = er.async_get(hass)

    def switch(key):
        return registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_{key}")

    assert hass.states.get(switch("occasion_kings_day")).state == "on"
    assert hass.states.get(switch("occasion_bastille_day")).state == "off"
    assert hass.states.get(switch("occasion_nudity")).state == "off"
    await hass.services.async_call("switch", "turn_off", {"entity_id": switch("occasion_christmas")}, blocking=True)
    assert manager.settings.occasions["christmas"] is False
    assert manager.state.settings["occasions"]["christmas"] is False


async def test_selection_and_subject_settings(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    registry = er.async_get(hass)
    select = registry.async_get_entity_id("select", DOMAIN, f"{entry.entry_id}_selection")
    assert hass.states.get(select).state == "broad"
    await hass.services.async_call("select", "select_option", {"entity_id": select, "option": "curated"}, blocking=True)
    assert manager.state.settings["selection"] == "curated"

    switch = registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_subject_people")
    assert hass.states.get(switch).state == "on"
    await hass.services.async_call("switch", "turn_off", {"entity_id": switch}, blocking=True)
    assert manager.settings.subjects["people"] is False
    assert manager.state.settings["subjects"]["people"] is False

    region = registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_region_east_asia")
    assert hass.states.get(region).state == "on"
    await hass.services.async_call("switch", "turn_off", {"entity_id": region}, blocking=True)
    assert manager.state.settings["regions"]["east_asia"] is False
    prints = registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_allow_prints")
    await hass.services.async_call("switch", "turn_off", {"entity_id": prints}, blocking=True)
    assert manager.settings.allow_prints is False and manager.state.settings["allow_prints"] is False
    assert registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_allow_abstract") is None
    assert registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_subject_animals")

    religious = registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_allow_religious")
    assert hass.states.get(religious).state == "off"
    easter = registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_occasion_easter")
    assert hass.states.get(easter).state == "off"


async def test_few_works_raises_a_repair_issue(hass, catalog, tv, forecast):
    from homeassistant.helpers import issue_registry as ir

    entry = await setup(hass, catalog)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, f"few_works_{entry.entry_id}")
    assert issue is not None  # the test catalogue holds only a handful of works
    assert issue.translation_placeholders["count"] == str(entry.runtime_data.everyday_count)

    # Ignored in the Repairs panel, it stays ignored when the entry is reloaded.
    ir.async_ignore_issue(hass, DOMAIN, f"few_works_{entry.entry_id}", True)
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"few_works_{entry.entry_id}").dismissed_version is not None

    assert await hass.config_entries.async_remove(entry.entry_id)
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"few_works_{entry.entry_id}") is None


async def test_dashboard_card_is_registered(hass):
    from unittest.mock import AsyncMock, MagicMock

    from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL, DATA_PANELS

    from custom_components.frame_of_mind import _register_card
    from custom_components.frame_of_mind.const import CARD_URL

    card = Path(__file__).parents[2] / "custom_components" / "frame_of_mind" / "frontend" / "frame-of-mind-card.js"
    assert "customElements.define" in card.read_text()

    hass.http = MagicMock(async_register_static_paths=AsyncMock())
    hass.config.components.add("frontend")
    hass.data[DATA_EXTRA_MODULE_URL] = set()
    await _register_card(hass)
    (configs,), _ = hass.http.async_register_static_paths.call_args
    assert configs[0].url_path == CARD_URL
    assert Path(configs[0].path) == card
    assert any(url.startswith(CARD_URL) for url in hass.data[DATA_EXTRA_MODULE_URL])
    panel = hass.data[DATA_PANELS]["frame-of-mind"]
    assert panel.config_panel_domain == DOMAIN
    assert panel.config["_panel_custom"]["name"] == "frame-of-mind-panel"
    assert panel.config["_panel_custom"]["module_url"].startswith(CARD_URL)


async def test_palette_setting(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    registry = er.async_get(hass)
    select = registry.async_get_entity_id("select", DOMAIN, f"{entry.entry_id}_palette")
    assert hass.states.get(select).state == "any"
    await hass.services.async_call("select", "select_option", {"entity_id": select, "option": "warm"}, blocking=True)
    assert entry.runtime_data.state.settings["palette"] == "warm"


async def test_favorites(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    registry = er.async_get(hass)
    await manager.async_show("monet-harbour")
    switch = registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_favorite")
    sensor = registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_artwork")
    assert hass.states.get(switch).state == "off"

    await hass.services.async_call("switch", "turn_on", {"entity_id": switch}, blocking=True)
    assert manager.state.favorites == ["monet-harbour"]
    assert hass.states.get(sensor).attributes["favorite"] is True
    assert hass.states.get(sensor).attributes["tier"] == "s"
    assert next(w for w in manager._rules(frozenset())["works"] if w.id == "monet-harbour").tier == "s"

    await hass.services.async_call(DOMAIN, "favorite", {"artwork_id": "van-gogh-wheat"}, blocking=True)
    await hass.services.async_call(DOMAIN, "unfavorite", {"artwork_id": "monet-harbour"}, blocking=True)
    assert manager.state.favorites == ["van-gogh-wheat"]
    assert hass.states.get(switch).state == "off"

    await manager.async_hide("van-gogh-wheat")  # hiding a work drops it from the favourites
    assert manager.state.favorites == []


async def test_top_picks_start_as_favourites(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    assert manager.is_favorite("bierstadt-yosemite")
    assert manager.tier("bierstadt-yosemite") == "s"
    await hass.services.async_call(DOMAIN, "unfavorite", {"artwork_id": "bierstadt-yosemite"}, blocking=True)
    assert not manager.is_favorite("bierstadt-yosemite")
    assert manager.tier("bierstadt-yosemite") == "a"  # an unstarred top pick is chosen as tier A
    assert manager.state.unfavorites == ["bierstadt-yosemite"]

    # The choice is kept across a reload, as a new catalogue or release would bring.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert not entry.runtime_data.is_favorite("bierstadt-yosemite")

    await hass.services.async_call(DOMAIN, "favorite", {"artwork_id": "bierstadt-yosemite"}, blocking=True)
    assert entry.runtime_data.is_favorite("bierstadt-yosemite")
    assert entry.runtime_data.state.unfavorites == [] and entry.runtime_data.state.favorites == []


async def test_change_time(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    registry = er.async_get(hass)
    entity_id = registry.async_get_entity_id("time", DOMAIN, f"{entry.entry_id}_change_time")
    assert hass.states.get(entity_id).state == "07:00:00"

    await hass.services.async_call("time", "set_value", {"entity_id": entity_id, "time": "06:30:00"}, blocking=True)
    await hass.async_block_till_done()
    assert entry.options[CONF_CHANGE_TIME] == "06:30:00"  # the same setting as in the options
    assert entry.runtime_data is manager  # applied without reloading the integration
    assert hass.states.get(entity_id).state == "06:30:00"

    assert manager.change_time.isoformat() == "06:30:00"  # the daily change follows it


async def test_next_action_narrows_one_choice(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    await manager.async_set_matte(style="modern", color="navy")
    settings_before = dict(manager.state.settings)

    dark = await hass.services.async_call(
        DOMAIN, "candidates", {"palette": "dark", "palette_only": True}, blocking=True, return_response=True
    )
    assert dark["count"] >= 1
    dark_ids = {work["id"] for work in dark["works"]}

    chosen = await hass.services.async_call(
        DOMAIN, "next", {"palette": "dark", "palette_only": True, "matte": "none"}, blocking=True, return_response=True
    )
    await hass.async_block_till_done()
    assert chosen["id"] == manager.state.current
    assert chosen["id"] in dark_ids
    assert chosen["reason"]
    assert manager.state.settings == settings_before  # the settings stay as they were
    assert sensor(hass, entry).attributes["matte"] == "none"  # this work only
    assert next(c for c in reversed(tv) if c.service in ("art_upload", "art_change_matte")).data["matte_id"] == "none"

    # The next work, without a matte of its own, gets the Matte setting again.
    await manager.async_next()
    await hass.async_block_till_done()
    assert sensor(hass, entry).attributes["matte"] == "modern_navy"


async def test_show_action_with_a_matte(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    other = next(work_id for work_id in manager.works if work_id not in (manager.state.current, "cabanel-venus"))
    await hass.services.async_call(
        DOMAIN, "show", {"artwork_id": other, "matte": "shadowbox", "matte_color": "black"}, blocking=True
    )
    await hass.async_block_till_done()
    assert manager.state.current == other
    assert sensor(hass, entry).attributes["matte"] == "shadowbox_black"
    await manager.async_set_matte(style="none")  # choosing a matte in the settings ends it
    assert sensor(hass, entry).attributes["matte"] == "none"


async def test_next_action_with_nothing_to_choose(hass, catalog, tv, forecast):
    await setup(hass, catalog)
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN, "next", {"subjects": ["people"], "palette": "dark", "palette_only": True}, blocking=True
        )


async def test_current_action_and_event(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    details = await hass.services.async_call(DOMAIN, "current", {}, blocking=True, return_response=True)
    assert details["id"] == manager.state.current
    assert details["title"] and details["artist"] and details["matte"] == "none"
    assert details["picture"].startswith("/local/frame_of_mind/")

    events = async_capture_events(hass, "frame_of_mind_artwork_changed")
    previous = manager.state.current
    await hass.services.async_call(DOMAIN, "next", {"matte": "modern"}, blocking=True)
    await hass.async_block_till_done()
    assert len(events) == 1
    data = events[0].data
    assert data["config_entry_id"] == entry.entry_id
    assert data["id"] == manager.state.current
    assert data["previous_id"] == previous
    assert data["manual"] is False
    assert data["matte"].startswith("modern_")


async def test_device_trigger(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    device = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, entry.entry_id)})
    triggers = await async_get_device_automations(hass, DeviceAutomationType.TRIGGER, device.id)
    assert sorted(t["type"] for t in triggers if t["domain"] == DOMAIN) == ["artwork_changed", "artwork_displayed"]
    group = dr.async_get(hass).async_get_device(identifiers={(DOMAIN, f"{entry.entry_id}_weather")})
    group_triggers = await async_get_device_automations(hass, DeviceAutomationType.TRIGGER, group.id)
    assert not [t for t in group_triggers if t["domain"] == DOMAIN]  # only the main device

    calls = async_mock_service(hass, "test", "automation")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "triggers": {"trigger": "device", "domain": DOMAIN, "device_id": device.id, "type": "artwork_changed"},
                "actions": {"action": "test.automation", "data": {"title": "{{ trigger.event.data.title }}"}},
            }
        },
    )
    await entry.runtime_data.async_next()
    await hass.async_block_till_done()
    assert len(calls) == 1
    assert calls[0].data["title"] == entry.runtime_data.current.title


async def test_matte_skipped_outside_art_mode(hass, catalog, tv, forecast, monkeypatch):
    monkeypatch.setattr("custom_components.frame_of_mind.manager.MATTE_SETTLE", 0)
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    first = manager.state.current

    async def skip(call: ServiceCall):
        tv.append(call)
        return {TV: {"skipped": True, "reason": "art_mode_off"}}

    hass.services.async_register(
        "samsungtv_smart", "art_change_matte", skip, supports_response=SupportsResponse.OPTIONAL
    )
    await manager.async_set_matte(style="modern", color="navy")
    assert tv[-1].service == "art_change_matte"  # skipped: not shown again
    assert manager.state.mattes.get(first, "none") == "none"  # not recorded, so tried again

    hass.services.async_register(
        "samsungtv_smart",
        "art_change_matte",
        lambda call: tv.append(call) or {TV: {"success": True}},
        supports_response=SupportsResponse.OPTIONAL,
    )
    await manager.async_show(first)  # shown again: the matte is tried again, before the work is selected
    await hass.async_block_till_done()
    assert [c.service for c in tv[-2:]] == ["art_change_matte", "art_select_image"]
    assert manager.state.mattes[first] == "modern_navy"


async def test_whole_painting(hass, catalog, tv, forecast, monkeypatch):
    monkeypatch.setattr("custom_components.frame_of_mind.manager.MATTE_SETTLE", 0)
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    await manager.async_show("monet-harbour")
    await hass.async_block_till_done()
    assert not manager.shows_whole(manager.current)  # off by default
    crop_upload = next(c for c in reversed(tv) if c.service == "art_upload")
    assert crop_upload.data["file_path"].endswith("/frame_of_mind/monet-harbour.jpg")

    registry = er.async_get(hass)
    switch = registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_whole_painting")
    await hass.services.async_call("switch", "turn_on", {"entity_id": switch}, blocking=True)
    await hass.async_block_till_done()
    assert not manager.shows_whole(manager.current)  # no matte: the TV would crop it anyway
    assert manager.state.on_tv == "monet-harbour"

    await manager.async_set_matte(style="modern")
    await hass.async_block_till_done()
    assert not manager.shows_whole(manager.current)  # a fixed opening: the TV would crop it itself

    calls = len(tv)
    await manager.async_set_matte(style="flexible")
    await hass.async_block_till_done()
    assert manager.shows_whole(manager.current)
    whole_upload = next(c for c in tv[calls:] if c.service == "art_upload")  # another image: uploaded
    path = Path(whole_upload.data["file_path"])
    assert path.parent.name == "whole"
    with Image.open(path) as image:
        assert image.size == (2880, 2160)  # shrunk to fit the TV's 4K, keeping its shape
    assert manager.state.on_tv == "monet-harbour@whole"
    attributes = sensor(hass, entry).attributes
    assert attributes["whole"] is True
    assert attributes["entity_picture"].startswith("/local/frame_of_mind/whole/monet-harbour-")

    calls = len(tv)
    await manager.async_set_matte(style="none")  # back to the crop, which the TV still has
    await hass.async_block_till_done()
    # The crop had the Modern matte: it gets none, then is shown again.
    assert [c.service for c in tv[calls:]] == ["art_change_matte", "art_select_image"]
    assert tv[-1].data["content_id"] == manager.state.uploads["monet-harbour"]
    assert sensor(hass, entry).attributes["whole"] is False

    # A painting much wider than the screen stays cropped: it made a TV fail.
    await manager.async_set_matte(style="shadowbox")
    await manager.async_show("bierstadt-yosemite")
    await hass.async_block_till_done()
    assert manager.current.full is not None and not manager.current.can_show_whole
    assert not manager.shows_whole(manager.current)
    assert manager.state.on_tv == "bierstadt-yosemite"


async def test_whole_painting_not_published(hass, catalog, tv, forecast, monkeypatch, caplog):
    monkeypatch.setattr("custom_components.frame_of_mind.manager.MATTE_SETTLE", 0)
    body = (catalog / "images_full" / "monet-harbour.jpg").read_bytes()
    (catalog / "images_full" / "monet-harbour.jpg").write_bytes(b"<html>Not found</html>")  # a redirect's page
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    await manager.async_set_matte(style="flexible")
    await manager.async_set_whole_painting(True)
    await manager.async_show("monet-harbour")
    await hass.async_block_till_done()
    assert not manager.shows_whole(manager.current)  # shown cropped instead
    assert "is not an image" in caplog.text

    (catalog / "images_full" / "monet-harbour.jpg").write_bytes(body)  # published after all
    await manager.async_set_whole_painting(False)
    await manager.async_set_whole_painting(True)  # turning it on again tries again
    await hass.async_block_till_done()
    assert manager.shows_whole(manager.current)
    assert manager.state.on_tv == "monet-harbour@whole"


async def test_up_next_is_for_the_day_of_the_next_change(hass, catalog, tv, forecast, freezer):
    """After today's change, up next is tomorrow's choice: on New Year's Eve, its works."""
    data = json.loads((catalog / "catalog.json").read_text())
    fireworks = {
        **data["works"][1],
        "id": "fireworks",
        "tags": {"seasons": [], "weather": [], "occasions": ["new_years_eve"]},
    }
    data["works"].append(fireworks)
    (catalog / "catalog.json").write_text(json.dumps(data))
    await hass.config.async_set_time_zone("Europe/Amsterdam")
    freezer.move_to("2026-12-30 12:00:00+01:00")  # after the 07:00 change
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    manager.settings.occasions["new_years_eve"] = True
    manager._notify()
    registry = er.async_get(hass)
    candidates = hass.states.get(registry.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_candidates"))
    assert candidates.attributes["day"] == "2026-12-31"
    assert candidates.attributes["rules"] == "new_years_eve"
    assert [w["id"] for w in candidates.attributes["works"]] == ["fireworks"]

    # Before the change, up next is today's choice, and New Year's Eve is still to come.
    freezer.move_to("2026-12-31 06:00:00+01:00")
    manager._notify()
    assert manager.pool_day == dt.date(2026, 12, 31)
    freezer.move_to("2026-12-30 06:00:00+01:00")
    manager.state.shown_on = "2026-12-29"
    manager._notify()
    assert manager.pool_day == dt.date(2026, 12, 30)
    assert "fireworks" not in {w.id for w in manager.pool.works}


async def test_failed_deletes_are_tried_again(hass, catalog, tv, forecast, monkeypatch):
    """An old upload the TV would not delete stays on the list, and is tried again at the next tidy."""
    monkeypatch.setattr("custom_components.frame_of_mind.manager.TV_KEEP", 2)
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    refuse = {"on": True}

    async def handle(call: ServiceCall):
        tv.append(call)
        if call.service == "art_delete" and refuse["on"]:
            raise HomeAssistantError("the TV did not answer")
        if call.service == "art_upload":
            return {TV: {"content_id": f"MY_F{len(tv):04d}"}}
        return {TV: {}}

    hass.services.async_register("samsungtv_smart", "art_upload", handle, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register("samsungtv_smart", "art_delete", handle, supports_response=SupportsResponse.OPTIONAL)
    for work in ("monet-harbour", "bierstadt-yosemite", "van-gogh-wheat"):
        await manager.async_show(work)
    first = next(iter(manager.state.uploads))
    assert len(manager.state.uploads) == 3  # the delete failed: kept, to try again
    assert manager.state.delete_tries[first] == 1

    refuse["on"] = False
    await manager.async_show("avercamp-skaters")
    assert first not in manager.state.uploads
    assert len(manager.state.uploads) == 2
    assert not manager.state.delete_tries


async def test_a_work_shown_again_becomes_the_newest_upload(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    for work in ("monet-harbour", "bierstadt-yosemite", "monet-harbour"):
        await manager.async_show(work)
    assert list(manager.state.uploads)[-1] == manager._key(manager.works["monet-harbour"])


async def test_without_a_tv(hass, catalog, forecast):
    """Without a Frame, each work is cached and published at the fixed address, and nothing is uploaded."""
    calls = async_mock_service(hass, "samsungtv_smart", "art_upload")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Frame of Mind",
        data={CONF_WEATHER: WEATHER, CONF_CATALOG_URL: str(catalog), CONF_CHANGE_TIME: "07:00:00"},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    manager = entry.runtime_data
    assert not manager.has_tv
    await manager.async_show("monet-harbour")
    assert not calls
    assert not manager.state.pending
    current = Path(hass.config.path("www", DOMAIN, "current", "painting.jpg"))
    assert current.read_bytes() == (catalog / "images" / "monet-harbour.jpg").read_bytes()
    assert sensor(hass, entry).attributes["entity_picture"] == "/local/frame_of_mind/monet-harbour.jpg"

    await manager.async_show("bierstadt-yosemite")
    assert current.read_bytes() == (catalog / "images" / "bierstadt-yosemite.jpg").read_bytes()


async def test_with_a_tv_the_work_on_screen_is_published_too(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    await entry.runtime_data.async_show("van-gogh-wheat")
    current = Path(hass.config.path("www", DOMAIN, "current", "painting.jpg"))
    assert current.read_bytes() == (catalog / "images" / "van-gogh-wheat.jpg").read_bytes()


async def test_setup_without_a_tv(hass, catalog):
    """An empty TV asks first: back to the form with the answers kept, or on without a TV."""
    answers = {CONF_CATALOG_URL: str(catalog), CONF_CHANGE_TIME: "07:00:00"}
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], answers)
    assert result["type"] == "menu"
    assert result["menu_options"] == ["user", "without_tv"]

    back = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "user"})
    assert back["type"] == "form"
    assert back["step_id"] == "user"
    result = await hass.config_entries.flow.async_configure(back["flow_id"], answers)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": "without_tv"})
    assert result["type"] == "create_entry"
    assert CONF_TV not in result["data"]


async def test_the_tv_can_be_changed_in_the_options(hass, catalog, tv, forecast):
    """A new TV gets the work on screen; the uploads on the old one are forgotten, never deleted on the new one."""
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    await manager.async_show("monet-harbour")
    old_uploads = set(manager.state.uploads.values())
    assert old_uploads

    other = "media_player.other_frame"
    hass.states.async_set(other, "on")
    options = {
        CONF_TV: other,
        CONF_CATALOG_URL: str(catalog),
        CONF_CHANGE_TIME: "07:00:00",
        "freezing_threshold": 0,
        "hot_threshold": 25,
    }
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], options)
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.unique_id == other
    manager = entry.runtime_data
    assert manager.state.tv == other
    assert not set(manager.state.uploads.values()) & old_uploads
    assert manager.state.current == "monet-harbour"
    assert not manager.state.pending  # shown on the new TV
    assert tv[-1].service == "art_upload" and tv[-1].data["entity_id"] == other
    assert not [c for c in tv if c.service == "art_delete" and c.data.get("content_id") in old_uploads]

    # Emptying the field removes the TV, instead of falling back to the one chosen at setup.
    del options[CONF_TV]
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], options)
    await hass.async_block_till_done()
    assert not entry.runtime_data.has_tv
    assert entry.unique_id is None


async def test_displayed_fires_once_the_tv_has_the_work(hass, catalog, tv, forecast):
    """``frame_of_mind_artwork_displayed`` waits for the TV, and current/painting.jpg is written by then."""
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    current = Path(hass.config.path("www", DOMAIN, "current", "painting.jpg"))
    seen: list[tuple[str, bool, bytes]] = []

    @callback
    def displayed(event):
        uploaded = any(
            c.service == "art_upload" and c.data["file_path"].endswith(f"/{event.data['id']}.jpg") for c in tv
        )
        seen.append((event.data["id"], uploaded, current.read_bytes()))

    hass.bus.async_listen("frame_of_mind_artwork_displayed", displayed)
    changed = async_capture_events(hass, "frame_of_mind_artwork_changed")

    hass.states.async_set(TV, "unavailable")
    await manager.async_show("bierstadt-yosemite")
    await hass.async_block_till_done()
    assert len(changed) == 1 and not seen  # chosen, but not on the TV yet

    hass.states.async_set(TV, "on")
    await hass.async_block_till_done()
    [(work, uploaded, image)] = seen
    assert work == "bierstadt-yosemite" and uploaded
    assert image == (catalog / "images" / "bierstadt-yosemite.jpg").read_bytes()


async def test_style_switches_filter_and_persist(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    registry = er.async_get(hass)

    def style_switch(name):
        return registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_style_{name}")

    # A switch only for the styles the catalogue has works in.
    assert manager.styles_in_catalogue() == ["baroque", "realism", "impressionism", "post_impressionism"]
    assert style_switch("abstract") is None
    assert hass.states.get(style_switch("impressionism")).state == "on"
    await hass.services.async_call(DOMAIN, "show", {"artwork_id": "van-gogh-wheat"}, blocking=True)
    for name in ("baroque", "realism", "post_impressionism"):
        await hass.services.async_call("switch", "turn_off", {"entity_id": style_switch(name)}, blocking=True)
    assert manager.state.settings["styles"]["baroque"] is False  # stored, so it survives a restart
    result = await hass.services.async_call(DOMAIN, "candidates", {}, blocking=True, return_response=True)
    # Only Impressionism is on, and the Yosemite has no style, so it stays (a recent work may be left out).
    found = {work["id"] for work in result["works"]}
    assert found and found <= {"monet-harbour", "bierstadt-yosemite"}

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(style_switch("baroque")).state == "off"


async def test_abstract_switch_of_the_first_beta_becomes_a_style(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    manager.state.settings = {"allow_abstract": False}  # as 0.5.0b1 stored it
    manager._load_settings()
    assert manager.settings.styles["abstract"] is False
    assert manager.settings.styles["baroque"] is True


async def test_set_styles_service(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    result = await hass.services.async_call(
        DOMAIN, "set_styles", {"styles": ["baroque"]}, blocking=True, return_response=True
    )
    assert result == {"styles": ["baroque"]}
    chosen = await hass.services.async_call(DOMAIN, "candidates", {}, blocking=True, return_response=True)
    assert {work["id"] for work in chosen["works"]} <= {"avercamp-skaters", "bierstadt-yosemite"}

    with pytest.raises(vol.Invalid):
        await hass.services.async_call(DOMAIN, "set_styles", {"styles": ["cubism"]}, blocking=True)

    # An empty list switches every style on again.
    result = await hass.services.async_call(DOMAIN, "set_styles", {"styles": []}, blocking=True, return_response=True)
    assert len(result["styles"]) == len(manager.settings.styles)


async def test_styles_narrow_one_choice_only(hass, catalog, tv, forecast):
    entry = await setup(hass, catalog)
    manager = entry.runtime_data
    chosen = await hass.services.async_call(
        DOMAIN, "next", {"styles": ["baroque"]}, blocking=True, return_response=True
    )
    await hass.async_block_till_done()
    assert chosen["id"] == "avercamp-skaters"
    assert manager.allowed_styles() == list(manager.settings.styles)  # the switches are untouched
