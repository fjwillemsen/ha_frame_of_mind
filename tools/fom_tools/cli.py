"""`fom` command line: validate, analyze, fetch and publish the catalogue."""

from __future__ import annotations

import argparse
import hashlib
import sys

from PIL import Image

from . import catalog, colors


def cmd_validate(args: argparse.Namespace) -> int:
    check = catalog.validator()
    ids: dict[str, str] = {}
    failures = 0
    count = 0
    for artwork in catalog.iter_artworks():
        count += 1
        found = catalog.problems(artwork, check)
        if artwork.id in ids:
            found.append(f"duplicate id, also used by {ids[artwork.id]}")
        ids.setdefault(artwork.id, artwork.path.name)
        if args.images and not artwork.image_path.exists():
            found.append(f"image missing: {artwork.image_path}")
        if found:
            failures += 1
            print(f"{artwork.path}:")
            for problem in found:
                print(f"  - {problem}")
    print(f"{count} artworks checked, {failures} with problems")
    rejected, found = catalog.rejected_problems(set(ids))
    if found:
        failures += 1
        print(f"{catalog.REJECTED_PATH}:")
        for problem in found:
            print(f"  - {problem}")
    print(f"{rejected} rejected works checked, {len(found)} problems")
    return 1 if failures else 0


def _sha256(path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def cmd_analyze(args: argparse.Namespace) -> int:
    missing = 0
    updated = 0
    for artwork in catalog.iter_artworks():
        if args.only and artwork.id not in args.only:
            continue
        path = artwork.image_path
        if not path.exists():
            print(f"skip {artwork.id}: {path} not found")
            missing += 1
            continue
        image = artwork.data["image"]
        digest = _sha256(path)
        if not args.force and image.get("sha256") == digest and "colors" in artwork.data:
            continue
        with Image.open(path) as handle:
            width, height = handle.size
        if (width, height) != (3840, 2160):
            print(f"warning {artwork.id}: image is {width}x{height}, expected 3840x2160")
        image.update(width=width, height=height, bytes=path.stat().st_size, sha256=digest)
        artwork.data["colors"] = colors.analyze(path)
        catalog.save(artwork)
        updated += 1
        print(f"updated {artwork.id}")
    print(f"{updated} updated, {missing} images missing")
    return 1 if missing else 0


def cmd_tag_styles(args: argparse.Namespace) -> int:
    from . import styles

    artworks = [a for a in catalog.iter_artworks() if not args.only or a.id in args.only]
    changed, unknown = styles.tag(artworks, force=args.force)
    if not args.check:
        for artwork in changed:
            catalog.save(artwork)
    verb = "would change" if args.check else "updated"
    print(f"{len(changed)} {verb}, {len(unknown)} without a known artist")
    for work_id in unknown:
        print(f"  add the artist of {work_id} to fom_tools/styles.py, or set tags.styles by hand")
    return 1 if unknown or (args.check and changed) else 0


def cmd_fetch_full(args: argparse.Namespace) -> int:
    from . import fetch

    return fetch.run(args.only, force=args.force, limit=args.limit)


def cmd_publish(args: argparse.Namespace) -> int:
    from pathlib import Path

    from . import publish

    if args.include_pending and not args.folder:
        print("pending works can only be written to a local folder")
        return 2
    index = publish.build(include_pending=args.include_pending)
    if args.folder:
        publish.to_folder(index, Path(args.folder))
    else:
        publish.to_r2(index, dry_run=args.dry_run)
    return 0


def cmd_cleveland(args: argparse.Namespace) -> int:
    from . import cleveland

    if args.action == "candidates":
        return cleveland.run_candidates(refresh=args.refresh, prints=not args.no_prints)
    if args.action == "download":
        return cleveland.run_download(skip_rejected=args.skip_rejected, limit=args.limit)
    if args.action == "rate":
        from . import rating

        return rating.run_rate(port=args.port, open_browser=not args.no_browser)
    if args.action == "trim":
        return cleveland.run_trim(redo=args.redo)
    return cleveland.run_add(args.only, limit=args.limit, force=args.force)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="fom", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    validate = sub.add_parser("validate", help="check catalogue files against the schema")
    validate.add_argument("--images", action="store_true", help="also require every image file")
    validate.set_defaults(func=cmd_validate)

    analyze = sub.add_parser("analyze", help="record image size, checksum and colours")
    analyze.add_argument("only", nargs="*", help="limit to these artwork ids")
    analyze.add_argument("--force", action="store_true", help="recompute even when unchanged")
    analyze.set_defaults(func=cmd_analyze)

    tag_styles = sub.add_parser("tag-styles", help="set tags.styles from the artist table in fom_tools/styles.py")
    tag_styles.add_argument("only", nargs="*", help="limit to these artwork ids")
    tag_styles.add_argument("--force", action="store_true", help="also replace styles that are already set")
    tag_styles.add_argument("--check", action="store_true", help="change nothing; fail if a work would change")
    tag_styles.set_defaults(func=cmd_tag_styles)

    full = sub.add_parser("fetch-full", help="fetch the whole, uncropped paintings into library/images_full")
    full.add_argument("only", nargs="*", help="limit to these artwork ids")
    full.add_argument("--force", action="store_true", help="fetch again even when the file is there")
    full.add_argument("--limit", type=int, help="stop after fetching this many")
    full.set_defaults(func=cmd_fetch_full)

    publish = sub.add_parser("publish", help="upload the catalogue and images to R2, or write them to a folder")
    publish.add_argument("--folder", help="write to this local folder instead of R2")
    publish.add_argument("--include-pending", action="store_true", help="also include pending works (folder only)")
    publish.add_argument("--dry-run", action="store_true", help="show what would be uploaded")
    publish.set_defaults(func=cmd_publish)

    cma = sub.add_parser("cleveland", help="add works from the Cleveland Museum of Art's open access collection")
    cma_sub = cma.add_subparsers(dest="action", required=True)
    candidates = cma_sub.add_parser("candidates", help="list the works that could join the catalogue, for review")
    candidates.add_argument("--refresh", action="store_true", help="download the museum's data again")
    candidates.add_argument("--no-prints", action="store_true", help="paintings only, without Japanese prints")
    download = cma_sub.add_parser("download", help="download every candidate's image, to rate them from the disk")
    download.add_argument("--skip-rejected", action="store_true", help="leave out the candidates marked reject")
    download.add_argument("--limit", type=int, help="stop after this many")
    rate = cma_sub.add_parser("rate", help="rate the candidates in the browser, saving each choice as it is made")
    rate.add_argument("--port", type=int, default=8765, help="the port on this computer (default 8765)")
    rate.add_argument("--no-browser", action="store_true", help="do not open the browser")
    trim = cma_sub.add_parser("trim", help="find the mount or margin around each downloaded painting")
    trim.add_argument("--redo", action="store_true", help="find it again, also where trim is already filled in")
    add = cma_sub.add_parser("add", help="add the works given a tier in the candidates file")
    add.add_argument("only", nargs="*", help="limit to these ids or accession numbers")
    add.add_argument("--limit", type=int, help="stop after adding this many")
    add.add_argument("--force", action="store_true", help="add again, also works already in the catalogue")
    cma.set_defaults(func=cmd_cleveland)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
