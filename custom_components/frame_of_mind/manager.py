"""The Frame of Mind manager: chooses, fetches and shows the day's work."""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import datetime as dt
import logging
import math
import os
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_change,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .catalog import Artwork, CatalogError, CatalogSource, whole_name
from .const import (
    CACHE_KEEP,
    CATALOG_REFRESH_HOURS,
    CONF_CATALOG_URL,
    CONF_CHANGE_TIME,
    CONF_FREEZING,
    CONF_HOT,
    CONF_TV,
    CONF_WEATHER,
    CURRENT_FILE,
    CURRENT_URL,
    DEFAULT_CHANGE_TIME,
    DEFAULT_FREEZING,
    DEFAULT_HOT,
    DEFAULT_REPEAT_DAYS,
    DELETE_TRIES,
    DOMAIN,
    EVENT_ARTWORK_CHANGED,
    EVENT_ARTWORK_DISPLAYED,
    FORECAST_INTERVAL,
    MATTE_COLORS,
    MATTE_HEX,
    MATTE_STYLES,
    RECENT_COUNT,
    RETRY_INTERVAL,
    SAMSUNG_DOMAIN,
    STORAGE_VERSION,
    THUMB_KEEP,
    THUMB_WIDTH,
    TV_KEEP,
)
from .forecast import weather_types
from .selection import (
    REGIONS,
    SEASONS,
    STYLES,
    SUBJECTS,
    WEATHER_TYPES,
    Palette,
    Pool,
    Preference,
    Selection,
    Settings,
    Work,
    candidates,
    choose,
    collection,
    everyday_count,
    season_for,
    too_few_works,
)

WHOLE_MATTES = ("flexible", "shadowbox")  # the mattes that fit their opening to a whole painting
MATTE_SETTLE = 1  # seconds between a new matte and showing the work again, as SamsungTV Smart waits
_LOGGER = logging.getLogger(__name__)


@dataclass
class State:
    """What the manager remembers between restarts."""

    current: str | None = None
    shown_on: str | None = None  # ISO date of the last change
    manual: bool = False
    reason: str | None = None
    forecast: list[str] = field(default_factory=list)
    rotation: bool = True
    pending: bool = False  # a change is waiting for the TV to come on
    history: dict[str, str] = field(default_factory=dict)  # id -> ISO date last shown
    tv: str | None = None  # the TV the uploads below are on
    uploads: dict[str, str] = field(default_factory=dict)  # key -> TV content id, oldest first
    delete_tries: dict[str, int] = field(default_factory=dict)  # key -> failed deletes of an old upload
    hidden: list[str] = field(default_factory=list)
    forgotten: list[str] = field(default_factory=list)  # shown works the repeat window ignores, until shown again
    queued: str | None = None  # chosen by hand to be shown at the next change
    matte_style: str = "none"  # one of MATTE_STYLES
    matte_color: str = "match_white"  # one of MATTE_COLORS
    whole_painting: bool = False  # with a matte, show the whole painting instead of the 16:9 crop
    on_tv: str | None = None  # the upload key (see FrameManager._key) of what the TV last showed
    # Keyed by FrameManager._key: the id, or "<id>@whole" for the whole painting.
    mattes: dict[str, str] = field(default_factory=dict)  # key -> matte id the TV has for that upload
    # A matte an automation chose for the work on screen: {"id", "style", "color"}, until another is shown.
    matte_override: dict[str, str] | None = None
    favorites: list[str] = field(default_factory=list)  # starred by the user; treated as tier S
    unfavorites: list[str] = field(default_factory=list)  # tier S works the user unstarred; treated as tier A
    settings: dict[str, Any] = field(default_factory=dict)


