"""Step 2: rank cards by how many decks play them."""
import csv
from collections import defaultdict

from .config import BASIC_LANDS, DATA
from .names import normalize


def rank(decks: list[dict], include_sideboard: bool = True) -> list[dict]:
    stats: dict[str, dict] = {}
    for deck in decks:
        in_deck = set()
        sections = ["mainboard"] + (["sideboard"] if include_sideboard else [])
        for section in sections:
            for entry in deck.get(section, []):
                key = normalize(entry["name"])
                if key in BASIC_LANDS:
                    continue
                s = stats.setdefault(key, {"name": entry["name"], "decks": 0, "total": 0, "main": 0, "side": 0})
                s["total"] += entry["qty"]
                s["main" if section == "mainboard" else "side"] += entry["qty"]
                in_deck.add(key)
        for key in in_deck:
            stats[key]["decks"] += 1

    ranked = sorted(stats.values(), key=lambda s: (-s["decks"], -s["total"], s["name"].lower()))
    for i, s in enumerate(ranked, 1):
        s["rank"] = i
        s["deck_pct"] = round(100 * s["decks"] / max(len(decks), 1), 1)

    with open(DATA / "card_ranking.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["rank", "name", "decks", "deck_pct", "total", "main", "side"])
        w.writeheader()
        w.writerows(ranked)
    print(f"[rank] {len(ranked)} unique non-basic cards across {len(decks)} decks"
          f" (sideboards {'included' if include_sideboard else 'excluded'})")
    return ranked
