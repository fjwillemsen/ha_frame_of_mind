"""Constants for Frame of Mind."""

from __future__ import annotations

import datetime as dt
from typing import Final

DOMAIN: Final = "frame_of_mind"

CONF_TV: Final = "tv"
CONF_WEATHER: Final = "weather"
CONF_CATALOG_URL: Final = "catalog_url"
CONF_CHANGE_TIME: Final = "change_time"
CONF_FREEZING: Final = "freezing_threshold"
CONF_HOT: Final = "hot_threshold"

DEFAULT_CATALOG_URL: Final = "https://fjwillemsen.com/frame-of-mind"
DEFAULT_CHANGE_TIME: Final = "07:00:00"
DEFAULT_FREEZING: Final = 0.0
DEFAULT_HOT: Final = 25.0
DEFAULT_REPEAT_DAYS: Final = 60

SAMSUNG_DOMAIN: Final = "samsungtv_smart"

# The image of the work on screen, at a fixed address for other screens (a kiosk, a wall tablet),
# relative to the cache folder /config/www/frame_of_mind and as Home Assistant serves it.
CURRENT_FILE: Final = "current/painting.jpg"
CURRENT_URL: Final = f"/local/{DOMAIN}/{CURRENT_FILE}"

# How many of our own uploads to keep on the TV, and images to keep cached.
TV_KEEP: Final = 8
DELETE_TRIES: Final = 3  # tidies that try to delete an old upload before Frame of Mind gives up on it
CACHE_KEEP: Final = 24
# Small copies of shown works for the dashboard cards: how many, and how wide.
THUMB_KEEP: Final = 400  # about 40 kB each, so the whole catalogue fits
THUMB_WIDTH: Final = 480
RECENT_COUNT: Final = 12  # works listed in the Artwork sensor's `recent` attribute

CATALOG_REFRESH_HOURS: Final = 24
FORECAST_INTERVAL: Final = dt.timedelta(hours=1)  # keeps the candidates sensor current
RETRY_INTERVAL: Final = dt.timedelta(minutes=15)
STORAGE_VERSION: Final = 1
CARD_URL: Final = "/frame_of_mind/frame-of-mind-card.js"  # served from the integration's frontend folder
PANEL_URL: Final = "frame-of-mind"  # the Frame of Mind page in the sidebar

# Devices that group the settings, linked to the main device.
GROUPS = ("occasions", "seasons", "weather")

# Mattes the TV draws around the painting. Only the styles that suit a 16:9 picture: panoramic,
# triptych, mix and squares are made for other shapes. "match_white" picks a white that suits the
# painting's warmth, "match_color" the colour closest to one of the painting's own colours.
MATTE_STYLES: Final = ("none", "modernthin", "modern", "modernwide", "flexible", "shadowbox")
MATTE_COLORS: Final = (
    "match_white",
    "match_color",
    "polar",
    "neutral",
    "antique",
    "warm",
    "sand",
    "black",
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

# The TV's matte colours as a screen shows them: measured on a 2022 Frame, with the camera's colour cast
# taken out and checked by eye next to the mattes.
MATTE_HEX: Final = {
    "polar": "#f3f2ed",
    "neutral": "#b0b1b9",
    "antique": "#dfd5d5",
    "warm": "#f0eadf",
    "sand": "#d1ae9b",
    "black": "#302d35",
    "seafoam": "#748497",
    "sage": "#9da794",
    "burgandy": "#6a2430",
    "navy": "#1f2c4b",
    "apricot": "#efb464",
    "byzantine": "#7c3e69",
    "lavender": "#dcbcdb",
    "redorange": "#d1532f",
    "skyblue": "#8db7da",
    "turquoise": "#3ea2a5",
}

# Fired each time a new work is shown, for automations; device triggers listen to it too.
EVENT_ARTWORK_CHANGED: Final = "frame_of_mind_artwork_changed"  # a work is chosen, before the TV has it
EVENT_ARTWORK_DISPLAYED: Final = "frame_of_mind_artwork_displayed"  # it is on the TV and in CURRENT_FILE
