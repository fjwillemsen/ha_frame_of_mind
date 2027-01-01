# fom-tools

Command-line tools for maintaining the Frame of Mind catalogue.

```sh
uv run --project tools fom validate          # check every catalogue file against the schema
uv run --project tools fom analyze           # fill in image size, checksum and colours from library/images
uv run --project tools fom analyze --force   # recompute for every work, not only missing ones
uv run --project tools fom fetch-full        # fetch the whole, uncropped paintings into library/images_full
uv run --project tools fom fetch-full --limit 5   # only the next five, to try it first
uv run --project tools --extra publish fom publish            # upload new images and catalog.json to R2
uv run --project tools --extra publish fom publish --dry-run  # show what would be uploaded
uv run --project tools fom publish --folder /path/to/folder   # write a local copy instead
uv run --project tools fom cleveland candidates   # list Cleveland Museum of Art works that could join
uv run --project tools fom cleveland download     # download their images first, to rate them from the disk
uv run --project tools fom cleveland trim         # find the mount around images downloaded before
uv run --project tools fom cleveland rate         # rate them in the browser
uv run --project tools fom cleveland add          # add the ones given a tier in the list
uv run --project tools --extra test pytest tools/tests   # test the tools
```

`fom publish` reads the bucket and credentials from the environment:
`R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` and `R2_BUCKET`.
Keep them in a `.env` file in the repository root (it is listed in
`.gitignore`) and load it with `uv run --env-file .env --project tools --extra publish fom publish`.

`fom fetch-full` fetches each work's whole painting from `source.file_url`, at
most 7680 by 4320 pixels, and records it as `image_full` in its catalogue file.
NGA images are put together from pieces, because its server gives at most 4096
pixels a side; Wikimedia originals are downloaded whole and scaled down, so
those take longer. It skips works whose file is already there, so it can be
stopped and run again. A work with no `file_url` can be put in
`library/images_full/<id>.jpg` by hand; the next run records it. See
`docs/catalog.md` for when the integration uses the whole painting.

`fom cleveland candidates` downloads the Cleveland Museum of Art's open data
once (about 130 MB, into `library/cleveland/`) and lists the works that could
join the catalogue: CC0, with a full-size image, public domain in the EU (the
artist died at least 70 full years ago), and in a shape that a 16:9 crop suits:
paintings, and Japanese woodblock prints. It leaves out works already in the
catalogue or in `catalog/rejected.yaml`, also ones that came from another
source, and keeps a pair of screens as its two screens. The list goes to
`library/cleveland/candidates.yaml`, with `candidates.html` to look through
them: each card shows the work with the part the crop would keep. Running it
again keeps what you filled in; `--refresh` downloads the museum's data again.
Some works come with a suggested `decision`, with a note that starts with
"Suggested".

`fom cleveland rate` opens the list in the browser, from a small server on this
computer, and saves each choice to `candidates.yaml` as it is made: a tier (`S`,
`A`, `B` or `C`) or `Reject` with a reason, notes, the crop moved by dragging
the yellow box (`anchor`), and the mount by dragging the blue edges (`trim`).
The keyboard is quicker: `j` and `k` go to the next and previous work, `s`, `a`,
`b` and `c` give a tier, `x` rejects, Enter keeps the suggestion, `n` goes to
the notes and `m` removes the mount. A suggestion shows as an outlined button
until you choose; a choice marks the work `reviewed`, and the page shows the
works still to review first. Stop the server with Ctrl+C; it then writes
`candidates.html` again. The list can also be edited by hand: set `decision`,
and `reviewed: true`.

`fom cleveland download` downloads every candidate's full-size TIFF and keeps
it as a JPEG of at most 7680 by 4320 in sRGB, in `library/cleveland/whole/`;
the TIFF, often 100 MB or more and up to 1.6 GB, is deleted. A progress bar
shows the works and gigabytes done, the speed and the time left. It can be
stopped and started again: it skips what is already there, and tries a failed
download again. `--skip-rejected` leaves out the candidates marked `reject`.
Afterwards `candidates.html` shows the images from the disk.

Many of the museum's images show more than the painting: the mount of an album
leaf, the brocade around a scroll, the paper margin of a print. For each
downloaded image the tools look for the mount's edges, straight lines running
right across with only plain silk, paper or brocade outside them, and record
in `trim` the share cut off at the left, top, right and bottom; the preview
draws it as a dashed blue box, with the crop inside it. `shape` and `kept` are
then the painting's own. Left and right are kept alike, since a mount is, and a
Western painting, photographed without its frame, loses at most 6% a side, so a
plain sky or a blank screen panel is not taken for a mount. Where it is wrong, correct `trim` by hand: it is kept.
`fom cleveland trim` does this for images downloaded before it existed, or
again for all with `--redo`. Run it after a `download` that is still running
has finished, as that run writes the list as it goes.

`fom cleveland add` then adds the reviewed works with a tier, and records the
reviewed rejections; suggestions nobody has looked at are left out. For each
it cuts off `trim` and
crops the painting to 16:9 at the `anchor` (downloading the TIFF first if `download` has not), and
saves the 4K JPEG in `library/images/` and the whole painting in
`library/images_full/`. Since the kept image is large enough to crop from, a
crop can be moved later, without downloading again. The catalogue file goes to `catalog/pending/`, with its
subjects, seasons and content flags guessed from the title. Rejected works are
added to `catalog/rejected.yaml`, so they are not listed again. Then run `fom
analyze`, check the tags, write a description, and move the file to
`catalog/artworks/` to publish it.

`art_channel_test.py` checks whether a Frame's Art Mode app answers on its art
channel, the one SamsungTV Smart uses for uploads and mattes. It helps when
those fail: it shows which port answers and what the TV says. Give it the TV's
address on your network:

```sh
uv run --with websockets python tools/art_channel_test.py 192.168.1.20
```

The TV may ask to allow "FrameOfMindTest"; choose Allow.

The tools expect to run from the repository root, with the 4K images in
`library/images/<id>.jpg` (that folder is not tracked by git). See
`docs/catalog.md` for the catalogue format.
