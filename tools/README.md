# fom-tools

Command-line tools for maintaining the Frame of Mind catalogue.

```sh
uv run --project tools fom validate          # check every catalogue file against the schema
uv run --project tools fom analyze           # fill in image size, checksum and colours from library/images
uv run --project tools fom analyze --force   # recompute for every work, not only missing ones
uv run --project tools --extra publish fom publish            # upload new images and catalog.json to R2
uv run --project tools --extra publish fom publish --dry-run  # show what would be uploaded
uv run --project tools fom publish --folder /path/to/folder   # write a local copy instead
```

`fom publish` reads the bucket and credentials from the environment:
`R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` and `R2_BUCKET`.
Keep them in a `.env` file in the repository root (it is listed in
`.gitignore`) and load it with `uv run --env-file .env --project tools --extra publish fom publish`.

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
