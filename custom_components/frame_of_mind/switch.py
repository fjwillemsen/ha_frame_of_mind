"""Switches: rotation, the whole painting, season and weather modes, occasions, and what may be shown:
content, subjects, regions, prints and art styles."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FrameOfMindConfigEntry
from .const import DOMAIN
from .entity import FrameOfMindEntity
from .selection import OCCASIONS, REGIONS, STYLES, SUBJECTS


async def async_setup_entry(
    hass: HomeAssistant, entry: FrameOfMindConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    manager = entry.runtime_data
    # Only styles the catalogue has works in: a switch for a style without works would do nothing.
    styles = manager.styles_in_catalogue()
    # Take away switches that are no longer made: styles without works, and Show abstract art from 0.5.0b1,
    # now a style like the others.
    registry = er.async_get(hass)
    for key in ["allow_abstract", *(f"style_{name}" for name in STYLES if name not in styles)]:
        if entity_id := registry.async_get_entity_id("switch", DOMAIN, f"{entry.entry_id}_{key}"):
            registry.async_remove(entity_id)
    async_add_entities(
        [
            RotationSwitch(manager, "rotation"),
            FavoriteSwitch(manager, "favorite"),
            WholePaintingSwitch(manager, "whole_painting"),
            ModeSwitch(manager, "season_mode", "seasons"),
            ModeSwitch(manager, "weather_mode", "weather"),
            ModeSwitch(manager, "allow_nudity"),
            ModeSwitch(manager, "allow_violence"),
            ModeSwitch(manager, "allow_religious"),
            ModeSwitch(manager, "allow_mythology"),
            ModeSwitch(manager, "allow_prints"),
            ModeSwitch(manager, "occasion_nudity", "occasions"),
            ModeSwitch(manager, "occasion_violence", "occasions"),
            ModeSwitch(manager, "occasion_religious", "occasions"),
            *(OccasionSwitch(manager, name) for name in OCCASIONS),
            *(SubjectSwitch(manager, name) for name in SUBJECTS),
            *(RegionSwitch(manager, name) for name in REGIONS),
            *(StyleSwitch(manager, name) for name in styles),
        ]
    )


class RotationSwitch(FrameOfMindEntity, SwitchEntity):
    """Pause or resume the daily change."""

    @property
    def is_on(self) -> bool:
        return self.manager.state.rotation

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_set_rotation(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_set_rotation(False)


class WholePaintingSwitch(FrameOfMindEntity, SwitchEntity):
    """With a matte, show the whole painting inside it instead of the 16:9 crop, where it fits."""

    _attr_entity_category = EntityCategory.CONFIG

    @property
    def is_on(self) -> bool:
        return self.manager.state.whole_painting

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_set_whole_painting(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_set_whole_painting(False)


class ModeSwitch(FrameOfMindEntity, SwitchEntity):
    """A setting that is on or off: season mode, weather mode, and which content may be shown."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager, key: str, group: str | None = None) -> None:
        super().__init__(manager, key, group)
        self._key = key

    @property
    def is_on(self) -> bool:
        return getattr(self.manager.settings, self._key)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_update_settings(**{self._key: True})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_update_settings(**{self._key: False})


class OccasionSwitch(FrameOfMindEntity, SwitchEntity):
    """Show the occasion's works on its day."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager, name: str) -> None:
        super().__init__(manager, f"occasion_{name}", "occasions")
        self._name = name

    @property
    def is_on(self) -> bool:
        return self.manager.settings.occasions.get(self._name, False)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_update_settings(occasion=(self._name, True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_update_settings(occasion=(self._name, False))


class SubjectSwitch(FrameOfMindEntity, SwitchEntity):
    """Allow works with this subject. A work with any subject switched off is left out."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager, name: str) -> None:
        super().__init__(manager, f"subject_{name}")
        self._name = name

    @property
    def is_on(self) -> bool:
        return self.manager.settings.subjects.get(self._name, True)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_update_settings(subject=(self._name, True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_update_settings(subject=(self._name, False))


class RegionSwitch(FrameOfMindEntity, SwitchEntity):
    """Allow works from this region, by the artist's nationality."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager, name: str) -> None:
        super().__init__(manager, f"region_{name}")
        self._name = name

    @property
    def is_on(self) -> bool:
        return self.manager.settings.regions.get(self._name, True)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_update_settings(region=(self._name, True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_update_settings(region=(self._name, False))


class StyleSwitch(FrameOfMindEntity, SwitchEntity):
    """Allow works in this art style. A work is left out only when all of its styles are off."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager, name: str) -> None:
        super().__init__(manager, f"style_{name}")
        self._name = name

    @property
    def is_on(self) -> bool:
        return self.manager.settings.styles.get(self._name, True)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_update_settings(style=(self._name, True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_update_settings(style=(self._name, False))


class FavoriteSwitch(FrameOfMindEntity, SwitchEntity):
    """Whether the work on screen is a favourite; turn it on to add it."""

    @property
    def available(self) -> bool:
        return self.manager.state.current is not None

    @property
    def is_on(self) -> bool:
        return self.manager.is_favorite(self.manager.state.current)

    async def async_turn_on(self, **kwargs: Any) -> None:
        if self.manager.state.current:
            await self.manager.async_set_favorite(self.manager.state.current, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.manager.state.current:
            await self.manager.async_set_favorite(self.manager.state.current, False)
