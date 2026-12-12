"""Fetch Premodern tournament decklists from mtgtop8.com into datalake/decks/<archetype>/*.md.

    ../.venv/bin/python fetch_decks.py                          # the 100 newest decks
    ../.venv/bin/python fetch_decks.py --limit 500
    ../.venv/bin/python fetch_decks.py --since 2026-11-01 --limit 0   # everything since a date
    ../.venv/bin/python fetch_decks.py --player Disengal

Each new deck costs one request, and robots.txt asks for 5 seconds between requests, so 100 decks
take about 9 minutes. Decks already on disk are skipped, so an interrupted run can just be restarted.
"""
import argparse
import json
import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

from bs4 import BeautifulSoup

from populate import DATALAKE, slug  # also puts the repo root on sys.path
from premodern_cube.names import normalize
from premodern_cube.net import PoliteSession

SITE = "https://www.mtgtop8.com"
CRAWL_DELAY = 5  # seconds, from mtgtop8.com/robots.txt
DECKS = DATALAKE / "decks"
DECK_HREF = re.compile(r"event\?e=(\d+)&d=(\d+)")
CARD_LINE = re.compile(r"^(\d+)\s+(.+)$")


def get_text(sess: PoliteSession, path: str, **params) -> str:
    # The site declares ISO-8859-1; cp1252 is the superset browsers actually use for it.
    return sess.get(f"{SITE}/{path}", params=params).content.decode("cp1252", "replace")


def parse_search(html: str) -> list[dict]:
    decks = []
    for row in BeautifulSoup(html, "html.parser").find_all("tr", class_="hover_tr"):
        cells = row.find_all("td")
        link = row.find("a", href=DECK_HREF)
        if not link or len(cells) != 8:
            continue
        event_id, deck_id = DECK_HREF.search(link["href"]).groups()
        _, name, player, _, event, level, rank, day = cells
        decks.append({
            "deck_id": int(deck_id),
            "archetype": name.get_text(strip=True) or "Unknown",
            "player": player.get_text(strip=True),
            "event": event.get_text(strip=True),
            "event_id": int(event_id),
            "event_level": len(level.find_all("img", src=re.compile("star"))),
            "rank": rank.get_text(strip=True),
            "date": datetime.strptime(day.get_text(strip=True), "%d/%m/%y").date().isoformat(),
            "source": f"{SITE}/event?e={event_id}&d={deck_id}&f=PREM",
        })
    return decks


def parse_decklist(text: str) -> tuple[list, list]:
    main, side = [], []
    board = main
    for line in text.splitlines():
        line = line.strip()
        if line.lower() == "sideboard":
            board = side
        elif m := CARD_LINE.match(line):
            board.append((int(m[1]), m[2]))
    return main, side


def card_index() -> dict[str, Path]:
    """Normalised card name -> its earliest markdown file in the datalake."""
    best: dict[str, tuple] = {}
    for path in DATALAKE.glob("*/*/*.md"):
        if DECKS in path.parents:
            continue
        meta = {}
        for line in path.read_text("utf-8").split("\n---", 1)[0].splitlines()[1:]:
            key, _, value = line.partition(": ")
            if key in ("name", "released_at"):
                meta[key] = json.loads(value)
        key, entry = normalize(meta["name"]), (meta["released_at"], path)
        best[key] = min(best.get(key, entry), entry)
    return {k: path for k, (_, path) in best.items()}


def render(deck: dict, main: list, side: list, folder: Path, index: dict[str, Path], unknown: set[str],
           credit: str = "MTGTop8") -> str:
    def board(title: str, cards: list) -> list[str]:
        out = [f"## {title} ({sum(q for q, _ in cards)})", ""]
        for qty, name in cards:
            path = index.get(normalize(name))
            if path:
                out.append(f"- {qty} [{name}]({Path(os.path.relpath(path, folder)).as_posix()})")
            else:
                unknown.add(name)
                out.append(f"- {qty} {name}")
        return out + [""]

    meta = {**deck, "mainboard_count": sum(q for q, _ in main), "sideboard_count": sum(q for q, _ in side)}
    return "\n".join([
        "---", *(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in meta.items()), "---", "",
        f"# {deck['archetype']} by {deck['player']}", "",
        f"- **Event:** {deck['event']}", f"- **Date:** {deck['date']}", f"- **Rank:** {deck['rank']}",
        f"- **Source:** [{credit}]({deck['source']})", "",
        *board("Mainboard", main), *board("Sideboard", side)])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int, default=100, help="max new decks to fetch, 0 = no limit (default 100)")
    ap.add_argument("--since", type=date.fromisoformat, metavar="YYYY-MM-DD")
    ap.add_argument("--until", type=date.fromisoformat, metavar="YYYY-MM-DD")
    ap.add_argument("--player", help="only decks by this player")
    args = ap.parse_args()

    query = {"format": "PREM"}
    if args.since:
        query["date_start"] = args.since.strftime("%d/%m/%Y")
    if args.until:
        query["date_end"] = args.until.strftime("%d/%m/%Y")
    if args.player:
        query["player"] = args.player

    DECKS.mkdir(parents=True, exist_ok=True)
    index = card_index()
    ids = (p.stem.rsplit("-", 1)[1] for p in DECKS.glob("*/*.md"))
    have = {int(i) for i in ids if i.isdigit()}  # fetch_topdeck.py's ids start with "td"
    print(f"[decks] {len(index)} card names indexed, {len(have)} decks already on disk")
    sess = PoliteSession(delay=CRAWL_DELAY)
    saved, failed, unknown, page = 0, 0, set(), 0
    done = False
    while not done:
        page += 1
        html = get_text(sess, "search", **query, current_page=page)
        decks = parse_search(html)
        if page == 1:
            total = re.search(r"(\d+) decks? matching", html)
            print(f"[decks] {total[1] if total else '?'} decks match on MTGTop8")
            if not decks and total and int(total[1]):
                print("! no rows parsed; the site's layout has probably changed")
                return 1
        if not decks:
            break
        for deck in decks:
            if deck["deck_id"] in have:
                continue
            if args.limit and saved + failed >= args.limit:
                done = True
                break
            try:
                main_board, side = parse_decklist(get_text(sess, "mtgo", d=deck["deck_id"]))
                if not main_board:
                    raise ValueError("empty decklist")
            except Exception as exc:  # keep going; a re-run retries this one
                failed += 1
                print(f"  ! deck {deck['deck_id']}: {exc}")
                continue
            folder = DECKS / (slug(deck["archetype"]) or "unknown")
            folder.mkdir(exist_ok=True)
            path = folder / f"{deck['date']}-{slug(deck['player']) or 'unknown'}-{deck['deck_id']}.md"
            path.write_text(render(deck, main_board, side, folder, index, unknown), "utf-8")
            have.add(deck["deck_id"])
            saved += 1
            if saved % 10 == 0:
                print(f"  {saved} saved (at {deck['date']})", flush=True)
    print(f"[decks] {saved} new decks saved, {failed} failed, {len(have)} on disk")
    if unknown:
        print(f"! not in the datalake, left unlinked: {', '.join(sorted(unknown))}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
