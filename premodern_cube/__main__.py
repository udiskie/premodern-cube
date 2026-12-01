"""CLI: python -m premodern_cube --count 360 --paper tabloid"""
import argparse
import csv
import sys

from . import config
from .images import download_all, prepare
from .lands import select_basics
from .pdf import PAPERS, build
from .rank import rank
from .scrape import scrape
from .scryfall import color_group, is_usable, match
from .names import normalize
from .verify import verify


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="premodern_cube", description=__doc__)
    ap.add_argument("--count", type=int, default=360, help="number of cards in the cube (default 360)")
    ap.add_argument("--paper", choices=sorted(PAPERS), default="tabloid",
                    help="tabloid = 17×11 in landscape, 6×3 cards; letter/a4 = 3×3 test sheets")
    ap.add_argument("--gap-mm", type=float, default=0.0, help="gap between cards in mm (default 0 = shared cuts)")
    ap.add_argument("--order", choices=["color", "rank"], default="color", help="card order in the PDF")
    ap.add_argument("--include-sideboard", action=argparse.BooleanOptionalAction, default=True,
                    help="count sideboard cards in the popularity ranking (default on)")
    ap.add_argument("--pages", type=int, default=0, help="only print the first N sheets (handy for test prints)")
    ap.add_argument("--lossless", action="store_true",
                    help="embed PNGs instead of quality-95 JPEGs (same resolution, much larger PDF)")
    ap.add_argument("--refresh-listing", action="store_true",
                    help="re-download the /decks listing to pick up new decks (deck pages stay cached)")
    ap.add_argument("--output", default=None, help="output PDF path")
    ap.add_argument("--lands", action="store_true",
                    help="instead of the cube, print every basic-land artwork from the Premodern editions (output/lands.pdf)")
    args = ap.parse_args(argv)
    config.ensure_dirs()

    if args.lands:
        return build_lands(args)

    decks = scrape(refresh_listing=args.refresh_listing)
    ranked = rank(decks, include_sideboard=args.include_sideboard)

    # Match a few extra names so unmatched ones don't shrink the cube below --count.
    pool = ranked[: args.count + 40]
    chosen, unmatched = match([r["name"] for r in pool])
    cube = []
    for r in pool:
        card = chosen.get(normalize(r["name"]))
        if card and len(cube) < args.count:
            cube.append((r, card))
    if len(cube) < args.count:
        print(f"! only {len(cube)} cards could be matched (wanted {args.count})")
    unmatched_in_range = [r["name"] for r in ranked[: args.count] if normalize(r["name"]) not in chosen]

    failed = download_all([c for _, c in cube])
    prepared = []
    for r, card in cube:
        path = prepare(card, lossless=args.lossless)
        if path:
            prepared.append((r, card, path))

    if args.order == "color":
        prepared.sort(key=lambda t: (color_group(t[1]), t[1]["name"].lower()))
    else:
        prepared.sort(key=lambda t: t[0]["rank"])

    with open(config.DATA / "cube.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["position", "rank", "name", "decks", "set", "collector_number", "frame", "border",
                    "released_at", "premodern", "highres_png", "scryfall_id"])
        for i, (r, c, _) in enumerate(prepared, 1):
            w.writerow([i, r["rank"], c["name"], r["decks"], c["set"].upper(), c["collector_number"], c.get("frame"),
                        c.get("border_color"), c.get("released_at"), c["legalities"].get("premodern"),
                        is_usable(c), c["id"]])

    per_page = PAPERS[args.paper][2] * PAPERS[args.paper][3]
    images = [p for _, _, p in prepared]
    if args.pages:
        images = images[: args.pages * per_page]
    out = config.OUTPUT / (args.output or f"premodern_cube_{args.paper}.pdf")
    sheets = build(images, out, paper=args.paper, gap_mm=args.gap_mm,
                   title=f"Premodern proxy cube ({len(prepared)} cards)")
    print(f"[pdf] wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")

    ok = verify(out, args.paper, out.with_name(out.stem + "_page1.png"))

    print("\n=== Summary ===")
    print(f"Decks scraped:      {len(decks)}")
    print(f"Unique cards:       {len(ranked)} (basic lands excluded)")
    print(f"Cards in the cube:  {len(prepared)} / {args.count}")
    print(f"Unmatched names:    {len(unmatched_in_range)}" + (f" — {', '.join(unmatched_in_range)}" if unmatched_in_range else ""))
    if failed:
        print(f"Image failures:     {len(failed)} — {', '.join(failed)} (re-run to retry)")
    print(f"Sheets:             {sheets} × {args.paper} ({per_page} per sheet)")
    print(f"Verification:       {'OK' if ok else 'FAILED'}")
    return 0 if ok else 1


def build_lands(args) -> int:
    cards = select_basics()
    failed = download_all(cards)
    images = [p for p in (prepare(c, lossless=args.lossless) for c in cards) if p]

    with open(config.DATA / "lands.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["position", "name", "set", "collector_number", "artist", "border", "released_at", "scryfall_id"])
        for i, c in enumerate(cards, 1):
            w.writerow([i, c["name"], c["set"].upper(), c["collector_number"], c.get("artist"),
                        c.get("border_color"), c.get("released_at"), c["id"]])

    per_page = PAPERS[args.paper][2] * PAPERS[args.paper][3]
    if args.pages:
        images = images[: args.pages * per_page]
    out = config.OUTPUT / (args.output or ("lands.pdf" if args.paper == "tabloid" else f"lands_{args.paper}.pdf"))
    sheets = build(images, out, paper=args.paper, gap_mm=args.gap_mm, title=f"Premodern basic lands ({len(cards)} artworks)")
    print(f"[pdf] wrote {out} ({out.stat().st_size / 1e6:.1f} MB)")
    ok = verify(out, args.paper, out.with_name(out.stem + "_page1.png"))

    print("\n=== Summary ===")
    print(f"Basic-land artworks: {len(cards)} (list in data/lands.csv)")
    if failed:
        print(f"Image failures:      {len(failed)} — {', '.join(failed)} (re-run to retry)")
    print(f"Sheets:              {sheets} × {args.paper} ({per_page} per sheet)")
    print(f"Verification:        {'OK' if ok else 'FAILED'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
