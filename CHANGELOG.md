# Changelog

All notable changes to Frame of Mind are listed here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

This file covers the Home Assistant integration. Additions to the art
catalogue are published separately and reach every installation without a
new release.

## [Unreleased]

## [0.5.0] - 2027-01-02

The first stable release with the Cleveland collection, regions, prints and art
styles. It holds everything from 0.5.0b1, listed below in full; in short:

- 436 works from the Cleveland Museum of Art, as suggested in
  [#1](https://github.com/fjwillemsen/ha_frame_of_mind/issues/1), among them
  many Japanese, Chinese and Korean works, bringing the catalogue to 697 works.
- Switches for regions, prints, an *Animals* subject, and art styles from the
  Renaissance to modern art.
- A *Collection* sensor and card that show how many works your settings leave,
  per season, weather type and occasion.

### Added

- Art styles: a switch for each art movement the catalogue has works in, from
  *Show Renaissance and earlier* to *Show modern art*, under a new Styles group
  in the settings. A work is left out only when all of its styles are off, so
  works without one, such as the East Asian works, always stay. `next` and
  `candidates` take a `styles` field, and a `set_styles` action sets them all
  at once. Every Western work in the catalogue has its styles, and the
  collection card counts them. Based on the idea and code of Dan Baird in
  [#5](https://github.com/fjwillemsen/ha_frame_of_mind/pull/5).

### Changed

- *Show abstract art* is now one of the style switches, and keeps its setting.
  Like every style switch, it only appears once the catalogue has works in it.
- When the TV does not accept a work, the error now includes the reason
  SamsungTV Smart gives, such as a matte the TV does not have, so the cause
  shows without digging through its logs.
- The *Show prints* switch has a stamp as its icon, in place of a printer.

## [0.5.0b1] - 2027-01-02

### New in the catalogue

- 436 works from the Cleveland Museum of Art, as suggested in
  [#1](https://github.com/fjwillemsen/ha_frame_of_mind/issues/1), bringing the
  catalogue to 697 works. Besides European paintings, they add many East Asian
  works, among them Japanese and Chinese hanging scrolls, screens and woodblock
  prints, and more American painting. Each one was checked by eye for its crop,
  tags and content, and has a short description. Like every catalogue update,
  they reach existing installations without a new release.

### Added

- Switches for regions: *Show European works*, *Show works from the
  Americas*, *Show East Asian works* and *Show works from elsewhere*, all on by
  default, so you can leave out works by where their artist came from.
- A *Show prints* switch, for woodblock prints and etchings, and a *Show
  abstract art* switch, both on by default.
- An *Animals* subject with its own switch, for works where animals carry the
  picture, such as horses, cattle and birds.
- The artwork details now include the region and styles.
- A *Collection* sensor and a *Frame of Mind: collection* card, also on the
  Frame of Mind page, that show how many works your settings leave: on an
  ordinary day, by tier, region, subject and kind, in each season, with each
  forecast (and how many of those match it) and on each occasion. The card
  warns when works would come back before the repeat window is over.

## [0.4.1] - 2026-12-31

### Added

- A `frame_of_mind_artwork_displayed` event and a *New artwork on screen*
  device trigger, which fire once the TV has the new work and
  `current/painting.jpg` holds its image, so an automation no longer has to
  guess how long the upload takes. Without a TV they fire once the image is
  ready.

### Changed

- The device trigger for a chosen work is now called *New artwork chosen*,
  to tell it apart. It works as before.

## [0.4.0] - 2026-12-31

### Added

- Frame of Mind works without a Frame TV: leave the TV empty during setup, and
  it chooses, caches and publishes each work for other screens, such as a wall
  tablet's screensaver, without uploading anything. Setup asks to be sure, and
  explains that a Frame only appears once SamsungTV Smart is set up.
- The TV can be added, changed or removed in the integration's options. A new
  TV gets the work on screen; the uploads on the old one are left alone.
- `/local/frame_of_mind/current/painting.jpg` always holds the painting on
  screen, at a fixed address for kiosks and other screens.
- A *Beyond the Frame* section in the README, on using the daily choice
  elsewhere.

### Fixed

- An old upload the TV would not delete is tried again at the next tidy,
  instead of being forgotten and left on the TV. After 3 failed tries it is
  left alone.
- A work shown again becomes the newest upload on the TV, so it is not the
  first to be tidied away, and it no longer holds up tidying while on screen.

## [0.3.1] - 2026-12-30

### Security

- Catalogue entries are checked before any of their values names a file: an
  id, file name or checksum that does not match the catalogue's schema leaves
  the entry out, so a changed or compromised catalogue cannot write files
  outside `/config/www/frame_of_mind/`. Images and small copies must also be
  JPEGs before they are saved. Reported by a user.

### Fixed

- *Up next* now shows what the next daily change will choose from, with that
  day's occasion, season and forecast. After the day's change it looks ahead
  to tomorrow, so the evening before New Year's Eve it shows the New Year's
  Eve works, says *Tomorrow*, and names the occasion as the settings do. The
  Candidates sensor has a `day` attribute with that date.

### Changed

- On an occasion, the season now narrows its works too, so a snowy Christmas
  scene stays out of a southern-hemisphere summer. When none of the
  occasion's works fits the season, all of them are used, as before.

## [0.3.0] - 2026-12-29

The first stable release with mattes, whole paintings and actions for
automations. It holds everything from 0.3.0b1 to 0.3.0b6, listed below in
full; in short:

- *Matte* and *Matte colour* settings: the TV draws one of its mattes around
  the painting, in one of its 16 colours or a white or colour matched to the
  painting, and the artwork card shows the same matte.
- *Whole painting (Flexible or Shadowbox matte)*: with those mattes, the TV
  shows the whole painting instead of the 16:9 crop, for paintings no wider
  than the screen.
- Actions for automations: `frame_of_mind.next`, `candidates`, `current` and
  `unhide`, `matte` and `matte_color` on `show`, and a *New artwork shown*
  device trigger and `frame_of_mind_artwork_changed` event.
- *Never show* in the dialog for *up next* and *recently shown*, an *Allow
  hidden works again* button, and a *Daily change at* setting.

### Changed

- New README screenshots.

## [0.3.0b6] - 2026-12-29

### Changed

- *Whole painting with a matte* is now *Whole painting (Flexible or Shadowbox
  matte)*. In the settings card it has an info button that explains what it
  does, and it is dimmed while another matte is chosen; *Daily change at* is
  dimmed while *Daily change* is off.
- The dialog for a work in *up next* or *recently shown* has its buttons in
  two rows: *Show next* and *Show now* side by side, then *Never show*, now
  in red, and *Cancel*.

### Fixed

- When the whole painting cannot be fetched, the log says when the host
  answered with something other than an image, such as a page from a
  redirect, instead of only reporting a checksum mismatch. Turning the
  whole painting setting off and on again tries the whole paintings again.
- The whole painting is used only with the Flexible and Shadowbox mattes. The Modern mattes have a fixed opening that
  the TV fills by cropping the painting, so they keep getting the crop.
- With the whole painting, the artwork card keeps the screen's 16:9 beside
  the label too, instead of taking the painting's shape.

## [0.3.0b5] - 2026-12-29

### Added

- A *Whole painting with a matte* setting, off by default: with a matte, the
  TV shows the whole painting inside it instead of the 16:9 crop, as the
  artwork card does. Only paintings no wider than the screen; wider ones,
  and every painting without a matte, stay cropped. The whole paintings come
  with the catalogue and are sent to the TV at 4K.

## [0.3.0b4] - 2026-12-29

### Changed

- The matte colours the artwork card draws, and *Match the painting: a colour*
  matches against, are now measured on a Frame and checked by eye next to the
  real mattes, instead of estimated.
- *Match the painting: a colour* weighs how colourful each close matte is
  against how close it is, instead of taking the closest, so a clear blue or
  red in a painting gets its matte rather than the muted sage or sand that are
  close to many paintings, and sage, sand and seafoam share the rest.
- The artwork card draws the TV's matte as the TV does, measured on a Frame:
  the screen keeps its shape and the painting is cropped to the opening, each
  style has the TV's border width, and all but the shadowbox have the thin
  white bevel around the opening.

## [0.3.0b3] - 2026-12-29

### Fixed

- A new matte now shows on the TV. The TV kept drawing the old frame until the
  work was selected again, so Frame of Mind now selects it again after
  changing its matte. A matte change the TV skips, outside Art Mode, is tried
  again when the work is shown next instead of being taken as done.

## [0.3.0b2] - 2026-12-29

### Added

- The dialog that opens when you tap a work in *up next* or *recently shown*
  has *Never show*, to leave that work out from now on. For a work already
  left out it offers *Allow again* instead, as does the new
  `frame_of_mind.unhide` action.
- An *Allow hidden works again* button, also in the settings card, that lets
  every work left out with *Never show this artwork* be chosen again.
- *Never show this artwork* and *Allow hidden works again* ask first, in the
  dialog, the settings card and on the Frame of Mind page, and each says how
  the other undoes or resets it.
- A *Daily change at* setting, also in the settings card below *Daily change*,
  so the time of the daily change no longer needs the integration's options.
- A `frame_of_mind.next` action for automations: it chooses and shows a new
  work like *Next artwork*, narrowed for that choice only: a palette to
  prefer, or with `palette_only` the only one, only some subjects, and a matte
  for that work. The settings stay as they are. It returns the chosen work.
- A `frame_of_mind.candidates` action that returns the works such a choice
  would be drawn from, with their chances.
- `frame_of_mind.show` takes `matte` and `matte_color` for that work.
- A *New artwork shown* device trigger, and a `frame_of_mind_artwork_changed`
  event, for every new work, with its title, artist, colours, matte and why it
  was chosen.
- A `frame_of_mind.current` action that returns everything about the work on
  screen.
- The Artwork sensor's attributes also hold the work's warmth, brightness,
  key and subjects.
- An *Automations* section in the README, with an example that shows a work
  with a matte in the morning and a dark one without in the evening.
- *Matte colour* has two ways to match the painting: *a white*, as before,
  picks polar, neutral or warm white by the painting's warmth; *a colour*
  picks the TV colour closest to one of the painting's own colours, and a
  white when none is close. A setting saved as *Match the painting* becomes
  *a white*.

### Fixed

- With the matte set to *None*, the artwork card's Modern and Classical frames
  no longer show their own mat, so the card looks like the TV.

## [0.3.0b1] - 2026-12-29

### Added

- *Matte* and *Matte colour* settings, also in the settings card: the TV can
  draw a matte around the painting (modern thin, modern, modern wide,
  flexible or shadowbox), in one of its 16 colours or in a colour that matches
  each painting. Off by default.
- The artwork card draws the same matte around the painting as the TV does.
  Turn it off in the card's options with *The TV's matte*.

### Changed

- On the Frame of Mind page, *Pick an artwork* is now below the recently
  shown works; *Next artwork* and *Never show this* stay below the painting.

## [0.2.2] - 2026-12-28

### Added

- Tap a work in the *up next* or *recently shown* card to show it now, or at
  the next change instead of a work chosen by the rules. A work chosen for
  next is shown at the top of *up next*, and the `frame_of_mind.show_next` and
  `frame_of_mind.clear_next` actions do the same from scripts.
- *Up next* can expand to list every work the next change could choose, and
  collapse again. Frame of Mind fetches the small copies of all of them.
- An *Allow recently shown works again* button, also in the settings card,
  that lets the works shown lately be chosen again without waiting for the
  repeat window.
- The Frame of Mind page has *Next artwork*, *Never show this* and *Pick an
  artwork* below the painting.

### Changed

- The switches for national days name their country: *King's Day
  (Netherlands)*, *Fourth of July (United States)* and *Bastille Day
  (France)*. Entity IDs stay the same.

### Fixed

- A work picked by hand that the TV already had did not show on the
  dashboard card, because its image was no longer in Home Assistant's cache.
  Frame of Mind now keeps the image of the work on screen, and the card tries
  again while an image is still on its way.
- *Recently shown* now lists works shown on the same day in the order they
  were shown, newest first.

## [0.2.1] - 2026-12-28

### Added

- A Frame of Mind page in the sidebar with the painting on screen, the works
  up next, the recently shown works and all settings. Settings → Devices &
  services opens it for the integration, the Frame of Mind device page links to
  it, and the integration's options say where the other settings are.
- Three more dashboard cards: *recently shown* (the works shown lately, each
  with a star to add it to or remove it from your favourites), *up next* (the
  works most likely to come next, with their chances) and *settings* (every
  setting, grouped as general, occasions, seasons and weather).
- The catalogue now comes with a small copy of each painting, which the cards
  show without loading the full images. When the copies cannot be fetched,
  Frame of Mind says so once in the log and the cards show the paintings'
  colours.
- The Artwork sensor has a `recent` attribute with the works shown lately, and
  each work in the Candidates sensor's `works` now has its main colours and a
  small picture.

### Changed

- The settings for occasions, seasons and weather moved to three devices of
  their own, linked to the main device, so each device's settings list stays
  short. The season and weather selects are now called *Spring*, *Rain* and so
  on, as their device already names the group. Existing entity IDs stay the
  same.

## [0.2.0] - 2026-12-28

### Added

- *Show nudity* and *Show violence* switches, both off by default. Works
  marked with nudity or violence can now be part of the catalogue and are
  only chosen when the matching switch is on.
- Occasions: Christmas, New Year's Eve, King's Day, the Fourth of July,
  Bastille Day, Armistice Day and WWII remembrance (4 and 5 May in the
  Netherlands, 8 May elsewhere). On an occasion, its works take the place of
  the usual choice; on other days they are left out. Each occasion has a switch; the national
  days are on by default in their own country. *Show nudity on occasions* and
  *Show violence on occasions* allow such content in occasion works on their day.
- Easter, from Good Friday to Easter Monday; off by default.
- Subjects: nature, cityscapes, still lifes and people in the foreground, each
  with a switch. A work with any subject switched off is left out.
- *Show religious works* (off by default) and *Show mythology* (on), which work
  like the nudity and violence switches, and *Show religious works on
  occasions* (on, so Christmas keeps its nativities).
- Catalogue tiers and a *Selection* setting: *Curated* (tiers S and A),
  *Broad* (S, A and B; the default) or *Everything* (every tier). S works, the
  catalogue's top picks, are chosen twice as often as A; B and C works less
  often.
- Favourites: a *Favourite* switch for the work on screen, a star on the
  dashboard card, and `frame_of_mind.favorite` and `frame_of_mind.unfavorite`
  actions. A favourite is chosen like a tier S work. The catalogue's S works
  start as favourites and can be unstarred; the choice survives new releases
  and catalogue updates.
- A *Palette* setting: *Warm*, *Cool*, *Light* or *Dark* makes works with that
  mood of colour three times as likely, without leaving any out.
- A dashboard card, *Frame of Mind*, that shows the painting with its title,
  artist, date and description, unframed or in a modern or classical frame.
  It is loaded with the integration, so it needs no manual resource.
- A warning under Settings → Repairs when the settings leave fewer works than
  the repeat window has days (and at least 20), so works would repeat sooner.

### Fixed

- With weather mode on and no forecast, a topical work could make the daily
  choice fail.

## [0.1.0] - 2026-12-28

First release. Frame of Mind is not stable yet: entities, settings and
behaviour may still change between 0.x versions.

### Added

- Daily public-domain painting on a Samsung The Frame TV, uploaded without a
  matte through the SamsungTV Smart integration.
- Selection by season and weather forecast, with season mode and weather mode
  switches and Auto / Always / Never for each season and weather type.
- Topical works, such as rainy street scenes, which only appear when their
  weather is forecast.
- No repeats within a configurable number of days.
- Entities: Artwork, Artist, Description and Candidates sensors; Next artwork and Never
  show this artwork buttons; an Artwork select to pick a work by hand; switches
  for the daily change, season mode and weather mode.
- Actions `frame_of_mind.show` and `frame_of_mind.hide`.
- Blueprint for a daily notification with Skip and Never show again buttons.
- Retry of failed uploads when the TV comes back and every 15 minutes.
- Catalogue of 145 works with sources, licences, colours and descriptions.
- Icon and logo for Home Assistant and the Marketplace.

[Unreleased]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.5.0...HEAD
[0.5.0]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.5.0b1...v0.5.0
[0.5.0b1]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.4.1...v0.5.0b1
[0.4.1]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.2.2...v0.3.0
[0.3.0b6]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.3.0b5...v0.3.0b6
[0.3.0b5]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.3.0b4...v0.3.0b5
[0.3.0b4]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.3.0b3...v0.3.0b4
[0.3.0b3]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.3.0b2...v0.3.0b3
[0.3.0b2]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.3.0b1...v0.3.0b2
[0.3.0b1]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.2.2...v0.3.0b1
[0.2.2]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/fjwillemsen/ha_frame_of_mind/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/fjwillemsen/ha_frame_of_mind/releases/tag/v0.1.0
