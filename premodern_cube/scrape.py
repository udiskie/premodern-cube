"""Step 1: scrape the decklists from premodernchronicles.com (cached)."""
import json
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .config import DATA, HTML_DIR, SITE
from .net import PoliteSession

LISTING_URL = f"{SITE}/decks"
CARD_LINE = re.compile(r"^\s*(\d+)\s*[×xX]\s*(.+?)\s*$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _cache_path(url: str):
    slug = urlparse(url).path.strip("/").replace("/", "__") or "index"
    return HTML_DIR / f"{slug}.html"


def fetch_html(sess: PoliteSession, url: str, refresh: bool = False) -> tuple[str, bool]:
    """Return (html, fetched_from_network)."""
    path = _cache_path(url)
    if path.exists() and not refresh:
        return path.read_text("utf-8"), False
    html = sess.get(url).text
    tmp = path.with_suffix(".tmp")
    tmp.write_text(html, "utf-8")
    tmp.replace(path)
    return html, True


def _root(html: str):
    soup = BeautifulSoup(html, "html.parser")
    return soup.find(id="seo-static") or soup


def parse_listing(html: str) -> list[dict]:
    root = _root(html)
    heading = next((h for h in root.find_all("h2") if re.match(r"All \d+ decklists", h.get_text(strip=True))), None)
    items = heading.find_next("ul").find_all("li", recursive=False) if heading else root.find_all("li")
    decks, seen = [], set()
    for li in items:
        a = li.find("a", href=True)
        if not a or not a["href"].startswith("/decks/"):
            continue
        url = urljoin(SITE, a["href"])
        if url in seen:
            continue
        seen.add(url)
        name = a.get_text(strip=True)
        tail = li.get_text().strip()[len(name):].lstrip(" :")
        parts = [p.strip() for p in tail.split("·") if p.strip()]
        date = parts.pop() if parts and DATE.match(parts[-1]) else ""
        decks.append({
            "url": url,
            "name": name,
            "placement": parts[0] if parts else "",
            "event": parts[1] if len(parts) > 1 else "",
            "location": " · ".join(parts[2:]),
            "date": date,
        })
    return decks


def parse_deck(html: str) -> dict:
    root = _root(html)
    out = {"mainboard": [], "sideboard": []}
    h1 = root.find("h1")
    if h1:
        out["page_title"] = h1.get_text(strip=True)
    meta = root.find("p", class_="seo-meta")
    if meta:
        m = re.search(r"(\d+)\s+players", meta.get_text())
        if m:
            out["players"] = int(m.group(1))
    for h2 in root.find_all("h2"):
        section = h2.get_text(strip=True).lower()
        if section not in out:
            continue
        ul = h2.find_next_sibling("ul")
        if not ul:
            continue
        for li in ul.find_all("li"):
            m = CARD_LINE.match(" ".join(li.get_text(" ").split()))
            if m:
                out[section].append({"qty": int(m.group(1)), "name": m.group(2)})
    return out


def scrape(refresh_listing: bool = False) -> list[dict]:
    sess = PoliteSession(delay=1.0)
    html, _ = fetch_html(sess, LISTING_URL, refresh=refresh_listing)
    listing = parse_listing(html)
    print(f"[scrape] listing: {len(listing)} decks")
    decks, fetched = [], 0
    for i, entry in enumerate(listing, 1):
        try:
            html, from_net = fetch_html(sess, entry["url"])
        except Exception as exc:  # keep going; a re-run will retry this one
            print(f"  ! failed {entry['url']}: {exc}")
            continue
        fetched += from_net
        if from_net:
            print(f"  [{i}/{len(listing)}] fetched {entry['url']}")
        deck = {**entry, **parse_deck(html)}
        if not deck["mainboard"]:
            print(f"  ! no mainboard parsed for {entry['url']}")
        decks.append(deck)
    print(f"[scrape] {len(decks)} decks parsed ({fetched} fetched from network, rest from cache)")
    (DATA / "decks.json").write_text(json.dumps(decks, indent=1, ensure_ascii=False), "utf-8")
    return decks