class FrameManager:
    """Owns the catalogue, the settings and the TV for one config entry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._source = CatalogSource(async_get_clientsession(hass), self._option(CONF_CATALOG_URL))
        self._cache = Path(hass.config.path("www", DOMAIN))
        self._lock = asyncio.Lock()
        self._listeners: list[Callable[[], None]] = []
        self._unsubscribe: list[CALLBACK_TYPE] = []
        self._unsubscribe_change: CALLBACK_TYPE | None = None
        self._own_options: dict[str, Any] | None = None
        self.state = State()
        self.settings = Settings()
        self.works: dict[str, Artwork] = {}
        self.last_error: str | None = None
        self.pool: Pool | None = None  # what the next choice would be drawn from
        self.pool_day: dt.date | None = None  # the day of that choice: the next daily change
        self.everyday_count: int | None = None  # works the settings allow on ordinary days
        self.collection: dict | None = None  # what the settings leave, per season, weather and occasion
        self._latest_forecast: frozenset[str] = frozenset()
        self._forecast_by_day: dict[dt.date, frozenset[str]] = {}  # the weather types of each forecast day
        self.thumbs: set[str] = set()  # ids of works with a small copy for the dashboard cards
        self._thumb_task: asyncio.Task | None = None
        self._thumb_failed: set[str] = set()  # not fetched since the catalogue was loaded; the cards show colours
        self._whole_failed: set[str] = set()  # whole paintings not fetched since; shown cropped until then
        self._thumb_warned = False

    # ----- set-up ---------------------------------------------------------

    def _option(self, key: str, default: Any = None) -> Any:
        return self.entry.options.get(key, self.entry.data.get(key, default))

    async def async_setup(self) -> None:
        stored = await self._store.async_load()
        if stored:
            self.state = State(**{k: v for k, v in stored.items() if k in State.__dataclass_fields__})
            if self.state.matte_color == "match":  # 0.3.0b1 had one way to match the painting
                self.state.matte_color = "match_white"
            if self.state.on_tv is None and self.state.current in self.state.uploads:  # from before 0.3.0b5
                self.state.on_tv = self.state.current
        self._load_settings()
        self._follow_tv()
        self.thumbs = await asyncio.to_thread(_list_thumbs, self._cache / "thumbs")
        self._latest_forecast = await self._forecast()
        await self.async_refresh_catalog()

        self._schedule_change()
        if self.has_tv:
            self._unsubscribe.append(
                async_track_state_change_event(self.hass, [self._option(CONF_TV)], self._tv_changed)
            )
        self._unsubscribe += [
            async_track_time_interval(self.hass, self._scheduled_refresh, dt.timedelta(hours=CATALOG_REFRESH_HOURS)),
            async_track_time_interval(self.hass, self._retry, RETRY_INTERVAL),
            async_track_time_interval(self.hass, self._scheduled_forecast, FORECAST_INTERVAL),
        ]
        if self.current:  # the dashboard card shows the cached image, which may have been removed
            self.entry.async_create_background_task(
                self.hass, self._ensure_image(self.current), f"{DOMAIN} current image"
            )
        # Catch up on a change missed while Home Assistant was down.
        if self.state.rotation and self._change_due():
            self.entry.async_create_task(self.hass, self.async_next(), f"{DOMAIN} catch-up")
        elif self.state.pending:  # waiting for the TV, or a new TV in the options
            self.entry.async_create_task(self.hass, self._push(), f"{DOMAIN} pending")

    async def async_unload(self) -> None:
        for unsubscribe in self._unsubscribe:
            unsubscribe()
        self._unsubscribe.clear()
        if self._unsubscribe_change is not None:
            self._unsubscribe_change()
            self._unsubscribe_change = None

    def _follow_tv(self) -> None:
        """After the TV was changed in the options, forget the uploads on the old one and show the work on the new one.

        The content ids belong to the old TV: on another TV the same id can be someone's own art.
        """
        tv = self._option(CONF_TV) or None
        if self.state.tv is None and self.state.uploads and tv:  # from before 0.4.0: the uploads are on this TV
            self.state.tv = tv
        if tv == self.state.tv:
            return
        self.state.tv = tv
        self.state.uploads.clear()
        self.state.mattes.clear()
        self.state.delete_tries.clear()
        self.state.on_tv = None
        if self.state.current:
            self.state.pending = True  # shown on the new TV as soon as it answers

    @property
    def has_tv(self) -> bool:
        """Whether there is a Frame TV. Without one, Frame of Mind only chooses, caches and publishes the work."""
        return bool(self._option(CONF_TV))

    @property
    def change_time(self) -> dt.time:
        """The time of the daily change, from the integration's options."""
        try:
            return dt.time.fromisoformat(self._option(CONF_CHANGE_TIME, DEFAULT_CHANGE_TIME))
        except (TypeError, ValueError):
            return dt.time.fromisoformat(DEFAULT_CHANGE_TIME)

    def _schedule_change(self) -> None:
        if self._unsubscribe_change is not None:
            self._unsubscribe_change()
        at = self.change_time
        self._unsubscribe_change = async_track_time_change(
            self.hass, self._scheduled_change, hour=at.hour, minute=at.minute, second=at.second
        )

    async def async_set_change_time(self, at: dt.time) -> None:
        """Change the time of the daily change, kept in the options, without reloading the integration."""
        value = at.replace(microsecond=0).isoformat()
        self._own_options = {**self.entry.options, CONF_CHANGE_TIME: value}
        if not self.hass.config_entries.async_update_entry(self.entry, options=self._own_options):
            self._own_options = None  # unchanged: no update follows
        self._schedule_change()
        self._notify()

    def is_own_options_update(self) -> bool:
        """Whether the options just changed only by ``async_set_change_time``, which needs no reload."""
        own, self._own_options = self._own_options, None
        return own is not None and dict(self.entry.options) == own

    def _change_due(self) -> bool:
        now = dt_util.now()
        at = self.change_time
        change_today = now.replace(hour=at.hour, minute=at.minute, second=at.second, microsecond=0)
        last = dt.date.fromisoformat(self.state.shown_on) if self.state.shown_on else None
        return self.state.current is None or (now >= change_today and last != now.date())

    def next_change_day(self) -> dt.date:
        """The day of the next daily change: today until it has happened, then tomorrow.

        With *Daily change* off, the next work is the one *Next artwork* shows, today.
        """
        now = dt_util.now()
        if not self.state.rotation or self._change_due():
            return now.date()
        at = self.change_time
        change_today = now.replace(hour=at.hour, minute=at.minute, second=at.second, microsecond=0)
        return now.date() if now < change_today else now.date() + dt.timedelta(days=1)

    # ----- listeners --------------------------------------------------------

    @callback
    def add_listener(self, listener: Callable[[], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def _notify(self) -> None:
        self._update_pool()
        self._fetch_thumbs_soon()
        for listener in list(self._listeners):
            listener()

    # ----- settings ---------------------------------------------------------

    def _load_settings(self) -> None:
        raw = self.state.settings
        self.settings = Settings(
            season_mode=raw.get("season_mode", True),
            weather_mode=raw.get("weather_mode", True),
            seasons={s: Preference(raw.get("seasons", {}).get(s, "auto")) for s in SEASONS},
            weather={w: Preference(raw.get("weather", {}).get(w, "auto")) for w in WEATHER_TYPES},
            repeat_days=raw.get("repeat_days", DEFAULT_REPEAT_DAYS),
            allow_nudity=raw.get("allow_nudity", False),
            allow_violence=raw.get("allow_violence", False),
            allow_religious=raw.get("allow_religious", False),
            allow_mythology=raw.get("allow_mythology", True),
            # A new occasion, or a new installation, starts with the default for this country.
            occasions={
                name: raw.get("occasions", {}).get(name, default)
                for name, default in Settings.occasion_defaults(self.hass.config.country).items()
            },
            occasion_nudity=raw.get("occasion_nudity", False),
            occasion_violence=raw.get("occasion_violence", False),
            occasion_religious=raw.get("occasion_religious", True),
            selection=Selection(raw.get("selection", Selection.BROAD.value)),
            palette=Palette(raw.get("palette", Palette.ANY.value)),
            subjects={name: raw.get("subjects", {}).get(name, True) for name in SUBJECTS},
            regions={name: raw.get("regions", {}).get(name, True) for name in REGIONS},
            allow_prints=raw.get("allow_prints", True),
            # 0.5.0b1 had a switch for abstract art alone: it is now one of the styles.
            styles={
                name: raw.get("styles", {}).get(name, raw.get("allow_abstract", True) if name == "abstract" else True)
                for name in STYLES
            },
        )

    async def async_update_settings(self, **changes: Any) -> None:
        """Change settings: season_mode, weather_mode, repeat_days, allow_nudity, allow_violence,
        allow_religious, allow_mythology, occasion_nudity, occasion_violence, occasion_religious, selection, palette,
        season=(name, pref), weather=(name, pref),
        allow_prints, occasion=(name, on), subject=(name, on), region=(name, on), style=(name, on)."""
        if "season" in changes:
            name, pref = changes.pop("season")
            self.settings.seasons[name] = Preference(pref)
        if "weather" in changes:
            name, pref = changes.pop("weather")
            self.settings.weather[name] = Preference(pref)
        if "occasion" in changes:
            name, on = changes.pop("occasion")
            self.settings.occasions[name] = on
        if "subject" in changes:
            name, on = changes.pop("subject")
            self.settings.subjects[name] = on
        if "region" in changes:
            name, on = changes.pop("region")
            self.settings.regions[name] = on
        if "style" in changes:
            name, on = changes.pop("style")
            self.settings.styles[name] = on
        if "selection" in changes:
            changes["selection"] = Selection(changes["selection"])
        if "palette" in changes:
            changes["palette"] = Palette(changes["palette"])
        for key, value in changes.items():
            setattr(self.settings, key, value)
        if "weather_mode" in changes:
            self._latest_forecast = await self._forecast()
        self.state.settings = {
            "season_mode": self.settings.season_mode,
            "weather_mode": self.settings.weather_mode,
            "repeat_days": self.settings.repeat_days,
            "allow_nudity": self.settings.allow_nudity,
            "allow_violence": self.settings.allow_violence,
            "allow_religious": self.settings.allow_religious,
            "allow_mythology": self.settings.allow_mythology,
            "occasion_nudity": self.settings.occasion_nudity,
            "occasion_violence": self.settings.occasion_violence,
            "occasion_religious": self.settings.occasion_religious,
            "occasions": dict(self.settings.occasions),
            "selection": self.settings.selection.value,
            "palette": self.settings.palette.value,
            "subjects": dict(self.settings.subjects),
            "regions": dict(self.settings.regions),
            "allow_prints": self.settings.allow_prints,
            "styles": dict(self.settings.styles),
            "seasons": {k: v.value for k, v in self.settings.seasons.items()},
            "weather": {k: v.value for k, v in self.settings.weather.items()},
        }
        await self._save()

    async def async_set_styles(self, styles: list[str] | None) -> None:
        """Allow only these styles and switch the others off; an empty or missing list switches every style on."""
        chosen = set(styles or ())
        unknown = chosen - set(STYLES)
        if unknown:
            raise HomeAssistantError(f"Unknown style {', '.join(sorted(unknown))}")
        for name in STYLES:
            self.settings.styles[name] = not chosen or name in chosen
        await self.async_update_settings()

    def styles_in_catalogue(self) -> list[str]:
        """The styles at least one work of the loaded catalogue has, oldest first."""
        found = {s for artwork in self.works.values() for s in (artwork.data.get("tags") or {}).get("styles", ())}
        return [name for name in STYLES if name in found]

    def allowed_styles(self) -> list[str]:
        """The styles that are switched on, oldest first."""
        return [name for name in STYLES if self.settings.styles.get(name, True)]

    async def async_set_rotation(self, on: bool) -> None:
        self.state.rotation = on
        await self._save()

    async def _save(self) -> None:
        await self._store.async_save(self.state.__dict__)
        self._notify()

    # ----- catalogue ----------------------------------------------------------

    async def async_refresh_catalog(self) -> None:
        try:
            works = await self._source.load()
        except CatalogError as err:
            self.last_error = str(err)
            _LOGGER.warning("Could not load the Frame of Mind catalogue: %s", err)
            if not self.works:
                raise
            return
        self.works = {w.id: w for w in works}
        self.last_error = None
        self._thumb_failed.clear()  # try the small copies again, for instance after the host was fixed
        self._whole_failed.clear()
        self._thumb_warned = False
        self._notify()

    async def _scheduled_refresh(self, _now: dt.datetime) -> None:
        with contextlib.suppress(CatalogError):
            await self.async_refresh_catalog()

    @property
    def current(self) -> Artwork | None:
        return self.works.get(self.state.current) if self.state.current else None

    # ----- choosing -----------------------------------------------------------

    async def _forecast(self) -> frozenset[str]:
        """Today's weather types; the other forecast days are kept in ``_forecast_by_day``."""
        self._forecast_by_day = {}
        entity_id = self._option(CONF_WEATHER)
        if not entity_id or not self.settings.weather_mode:
            return frozenset()
        try:
            response = await self.hass.services.async_call(
                "weather",
                "get_forecasts",
                {"type": "daily"},
                target={"entity_id": entity_id},
                blocking=True,
                return_response=True,
            )
        except HomeAssistantError as err:
            _LOGGER.warning("Could not read the forecast from %s: %s", entity_id, err)
            return frozenset()
        days = (response or {}).get(entity_id, {}).get("forecast") or []
        if not days:
            return frozenset()
        state = self.hass.states.get(entity_id)
        attrs = state.attributes if state else {}

        def types(day: dict[str, Any]) -> frozenset[str]:
            return weather_types(
                day,
                temperature_unit=attrs.get("temperature_unit"),
                wind_speed_unit=attrs.get("wind_speed_unit"),
                freezing_c=float(self._option(CONF_FREEZING, DEFAULT_FREEZING)),
                hot_c=float(self._option(CONF_HOT, DEFAULT_HOT)),
            )

        for day in days:
            when = dt_util.parse_datetime(day.get("datetime", ""))
            if when:
                self._forecast_by_day.setdefault(dt_util.as_local(when).date(), types(day))
        return self._forecast_by_day.get(dt_util.now().date()) or types(days[0])

    def is_favorite(self, artwork_id: str | None) -> bool:
        """A work is a favourite when the user starred it, or when it is tier S and not unstarred."""
        artwork = self.works.get(artwork_id) if artwork_id else None
        if artwork is None:
            return False
        if artwork_id in self.state.favorites:
            return True
        return artwork.data.get("tier") == "s" and artwork_id not in self.state.unfavorites

    def tier(self, artwork_id: str) -> str:
        """The tier a work is chosen with here: S for a favourite, A for an unstarred S work."""
        catalogue_tier = self.works[artwork_id].data.get("tier", "a")
        if self.is_favorite(artwork_id):
            return "s"
        return "a" if catalogue_tier == "s" else catalogue_tier

    def _work(self, artwork: Artwork) -> Work:
        """The selection's view of a work, with the user's favourites applied."""
        work = Work.from_catalog(artwork.data)
        tier = self.tier(artwork.id)
        return work if tier == work.tier else dataclasses.replace(work, tier=tier)

    def _rules(
        self, forecast: frozenset[str], settings: Settings | None = None, day: dt.date | None = None
    ) -> dict[str, Any]:
        """The arguments the selection rules need, as things stand now, or for a choice on ``day``."""
        today = day or dt_util.now().date()
        exclude = set(self.state.hidden)
        if self.state.current:
            exclude.add(self.state.current)
        return {
            "works": [self._work(w) for w in self.works.values()],
            "settings": settings or self.settings,
            "today": today,
            "season": season_for(today, southern=self.hass.config.latitude < 0),
            "forecast": forecast,
            "history": {
                k: dt.date.fromisoformat(v) for k, v in self.state.history.items() if k not in self.state.forgotten
            },
            "exclude": exclude,
            "country": self.hass.config.country,
        }

    @callback
    def _update_pool(self) -> None:
        if not self.works:
            self.pool = None
            self.collection = None
            return
        # Up next is what the next daily change would choose from: its day's occasion, season and forecast.
        day = self.next_change_day()
        self.pool_day = day
        forecast = self._forecast_by_day.get(day, self._latest_forecast)  # without that day's forecast, today's
        rules = self._rules(forecast, day=day)
        self.pool = candidates(**rules)
        self.everyday_count = everyday_count(rules["works"], self.settings, self.state.hidden)
        self.collection = collection(rules["works"], self.settings, season=rules["season"], exclude=self.state.hidden)
        issue_id = f"few_works_{self.entry.entry_id}"
        if too_few_works(self.everyday_count, self.settings):
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                issue_id,
                is_fixable=False,
                severity=ir.IssueSeverity.WARNING,
                translation_key="few_works",
                translation_placeholders={
                    "count": str(self.everyday_count),
                    "total": str(len(self.works)),
                    "days": str(self.settings.repeat_days),
                },
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)

    async def _scheduled_forecast(self, _now: dt.datetime) -> None:
        """Keep the candidates in step with the forecast and the date."""
        self._latest_forecast = await self._forecast()
        self._notify()

    async def async_next(
        self,
        *,
        palette: str | None = None,
        palette_only: bool = False,
        subjects: list[str] | None = None,
        styles: list[str] | None = None,
        matte: str | None = None,
        matte_color: str | None = None,
    ) -> dict[str, Any]:
        """Choose a new work by the rules and show it, and return it.

        An automation can narrow this one choice, without changing the settings: a ``palette``
        (preferred, or with ``palette_only`` the only one), only some ``subjects`` or ``styles``, and a
        ``matte`` and ``matte_color`` for the work it shows.
        """
        if not self.works:
            raise HomeAssistantError("The Frame of Mind catalogue is not loaded")
        settings = self._narrowed(palette=palette, palette_only=palette_only, subjects=subjects, styles=styles)
        forecast = await self._forecast()
        self._latest_forecast = forecast
        queued = self.state.queued
        if queued in self.works and queued not in self.state.hidden:
            self.state.forecast = sorted(forecast)
            reason = "chosen in advance"
            await self.async_show(queued, manual=False, reason=reason, matte=matte, matte_color=matte_color)
            return {**artwork_summary(self.works[queued]), "reason": reason}
        choice = choose(**self._rules(forecast, settings))
        if choice is None:
            raise HomeAssistantError(
                "No artwork is allowed by the current settings"
                + (" and this choice" if settings is not self.settings else "")
            )
        self.state.forecast = sorted(forecast)
        await self.async_show(choice.id, manual=False, reason=choice.reason, matte=matte, matte_color=matte_color)
        return {**artwork_summary(self.works[choice.id]), "reason": choice.reason}

    def current_details(self) -> dict[str, Any] | None:
        """The work on screen, with everything the catalogue says about it and how it came to be shown."""
        artwork = self.current
        if artwork is None:
            return None
        return {
            **artwork_details(artwork, self.hass.config.language),
            "picture": self.picture(artwork),
            "favorite": self.is_favorite(artwork.id),
            "tier": self.tier(artwork.id),
            "matte": self.matte_id(artwork),
            "shown_on": self.state.shown_on,
            "reason": self.state.reason,
            "manual": self.state.manual,
            "waiting_for_tv": self.state.pending,
        }

    def candidate_works(
        self,
        *,
        palette: str | None = None,
        palette_only: bool = False,
        subjects: list[str] | None = None,
        styles: list[str] | None = None,
    ) -> dict[str, Any]:
        """The works a choice would be drawn from, with each one's chance, for the same filters as ``async_next``."""
        settings = self._narrowed(palette=palette, palette_only=palette_only, subjects=subjects, styles=styles)
        pool = candidates(**self._rules(self._latest_forecast, settings)) if self.works else None
        if pool is None:
            return {"count": 0, "rules": None, "works": []}
        chances = sorted(pool.chances().items(), key=lambda item: (-item[1], item[0]))
        return {
            "count": len(pool.works),
            "rules": "; ".join(pool.reasons) or "any",
            "works": [{**artwork_summary(self.works[i]), "chance": round(c * 100, 1)} for i, c in chances],
        }

    def _narrowed(
        self, *, palette: str | None, palette_only: bool, subjects: list[str] | None, styles: list[str] | None = None
    ) -> Settings:
        """The settings, narrowed for one choice from an automation."""
        if palette is None and not palette_only and not subjects and not styles:
            return self.settings
        unknown = set(subjects or ()) - set(SUBJECTS)
        if unknown:
            raise HomeAssistantError(f"Unknown subject {', '.join(sorted(unknown))}")
        unknown = set(styles or ()) - set(STYLES)
        if unknown:
            raise HomeAssistantError(f"Unknown style {', '.join(sorted(unknown))}")
        try:
            chosen = Palette(palette) if palette is not None else self.settings.palette
        except ValueError as err:
            raise HomeAssistantError(f"Unknown palette {palette}") from err
        return dataclasses.replace(
            self.settings,
            palette=chosen,
            palette_only=palette_only,
            only_subjects=frozenset(subjects) if subjects else None,
            only_styles=frozenset(styles) if styles else None,
        )

    async def async_set_favorite(self, artwork_id: str, favorite: bool) -> None:
        """Mark or unmark a work as a favourite; favourites are chosen like tier S works."""
        if artwork_id not in self.works:
            raise HomeAssistantError(f"Unknown artwork {artwork_id}")
        top_pick = self.works[artwork_id].data.get("tier") == "s"
        favorites, unfavorites = self.state.favorites, self.state.unfavorites
        if favorite:
            if artwork_id in unfavorites:
                unfavorites.remove(artwork_id)
            if not top_pick and artwork_id not in favorites:
                favorites.append(artwork_id)
            if artwork_id in self.state.hidden:
                self.state.hidden.remove(artwork_id)
        else:
            if artwork_id in favorites:
                favorites.remove(artwork_id)
            if top_pick and artwork_id not in unfavorites:
                unfavorites.append(artwork_id)
        await self._save()

    async def async_hide(self, artwork_id: str) -> None:
        """Never choose this work again, and move on if it is on screen."""
        if self.is_favorite(artwork_id):
            await self.async_set_favorite(artwork_id, False)
        if artwork_id not in self.state.hidden:
            self.state.hidden.append(artwork_id)
        if self.state.queued == artwork_id:
            self.state.queued = None
        if self.state.current == artwork_id:
            await self.async_next()
        else:
            await self._save()

    async def async_unhide(self, artwork_id: str | None = None) -> None:
        """Let a work that was left out be chosen again, or with None every such work."""
        if artwork_id is None:
            self.state.hidden.clear()
        elif artwork_id in self.state.hidden:
            self.state.hidden.remove(artwork_id)
        await self._save()

    async def async_set_next(self, artwork_id: str | None) -> None:
        """Show this work at the next change instead of choosing one, or with None choose by the rules again."""
        if artwork_id is not None and artwork_id not in self.works:
            raise HomeAssistantError(f"Unknown artwork {artwork_id}")
        self.state.queued = artwork_id
        await self._save()

    # ----- showing --------------------------------------------------------------

    async def async_show(
        self,
        artwork_id: str,
        *,
        manual: bool = True,
        reason: str | None = None,
        matte: str | None = None,
        matte_color: str | None = None,
    ) -> None:
        """Show a work; ``matte`` and ``matte_color`` give it a matte of its own until the next work."""
        artwork = self.works.get(artwork_id)
        if artwork is None:
            raise HomeAssistantError(f"Unknown artwork {artwork_id}")
        if matte is not None and matte not in MATTE_STYLES:
            raise HomeAssistantError(f"Unknown matte style {matte}")
        if matte_color is not None and matte_color not in MATTE_COLORS:
            raise HomeAssistantError(f"Unknown matte colour {matte_color}")
        if matte or matte_color:
            self.state.matte_override = {"id": artwork_id, "style": matte or "", "color": matte_color or ""}
        else:
            self.state.matte_override = None
        # Have the image here before the sensors point the dashboard at it.
        await self._ensure_image(artwork)
        today = dt_util.now().date().isoformat()
        previous = self.state.current
        self.state.current = artwork_id
        self.state.shown_on = today
        self.state.manual = manual
        self.state.reason = "chosen by hand" if manual else reason
        # Keep the history in the order works were shown, so works shown on the same day stay in order.
        self.state.history.pop(artwork_id, None)
        self.state.history[artwork_id] = today
        if artwork_id in self.state.forgotten:
            self.state.forgotten.remove(artwork_id)
        if self.state.queued == artwork_id:
            self.state.queued = None
        await self._save()
        self.hass.bus.async_fire(
            EVENT_ARTWORK_CHANGED,
            {
                "config_entry_id": self.entry.entry_id,
                **artwork_summary(artwork),
                "reason": self.state.reason,
                "manual": manual,
                "matte": self.matte_id(artwork),
                "previous_id": previous,
            },
        )
        await self._push()

    async def async_forget_recent(self) -> None:
        """Let the works shown lately be chosen again, without waiting for the repeat window.

        They stay in the recently shown list; the work on screen is still not chosen again at once.
        """
        self.state.forgotten = [work_id for work_id in self.state.history if work_id != self.state.current]
        await self._save()

    async def _ensure_image(self, artwork: Artwork) -> None:
        """Keep the image in the cache, which the dashboard card shows, also when the TV already has it."""
        try:
            path = await self._image(artwork)
        except CatalogError as err:
            _LOGGER.warning("Could not fetch the image of %s: %s", artwork.id, err)
            return
        # The cache keeps the newest files: mark this one as used now.
        await asyncio.to_thread(os.utime, path)
        if artwork.id == self.state.current:
            await self._publish_current(path)

    async def _publish_current(self, path: Path) -> None:
        """Copy the image of the work on screen to the fixed address ``CURRENT_URL``, for other screens."""
        await asyncio.to_thread(_copy, path, self._cache / CURRENT_FILE)

    # ----- the whole painting ----------------------------------------------------

    def shows_whole(self, artwork: Artwork) -> bool:
        """Whether the TV gets the whole painting: when asked for, with a matte that fits it, and when it fits.

        Only the Flexible and Shadowbox mattes fit their opening to the painting. The Modern ones have a
        fixed opening that the TV fills, cropping the painting itself, so they keep getting our crop.
        """
        if not (self.state.whole_painting and artwork.can_show_whole):
            return False
        if self.matte_id(artwork).split("_")[0] not in WHOLE_MATTES:
            return False
        return artwork.id not in self._whole_failed

    def _key(self, artwork: Artwork) -> str:
        """The key of a work's upload: the whole painting and the crop are separate uploads on the TV."""
        return f"{artwork.id}@whole" if self.shows_whole(artwork) else artwork.id

    def picture(self, artwork: Artwork) -> str:
        """The address of the image the dashboard shows for a work: the one the TV gets."""
        if self.shows_whole(artwork):
            return f"/local/{DOMAIN}/whole/{whole_name(artwork)}"
        return f"/local/{DOMAIN}/{artwork.file}"

    async def _image(self, artwork: Artwork) -> Path:
        """The cached image for the TV: the whole painting, shrunk to 4K, or the crop."""
        if self.shows_whole(artwork):
            try:
                return await self._source.fetch_whole(artwork, self._cache / "whole")
            except CatalogError as err:
                # Show the crop instead, until the catalogue is fetched again.
                _LOGGER.warning("Could not fetch the whole painting of %s; showing it cropped: %s", artwork.id, err)
                self._whole_failed.add(artwork.id)
        return await self._source.fetch_image(artwork, self._cache)

    async def async_set_whole_painting(self, on: bool) -> None:
        """Show the whole painting when there is a matte, or always the crop."""
        self.state.whole_painting = on
        self._whole_failed.clear()  # turning it on again tries the whole paintings again
        await self._save()
        await self._update_on_tv()

    async def _push(self) -> None:
        """Put the current work on the TV, or wait until the TV is on."""
        artwork = self.current
        if artwork is None:
            return
        if not self.has_tv:
            await self._keep_without_tv(artwork)
            return
        tv = self.hass.states.get(self._option(CONF_TV))
        if tv is None or tv.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            self.state.pending = True
            await self._save()
            return
        displayed = False
        async with self._lock:
            try:
                await self._display(artwork)
            except (HomeAssistantError, CatalogError) as err:
                self.last_error = str(err)
                self.state.pending = True
                _LOGGER.warning("Could not show %s on the TV: %s", artwork.id, err)
            else:
                self.last_error = None
                self.state.pending = False
                await self._publish_current(await self._image(artwork))
                displayed = True
            await self._save()
        if displayed:
            self._fire_displayed(artwork)

    async def _keep_without_tv(self, artwork: Artwork) -> None:
        """Without a TV, the work is shown once its image is cached and published."""
        displayed = False
        async with self._lock:
            try:
                path = await self._image(artwork)
            except CatalogError as err:
                self.last_error = str(err)
                self.state.pending = True  # tried again every 15 minutes
                _LOGGER.warning("Could not fetch the image of %s: %s", artwork.id, err)
            else:
                await self._publish_current(path)
                self.state.on_tv = self._key(artwork)
                await self._thumbnail(artwork)
                self.last_error = None
                self.state.pending = False
                displayed = True
            await self._save()
        if displayed:
            self._fire_displayed(artwork)

    @callback
    def _fire_displayed(self, artwork: Artwork) -> None:
        """The work is on the TV, or without one ready, and ``CURRENT_FILE`` holds its image."""
        self.hass.bus.async_fire(
            EVENT_ARTWORK_DISPLAYED,
            {
                "config_entry_id": self.entry.entry_id,
                **artwork_summary(artwork),
                "matte": self.matte_id(artwork),
                "whole": self.shows_whole(artwork),
                "image": CURRENT_URL,
            },
        )

    async def _display(self, artwork: Artwork) -> None:
        key = self._key(artwork)
        content_id = self.state.uploads.get(key)
        if content_id:
            try:
                # The matte first: the TV redraws the frame only when the work is selected (again).
                await self._apply_matte(artwork)
                await self._tv("art_select_image", content_id=content_id, show=True, wake=False)
                self.state.on_tv = key
                # Shown again: now the newest upload, so it is the last to be tidied away.
                self.state.uploads[key] = self.state.uploads.pop(key)
                self.state.delete_tries.pop(key, None)
                await self._thumbnail(artwork)
                return
            except HomeAssistantError:
                self.state.uploads.pop(key, None)  # gone from the TV; upload again
                self.state.mattes.pop(key, None)
                self.state.delete_tries.pop(key, None)
        path = await self._image(artwork)
        key = self._key(artwork)  # the crop, if the whole painting could not be fetched
        matte = self.matte_id(artwork)
        response = await self._tv("art_upload", file_path=str(path), matte_id=matte, file_type="jpg", show=True)
        content_id = _find(response, "content_id")
        if not content_id:
            # SamsungTV Smart answers a failed upload with its reason: pass it on, so the cause shows here.
            reason = _find(response, "error")
            why = f"SamsungTV Smart says: {reason}" if reason else "its Art Mode may not be answering"
            raise HomeAssistantError(
                f"The TV did not accept {artwork.id}; {why}. "
                "Frame of Mind will try again when the TV comes back, and every 15 minutes."
            )
        self.state.uploads[key] = content_id
        self.state.mattes[key] = matte
        self.state.on_tv = key
        await self._thumbnail(artwork)
        await self._tidy()

    # ----- matte ----------------------------------------------------------------

    def matte_id(self, artwork: Artwork) -> str:
        """The TV's matte id for a work, such as ``modernthin_polar``, or ``none``."""
        style, color = self.state.matte_style, self.state.matte_color
        override = self.state.matte_override
        if override and override.get("id") == artwork.id:
            style, color = override.get("style") or style, override.get("color") or color
        style = style if style in MATTE_STYLES else "none"
        if style == "none":
            return "none"
        color = color if color in MATTE_COLORS else "match_white"
        if color == "match_white":
            color = matched_matte_color(artwork)
        elif color == "match_color":
            color = matched_matte_colour_from_palette(artwork)
        return f"{style}_{color}"

    async def async_set_matte(self, *, style: str | None = None, color: str | None = None) -> None:
        """Change the matte, and put it around the work on screen."""
        if style is not None:
            if style not in MATTE_STYLES:
                raise HomeAssistantError(f"Unknown matte style {style}")
            self.state.matte_style = style
        if color is not None:
            if color not in MATTE_COLORS:
                raise HomeAssistantError(f"Unknown matte colour {color}")
            self.state.matte_color = color
        self.state.matte_override = None  # the settings apply again, also to the work on screen
        await self._save()
        await self._update_on_tv()

    async def _update_on_tv(self) -> None:
        """Bring the work on screen in line with the matte settings: a new matte, or the other image."""
        artwork = self.current
        if artwork is None or self.state.pending:
            return
        if self._key(artwork) != self.state.on_tv:
            # Now the whole painting, or the crop again: that is another image on the TV.
            await self._ensure_image(artwork)
            self._notify()
            await self._push()
            return
        async with self._lock:
            if await self._apply_matte(artwork):
                # The TV keeps drawing the old frame until the work is selected again.
                await asyncio.sleep(MATTE_SETTLE)
                try:
                    await self._tv(
                        "art_select_image", content_id=self.state.uploads[self._key(artwork)], show=True, wake=False
                    )
                except HomeAssistantError as err:
                    _LOGGER.debug("Could not show %s again with its new matte: %s", artwork.id, err)
        await self._save()

    async def _apply_matte(self, artwork: Artwork) -> bool:
        """Give the TV's copy of a work the matte the settings ask for, if it has another one.

        True when the TV took a new matte. It does not redraw the frame of the work on screen by
        itself: the caller selects the work (again) for that. When the TV skips the change, as it
        does outside Art Mode, or fails, the matte is not recorded, so it is tried again next time.
        """
        key = self._key(artwork)
        content_id = self.state.uploads.get(key)
        matte = self.matte_id(artwork)
        if not content_id or self.state.mattes.get(key, "none") == matte:
            return False
        try:
            response = await self._tv("art_change_matte", content_id=content_id, matte_id=matte, wake=False)
        except HomeAssistantError as err:
            _LOGGER.warning("Could not change the matte of %s to %s: %s", artwork.id, matte, err)
            return False
        if _find(response, "skipped"):
            _LOGGER.debug("The TV is not in Art Mode; the matte of %s changes when it is shown next", artwork.id)
            return False
        if error := _find(response, "error"):
            _LOGGER.warning("Could not change the matte of %s to %s: %s", artwork.id, matte, error)
            return False
        self.state.mattes[key] = matte
        return True

    async def _thumbnail(self, artwork: Artwork) -> None:
        """Keep a small copy of a shown work for the dashboard cards: the catalogue's, or one made here."""
        if artwork.id in self.thumbs:
            return
        if await self._fetch_thumb(artwork):
            self._notify()
            return
        try:
            made = await asyncio.to_thread(
                _make_thumbnail, self._cache / artwork.file, self._cache / "thumbs", artwork.id, THUMB_WIDTH, THUMB_KEEP
            )
        except OSError as err:  # a damaged image or a full disk; the cards then show the colours only
            _LOGGER.debug("Could not make a small copy of %s: %s", artwork.id, err)
            return
        if made is not None:
            self.thumbs = made
            self._notify()

    async def _fetch_thumb(self, artwork: Artwork) -> bool:
        """Fetch the catalogue's small copy of a work; False if it has none or it could not be fetched."""
        if artwork.thumb is None or artwork.id in self._thumb_failed:
            return False
        try:
            fetched = await self._source.fetch_thumb(artwork, self._cache / "thumbs")
        except CatalogError as err:
            self._thumb_failed.add(artwork.id)
            if not self._thumb_warned:
                self._thumb_warned = True
                _LOGGER.warning(
                    "Could not fetch the small copies of the artworks for the dashboard cards, "
                    "which then show their colours (%s). Frame of Mind tries again when it next loads the catalogue",
                    err,
                )
            else:
                _LOGGER.debug("Could not fetch the small copy of %s: %s", artwork.id, err)
            return False
        if fetched:
            self.thumbs = await asyncio.to_thread(_prune_thumbs, self._cache / "thumbs", THUMB_KEEP)
        return fetched

    def _wanted_thumbs(self) -> list[Artwork]:
        """Works the cards list without a small copy yet: the recent ones and the likeliest next ones."""
        ids = [work_id for work_id, _day in self._shown_newest_first()[:RECENT_COUNT]]
        if self.state.queued:
            ids.append(self.state.queued)
        if self.pool:
            chances = self.pool.chances()
            # Likeliest first, and every work the next change could choose, for the expanded up next list.
            ids += sorted(chances, key=lambda work_id: -chances[work_id])
        wanted = []
        for work_id in dict.fromkeys(ids):
            artwork = self.works.get(work_id)
            if artwork and artwork.thumb and work_id not in self.thumbs and work_id not in self._thumb_failed:
                wanted.append(artwork)
        return wanted

    @callback
    def _fetch_thumbs_soon(self) -> None:
        if self._thumb_task is not None or not self._wanted_thumbs():
            return
        self._thumb_task = self.entry.async_create_background_task(
            self.hass, self._fetch_thumbs(), f"{DOMAIN} small copies"
        )

    async def _fetch_thumbs(self) -> None:
        fetched = False
        try:
            for artwork in self._wanted_thumbs():
                fetched |= await self._fetch_thumb(artwork)
        finally:
            self._thumb_task = None
        if fetched:
            self._notify()

    def thumbnail_url(self, artwork_id: str) -> str | None:
        return f"/local/{DOMAIN}/thumbs/{artwork_id}.jpg" if artwork_id in self.thumbs else None

    def queued(self) -> dict[str, Any] | None:
        """The work chosen to be shown at the next change, if any."""
        artwork = self.works.get(self.state.queued) if self.state.queued else None
        if artwork is None:
            return None
        return {**artwork_summary(artwork), "picture": self.thumbnail_url(artwork.id)}

    def _shown_newest_first(self) -> list[tuple[str, str]]:
        """The history, newest first: by date, and within a day in the order the works were shown."""
        order = list(self.state.history.items())
        return [item for _, item in sorted(enumerate(order), key=lambda pair: (pair[1][1], pair[0]), reverse=True)]

    def recent(self) -> list[dict[str, Any]]:
        """The works shown most recently, newest first, with the date each was last shown."""
        shown = self._shown_newest_first()
        recent = []
        for work_id, day in shown:
            artwork = self.works.get(work_id)
            if artwork is None:
                continue
            recent.append(
                {
                    **artwork_summary(artwork),
                    "shown_on": day,
                    "picture": self.thumbnail_url(work_id),
                    "favorite": self.is_favorite(work_id),
                    "hidden": work_id in self.state.hidden,
                }
            )
            if len(recent) == RECENT_COUNT:
                break
        return recent

    async def _tv(self, service: str, **data: Any) -> Any:
        return await self.hass.services.async_call(
            SAMSUNG_DOMAIN,
            service,
            data,
            target={"entity_id": self._option(CONF_TV)},
            blocking=True,
            return_response=True,
        )

    async def _tidy(self) -> None:
        """Remove our older uploads from the TV and older images from the cache."""
        while len(self.state.uploads) > TV_KEEP:
            old_key = next(iter(self.state.uploads))
            if old_key == self.state.on_tv:
                break
            content_id = self.state.uploads[old_key]
            try:
                await self._tv("art_delete", content_id=content_id)
            except HomeAssistantError as err:
                # Keep it, so a later tidy tries again, unless the TV keeps refusing: then it may
                # have been deleted on the TV already, and it is left alone.
                tries = self.state.delete_tries.get(old_key, 0) + 1
                if tries < DELETE_TRIES:
                    self.state.delete_tries[old_key] = tries
                    _LOGGER.debug("Could not delete %s from the TV, will try again: %s", content_id, err)
                    break
                _LOGGER.warning("Could not delete %s from the TV after %d tries: %s", content_id, tries, err)
            del self.state.uploads[old_key]
            self.state.mattes.pop(old_key, None)
            self.state.delete_tries.pop(old_key, None)
        current = self.current
        await asyncio.to_thread(_prune_cache, self._cache, CACHE_KEEP, current.file if current else None)
        await asyncio.to_thread(
            _prune_cache, self._cache / "whole", CACHE_KEEP, whole_name(current) if current and current.full else None
        )

    # ----- events ---------------------------------------------------------------

    async def _scheduled_change(self, _now: dt.datetime) -> None:
        if not self.state.rotation:
            return
        try:
            await self.async_next()
        except HomeAssistantError as err:
            self.last_error = str(err)
            _LOGGER.warning("Daily change failed: %s", err)
            self._notify()

    async def _retry(self, _now: dt.datetime) -> None:
        """Try again to show a work that could not be shown earlier."""
        if self.state.pending:
            await self._push()

    @callback
    def _tv_changed(self, event: Event[EventStateChangedData]) -> None:
        new = event.data["new_state"]
        if self.state.pending and new is not None and new.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN, STATE_OFF):
            self.entry.async_create_task(self.hass, self._push(), f"{DOMAIN} retry")


