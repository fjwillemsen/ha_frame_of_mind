"""Selects: pick a work by hand, how much of the catalogue to use, and Auto/Always/Never per season and weather type."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FrameOfMindConfigEntry
from .const import MATTE_COLORS, MATTE_STYLES
from .entity import FrameOfMindEntity
from .selection import SEASONS, WEATHER_TYPES, Palette, Preference, Selection


async def async_setup_entry(
    hass: HomeAssistant, entry: FrameOfMindConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    manager = entry.runtime_data
    entities: list[SelectEntity] = [
        ArtworkSelect(manager, "artwork_select"),
        SelectionSelect(manager, "selection"),
        PaletteSelect(manager, "palette"),
        MatteSelect(manager, "matte_style"),
        MatteSelect(manager, "matte_color"),
    ]
    entities += [PreferenceSelect(manager, "season", name) for name in SEASONS]
    entities += [PreferenceSelect(manager, "weather", name) for name in WEATHER_TYPES]
    async_add_entities(entities)


class ArtworkSelect(FrameOfMindEntity, SelectEntity):
    """Choose the work on screen by hand."""

    def _labels(self) -> dict[str, str]:
        labels: dict[str, str] = {}
        for artwork in sorted(self.manager.works.values(), key=lambda a: (a.artist, a.title)):
            label = artwork.label
            if label in labels:
                label = f"{label} ({artwork.id})"
            labels[label] = artwork.id
        return labels

    @property
    def options(self) -> list[str]:
        return list(self._labels())

    @property
    def current_option(self) -> str | None:
        current = self.manager.state.current
        return next((label for label, id_ in self._labels().items() if id_ == current), None)

    async def async_select_option(self, option: str) -> None:
        await self.manager.async_show(self._labels()[option])


class PreferenceSelect(FrameOfMindEntity, SelectEntity):
    """Auto, Always or Never for one season or weather type."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = [p.value for p in Preference]

    def __init__(self, manager, kind: str, name: str) -> None:
        super().__init__(manager, f"{kind}_{name}", "seasons" if kind == "season" else "weather")
        self._kind = kind
        self._name = name

    @property
    def current_option(self) -> str:
        prefs = self.manager.settings.seasons if self._kind == "season" else self.manager.settings.weather
        return prefs[self._name].value

    async def async_select_option(self, option: str) -> None:
        await self.manager.async_update_settings(**{self._kind: (self._name, option)})


class SelectionSelect(FrameOfMindEntity, SelectEntity):
    """Curated (tier A), Broad (A and B) or Everything (A, B and C)."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = [s.value for s in Selection]

    @property
    def current_option(self) -> str:
        return self.manager.settings.selection.value

    async def async_select_option(self, option: str) -> None:
        await self.manager.async_update_settings(selection=option)


class PaletteSelect(FrameOfMindEntity, SelectEntity):
    """Any, warm, cool, light or dark: works in that palette are chosen more often."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = [p.value for p in Palette]

    @property
    def current_option(self) -> str:
        return self.manager.settings.palette.value

    async def async_select_option(self, option: str) -> None:
        await self.manager.async_update_settings(palette=option)


class MatteSelect(FrameOfMindEntity, SelectEntity):
    """The matte the TV draws around the painting: its style, or its colour, which can follow the painting."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, manager, key: str) -> None:
        super().__init__(manager, key)
        self._style = key == "matte_style"
        self._attr_options = list(MATTE_STYLES if self._style else MATTE_COLORS)

    @property
    def current_option(self) -> str:
        return self.manager.state.matte_style if self._style else self.manager.state.matte_color

    async def async_select_option(self, option: str) -> None:
        if self._style:
            await self.manager.async_set_matte(style=option)
        else:
            await self.manager.async_set_matte(color=option)
