"""Populate datalake/<set>/<color>/<card>.md and card_imgs/ with every card in the Premodern sets.

    ../.venv/bin/python populate.py                  # everything
    ../.venv/bin/python populate.py --sets usg ulg   # only some sets
    ../.venv/bin/python populate.py --no-images      # markdown only

Card data comes from the Scryfall bulk file shared with premodern_cube. Safe to re-run: markdown
is rewritten, and images already on disk are skipped.
"""
import argparse
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP.parent))

from premodern_cube.config import ensure_dirs  # noqa: E402
from premodern_cube.lands import PREMODERN_SETS  # noqa: E402
from premodern_cube.net import PoliteSession  # noqa: E402
from premodern_cube.scryfall import SKIP_LAYOUTS, color_group, ensure_bulk, image_uris, iter_bulk  # noqa: E402

DATALAKE = APP / "datalake"
IMAGES = APP / "card_imgs"
COLORS = ["white", "blue", "black", "red", "green", "multicolor", "colorless", "land"]  # color_group() order


def slug(text: str) -> str:
    text = text.replace("Æ", "Ae").replace("æ", "ae").replace("'", "").replace("’", "")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def number_key(card: dict) -> tuple:
    num = card["collector_number"]
    return int(re.sub(r"\D", "", num) or 0), num


def load_cards(sets: set[str]) -> dict[str, list[dict]]:
    """Cards per set, keeping one printing per artwork (drops e.g. 7th Edition's duplicate foil entries)."""
    best: dict[tuple, dict] = {}

    def pref(c: dict) -> tuple:
        return not c["collector_number"].isdigit(), number_key(c)

    for card in iter_bulk(ensure_bulk()):
        if card.get("set") not in sets or card.get("layout") in SKIP_LAYOUTS or card.get("digital"):
            continue
        if not card.get("multiverse_ids"):  # Chinese alternate art, misprints, foil variants: not on Gatherer
            continue
        key = (card["set"], card["name"], card.get("illustration_id") or card["id"])
        if key not in best or pref(card) < pref(best[key]):
            best[key] = card
    by_set = defaultdict(list)
    for card in best.values():
        by_set[card["set"]].append(card)
    return {s: sorted(cards, key=number_key) for s, cards in by_set.items()}


def gatherer_url(card: dict) -> str:
    return f"https://gatherer.wizards.com/Pages/Card/Details.aspx?multiverseid={card['multiverse_ids'][0]}"


def face_markdown(face: dict) -> list[str]:
    out = []
    if face.get("mana_cost"):
        out.append(f"- **Mana cost:** {face['mana_cost']}")
    out.append(f"- **Type:** {face.get('type_line', '')}")
    if face.get("power") is not None:
        out.append(f"- **Power / Toughness:** {face['power']}/{face['toughness']}")
    if face.get("oracle_text"):
        out += ["", "**Oracle text**", "", face["oracle_text"].replace("\n", "\n\n")]
    if face.get("flavor_text"):
        out += ["", "**Flavor text**", ""] + [f"> {line}  " for line in face["flavor_text"].split("\n")]
    return out


