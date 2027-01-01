"""Frame of Mind: a daily public-domain painting for Samsung The Frame."""

from __future__ import annotations

from pathlib import Path

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse, callback
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir

from .catalog import CatalogError
from .const import CARD_URL, CONF_TV, DOMAIN, MATTE_COLORS, MATTE_STYLES, PANEL_URL
from .entity import async_create_devices
from .manager import FrameManager
from .selection import STYLES, SUBJECTS, Palette

PLATFORMS = [Platform.BUTTON, Platform.NUMBER, Platform.SELECT, Platform.SENSOR, Platform.SWITCH, Platform.TIME]

type FrameOfMindConfigEntry = ConfigEntry[FrameManager]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SERVICE_SCHEMA = vol.Schema({vol.Optional("config_entry_id"): cv.string, vol.Required("artwork_id"): cv.string})
ENTRY_SCHEMA = vol.Schema({vol.Optional("config_entry_id"): cv.string})
MATTE_FIELDS = {vol.Optional("matte"): vol.In(MATTE_STYLES), vol.Optional("matte_color"): vol.In(MATTE_COLORS)}
FILTER_FIELDS = {
    vol.Optional("palette"): vol.In([p.value for p in Palette]),
    vol.Optional("palette_only", default=False): cv.boolean,
    vol.Optional("subjects"): vol.All(cv.ensure_list, [vol.In(SUBJECTS)]),
    vol.Optional("styles"): vol.All(cv.ensure_list, [vol.In(STYLES)]),
}
SET_STYLES_SCHEMA = ENTRY_SCHEMA.extend({vol.Optional("styles"): vol.All(cv.ensure_list, [vol.In(STYLES)])})
SHOW_SCHEMA = SERVICE_SCHEMA.extend(MATTE_FIELDS)
NEXT_SCHEMA = ENTRY_SCHEMA.extend({**FILTER_FIELDS, **MATTE_FIELDS})
CANDIDATES_SCHEMA = ENTRY_SCHEMA.extend(FILTER_FIELDS)


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    @callback
    def manager_for(call: ServiceCall) -> FrameManager:
        entries = [e for e in hass.config_entries.async_loaded_entries(DOMAIN)]
        wanted = call.data.get("config_entry_id")
        for entry in entries:
            if wanted in (None, entry.entry_id):
                return entry.runtime_data
        raise ServiceValidationError("No Frame of Mind entry is loaded")

    async def show(call: ServiceCall) -> None:
        await manager_for(call).async_show(
            call.data["artwork_id"], matte=call.data.get("matte"), matte_color=call.data.get("matte_color")
        )

    def filters(call: ServiceCall) -> dict:
        return {
            "palette": call.data.get("palette"),
            "palette_only": call.data["palette_only"],
            "subjects": call.data.get("subjects"),
            "styles": call.data.get("styles"),
        }

    async def next_artwork(call: ServiceCall) -> ServiceResponse:
        chosen = await manager_for(call).async_next(
            **filters(call), matte=call.data.get("matte"), matte_color=call.data.get("matte_color")
        )
        return chosen if call.return_response else None

    async def list_candidates(call: ServiceCall) -> ServiceResponse:
        return manager_for(call).candidate_works(**filters(call))

    async def current(call: ServiceCall) -> ServiceResponse:
        details = manager_for(call).current_details()
        if details is None:
            raise ServiceValidationError("No artwork is on screen yet")
        return details

    async def hide(call: ServiceCall) -> None:
        await manager_for(call).async_hide(call.data["artwork_id"])

    async def unhide(call: ServiceCall) -> None:
        await manager_for(call).async_unhide(call.data["artwork_id"])

    hass.services.async_register(DOMAIN, "show", show, schema=SHOW_SCHEMA)
    hass.services.async_register(
        DOMAIN, "next", next_artwork, schema=NEXT_SCHEMA, supports_response=SupportsResponse.OPTIONAL
    )
    hass.services.async_register(
        DOMAIN, "current", current, schema=ENTRY_SCHEMA, supports_response=SupportsResponse.ONLY
    )
    hass.services.async_register(
        DOMAIN, "candidates", list_candidates, schema=CANDIDATES_SCHEMA, supports_response=SupportsResponse.ONLY
    )

    async def set_styles(call: ServiceCall) -> ServiceResponse:
        manager = manager_for(call)
        await manager.async_set_styles(call.data.get("styles"))
        return {"styles": manager.allowed_styles()}

    hass.services.async_register(
        DOMAIN, "set_styles", set_styles, schema=SET_STYLES_SCHEMA, supports_response=SupportsResponse.OPTIONAL
    )

    hass.services.async_register(DOMAIN, "hide", hide, schema=SERVICE_SCHEMA)
    hass.services.async_register(DOMAIN, "unhide", unhide, schema=SERVICE_SCHEMA)

    async def favorite(call: ServiceCall) -> None:
        await manager_for(call).async_set_favorite(call.data["artwork_id"], True)

    async def unfavorite(call: ServiceCall) -> None:
        await manager_for(call).async_set_favorite(call.data["artwork_id"], False)

    hass.services.async_register(DOMAIN, "favorite", favorite, schema=SERVICE_SCHEMA)
    hass.services.async_register(DOMAIN, "unfavorite", unfavorite, schema=SERVICE_SCHEMA)

    async def show_next(call: ServiceCall) -> None:
        await manager_for(call).async_set_next(call.data["artwork_id"])

    async def clear_next(call: ServiceCall) -> None:
        await manager_for(call).async_set_next(None)

    hass.services.async_register(DOMAIN, "show_next", show_next, schema=SERVICE_SCHEMA)
    hass.services.async_register(DOMAIN, "clear_next", clear_next, schema=ENTRY_SCHEMA)
    await _register_card(hass)
    return True


