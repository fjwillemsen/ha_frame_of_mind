# The catalogue

Each artwork is described by one YAML file, `catalog/artworks/<id>.yaml`, that
must validate against [`catalog/schema/artwork.schema.json`](../catalog/schema/artwork.schema.json).
Run `uv run --project tools fom validate` to check.

Works whose image source or rights are not yet recorded live in
`catalog/pending/` instead. They follow the same format but are never
published; move a file to `catalog/artworks/` once its source is known.

## Ids

The id is `<artist surname>-<title>` in lowercase ASCII with hyphens, at most
seven words of the title, without a leading article: `monet-ice-floes`,
`van-gogh-almond-blossom`. Add `-2`, `-3` for a second work with the same id.
The file name, the id and `image.file` must match.

## Fields

```yaml
schema_version: 1
id: avercamp-scene-on-the-ice
title: A Scene on the Ice
artist:
  name: Hendrick Avercamp      # as the collection gives it, first name first
  born: 1585
  died: 1634                   # needed to show the work is out of copyright
  nationality: Dutch
date:
  display: c. 1625             # as the collection writes it
  year: 1625                   # for sorting; null when unknown
medium: oil on panel           # optional
dimensions_cm: {height: 39.2, width: 77}   # optional
collection:                    # where the original hangs; optional
  institution: National Gallery of Art, Washington
  accession_number: 1967.3.1
  url: https://www.nga.gov/collection/art-object-page.50721.html
source:                        # the file the image was made from
  provider: wikimedia_commons  # nga, wikimedia_commons, rijksmuseum, met, getty, cleveland, artic, other
  page_url: https://commons.wikimedia.org/wiki/File:...
  file_url: https://upload.wikimedia.org/...
  width: 10718
  height: 5438
  retrieved: '2026-12-27'
rights:
  artwork: public_domain
  artwork_basis: The artist died in 1634; ...
  reproduction: pd_art         # cc0, public_domain_mark, pd_art, cc_by, cc_by_sa, unknown
  license_url: https://...
  credit: Courtesy National Gallery of Art, Washington
image:
  file: avercamp-scene-on-the-ice.jpg
  width: 3840                  # filled in by `fom analyze`
  height: 2160
  bytes: 3141592
  sha256: ...
  crop: {x: 669, y: 81, width: 9380, height: 5276}   # in source pixels; null if not recorded
  upscaled: false              # true when the crop was smaller than 3840 wide
image_full:                    # the whole painting, uncropped; filled in by `fom fetch-full`
  file: avercamp-scene-on-the-ice.jpg
  width: 7680                  # at most 7680 by 4320, keeping the painting's shape, never enlarged
  height: 3897
  bytes: 8123456
  sha256: ...
colors:                        # filled in by `fom analyze`
  dominant:
    - {hex: '#9aa3a1', share: 0.31}
  brightness: 0.62             # mean lightness, 0 dark to 1 light
  key: 0.58                    # perceived lightness of mid-tones and highlights
  shadows: 0.21                # lightness of the darkest tenth
  warmth: -0.08                # -1 cool (blue) to 1 warm (yellow/orange)
tier: a                        # a, b or c
tags:
  seasons: [winter]            # empty: suits any season
  weather: [freezing]          # empty: neutral
  topical: false               # optional; true: only when this weather is forecast
  occasions: []                # e.g. [christmas]: only on that day; empty: none
  subjects: [nature]           # at least one; see below
  region: europe               # europe, americas, east_asia or other; see below
  medium: painting             # painting, print or drawing
  styles: [impressionism]      # one or two art movements; [] for none, see below
content:
  nudity: false
  violence: false
  religious: false
  mythology: false
  notes: null
description:                   # optional; one short paragraph per language
  en: ...
review:
  identity: verified           # verified, probable, unverified
  source: verified             # verified, unverified
  notes: null
```

`image.width`, `height`, `bytes`, `sha256` and `colors` are computed from the
image by `fom analyze`; do not edit them by hand.

## Whole paintings

