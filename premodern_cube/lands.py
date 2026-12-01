"""Basic lands: every distinct artwork printed in a Premodern-legal edition."""
from .scryfall import ensure_bulk, is_usable, iter_bulk

# The Premodern card pool: Fourth Edition through Scourge (29 sets). Portal and Starter sets
# are not Premodern editions, so their basics are left out.
PREMODERN_SETS = {
    "4ed", "ice", "chr", "hml", "all", "mir", "vis", "5ed", "wth", "tmp", "sth", "exo",
    "usg", "ulg", "6ed", "uds", "mmq", "nem", "pcy", "inv", "pls", "7ed", "apc",
    "ody", "tor", "jud", "ons", "lgn", "scg",
}
LAND_ORDER = ["Plains", "Island", "Swamp", "Mountain", "Forest"]


def _land_type(name: str) -> str:
    return name.replace("Snow-Covered ", "")


def _pref(card: dict) -> tuple:
    """Which printing to keep when the same artwork appears in several sets."""
    return (not is_usable(card), card.get("border_color") != "black", card.get("lang") != "en",
            card.get("released_at", "9999"), card.get("collector_number", ""))


def select_basics() -> list[dict]:
    by_art: dict[str, dict] = {}
    for card in iter_bulk(ensure_bulk()):
        if card.get("set") not in PREMODERN_SETS or not card.get("type_line", "").startswith(("Basic Land", "Basic Snow Land")):
            continue
        if _land_type(card["name"]) not in LAND_ORDER:
            continue
        art = card.get("illustration_id") or card["id"]
        if art not in by_art or _pref(card) < _pref(by_art[art]):
            by_art[art] = card
    cards = sorted(by_art.values(), key=lambda c: (
        LAND_ORDER.index(_land_type(c["name"])), c["name"].startswith("Snow"),
        c.get("released_at", ""), int("".join(ch for ch in c["collector_number"] if ch.isdigit()) or 0)))
    counts = {t: sum(_land_type(c["name"]) == t for c in cards) for t in LAND_ORDER}
    print(f"[lands] {len(cards)} distinct basic-land artworks: "
          + ", ".join(f"{n} {t}" for t, n in counts.items()))
    return cards
