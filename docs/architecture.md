# Architecture

Frame of Mind has three parts:

1. **The catalogue** (`catalog/`): one YAML file per artwork, validated against
   `catalog/schema/artwork.schema.json`.
2. **The image library**: 3840×2160 JPEGs named `<id>.jpg`, published on a
   public bucket together with a generated `catalog.json` index. They are not
   tracked in git.
3. **The integration** (`custom_components/frame_of_mind/`): a Home
   Assistant integration installed through the Marketplace that picks the day's work,
   uploads it to the TV and exposes controls.

```
catalog/artworks/*.yaml ──fom publish──▶ bucket: catalog.json + images/<id>.jpg + thumbs/<id>.jpg
                                              │
                                              ▼
                          Home Assistant: frame_of_mind
                    (choose work ─▶ cache image ─▶ upload ─▶ select on TV)
```

## Talking to the TV

The integration does not talk to the TV directly. It calls the Art Mode
services of the [SamsungTV Smart and Art Mode](https://github.com/TheFab21/ha-samsungtv-smart) integration (`art_upload`, `art_select_image`,
`art_delete`, `art_available`, `art_change_matte`), which work over the TV's
local WebSocket API. Frame of Mind keeps a small number of its own uploads on
the TV and removes older ones, and it never touches photos you uploaded yourself.

## Choosing the day's work

Each day at a set time (and on *Next*), the integration builds a pool of
candidates and draws one from it, weighted by how well each work fits.

### Settings

| Setting | Values | Default |
|---|---|---|
| Season mode | on / off | on |
| Weather mode | on / off | on |
| Each season (spring, summer, autumn, winter) | Auto / Always / Never | Auto |
| Each weather type | Auto / Always / Never | Auto |
| Freezing threshold | °C | 0 |
| Hot threshold | °C | 25 |
| Do not repeat within | days | 60 |

The weather types are: sunny, calm, wind, storm, rain, fog, snow, freezing,
hot and clear night.

### Rules

1. **Never always wins.** A work tagged with a season or weather type set to
   *Never* is not chosen, whatever else applies. Nor is a hidden work, a work
   with nudity, violence, a religious subject or mythology unless it is allowed, a work with any subject whose
   switch is off, a work from a region that is switched off, a print with prints switched off, a work whose styles are all switched off, or a work whose tier is outside the *Selection* setting.
2. **Occasions take over.** On an occasion that is switched on, the pool holds
   only that occasion's works. With season mode on, the season narrows them:
   works tagged with another season are left out, so a snowy Christmas scene
   stays out of a southern-hemisphere summer, unless none of the occasion's
   works fits the season. The weather rules are skipped.
   On those days, *Show nudity on occasions* and *Show violence on occasions*
   allow such content in occasion works, in addition to the general switches.
   On every other day, occasion works are left out. If an occasion has no
   allowed works, it is a normal day.
3. **Season sets the pool.** With season mode on, the pool holds works tagged
   with the current season, works with no season tag (they suit any time of
   year), and works tagged with a season set to *Always*. With season mode off,
   every work is in the pool.
4. **Weather adjusts the odds.** With weather mode on, today's forecast is turned
   into weather types. Works tagged with a matching type are much more likely to
   be chosen; works whose tags contradict the forecast (snow on a hot day) are
   left out; untagged works keep their normal chance. A weather type set to
   *Always* is treated as if it were always forecast. Works marked *topical*
   (a rainy street, say) are only chosen when one of their weather types is
   forecast or set to *Always*. Weather never empties the pool: if nothing is
   left, the rule is dropped for that day. With weather mode off, none of this
   applies and topical works are treated like any other.
5. **No repeats.** Works shown within the repeat window are left out. If that
   would empty the pool, the oldest shown work is allowed back.
6. **Hand-picked works win.** A work you choose manually is shown until the
   next daily change.

Tiers and weights: within the pool, a tier S work (the catalogue's top picks,
and your favourites) has weight 2, tier A 1, tier B 0.5 and tier C 0.25, multiplied by 5 when the work matches the forecast and by 3 when it
is in the preferred *Palette*. *Warm* and *Cool* are the warmest and coolest
quarter of the catalogue by `warmth`; *Light* the quarter with the lightest
`shadows`, so pictures without heavy shadows; *Dark* the 15% with the lowest
`key`, the perceived lightness of the middle tones and brightest passages, so
nocturnes and candlelit scenes rather than vivid pictures that merely have deep
shadows. `fom analyze` records all three. The palette never leaves a work out. *Selection*
sets which tiers take part: *Curated* (S and A), *Broad* (S, A and B, the
default) or *Everything* (every tier).