def _find(data: Any, key: str) -> Any:
    """Find a key anywhere in a nested service response."""
    if isinstance(data, dict):
        if key in data:
            return data[key]
        for value in data.values():
            found = _find(value, key)
            if found:
                return found
    elif isinstance(data, list):
        for value in data:
            found = _find(value, key)
            if found:
                return found
    return None


def matched_matte_color(artwork: Artwork) -> str:
    """A matte colour that suits the painting: white for cool tones, warm for warm ones, neutral between."""
    warmth = (artwork.data.get("colors") or {}).get("warmth")
    if warmth is None:
        return "neutral"
    if warmth < 0.3:
        return "polar"
    if warmth > 0.6:
        return "warm"
    return "neutral"


# Colours that are not whites or black, for matching a painting's own colours.
_COLOURED_MATTES = (
    "sand",
    "seafoam",
    "sage",
    "burgandy",
    "navy",
    "apricot",
    "byzantine",
    "lavender",
    "redorange",
    "skyblue",
    "turquoise",
)
_MIN_SHARE = 0.08  # a colour must cover this much of the painting to be matched
_MAX_DISTANCE = 20  # and lie this close to a matte colour (CIE76 ΔE); otherwise a white is chosen
_CLOSENESS = 1.5  # how much chroma one unit of ΔE closer is worth, among the close mattes


