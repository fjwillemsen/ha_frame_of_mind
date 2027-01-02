"""Sensors for the work on screen (title, artist, description) and the works the next choice is drawn from."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FrameOfMindConfigEntry
from .entity import FrameOfMindEntity
from .manager import artwork_details, artwork_summary

MAX_STATE = 255


async def async_setup_entry(
    hass: HomeAssistant, entry: FrameOfMindConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    manager = entry.runtime_data
    async_add_entities(
        [
            ArtworkSensor(manager),
            ArtistSensor(manager),
            DescriptionSensor(manager),
            CandidatesSensor(manager),
            CollectionSensor(manager),
        ]
    )


class ArtworkSensor(FrameOfMindEntity, SensorEntity):
    """The title of the work on screen, with its details as attributes."""

    # The recent works are for the dashboard card; the recorder keeps the history of the state itself.
    _unrecorded_attributes = frozenset({"recent", "next"})

    def __init__(self, manager) -> None:
        super().__init__(manager, "artwork")

    @property
    def native_value(self) -> str | None:
        artwork = self.manager.current
        return artwork.title[:MAX_STATE] if artwork else None

    @property
    def entity_picture(self) -> str | None:
        artwork = self.manager.current
        return self.manager.picture(artwork) if artwork else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        state = self.manager.state
        attrs: dict[str, Any] = {
            "reason": state.reason,
            "forecast": state.forecast,
            "manual": state.manual,
            "waiting_for_tv": state.pending,
            "catalogue_size": len(self.manager.works),
            "config_entry_id": self.manager.entry.entry_id,  # for the cards' favourite buttons
            "error": self.manager.last_error,
            "recent": self.manager.recent(),
            "next": self.manager.queued(),  # chosen by hand for the next change
        }
        artwork = self.manager.current
        if artwork is None:
            return attrs
        details = artwork_details(artwork, self.hass.config.language)
        attrs.update(
            {
                "matte": self.manager.matte_id(artwork),  # the dashboard card draws the same matte
                "whole": self.manager.shows_whole(artwork),  # the whole painting, fitted inside the matte
                "artwork_id": details.pop("id"),
                "favorite": self.manager.is_favorite(artwork.id),
                "tier": self.manager.tier(artwork.id),
                **details,
            }
        )
        return attrs


class ArtistSensor(FrameOfMindEntity, SensorEntity):
    """The artist of the work on screen."""

    def __init__(self, manager) -> None:
        super().__init__(manager, "artist")

    @property
    def native_value(self) -> str | None:
        artwork = self.manager.current
        return artwork.artist[:MAX_STATE] if artwork else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        artwork = self.manager.current
        if artwork is None:
            return {}
        artist = artwork.data["artist"]
        return {"life": _life(artist), "nationality": artist.get("nationality")}


class DescriptionSensor(FrameOfMindEntity, SensorEntity):
    """A short description of the work on screen."""

    def __init__(self, manager) -> None:
        super().__init__(manager, "description")

    @property
    def native_value(self) -> str | None:
        artwork = self.manager.current
        text = artwork.description(self.hass.config.language) if artwork else None
        if not text:
            return None
        # A state holds at most 255 characters; the full text stays on the Artwork sensor.
        return text if len(text) <= MAX_STATE else text[: MAX_STATE - 1].rstrip() + "…"


class CandidatesSensor(FrameOfMindEntity, SensorEntity):
    """How many works the next choice is drawn from, with the list as an attribute."""

    _attr_native_unit_of_measurement = "works"
    _attr_state_class = SensorStateClass.MEASUREMENT
    # The list is long and changes daily: keep it out of the recorder.
    _unrecorded_attributes = frozenset({"works"})

    def __init__(self, manager) -> None:
        super().__init__(manager, "candidates")

    @property
    def native_value(self) -> int | None:
        pool = self.manager.pool
        return len(pool.works) if pool else 0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        pool = self.manager.pool
        if pool is None:
            return {"rules": None, "everyday_works": self.manager.everyday_count, "works": []}
        chances = pool.chances()
        works = []
        for work_id, chance in sorted(chances.items(), key=lambda item: (-item[1], item[0])):
            artwork = self.manager.works[work_id]
            works.append(
                {
                    **artwork_summary(artwork),
                    "chance": round(chance * 100, 1),
                    "picture": self.manager.thumbnail_url(work_id),
                }
            )
        day = self.manager.pool_day
        return {
            "rules": "; ".join(pool.reasons) or "any",
            "day": day.isoformat() if day else None,
            "everyday_works": self.manager.everyday_count,
            "works": works,
        }


class CollectionSensor(FrameOfMindEntity, SensorEntity):
    """How many works the settings allow on an ordinary day, with what that leaves per season,
    weather type and occasion as attributes, for the collection card."""

    _attr_native_unit_of_measurement = "works"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _unrecorded_attributes = frozenset(
        {"tiers", "regions", "subjects", "media", "seasons", "weather", "occasions", "no_weather", "minimum"}
    )

    def __init__(self, manager) -> None:
        super().__init__(manager, "collection")

    @property
    def native_value(self) -> int | None:
        stats = self.manager.collection
        return stats["everyday"] if stats else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        stats = self.manager.collection
        if not stats:
            return {}
        attrs = {key: value for key, value in stats.items() if key != "everyday"}
        return attrs | {"catalogue_size": len(self.manager.works)}


def _life(artist: dict[str, Any]) -> str | None:
    born, died = artist.get("born"), artist.get("died")
    if born and died:
        return f"{born}–{died}"
    return None