`image` is the painting cropped to the TV's 16:9. `image_full` is the whole
painting, uncropped, which the integration can show inside a matte. `fom
fetch-full` fetches it from `source.file_url` into `library/images_full/` and
fills in `image_full`; `fom publish` uploads it to `images_full/`, with a small
copy in `thumbs_full/`. Wherever the catalogue is served from must serve those
two folders too, like `images/` and `thumbs/`: a redirect that leaves them out
answers with a page instead, and the integration then shows the crop and logs
that the file "is not an image".

The integration uses the whole painting only for works no wider than 16:9, and
only with the Flexible or Shadowbox matte. This follows tests on a 2022 Frame
(QE55LS03B, with SamsungTV Smart):

- With no matte, the TV crops any picture to fill the screen, so a whole
  painting shows no more than our crop, and is cut less carefully.
- With the Flexible or Shadowbox matte, the TV fits a painting narrower than
  16:9 inside the opening and fills the sides with the matte, so the whole
  painting shows.
- The Modern mattes (modern thin, modern, modern wide) have a fixed opening,
  which the TV fills by cropping the painting, so a whole painting shows no
  more than our crop there either.
- A painting much wider than 16:9 (*Green River Cliffs, Wyoming*, 2.5:1) with a
  matte made the TV fail with error 40000 and ask for a restart, at 7680 and
  at 3840 pixels wide, and again whenever it was selected. How much wider than
  16:9 the TV can take was not tested further.

So works wider than 16:9 still get an `image_full`, ready for when a TV or
firmware handles them, but the integration does not use it for now. Of the
works with a recorded crop, 143 are narrower than 16:9, with a median of 9% of
the painting cropped away, and only 35 are wider, with a median of 4%.

## Tagging

