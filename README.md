<!-- One logo on its own light panel, legible on a light or a dark page. A <picture> with a dark version
     depends on the system's mode, which viewers such as the Home Assistant Marketplace do not follow. -->
<p align="center">
  <img alt="Frame of Mind" src="docs/brand/logo-panel@2x.png" width="460">
</p>

# Frame of Mind

A Home Assistant integration that puts a new public-domain painting on a
Samsung The Frame TV every day, chosen to suit the season and the weather.

> **Status:** early release (0.x). It works day to day, but entities, settings and behavior may change between versions.
> Check the [changelog](CHANGELOG.md) before updating, and please [report problems](https://github.com/fjwillemsen/ha_frame_of_mind/issues).

## What it does

- **A painting a day.** Each morning Frame of Mind picks a work from a curated
  catalogue of nearly 700 4K (3840×2160) public-domain paintings, prints and
  drawings, and shows it in Art Mode.
- **Season and weather aware.** Skaters on the ice when it freezes, blossom in
  spring, a stormy sky when a storm is forecast. Both modes can be switched off,
  and every season and weather type can be set to *Auto*, *Always* or *Never*.
- **Occasions.** A fitting work on Christmas, Easter, New Year's Eve, King's
  Day, the Fourth of July, Bastille Day, Armistice Day and WWII remembrance,
  each with its own switch.
- **Your taste.** Switch subjects on or off (nature, cityscapes, still lifes,
  people, animals), regions (Europe, the Americas, East Asia, elsewhere),
  prints, and art styles (from the Renaissance and Baroque to Impressionism and
  modern art) too, choose whether to see religious works and mythology, prefer a warm,
  cool, light or dark palette, and choose between the curated core of the
  catalogue or a broader selection.
- **A matte, if you like.** By default the painting fills the screen. Choose a
  matte (modern thin, modern, modern wide, flexible or shadowbox) and a
  colour, or let Frame of Mind match the colour to each painting. A manually
  calibrated preview shows what to expect. With the Flexible or Shadowbox
  matte, it can show the whole painting inside it instead of a 16:9 crop.
- **You stay in charge.** Skip today's work, pick one by hand, star your
  favourites so they come back more often, or pause the rotation.
  A *Candidates* sensor lists the works the next change would choose from, with
  each one's chance, so you can see what your settings do, and the *collection*
  card shows how many works they leave for each season and weather type.
- **Automate it your way.** Automations can choose a painting with a palette,
  subjects and matte of their own, without touching your settings: a work with
  a matte in the morning and a dark one without in the evening, for example.
  See [Automations](#automations).
- **Know what you're looking at.** Each work comes with its title, artist, date
  and a short description, exposed as sensor attributes and in an optional
  morning notification.
- **Local.** The TV is controlled over your local network. No Samsung Art Store
  subscription and no SmartThings cloud are needed. Images are downloaded once
  and cached in Home Assistant.
- **Family friendly by default.** Works that show nudity or violence are marked
  in the catalogue and left out unless you turn on *Show nudity* or
  *Show violence*. Religious works are left out unless you turn on
  *Show religious works*.
- **One page for it all.** A Frame of Mind page in the sidebar shows the
  painting on screen, the works shown lately, the works up next with their
  chances, and every setting.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/page-dark.jpg">
  <img alt="The Frame of Mind page: Hokusai's Great Wave in a flexible white matte with its label, the works up next and the recently shown works below it, and the settings beside it" src="docs/screenshots/page-light.jpg">
</picture>

## Requirements

- Home Assistant 2026.12 or later
- A Samsung The Frame TV, controlled by the
  [SamsungTV Smart and Art Mode](https://github.com/TheFab21/ha-samsungtv-smart)
  integration (`samsungtv_smart`, installed through the Marketplace), which provides the
  Art Mode services. Frame of Mind is tested with version 9.20.4 of that
  integration and a 2022 The Frame (QE55LS03B). Without a Frame, it can show
  the paintings on other screens instead: see
  [Beyond the Frame](#beyond-the-frame).
- A weather entity with a daily forecast, for weather mode

## Installation

[![Open in the Marketplace](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=fjwillemsen&repository=ha_frame_of_mind&category=integration)
[![Set up Frame of Mind](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=frame_of_mind)

1. Click the first button to open Frame of Mind in your Home Assistant's
   Marketplace, and install it. Or go to **Settings → Marketplace**, choose
   **Add from link** and paste `https://github.com/fjwillemsen/ha_frame_of_mind`.
   (Before Home Assistant 2026.11, the Marketplace was the separate HACS add-on.)
2. Set it up when asked, or click the second button, or go to
   **Settings → Devices & services → Add integration → Frame of Mind**.
3. Choose your Frame TV, a weather entity with a daily forecast and the time
   of the daily change. The catalogue address is filled in for you. Leave the
   TV empty to use Frame of Mind without one; setup asks to be sure. You can
   add, change or remove the TV later in the integration's options.

To get a notification with each new work, import the blueprint:

[![Import blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Ffjwillemsen%2Fha_frame_of_mind%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fframe_of_mind%2Fdaily_notification.yaml)

See [docs/architecture.md](docs/architecture.md#controls-in-home-assistant)
for the entities it creates.

## Dashboard cards

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/card-dark.jpg">
  <img alt="The Frame of Mind dashboard card showing Hokusai's Great Wave in a flexible white matte, with its palette, title, artist, date and description beside it" src="docs/screenshots/card-light.jpg">
</picture>

*The card with* `layout: side` *and* `frame: modern`*. You see its light or dark version to match your own theme.*

Frame of Mind brings its own dashboard card, loaded automatically with the
integration. Edit a dashboard, choose **Add card** and pick **Frame of Mind**,
or add it in YAML:

```yaml
type: custom:frame-of-mind-card
entity: sensor.frame_of_mind_artwork
layout: stacked         # or side: the picture beside the label
frame: none             # or modern (black frame, white mat) or classical (gilded)
show_description: true
show_palette: true      # a strip of the painting's main colours
show_credit: false      # the collection and credit line
show_favorite: true     # a star to add the work to your favourites
```

It shows the painting, optionally hung in a modern or a classical frame, with a museum-style label: title, artist and life dates,
date and medium, and the description. Tap the picture for the sensor's details,
or the star to make the work a favourite: favourites are chosen twice as often.

Frame of Mind also adds its own page to the sidebar, with the painting on
screen and buttons to skip, hide or pick a work, the recently shown works, the works up next, all settings and the collection. It is
also the page Settings → Devices & services opens for the integration. Each
user can hide it from the sidebar in their profile.

Four more cards come with it, also in the card picker:

```yaml
# The works shown lately, newest first, as small pictures with the day each was shown.
type: custom:frame-of-mind-recent-card
entity: sensor.frame_of_mind_artwork
count: 6                # up to 12
show_favorite: true     # a star on each work to add it to your favourites

# The works most likely to be chosen at the next change, with their chances.
type: custom:frame-of-mind-up-next-card
entity: sensor.frame_of_mind_artwork
count: 5
show_rules: false       # the rules that shape the choice, such as the season

# Every setting in one card, under General, Occasions, Seasons and Weather.
type: custom:frame-of-mind-settings-card
entity: sensor.frame_of_mind_artwork
groups: [general, styles, occasions, seasons, weather]  # leave out the groups you don't need

# How many works your settings leave: on an ordinary day, in each season, with
# each forecast and on each occasion, with a warning when works would come back
# before the repeat window is over.
type: custom:frame-of-mind-collection-card
entity: sensor.frame_of_mind_artwork
show_breakdown: true    # the works by tier, region, subject and kind
```

The cards show small copies of the paintings, published with the catalogue
and kept by the integration in `/config/www/frame_of_mind/thumbs/`, so the
full images are never loaded on the dashboard. While a copy is not there yet,
the work appears as its main colours.

Tap a work in *up next* or *recently shown* to show it now, or at the next
change instead of a work chosen by the rules. *Up next* can expand to list
every work the next change could choose.

## Automations

Frame of Mind's actions let automations choose the painting their own way.
`frame_of_mind.next` chooses and shows a new work by the usual rules, narrowed
for that one choice: the settings stay as they are, so the next daily change
or *Next artwork* follows them again.

| Field | What it does |
| --- | --- |
| `palette` | Prefer `warm`, `cool`, `light` or `dark` works, instead of the *Palette* setting. |
| `palette_only` | With `true`, choose only works in that palette. |
| `subjects` | Choose only works with one of these subjects: `nature`, `cityscape`, `still_life`, `people`, `animals`. |
| `styles` | Choose only works in one of these art styles, instead of following the style switches: `renaissance`, `baroque`, `rococo`, `neoclassicism`, `romanticism`, `realism`, `impressionism`, `post_impressionism`, `modern`, `abstract`. |
| `matte`, `matte_color` | A matte for this work only, such as `none`, or `modernthin` with `match_color`. |

The action returns the work it chose, so the automation can use it:

```yaml
# A painting with a matte in the morning, a dark one without a matte in the evening.
automation:
  - alias: Frame of Mind morning
    triggers:
      - trigger: time
        at: "07:00:00"
    actions:
      - action: frame_of_mind.next
        data:
          matte: modernthin
          matte_color: match_color
  - alias: Frame of Mind evening
    triggers:
      - trigger: sun
        event: sunset
    actions:
      - action: frame_of_mind.next
        data:
          palette: dark
          palette_only: true
          matte: none
        response_variable: chosen
      - action: notify.notify
        data:
          message: "Tonight: {{ chosen.title }} by {{ chosen.artist }}"
```

When automations choose the works, turn *Daily change* off so it does not
change the painting in between; the actions keep working. A work chosen with
*Show next* or tapped in *up next* is still the one `next` shows.

To act when a new work appears, use the *New artwork chosen* trigger of the
Frame of Mind device in the automation editor, or the
`frame_of_mind_artwork_changed` event, which carries the work's `id`,
`title`, `artist`, `colors`, `matte`, `reason` and `previous_id`, and whether
it was chosen by hand (`manual`). Both fire for every new work: the daily
change, *Next artwork*, a work picked by hand and the actions.

They fire as soon as the work is chosen, before the TV has it. To act once
it is on the TV, use *New artwork on screen* or the
`frame_of_mind_artwork_displayed` event instead. It fires after the upload,
or when a TV that was off comes back and gets the work, and by then
`/local/frame_of_mind/current/painting.jpg` holds the new image. It carries
the work's `id`, `title`, `artist`, `colors`, `matte`, whether the whole
painting is shown (`whole`) and the image's address (`image`). Without a TV
it fires once the image is ready.

```yaml
triggers:
  - trigger: event
    event_type: frame_of_mind_artwork_changed
actions:
  - action: notify.notify
    data:
      message: "Now showing {{ trigger.event.data.title }} by {{ trigger.event.data.artist }}"
```

`frame_of_mind.current` returns everything about the work on screen: title,
artist, date, medium, collection, description, colours with their warmth and
lightness, seasons, weather, subjects, styles, matte, and why and when it was shown.
The same is in the Artwork sensor's attributes.

`frame_of_mind.set_styles` switches on only the styles you list and the
others off, as the style switches do; an empty list switches every style back
on. It returns the styles that are on.

`frame_of_mind.candidates` takes the same `palette`, `palette_only`,
`subjects` and `styles` and returns the works such a choice would be drawn from, with each
one's chance, without showing anything. `frame_of_mind.show` shows a work of
your choice, also with `matte` and `matte_color`. The other actions are
`show_next`, `clear_next`, `hide`, `unhide`, `favorite` and `unfavorite`;
every setting is an entity, which automations can change too.

## Beyond the Frame

The daily choice works for any screen, with or without a Frame TV. Without a
TV, leave it empty during setup: Frame of Mind then chooses, caches and
publishes each work, and uploads nothing.

- `/local/frame_of_mind/current/painting.jpg` always holds the painting on
  screen, at up to 3840 by 2160, as the TV gets it. Its address never changes,
  so a kiosk screensaver (such as Fully Kiosk Browser's) or a wall panel can
  point to it once. Like everything under `/local/`, it is served without
  signing in. With more than one Frame of Mind entry, it holds the latest
  change.
- The Artwork sensor's picture is the same image at an address of its own for
  each work, and its attributes hold everything about the work, as
  `frame_of_mind.current` returns it.
- The *New artwork on screen* trigger and the
  `frame_of_mind_artwork_displayed` event fire once
  `current/painting.jpg` holds a new image, for anything that should follow
  it. *New artwork chosen* and `frame_of_mind_artwork_changed` fire earlier,
  when the work is chosen.

Built something on Frame of Mind, such as an overlay or another screen?
Share it in the [discussions](https://github.com/fjwillemsen/ha_frame_of_mind/discussions),
so others can use it too.

## The catalogue

The catalogue holds 697 works, most of them from the Cleveland Museum of Art
(437) and the National Gallery of Art in Washington (185), the rest from
museums such as the Metropolitan Museum of Art, the Musée d'Orsay, the Getty
and the Rijksmuseum. New works reach every installation without a new
release.

The catalogue lives in [`catalog/artworks`](catalog/artworks): one YAML file per
work, with its source, collection, licence and review status, its season and
weather tags, and its dominant colours. Every image is cropped to 16:9 at
3840×2160 so it fills the screen without a matte.

The images themselves are not in this repository. They are published on a
public bucket and downloaded by the integration as needed.

- [Catalogue format and tagging guide](docs/catalog.md)
- [Licensing and sources](docs/licensing.md)
- [Architecture and selection rules](docs/architecture.md)

## Development

```sh
uv venv && uv pip install -r requirements_test.txt
uv run pytest
```

## Releasing

1. Update `version` in `custom_components/frame_of_mind/manifest.json`.
2. In `CHANGELOG.md`, rename *Unreleased* to the new version and date, and
   start a new empty *Unreleased* section.
3. Commit and push, then create a GitHub release with the tag `v<version>`.
   The *Release* workflow checks that the tag, the manifest and the changelog
   agree, and runs all checks on the tagged code.

## Contributing art

Suggestions are very welcome, both single works and whole collections:

- **Suggest a work:** open an issue with the
  [artwork form](https://github.com/fjwillemsen/ha_frame_of_mind/issues/new?template=artwork_suggestion.yml).
  It asks for the title, artist, a link to a high-resolution public-domain image
  and the season or weather it shows.
- **Suggest a collection or archive:** if you know a museum collection, archive
  or other library of high-resolution public-domain art, open an issue with the
  [art source form](https://github.com/fjwillemsen/ha_frame_of_mind/issues/new?template=art_source.yml).
  Sources with an open licence and an API or bulk download are especially useful.

### Adding a work to the catalogue

The images themselves are not stored in this repository, so new works are
added by the maintainer from a suggestion. The steps, for reference:

1. Find a high-resolution, public-domain reproduction (museum open-access
   collections and Wikimedia Commons are good sources).
2. Crop it to 16:9 at 3840×2160 and save it as `library/images/<id>.jpg`.
3. Add `catalog/artworks/<id>.yaml` (see [docs/catalog.md](docs/catalog.md)).
   Check `catalog/rejected.yaml` first: the work may have been turned down before.
4. Run the tools from the repository root, then publish:

   ```sh
   uv run --project tools fom analyze <id>
   uv run --project tools fom validate --images
   uv run --env-file .env --project tools --extra publish fom publish
   ```

## Licence

The code is MIT licensed (see [LICENSE](LICENSE)). The catalogue metadata and
descriptions are dedicated to the public domain under CC0 1.0 (see
[catalog/LICENSE](catalog/LICENSE)). The artworks are in the public domain;
see [docs/licensing.md](docs/licensing.md) for the status of each reproduction.

Frame of Mind is not affiliated with Samsung. "The Frame" is a trademark of
Samsung Electronics.

## Thank you

Frame of Mind exists because museums and open projects share their work
freely.

**Collections**, for the high-resolution reproductions they make openly
available:

- The [National Gallery of Art](https://www.nga.gov/), Washington
- The [Rijksmuseum](https://www.rijksmuseum.nl/), Amsterdam
- The [Metropolitan Museum of Art](https://www.metmuseum.org/), New York
- The [Imperial War Museums](https://www.iwm.org.uk/), London
- [Google Arts & Culture](https://artsandculture.google.com/)
- The many other museums whose works appear in the catalogue; each work's
  entry names its collection

**Open projects and their volunteers**:

- [Wikimedia Commons](https://commons.wikimedia.org/) and
  [Wikidata](https://www.wikidata.org/), and everyone who uploads, describes and
  checks their reproductions, for many of the other works and for help in
  identifying them
- [SamsungTV Smart](https://github.com/TheFab21/ha-samsungtv-smart), the
  Home Assistant integration that makes Art Mode work
