"""Brews from the app's datalake (premodern_app/datalake/brews/*.md) → one printable proxy PDF.

The PDF holds the main deck, then the sideboard, then the testing pool, one image per copy.
"""
import json
import re
from pathlib import Path

from .config import OUTPUT
from .images import download_all, prepare
from .lands import select_basics
from .names import normalize
from .pdf import PAPERS, build
from .scryfall import match
from .verify import verify

BREWS_OUT = OUTPUT / "brews"
BOARDS = ("Mainboard", "Sideboard", "Testing pool")
BASICS = {"Plains", "Island", "Swamp", "Mountain", "Forest"}


def read(path: Path) -> tuple[str, dict[str, list[tuple[str, int]]]]:
    """The brew's name and its boards as (card name, copies), in file order."""
    text = path.read_text("utf-8")
    name = re.search(r"^name: (.+)$", text, re.M)
    boards = {}
    for title in BOARDS:
        m = re.search(rf"^## {re.escape(title)} \(\d+\)\n(.*?)(?=^## |\Z)", text, re.M | re.S)
        boards[title] = [(n, int(q)) for q, n in re.findall(r"^- (\d+) \[(.+?)\]\(", m.group(1), re.M)] if m else []
    return (json.loads(name.group(1)) if name else path.stem), boards


def build_brew(path: Path, paper: str = "tabloid", gap_mm: float = 0.0, lossless: bool = False, pages: int = 0) -> int:
    name, boards = read(path)
    if not boards["Mainboard"]:
        print(f"[brew] ! no main deck found in {path}")
        return 1
    spells = sorted({n for cards in boards.values() for n, _ in cards} - BASICS)
    chosen, _ = match(spells)

    # Basic lands rotate through the black-bordered Premodern artworks, as in the deck PDFs.
    arts: dict[str, list[dict]] = {}
    if any(n in BASICS for cards in boards.values() for n, _ in cards):
        for card in select_basics():
            if card["name"] in BASICS and card.get("border_color") == "black":
                arts.setdefault(card["name"], []).append(card)

    cards, missing, seen = [], [], {}
    for board in BOARDS:
        for card_name, qty in boards[board]:
            for _ in range(qty):
                k = seen[card_name] = seen.get(card_name, -1) + 1
                card = arts[card_name][k % len(arts[card_name])] if card_name in arts else chosen.get(normalize(card_name))
                (cards.append(card) if card else missing.append(card_name))

    failed = download_all(list({c["id"]: c for c in cards}.values()))
    paths = {c["id"]: prepare(c, lossless=lossless) for c in cards}
    images = [paths[c["id"]] for c in cards if paths.get(c["id"])]
    if pages:
        images = images[: pages * PAPERS[paper][2] * PAPERS[paper][3]]

    BREWS_OUT.mkdir(parents=True, exist_ok=True)
    out = BREWS_OUT / (f"{path.stem}.pdf" if paper == "tabloid" else f"{path.stem}_{paper}.pdf")
    sheets = build(images, out, paper=paper, gap_mm=gap_mm, title=f"{name} (Premodern brew, proxies)")
    ok = verify(out, paper) and not missing and len(images) == len(cards)

    counts = ", ".join(f"{sum(q for _, q in boards[b])} {b.lower()}" for b in BOARDS if boards[b])
    print(f"\n[brew] {name}: {len(images)} cards ({counts}) → {out}, {sheets} sheets")
    if missing:
        print(f"[brew] ! not found on Scryfall: {', '.join(sorted(set(missing)))}")
    if failed:
        print(f"[brew] ! image downloads failed: {', '.join(failed)} (run again to retry)")
    print(f"[brew] verification: {'OK' if ok else 'FAILED'}")
    return 0 if ok else 1