def matched_matte_colour_from_palette(artwork: Artwork) -> str:
    """A coloured matte close to one of the painting's main colours, or a suitable white if none is close.

    Of the mattes close enough, the one that is most colourful for how close it is wins: a clear blue
    or red in a painting gets its matte rather than the muted sage or sand that are close to many
    paintings' mid-tones, and between those muted ones the closer one counts for more.
    """
    dominant = [c for c in (artwork.data.get("colors") or {}).get("dominant", []) if c.get("share", 0) >= _MIN_SHARE]
    close: dict[str, float] = {}  # matte -> its smallest distance to one of the colours
    for color in dominant:
        try:
            painted = _lab(color["hex"])
        except (KeyError, ValueError):
            continue
        for matte in _COLOURED_MATTES:
            distance = math.dist(painted, _lab(MATTE_HEX[matte]))
            if distance < _MAX_DISTANCE:
                close[matte] = min(distance, close.get(matte, distance))
    if not close:
        return matched_matte_color(artwork)
    return max(close, key=lambda matte: _chroma(MATTE_HEX[matte]) - _CLOSENESS * close[matte])


def _chroma(hex_color: str) -> float:
    """How colourful a colour is: its CIELAB chroma."""
    _, a, b = _lab(hex_color)
    return math.hypot(a, b)