Tags decide when a work is likely to be shown (see
[architecture.md](architecture.md#choosing-the-days-work)), so tag what the
painting *looks like*, not when it was painted.

**Seasons.** Tag the season you can see: snow or bare trees is winter, blossom
is spring, harvest or ripe fields is summer, coloured leaves is autumn. A work
can have two seasons (late summer fields: summer and autumn). Leave it empty
when the season does not show, as in many harbour and city scenes.

**Weather.** Tag only weather that clearly shows:

| Tag | Use for |
|---|---|
| sunny | bright sun, strong shadows |
| calm | still water, no wind |
| wind | bending trees, rough water, full sails |
| storm | thunderclouds, lightning, gales at sea |
| rain | visible rain, wet streets, umbrellas |
| fog | mist, haze |
| snow | falling or lying snow |
| freezing | ice, skaters, frozen rivers |
| hot | glaring midday heat |
| clear_night | moonlight, starry skies, dusk after sunset |

**Topical.** Most weather tags only make a work more likely on a matching day; on
other days it is neutral. Set `topical: true` for a work that is *about* its
weather and looks out of place otherwise, such as umbrellas in the rain. It is
then shown only when one of its weather types is forecast. Use it sparingly: a
snowy landscape suits any winter day, so it should not be topical.

**Tier.** `s` for the very best, chosen twice as often as A works; `a` for the
core selection; `b` and `c` for works that are good but not at that level. B
works are chosen half as often as A works, C works a quarter as often, and the
*Selection* setting can leave them out altogether. S works start as every
user's favourites; users can unstar them, and star other works, which are then
chosen as S works on their installation.

**Subjects.** Every work has at least one subject, and the user can switch
each off; a work with any subject switched off is not shown.

| Subject | Use for |
|---|---|
| `nature` | Landscapes, seascapes, skies, gardens |
| `cityscape` | Towns, streets, squares, buildings and harbours seen as places |
| `still_life` | Flowers, fruit, objects on a table |
| `people` | People in the foreground: portraits, genre scenes, figures that carry the picture |
| `animals` | Animals that carry the picture: horses, cattle, birds, a hunting dog |

Small figures in a landscape do not make it `people`, and a few cows in the
distance do not make it `animals`.

**Region.** Where the work's tradition comes from, by the artist's
nationality: `europe`, `americas` (American, Canadian, Mexican and other
nationalities of the Americas), `east_asia` (Chinese, Japanese, Korean) or
`other`. For an artist born in one place who worked in another, like
"American, born Germany", the first nationality counts. A work by an unknown
maker, a follower or a circle takes the region of the tradition it belongs
to. `fom validate` checks that every work has one; `region_for` in
`tools/fom_tools/catalog.py` holds the mapping the tools use. Users can switch
each region off.

**Medium and styles.** `medium` is `print` for woodblock prints, etchings and
engravings, `drawing` for drawings, and `painting` for everything else,
watercolour and ink on silk or paper included. Users can switch prints off.

**Styles.** `styles` holds the work's art movement, or two where a work sits
between them, such as Corot between Romanticism and Realism. Users can switch
each style off; a work is left out only when all of its styles are off. East
Asian works and folk art have no style, and are always allowed. The museums
rarely record a movement, so the styles are kept per artist in
`tools/fom_tools/styles.py`, with exceptions per work; `fom tag-styles` sets
them on new works, and a test checks that every work matches the table.

| Style | Use for |
|---|---|
| `renaissance` | The Renaissance and earlier: Gothic and Early Renaissance altarpieces, Titian, Bruegel |
| `baroque` | The 17th century: the Dutch Golden Age, Caravaggio's followers, Claude and Poussin |
| `rococo` | The 18th century before Neoclassicism: Boucher, Guardi, Canaletto's Venice |
| `neoclassicism` | Classical landscape and subjects: David, Valenciennes, and later academic classicism such as Alma-Tadema |
| `romanticism` | Romantic landscape and history: Turner, Constable, Delacroix, the Hudson River School and Luminism |
| `realism` | Courbet and the Barbizon School, the Hague School, Tonalism and American realism such as Homer and Eakins |
| `impressionism` | French Impressionism and its followers abroad, American Impressionism included |
| `post_impressionism` | Van Gogh, Cézanne, Gauguin, Seurat, the Nabis and Symbolism |
| `modern` | The 20th century after 1905: Expressionism, the Cleveland School, Ravilious and Nash |
| `abstract` | Abstract art |

**Occasions.** Tag a work with an occasion (`christmas`, `new_years_eve`,
`easter`, `kings_day`, `independence_day`, `bastille_day`, `armistice_day`,
`ww2_remembrance`) when it is made for that day,
such as a nativity scene or *Washington Crossing the Delaware*. It is then
shown only on that day, and never on others. Leave a merely wintry scene
untagged: it can appear any winter day. Give each occasion several works, so
that an occasion of more than one day, like Christmas, can show a different one
each day, and so that a milder work is available when an occasion's best-known
work shows nudity or violence.

**Content.** Set `nudity` or `violence` to true when the work shows them, even
in small figures. Such works may be in the catalogue, but they are left out
unless the user turns on the *Show nudity* or *Show violence* switch. Each
switch only covers its own flag: a work marked with both is shown only when
both are on. Set `religious` for biblical
scenes and saints, and `mythology` for classical myth and literature such as
Orpheus or Tasso's Armida. Religious works are left out unless the user turns
on *Show religious works* (or, on an occasion, *Show religious works on
occasions*); mythology is shown unless *Show mythology* is off. A biblical
subject in a landscape, like a Flight into Egypt, is `religious` with the
subject `nature`.

## Adding works from the Cleveland Museum of Art

The Cleveland Museum of Art releases its public-domain works as CC0, with
full-size TIFFs. `fom cleveland candidates` lists the ones that suit the
catalogue and `fom cleveland add` adds the chosen ones; see `tools/README.md`.
The museum marks works CC0 by US law, which frees works published before 1931,
so some of its CC0 works are still protected in the EU (Sheeler's *Church
Street El*, 1920, until 2036, since he died in 1965). The tools keep only works
whose artist died at least 70 full years ago, or, for an unknown maker, made at
least 70 years ago; `fom validate` checks the first again.

## Rejected works

`catalog/rejected.yaml` lists works that were considered and not added, with
the reason (`quality`, `format`, `copyright`, `not_painting` or `choice`), so
they are not suggested again by mistake. Works marked `revisit: true` are worth
another look when something changes: a larger scan, the copyright running out,
or support for portrait works. `fom validate` checks the list and that none of
its works is also in the catalogue. When a work is removed from the catalogue,
add it here.

## Review status

`review.identity` records how sure we are of the title, artist and date:
*verified* when matched to a collection record, *probable* when matched by
title or composition but not checked against the record, *unverified* when not
yet identified. `review.source` is *verified* when the source file is
recorded. Works migrated from an earlier collection carry notes about what is
still to be checked.