def render(card: dict, color: str, image_ref: str | None) -> str:
    meta = {
        "name": card["name"],
        "set": card["set"],
        "set_name": card["set_name"],
        "collector_number": card["collector_number"],
        "released_at": card["released_at"],
        "color": color,
        "colors": card.get("colors") or [],
        "color_identity": card.get("color_identity") or [],
        "mana_cost": card.get("mana_cost", ""),
        "mana_value": card.get("cmc", 0),
        "type_line": card.get("type_line", ""),
        "power": card.get("power"),
        "toughness": card.get("toughness"),
        "rarity": card["rarity"],
        "artist": card.get("artist", ""),
        "keywords": card.get("keywords") or [],
        "reserved": bool(card.get("reserved")),
        "premodern": card["legalities"].get("premodern"),
        "scryfall_id": card["id"],
        "oracle_id": card.get("oracle_id"),
        "multiverse_ids": card["multiverse_ids"],
        "gatherer": gatherer_url(card),
        "scryfall": card["scryfall_uri"].split("?")[0],
        "image": image_ref,
    }
    # JSON scalars and lists are valid YAML, so this needs no YAML dependency.
    lines = ["---", *(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in meta.items()), "---", "",
             f"# {card['name']}", ""]
    if image_ref:
        lines += [f"![{card['name']}]({image_ref})", ""]
    faces = card.get("card_faces")
    if faces:
        for face in faces:
            lines += [f"## {face['name']}", "", *face_markdown(face), ""]
    else:
        lines += [*face_markdown(card), ""]
    lines += ["## Printing", "",
              f"- **Set:** {card['set_name']} ({card['set'].upper()}) #{card['collector_number']}",
              f"- **Rarity:** {card['rarity']}",
              f"- **Artist:** {card.get('artist', '')}",
              f"- **Premodern:** {meta['premodern']}", "",
              "## Links", "", f"- [Gatherer]({meta['gatherer']})", f"- [Scryfall]({meta['scryfall']})", ""]
    return "\n".join(lines)


def write_set(cards: list[dict]) -> list[tuple[str, Path]]:
    """Write one set's markdown files; return its (image URL, destination) pairs."""
    set_dir = DATALAKE / f"{cards[0]['set']}-{slug(cards[0]['set_name'])}"
    for color in COLORS:
        (set_dir / color).mkdir(parents=True, exist_ok=True)
    copies = Counter(slug(c["name"]) for c in cards)
    images = []
    for card in cards:
        name = slug(card["name"])
        number = card["collector_number"].replace("★", "s").replace("†", "d")
        if copies[name] > 1:  # several artworks in this set, e.g. basic lands
            name += f"-{number}"
        color = COLORS[color_group(card)]
        path = set_dir / color / f"{name}.md"
        ref = None
        url = (image_uris(card) or {}).get("large")
        if url:
            img = IMAGES / f"{card['set']}-{name}.jpg"
            images.append((url, img))
            ref = Path(os.path.relpath(img, path.parent)).as_posix()
        path.write_text(render(card, color, ref), "utf-8")
    print(f"  {set_dir.name}: {len(cards)} cards")
    return images


def download(images: list[tuple[str, Path]], workers: int = 4) -> int:
    todo = [(u, p) for u, p in images if not p.exists()]
    print(f"[images] {len(images) - len(todo)} already on disk, {len(todo)} to download")
    sess = PoliteSession(delay=0.05)

    def fetch(url: str, dest: Path) -> None:
        tmp = dest.with_suffix(".part")
        tmp.write_bytes(sess.get(url).content)
        tmp.replace(dest)

    failed = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fetch, u, p): p for u, p in todo}
        for i, fut in enumerate(as_completed(futures), 1):
            if fut.exception():
                failed += 1
                print(f"  ! {futures[fut].name}: {fut.exception()}")
            if i % 250 == 0 or i == len(todo):
                print(f"  {i}/{len(todo)}", flush=True)
    return failed


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sets", nargs="+", metavar="CODE", help="only these set codes (default: all Premodern sets)")
    ap.add_argument("--no-images", action="store_true", help="write the markdown only")
    args = ap.parse_args()
    sets = {s.lower() for s in args.sets} if args.sets else set(PREMODERN_SETS)
    if sets - PREMODERN_SETS:
        ap.error(f"not Premodern sets: {', '.join(sorted(sets - PREMODERN_SETS))}")

    ensure_dirs()
    IMAGES.mkdir(exist_ok=True)
    by_set = load_cards(sets)
    if sets - by_set.keys():
        print(f"! no cards found for: {', '.join(sorted(sets - by_set.keys()))}")
    images = []
    for cards in sorted(by_set.values(), key=lambda cs: cs[0]["released_at"]):
        images += write_set(cards)
    print(f"[datalake] {sum(map(len, by_set.values()))} cards in {len(by_set)} sets")
    failed = 0 if args.no_images else download(images)
    if failed:
        print(f"! {failed} images failed; run again to retry them")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