def _lab(hex_color: str) -> tuple[float, float, float]:
    """An sRGB hex colour such as ``#a8c3b9`` in CIELAB, under D65."""
    r, g, b = (int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5))

    def linear(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = linear(r), linear(g), linear(b)
    x = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047
    y = 0.2126 * r + 0.7152 * g + 0.0722 * b
    z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883

    def f(v: float) -> float:
        return v ** (1 / 3) if v > 0.008856 else 7.787 * v + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def artwork_details(artwork: Artwork, language: str) -> dict[str, Any]:
    """Everything the catalogue says about a work that automations and the Artwork sensor share."""
    data = artwork.data
    collection = data.get("collection") or {}
    rights = data.get("rights") or {}
    colors = data.get("colors") or {}
    artist = data.get("artist") or {}
    born, died = artist.get("born"), artist.get("died")
    return {
        "id": artwork.id,
        "title": artwork.title,
        "artist": artwork.artist,
        "artist_life": f"{born}–{died}" if born and died else None,
        "date": (data.get("date") or {}).get("display"),
        "medium": data.get("medium"),
        "collection": collection.get("institution"),
        "collection_url": collection.get("url"),
        "credit": rights.get("credit"),
        "description": artwork.description(language),
        "colors": [c["hex"] for c in colors.get("dominant", [])],
        "warmth": colors.get("warmth"),  # -1 cool to 1 warm
        "brightness": colors.get("brightness"),  # 0 dark to 1 light
        "key": colors.get("key"),  # perceived lightness, 0 dark to 1 light
        "seasons": (data.get("tags") or {}).get("seasons", []),
        "weather": (data.get("tags") or {}).get("weather", []),
        "subjects": (data.get("tags") or {}).get("subjects", []),
        "region": (data.get("tags") or {}).get("region"),
        "styles": (data.get("tags") or {}).get("styles", []),
    }


def artwork_summary(artwork: Artwork) -> dict[str, Any]:
    """What the dashboard cards show of a work in a list."""
    colors = [c["hex"] for c in (artwork.data.get("colors") or {}).get("dominant", [])][:4]
    return {"id": artwork.id, "title": artwork.title, "artist": artwork.artist, "colors": colors}


def _list_thumbs(folder: Path) -> set[str]:
    return {path.stem for path in folder.glob("*.jpg")} if folder.exists() else set()


def _make_thumbnail(source: Path, folder: Path, artwork_id: str, width: int, keep: int) -> set[str] | None:
    """Write a small copy of ``source`` and drop the oldest copies beyond ``keep``; return the ids kept."""
    from PIL import Image  # noqa: PLC0415  (Pillow ships with Home Assistant; imported only when needed)

    if not source.exists():
        return None
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{artwork_id}.jpg"
    temporary = target.with_suffix(".part")
    with Image.open(source) as image:
        image.thumbnail((width, width))
        image.convert("RGB").save(temporary, "JPEG", quality=82, optimize=True)
    temporary.replace(target)
    return _prune_thumbs(folder, keep)


def _prune_thumbs(folder: Path, keep: int) -> set[str]:
    """Drop the oldest small copies beyond ``keep``; return the ids kept."""
    files = sorted(folder.glob("*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in files[keep:]:
        path.unlink(missing_ok=True)
    return {path.stem for path in files[:keep]}


def _copy(source: Path, target: Path) -> None:
    """Copy a file, replacing ``target`` at once, so a reader never sees half of it."""
    target.parent.mkdir(parents=True, exist_ok=True)
    # A name of its own, as two copies can run at once (the image fetched at start-up and a change).
    handle, name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.stem}-", suffix=".part")
    os.close(handle)
    partial = Path(name)
    try:
        shutil.copyfile(source, partial)
        partial.replace(target)
    finally:
        partial.unlink(missing_ok=True)


def _prune_cache(folder: Path, keep: int, current: str | None) -> None:
    if not folder.exists():
        return
    files = sorted(folder.glob("*.jpg"), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in files[keep:]:
        if path.name != current:
            path.unlink(missing_ok=True)
