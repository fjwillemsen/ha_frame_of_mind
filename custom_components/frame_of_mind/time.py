"""Time: when the daily change happens."""

from __future__ import annotations

import datetime as dt

from homeassistant.components.time import TimeEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FrameOfMindConfigEntry
from .entity import FrameOfMindEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: FrameOfMindConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([ChangeTime(entry.runtime_data, "change_time")])


class ChangeTime(FrameOfMindEntity, TimeEntity):
    """The time of day a new work appears; the same setting as in the integration's options."""

    _attr_entity_category = EntityCategory.CONFIG

    @property
    def native_value(self) -> dt.time:
        return self.manager.change_time

    async def async_set_value(self, value: dt.time) -> None:
        await self.manager.async_set_change_time(value)
