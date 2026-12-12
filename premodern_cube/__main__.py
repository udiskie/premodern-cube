"""CLI: python -m premodern_cube --count 360 --paper tabloid"""
import argparse
import csv
import sys
from pathlib import Path

from . import config
from .images import download_all, prepare
from .lands import select_basics
from . import premodernmagic as pmm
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
    ap.add_argument("--preview", action="store_true", help="also save a PNG preview of sheet 1 next to each PDF")
    ap.add_argument("--lands", action="store_true",
                    help="instead of the cube, print every basic-land artwork from the Premodern editions (output/lands.pdf)")
    ap.add_argument("--premodernmagic-decks", action="store_true",
                    help="one PDF per decklist on premodernmagic.com/decks, with a decklist card first (output/decks/)")
    ap.add_argument("--brew", metavar="FILE", default=None,
                    help="one PDF for a brew from premodern_app/datalake/brews/: main deck, sideboard, then testing pool (output/brews/)")
    args = ap.parse_args(argv)
    config.ensure_dirs()

    if args.brew:
        from .brew import build_brew
        return build_brew(Path(args.brew), paper=args.paper, gap_mm=args.gap_mm, lossless=args.lossless, pages=args.pages)
    if args.lands:
        return build_lands(args)
    if args.premodernmagic_decks:
        return build_premodernmagic_decks(args)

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

    ok = verify(out, args.paper, out.with_name(out.stem + "_page1.png") if args.preview else None)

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
    ok = verify(out, args.paper, out.with_name(out.stem + "_page1.png") if args.preview else None)

    print("\n=== Summary ===")
    print(f"Basic-land artworks: {len(cards)} (list in data/lands.csv)")
    if failed:
        print(f"Image failures:      {len(failed)} — {', '.join(failed)} (re-run to retry)")
    print(f"Sheets:              {sheets} × {args.paper} ({per_page} per sheet)")
    print(f"Verification:        {'OK' if ok else 'FAILED'}")
    return 0 if ok else 1


def build_premodernmagic_decks(args) -> int:
    decks = pmm.fetch(refresh=args.refresh_listing)
    names = sorted({n for d in decks for cards in d["main"].values() for n, _ in cards} |
                   {n for d in decks for n, _ in d["sideboard"]})
    spells = [n for n in names if n not in pmm.BASICS]
    chosen, unmatched = match(spells)

    # Basic lands rotate through the black-bordered artworks of the Premodern editions.
    arts: dict[str, list[dict]] = {}
    for card in select_basics():
        if card["name"] in pmm.BASICS and card.get("border_color") == "black":
            arts.setdefault(card["name"], []).append(card)

    def printing(name: str, copy: int) -> dict | None:
        if name in arts:
            return arts[name][copy % len(arts[name])]
        return chosen.get(normalize(name))

    plans = []
    for d in decks:
        cards, missing = [], []
        entries = [(n, q) for group in d["main"].values() for n, q in group] + d["sideboard"]
        seen: dict[str, int] = {}
        for name, qty in entries:
            for _ in range(qty):
                k = seen.get(name, 0)
                seen[name] = k + 1
                card = printing(name, k)
                (cards.append(card) if card else missing.append(name))
        plans.append((d, cards, sorted(set(missing))))

    unique = {c["id"]: c for _, cards, _ in plans for c in cards}
    failed = download_all(list(unique.values()))
    paths = {cid: prepare(c, lossless=args.lossless) for cid, c in unique.items()}

    pmm.DECKS_DIR.mkdir(parents=True, exist_ok=True)
    all_ok, per_page = True, PAPERS[args.paper][2] * PAPERS[args.paper][3]
    print()
    for d, cards, missing in plans:
        stem = pmm.slug(d["name"])
        (pmm.DECKS_DIR / f"premodernmagic.com__{d['name']}__.txt").write_bytes(pmm.text_export(d).encode("utf-8"))
        items = [pmm.decklist_card(d)] + [paths[c["id"]] for c in cards if paths.get(c["id"])]
        if args.pages:
            items = items[: args.pages * per_page]
        out = pmm.DECKS_DIR / (f"{stem}.pdf" if args.paper == "tabloid" else f"{stem}_{args.paper}.pdf")
        sheets = build(items, out, paper=args.paper, gap_mm=args.gap_mm, title=f"{d['name']} (Premodern)")
        print(f"[deck] {d['name']}: {len(cards)} cards + decklist → {out.name}, {sheets} sheets"
              + (f" — MISSING: {', '.join(missing)}" if missing else ""))
        all_ok &= verify(out, args.paper, out.with_name(out.stem + "_page1.png") if args.preview else None) and not missing

    print("\n=== Summary ===")
    print(f"Decks:            {len(decks)} (PDFs and .txt lists in {pmm.DECKS_DIR})")
    print(f"Unmatched names:  {len(unmatched)}" + (f" — {', '.join(unmatched)}" if unmatched else ""))
    if failed:
        print(f"Image failures:   {len(failed)} — {', '.join(failed)} (re-run to retry)")
    print(f"Verification:     {'OK' if all_ok else 'FAILED'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
