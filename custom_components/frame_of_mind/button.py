"""Buttons: next artwork, hide artwork, and let recently shown or hidden works be chosen again."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FrameOfMindConfigEntry
from .entity import FrameOfMindEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: FrameOfMindConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    manager = entry.runtime_data
    async_add_entities(
        [
            NextButton(manager, "next"),
            HideButton(manager, "hide"),
            ForgetRecentButton(manager, "forget_recent"),
            UnhideAllButton(manager, "unhide_all"),
        ]
    )


class NextButton(FrameOfMindEntity, ButtonEntity):
    """Skip to another work now."""

    async def async_press(self) -> None:
        await self.manager.async_next()


class HideButton(FrameOfMindEntity, ButtonEntity):
    """Never show the current work again, and move on."""

    async def async_press(self) -> None:
        if self.manager.state.current:
            await self.manager.async_hide(self.manager.state.current)


class ForgetRecentButton(FrameOfMindEntity, ButtonEntity):
    """Let the works shown lately be chosen again, without waiting for the repeat window."""

    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self) -> None:
        await self.manager.async_forget_recent()


class UnhideAllButton(FrameOfMindEntity, ButtonEntity):
    """Let every work left out with Never show this artwork be chosen again."""

    _attr_entity_category = EntityCategory.CONFIG

    async def async_press(self) -> None:
        await self.manager.async_unhide()
