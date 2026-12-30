"""Config and options flow for Frame of Mind."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .catalog import CatalogError, CatalogSource
from .const import (
    CONF_CATALOG_URL,
    CONF_CHANGE_TIME,
    CONF_FREEZING,
    CONF_HOT,
    CONF_TV,
    CONF_WEATHER,
    DEFAULT_CATALOG_URL,
    DEFAULT_CHANGE_TIME,
    DEFAULT_FREEZING,
    DEFAULT_HOT,
    DOMAIN,
    SAMSUNG_DOMAIN,
)


def _schema(defaults: dict[str, Any], *, options: bool) -> vol.Schema:
    fields: dict[Any, Any] = {}
    fields[vol.Optional(CONF_TV, description={"suggested_value": defaults.get(CONF_TV) or None})] = (
        selector.EntitySelector(selector.EntitySelectorConfig(domain="media_player", integration=SAMSUNG_DOMAIN))
    )
    fields.update(
        {
            vol.Optional(
                CONF_WEATHER, description={"suggested_value": defaults.get(CONF_WEATHER)}
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="weather")),
            vol.Required(
                CONF_CATALOG_URL, default=defaults.get(CONF_CATALOG_URL, DEFAULT_CATALOG_URL)
            ): selector.TextSelector(),
            vol.Required(
                CONF_CHANGE_TIME, default=defaults.get(CONF_CHANGE_TIME, DEFAULT_CHANGE_TIME)
            ): selector.TimeSelector(),
        }
    )
    if options:
        fields[vol.Required(CONF_FREEZING, default=defaults.get(CONF_FREEZING, DEFAULT_FREEZING))] = (
            selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=-20, max=10, step=0.5, unit_of_measurement="°C", mode=selector.NumberSelectorMode.BOX
                )
            )
        )
        fields[vol.Required(CONF_HOT, default=defaults.get(CONF_HOT, DEFAULT_HOT))] = selector.NumberSelector(
            selector.NumberSelectorConfig(
                min=15, max=40, step=0.5, unit_of_measurement="°C", mode=selector.NumberSelectorMode.BOX
            )
        )
    return vol.Schema(fields)


async def _check_catalog(flow: ConfigFlow | OptionsFlow, location: str) -> str | None:
    try:
        works = await CatalogSource(async_get_clientsession(flow.hass), location).load()
    except CatalogError:
        return "cannot_load"
    return None if works else "empty"


class FrameOfMindConfigFlow(ConfigFlow, domain=DOMAIN):
    """Set up Frame of Mind for one Frame TV, or without one for other screens."""

    VERSION = 1

    def __init__(self) -> None:
        self._input: dict[str, Any] = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._input = user_input
            if user_input.get(CONF_TV):  # one entry per TV; any number without one
                await self.async_set_unique_id(user_input[CONF_TV])
                self._abort_if_unique_id_configured()
            error = await _check_catalog(self, user_input[CONF_CATALOG_URL])
            if error:
                errors["base"] = error
            elif not user_input.get(CONF_TV):
                return await self.async_step_no_tv()
            else:
                return self.async_create_entry(title="Frame of Mind", data=user_input)
        return self.async_show_form(step_id="user", data_schema=_schema(self._input, options=False), errors=errors)

    async def async_step_no_tv(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask first: most people have a Frame, so an empty TV is more often a slip than a choice."""
        return self.async_show_menu(step_id="no_tv", menu_options=["user", "without_tv"])

    async def async_step_without_tv(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Set up without a TV, as confirmed."""
        return self.async_create_entry(title="Frame of Mind", data=self._input)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return FrameOfMindOptionsFlow()


class FrameOfMindOptionsFlow(OptionsFlow):
    """Change the TV, weather source, catalogue, time and thresholds."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            # An emptied field is left out of the answer: store "" so it does not fall back to the setup's TV.
            tv = user_input.setdefault(CONF_TV, "")
            others = {
                e.unique_id
                for e in self.hass.config_entries.async_entries(DOMAIN)
                if e.entry_id != self.config_entry.entry_id
            }
            error = "already_configured" if tv and tv in others else None
            error = error or await _check_catalog(self, user_input[CONF_CATALOG_URL])
            if error:
                errors["base"] = error
            else:
                return self.async_create_entry(data=user_input)
        defaults = {**self.config_entry.data, **self.config_entry.options, **(user_input or {})}
        return self.async_show_form(step_id="init", data_schema=_schema(defaults, options=True), errors=errors)