Occasions and their days:

| Occasion | Day |
|---|---|
| Christmas | 24–26 December |
| Easter | Good Friday to Easter Monday |
| New Year's Eve | 31 December |
| King's Day | 27 April, or 26 April when the 27th is a Sunday |
| Fourth of July | 4 July |
| Bastille Day | 14 July |
| Armistice Day | 11 November |
| WWII remembrance | 4 and 5 May in the Netherlands (Remembrance and Liberation Day); 8 May (VE Day) elsewhere |

Seasons are meteorological (spring is March to May in the northern
hemisphere), and the hemisphere follows Home Assistant's location.

### From forecast to weather types

The forecast for today (or for the coming hours, when the change happens in the
evening) is mapped as follows:

| Forecast | Weather type |
|---|---|
| condition `sunny` | sunny |
| condition `clear-night` | clear night |
| condition `rainy`, `pouring` | rain |
| condition `snowy`, `snowy-rainy` | snow |
| condition `lightning`, `lightning-rainy` | storm |
| condition `fog` | fog |
| condition `windy`, `windy-variant`, or wind ≥ 39 km/h | wind |
| wind ≤ 11 km/h and no precipitation | calm |
| minimum temperature ≤ freezing threshold | freezing |
| maximum temperature ≥ hot threshold | hot |

## Controls in Home Assistant