async def _register_card(hass: HomeAssistant) -> None:
    """Serve the dashboard cards and load them in every dashboard, so they need no manual resource.

    The same file holds the Frame of Mind page in the sidebar, which is also the
    page that Settings > Devices & services opens for the integration.
    """
    if hass.http is None or "frontend" not in hass.config.components:
        return
    from homeassistant.components import panel_custom  # noqa: PLC0415
    from homeassistant.components.frontend import add_extra_js_url  # noqa: PLC0415
    from homeassistant.components.http import StaticPathConfig  # noqa: PLC0415
    from homeassistant.loader import async_get_integration  # noqa: PLC0415

    path = Path(__file__).parent / "frontend" / "frame-of-mind-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(path), cache_headers=False)])
    version = (await async_get_integration(hass, DOMAIN)).version
    url = f"{CARD_URL}?v={version}"
    add_extra_js_url(hass, url)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="frame-of-mind-panel",
        sidebar_title="Frame of Mind",
        sidebar_icon="mdi:image-frame",
        module_url=url,
        config_panel_domain=DOMAIN,
    )


async def async_setup_entry(hass: HomeAssistant, entry: FrameOfMindConfigEntry) -> bool:
    # One entry per TV: the entry is known by its TV, also after a change in the options, or by nothing
    # without one. Before the update listener is added, so this needs no reload.
    tv = entry.options.get(CONF_TV, entry.data.get(CONF_TV)) or None
    if entry.unique_id != tv:
        hass.config_entries.async_update_entry(entry, unique_id=tv)
    manager = FrameManager(hass, entry)
    try:
        await manager.async_setup()
    except CatalogError as err:
        await manager.async_unload()
        raise ConfigEntryNotReady(str(err)) from err
    entry.runtime_data = manager
    async_create_devices(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: FrameOfMindConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_unload()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: FrameOfMindConfigEntry) -> None:
    """Remove the integration's repair issue with the entry. On unload it stays, so an ignored issue stays ignored."""
    ir.async_delete_issue(hass, DOMAIN, f"few_works_{entry.entry_id}")


async def _reload(hass: HomeAssistant, entry: FrameOfMindConfigEntry) -> None:
    if entry.runtime_data.is_own_options_update():  # the Daily change at setting: already applied
        return
    await hass.config_entries.async_reload(entry.entry_id)
