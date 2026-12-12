"""Fetch decklists from the major Premodern tournaments on TopDeck.gg into datalake/decks/<archetype>/*.md.

    ../.venv/bin/python fetch_topdeck.py                 # major tournaments, all history
    ../.venv/bin/python fetch_topdeck.py --list          # only show which tournaments qualify
    ../.venv/bin/python fetch_topdeck.py --top 8         # only the top 8 of each
    ../.venv/bin/python fetch_topdeck.py --min-players 64 --since 2026-01-01

"Major" means at least --min-players players, or at least 16 and a name that says championship,
nationals or qualifier. Needs TOPDECK_API_KEY in premodern_app/.env or the environment.
Data provided by TopDeck.gg (https://topdeck.gg); their terms require that credit wherever it is used.
"""
import argparse
import hashlib
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone

import requests

from fetch_decks import DECKS, card_index, render
from populate import APP, slug
from premodern_cube.config import USER_AGENT
from premodern_cube.names import normalize

API = "https://topdeck.gg/api/v2/tournaments"
REQUEST_GAP = 12.5  # seconds; this endpoint allows 5 requests a minute
WINDOW = timedelta(days=180)
FIRST_EVENT = date(2024, 1, 1)  # the oldest Premodern event on the site is from March 2024
MAJOR_NAME = re.compile(r"champ|campeonato|national|nacional|qualifier|\bptq\b|\brcq\b", re.I)
MAJOR_NAME_MIN = 16
TEST_EVENT = re.compile(r"\b(test|prueba)\b", re.I)


def api_key() -> str:
    key = os.environ.get("TOPDECK_API_KEY", "")
    env = APP / ".env"
    if not key and env.exists():
        m = re.search(r"^\s*(?:export\s+)?TOPDECK_API_KEY\s*=\s*(.+?)\s*$", env.read_text("utf-8"), re.M)
        key = m[1].strip("\"'") if m else ""
    if not key:
        sys.exit("TOPDECK_API_KEY not found in premodern_app/.env or the environment")
    return key


def query(key: str, start: date, end: date) -> list[dict]:
    def stamp(d: date) -> int:
        return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())

    body = {"game": "Magic: The Gathering", "format": "Premodern", "start": stamp(start), "end": stamp(end) - 1,
            "columns": ["name", "id", "decklist", "wins", "draws", "losses"]}
    for _ in range(4):
        resp = requests.post(API, json=body, headers={"Authorization": key, "User-Agent": USER_AGENT}, timeout=180)
        if resp.status_code != 429 and resp.status_code < 500:
            break
        wait = resp.headers.get("Retry-After", "")
        time.sleep(int(wait) if wait.isdigit() else 60)
    resp.raise_for_status()
    return resp.json()


def is_major(t: dict, min_players: int) -> bool:
    players, name = len(t["standings"]), t["tournamentName"]
    if TEST_EVENT.search(name):
        return False
    return players >= min_players or (players >= MAJOR_NAME_MIN and bool(MAJOR_NAME.search(name)))


def split_halves(index: dict) -> dict[str, str]:
    """{"ice": "Fire // Ice"}: some TopDeck lists name a split card by one half only."""
    return {half: key.title() for key in index if " // " in key for half in key.split(" // ") if half not in index}


def board(deck_obj: dict, section: str, halves: dict[str, str]) -> list[tuple[int, str]]:
    return [(card["count"], halves.get(normalize(name), name)) for name, card in (deck_obj.get(section) or {}).items()]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--since", type=date.fromisoformat, default=FIRST_EVENT, metavar="YYYY-MM-DD")
    ap.add_argument("--min-players", type=int, default=32, help="default 32")
    ap.add_argument("--top", type=int, default=0, metavar="N", help="only the top N decks per tournament (default all)")
    ap.add_argument("--list", action="store_true", help="show the qualifying tournaments without saving decks")
    args = ap.parse_args()

    key = api_key()
    tournaments: dict[str, dict] = {}
    start, end = args.since, datetime.now(timezone.utc).date() + timedelta(days=1)
    while start < end:
        stop = min(start + WINDOW, end)
        tournaments.update((t["TID"], t) for t in query(key, start, stop))
        start = stop
        if start < end:
            time.sleep(REQUEST_GAP)
    major = sorted((t for t in tournaments.values() if is_major(t, args.min_players)), key=lambda t: t["startDate"])
    print(f"[topdeck] {len(tournaments)} Premodern tournaments, {len(major)} major")

    index = {} if args.list else card_index()
    halves = split_halves(index)
    on_disk = {p.stem.rsplit("-", 1)[1]: p for p in DECKS.glob("*/*-td*.md")}
    unknown: set[str] = set()
    saved = 0
    for t in major:
        day = datetime.fromtimestamp(t["startDate"], timezone.utc).date().isoformat()
        players = t["standings"]
        # Standings come in finishing order. Entries without deckObj are hidden lists or links to other sites.
        ranked = [(i, p) for i, p in enumerate(players, 1) if (p.get("deckObj") or {}).get("Mainboard")]
        if args.top:
            ranked = [(i, p) for i, p in ranked if i <= args.top]
        print(f"  {day}  {len(players):3} players  {len(ranked):3} decks  {t['tournamentName'].strip()}")
        if args.list:
            continue
        for rank, p in ranked:
            # Hashed so that a player's TopDeck account id isn't stored.
            deck_id = "td" + hashlib.sha1(f"{t['TID']}/{p.get('id') or p['name']}".encode()).hexdigest()[:10]
            deck = {
                "deck_id": deck_id,
                "archetype": p.get("archetype") or p.get("archetypeInput") or "Unknown",
                "player": p["name"].strip(),
                "event": t["tournamentName"].strip(),
                "event_id": t["TID"],
                "event_players": len(players),
                "rank": str(rank),
                "record": f"{p.get('wins', 0)}-{p.get('losses', 0)}-{p.get('draws', 0)}",
                "date": day,
                "source": f"https://topdeck.gg/event/{t['TID']}",
            }
            folder = DECKS / (slug(deck["archetype"]) or "unknown")
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"{day}-{slug(deck['player']) or 'unknown'}-{deck_id}.md"
            text = render(deck, board(p["deckObj"], "Mainboard", halves),
                          board(p["deckObj"], "Sideboard", halves),
                          folder, index, unknown, credit="TopDeck.gg")
            path.write_text(text + "\nData provided by [TopDeck.gg](https://topdeck.gg)\n", "utf-8")
            old = on_disk.get(deck_id)
            if old and old != path:  # TopDeck relabelled the archetype or player since the last run
                old.unlink()
            saved += 1
    if not args.list:
        print(f"[topdeck] {saved} decks saved")
    if unknown:
        print(f"! not in the datalake, left unlinked: {', '.join(sorted(unknown))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