| Entity | What it does |
|---|---|
| Sensor *Artwork* | The title of the work on screen. Attributes hold the artist, date, collection, credit, description, colours, tags, the forecast used and why the work was chosen. Its picture is the work itself. |
| Sensors *Artist*, *Description* | The artist (with life dates as attributes) and a short description of the work on screen, for dashboards. |
| Repair issue *Few artworks left to choose from* | Shown under Settings → Repairs when the settings allow fewer works on ordinary days than the repeat window has days (and never fewer than 20), so works would come back sooner than the window says. It lists how many works are left and how to widen the choice, and goes away by itself once the settings allow enough. It can be ignored in the Repairs panel; it then stays hidden, also after a restart, until the settings allow enough works and later become too restrictive again. |
| Dashboard card *Frame of Mind* | `custom:frame-of-mind-card`, served from `frontend/` and loaded in every dashboard by the integration. Shows the Artwork sensor's picture and attributes as a museum-style label. |
| Sidebar page *Frame of Mind* | `frame-of-mind-panel`, in the same file as the cards and registered with `panel_custom` as the integration's own page, so Settings → Devices & services links to it. It shows the four cards for each Frame of Mind entry, with Home Assistant's tile cards for *Next artwork* and *Never show this* below the painting, and the *Artwork* select below the recently shown works. The settings card needs Home Assistant's card helpers, which the page loads itself when no dashboard has been opened yet. |
| Dashboard cards *recently shown*, *up next*, *settings*, *collection* | `custom:frame-of-mind-recent-card` reads the Artwork sensor's `recent` attribute (the last 12 works shown, newest first, with the day each was last shown and whether it is a favourite); its stars call `frame_of_mind.favorite` and `unfavorite` with the sensor's `config_entry_id`. `custom:frame-of-mind-up-next-card` reads the Candidates sensor of the same entry. `custom:frame-of-mind-settings-card` finds the entry's settings on its main device and the devices linked to it, and shows them in a standard entities card under General, Styles, Occasions, Seasons and Weather. `custom:frame-of-mind-collection-card` reads the Collection sensor of the same entry. The integration fetches the catalogue's small copies of the recent works and of every work the next change could choose into `/config/www/frame_of_mind/thumbs/`, keeping up to 400. For a work the catalogue has no small copy of, it makes one from the full image once that work is shown. |
| Sensor *Candidates* | How many works the next change would be drawn from. That is the next daily change: today's until it has happened, then tomorrow's, with that day's occasion, season and forecast (today's forecast when the weather entity has none for that day); with *Daily change* off, a choice now. The `day` attribute is that day. The `works` attribute lists each with its title, artist and chance in percent (most likely first); `rules` says which rules shaped the pool; `everyday_works` is how many works the settings allow on ordinary days, whatever the season, weather or history. It uses the same rules as the change itself, and is updated when settings or the catalogue change, after each change, and hourly with the forecast. The list is not stored in the recorder. |
| Sensor *Collection* (diagnostic) | How many works the settings allow on an ordinary day: not hidden, in the selection, of an allowed subject, region and kind, and allowed by the content switches, without occasion works. The attributes break that down by `tiers`, `regions`, `subjects`, `media` and `styles`, with `no_style` for the works without one; `seasons` gives how many works an ordinary day in each season draws from; with *Weather mode* on, `weather` gives for each weather type how many works a day in the current `season` with that forecast leaves (`left`) and how many of those match it (`matching`), next to `no_weather` without a forecast; `occasions` gives how many works each occasion that is on has. `minimum` is the number below which works come back before `repeat_days`. It uses the same rules as the choice, without the history, and is updated with the Candidates sensor. Only the state is stored in the recorder. |
| Button *Next artwork* | Choose another work now, by the same rules. |
| Button *Never show this artwork* | Leave the work on screen out from now on, and move on. |
| Button *Allow recently shown works again* | Let the works shown lately be chosen again without waiting for *Do not repeat within*. They stay in the recently shown list; the work on screen is not chosen again at once, and a work counts as recent again once it is shown again. |
| Button *Allow hidden works again* | Let every work left out with *Never show this artwork* be chosen again. |
| Select *Artwork* | Show a work of your choice until the next daily change. |
| Switch *Daily change* | Pause or resume the daily change. |
| Time *Daily change at* | When the daily change happens. The same setting as *Daily change at* in the integration's options, where it is kept; changing it here applies at once, without reloading the integration. |
| Switches *Season mode*, *Weather mode* | Turn either mode on or off. |
| Switches *Show nudity*, *Show violence* | Off by default. Allow works marked with nudity or violence to be chosen. A work you pick by hand is always shown. |
| Select *Palette* | *Any* (the default), *Warm*, *Cool*, *Light* or *Dark*. Works in that palette are three times as likely to be chosen; none are left out. |
| Selects *Matte* and *Matte colour* | The matte the TV draws around the painting: *None* (the default), *Modern thin*, *Modern*, *Modern wide*, *Flexible* or *Shadowbox*, in one of the TV's 16 colours or matched to each painting. *Match the painting: a white* (the default) picks polar white for cool paintings, warm for warm ones and neutral between, by the catalogue's `warmth`. *Match the painting: a colour* looks at the coloured mattes (sand, seafoam, sage, burgundy, navy, apricot, byzantine, lavender, red-orange, sky blue and turquoise) within CIE76 ΔE 20 in CIELAB of one of the painting's dominant colours that covers at least 8% of it, and picks the one with the highest CIELAB chroma minus 1.5 times its ΔE, so a clear colour in the painting wins over the muted mattes close to many paintings' mid-tones, and among those the closer one counts; when none is that close it falls back to the white. The matte colours are measured on a 2022 Frame. In the catalogue that gives sage for about a third of the works, sand for about three in ten, a brighter colour for about three in ten, seafoam for about one in sixteen, and a white for about one in seventeen. A new matte is passed with each upload; a work the TV already has, and the one on screen when the setting changes, get it through `samsungtv_smart.art_change_matte` without waking the TV. The TV keeps drawing the old frame until the work is selected again, so a work the TV already has gets its matte before `art_select_image`, and the one on screen is selected again a second after the change. A change the TV skips (outside Art Mode) or fails is not recorded, so it is tried again when the work is shown next. |
| Switch *Whole painting (Flexible or Shadowbox matte)* | Off by default. On, a work with one of those mattes is shown whole inside it, instead of cropped to 16:9: the catalogue's `image_full`, fetched from `images_full/`, shrunk to fit 3840 by 2160 and kept in `www/frame_of_mind/whole/`. Only with the Flexible or Shadowbox matte, as the Modern mattes have a fixed opening that the TV fills by cropping, and only works no wider than 16:9 (`Artwork.can_show_whole`), because a 2022 Frame failed with error 40000 on a 2.5:1 painting with a matte; wider works, works without a whole painting, and every work without a matte are shown cropped, as without a matte the TV crops any picture to fill the screen. The whole painting and the crop are separate uploads on the TV, keyed `<id>@whole` and `<id>`; turning the switch or the matte on or off shows the other one. See docs/catalog.md. |
| Select *Selection* | *Curated* (tiers S and A), *Broad* (S, A and B; the default) or *Everything* (every tier). S works are chosen twice as often as A, B and C works less often. |
| Switch *Favourite* | Whether the work on screen is one of your favourites. The catalogue's tier S works start as favourites. Turn it on to add a work: a favourite is chosen as a tier S work. Turn it off for a tier S work and it is chosen as tier A. Your choices are kept by the integration, so a new catalogue or release does not undo them. Hiding a work removes it from the favourites. |
| Switches *Show nature*, *Show cityscapes*, *Show still lifes*, *Show people in the foreground*, *Show animals* | On by default. A work with any subject switched off is left out, on occasions too. |
| Switches *Show European works*, *Show works from the Americas*, *Show East Asian works*, *Show works from elsewhere* | On by default. A work from a region switched off is left out, on occasions too. The region comes from the catalogue's `tags.region`; a work without one, from an older catalogue, is always allowed. |
| Switch *Show prints* | On by default. Off, works with `medium: print` are left out. |
| Switches *Show Renaissance and earlier*, *Show Baroque*, *Show Rococo*, *Show Neoclassicism*, *Show Romanticism*, *Show Realism*, *Show Impressionism*, *Show Post-Impressionism*, *Show modern art*, *Show abstract art* | On by default, one for each style the catalogue has works in. A work is left out, on occasions too, when all of its `tags.styles` are switched off; a work without a style, such as an East Asian work, is always allowed. `frame_of_mind.set_styles` sets them all at once. *Show abstract art* from 0.5.0b1 became one of them, and keeps its setting. |
| Switches *Show religious works*, *Show mythology* | Religious works are off by default, mythology on. Like the nudity and violence switches, they hold back works marked with that content. |
| Switch *Show religious works on occasions* | On by default. On an occasion, allow religious works for that occasion, such as a nativity at Christmas. |
| Switches *Christmas*, *Easter*, *New Year's Eve*, *King's Day (Netherlands)*, *Fourth of July (United States)*, *Bastille Day (France)*, *Armistice Day*, *WWII remembrance* | Show the occasion's works on its day. Christmas and New Year's Eve are on by default everywhere, Easter nowhere; the others only when Home Assistant's country is one that marks the day: King's Day in NL, the Fourth of July in the US, Bastille Day in FR, Armistice Day in AU, BE, CA, FR, GB and NZ, WWII remembrance in BE, FR, GB and NL. |
| Switches *Show nudity on occasions*, *Show violence on occasions* | Off by default. On an occasion, allow such content in that occasion's works, such as *Liberty Leading the People* on Bastille Day. |
| Selects *Spring*, *Summer*, *Autumn*, *Winter* and one per weather type | Auto, Always or Never for each season and weather type. |
| Number *Do not repeat within* | Days before a work may come back. |

The settings for occasions, seasons and weather sit on three devices of their
own, *Frame of Mind occasions*, *Frame of Mind seasons* and *Frame of Mind
weather*, linked to the main device. Home Assistant lists all of a device's
settings in one list, and with some 45 settings that list was hard to read.
The main device keeps the general settings: the daily change, selection,
palette, subjects, content and repeat window.

`frame_of_mind.next` chooses and shows a work by the same rules as the daily
change, narrowed for that one choice without touching the settings: `palette`
replaces the *Palette* setting, `palette_only` leaves out the works outside it
(`Settings.palette_only`), and `subjects` keeps only works with one of these
subjects, whatever the subject switches say (`Settings.only_subjects`), and
`styles` likewise keeps only works in one of these styles
(`Settings.only_styles`). A
narrowed copy of the settings goes to `choose`; nothing of it is stored. When
nothing is left, the action fails and the painting stays. A work chosen in
advance still wins. It returns the chosen work's id, title, artist, colours
and reason. `frame_of_mind.candidates` returns, without showing anything, the
works `frame_of_mind.next` would choose from now, with the same narrowing. It
can differ from the *Candidates* sensor, which looks ahead to the next daily
change.

Each new work fires `frame_of_mind_artwork_changed` with the entry id, the
work's id, title, artist and colours, the reason, `manual`, the matte and the
previous work's id, after the state is saved and before the TV gets it. Once
the TV has it, after the upload or the select, or when a TV that was off
comes back, and `current/painting.jpg` holds its image, the work fires
`frame_of_mind_artwork_displayed` with the entry id, its id, title, artist,
colours, matte, `whole` and `image`, the fixed address. Without a TV it fires
once the image is cached and copied. It also fires when the TV gets a
different picture of the same work, such as the whole painting after a
change of matte. The main device offers both as device triggers, *New artwork
chosen* and *New artwork on screen* (`device_trigger.py`, an event trigger on
each event for the device's entry).
`frame_of_mind.current` returns `FrameManager.current_details()`: the
catalogue's details of the work on screen (`artwork_details`, which the
Artwork sensor's attributes use too), with its picture, favourite, tier,
matte, date shown, reason and whether the TV is still to get it.

`matte` and `matte_color` on `next` and `show` give that work a matte of its
own, kept as `matte_override` with the work's id; either one left out comes
from the settings. It lasts until another work is shown or the *Matte* or
*Matte colour* setting changes.

Actions do the same from scripts: `frame_of_mind.show`, `frame_of_mind.hide`,
`frame_of_mind.unhide`, `frame_of_mind.favorite`, `frame_of_mind.unfavorite`
and `frame_of_mind.show_next` each take an `artwork_id`;
`frame_of_mind.clear_next` takes none. `show_next` sets the work the next
change shows instead of choosing one by the rules: the daily change or
*Next artwork*, whichever comes first. The Artwork sensor's `next` attribute
holds that work, and the *up next* card shows it at the top. In the *up next*
and *recently shown* cards, tapping a work offers to show it now or next, or never; a work left out
offers to be allowed again instead.

The blueprint in `blueprints/automation/frame_of_mind/` sends a notification
with the title and description of each new work, with *Skip* and *Never show
again* buttons.

The daily change time, weather entity, catalogue address and the freezing and
hot thresholds are set in the integration's options; the daily change time is
also the *Daily change at* setting.

## Images and the TV

Images are fetched from the catalogue when a work is first shown and kept in
`/config/www/frame_of_mind/`, checked against the `sha256` in the catalogue;
the most recent 24 are kept. Each is uploaded to the TV without a matte and
shown. Frame of Mind remembers the TV's content id for its last 8 uploads, so
a work shown again is selected rather than uploaded again, and deletes older
uploads of its own. It never deletes anything it did not upload.

If the TV is unreachable at the daily change, the work is chosen anyway and
shown as soon as the TV comes back.

After each work is shown, its image is also copied to
`/config/www/frame_of_mind/current/painting.jpg`, served at the fixed address
`/local/frame_of_mind/current/painting.jpg` for other screens. Without a TV
(the TV is optional during setup), that is all that happens: the work counts
as shown once its image is cached and copied, and nothing is uploaded. The
matte settings then only change how the dashboard card draws it. Setup asks
before going on without a TV, since an empty TV is more often a slip than a
choice.

The TV can be added, changed or removed in the options; an entry's unique id
follows it, so each TV still has one entry. After a change, the uploads
Frame of Mind remembers are forgotten, never deleted, since their content ids
belong to the old TV and may name someone's own art on the new one, and the
work on screen is put on the new TV.

When the TV does not delete one of our old uploads, it stays on the list and
the next tidy tries again; after 3 failed tries it is left alone, as it may
have been deleted on the TV already. A work shown again becomes the newest
upload, so it is the last to be tidied away.

The catalogue index is refreshed once a day, so new works appear without
updating the integration.

The integration does not trust the catalogue host to keep to the schema. Before
any value from `catalog.json` names a file, each entry is checked against the
schema's patterns: its id, the file names of its image, small copy and whole
painting, and their checksums. An entry that does not match is left out with a
warning, so no name in the catalogue can point outside
`/config/www/frame_of_mind/`. Every file is also checked to be a JPEG before it
is saved, and a path that would end up outside its folder is refused.

## Publishing

`fom publish` builds `catalog.json` from `catalog/artworks` (never from
`catalog/pending`) and uploads it with any new or changed images to a
Cloudflare R2 bucket. `fom publish --folder <path>` writes the same to a
local folder instead; with `--include-pending` that folder also holds the
pending works, for private use.

Each image also gets a small copy, 480 pixels wide, in `thumbs/`, made by
`fom publish` in `library/thumbs/` whenever the image is new or changed and
listed in `catalog.json` as `image.thumb` with its checksum. The dashboard
cards show these instead of the full images.
