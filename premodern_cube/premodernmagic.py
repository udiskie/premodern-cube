"""Decklists from premodernmagic.com/decks → one printable PDF per deck, led by a decklist card."""
import json
import re
from collections import Counter

from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth

from .config import CACHE, OUTPUT
from .net import PoliteSession

# The /decks page is an Angular app; its "download text file" button renders this JSON client-side.
DECKS_URL = "https://premodernmagic.com/_serverside/get-decks.php"
CACHE_FILE = CACHE / "premodernmagic" / "get-decks.json"
DECKS_DIR = OUTPUT / "decks"
BASICS = ["Plains", "Island", "Swamp", "Mountain", "Forest"]


def _fix_name(name: str) -> str:
    # The site's data has some unicode escapes with the backslash lost, e.g. "Hurkylu00b4s Recall".
    return re.sub(r"u00([0-9a-fA-F]{2})", lambda m: chr(int(m.group(1), 16)), name).strip()


def fetch(refresh: bool = False) -> list[dict]:
    CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    if refresh or not CACHE_FILE.exists():
        data = PoliteSession(delay=1.0).get(DECKS_URL).text
        CACHE_FILE.write_text(data, "utf-8")
    raw = json.loads(CACHE_FILE.read_text("utf-8"))["decks"]
    decks = []
    for d in raw:
        groups: dict[str, Counter] = {}
        for card in d["main"]:  # keep the site's group order (first appearance)
            group = card.get("spellGroup", "Others").capitalize()
            groups.setdefault(group, Counter())[_fix_name(card["cardName"])] += 1
        decks.append({
            "id": d["id"], "name": d["name"], "type": d.get("type", "").capitalize(),
            "main": {g: sorted(c.items(), key=lambda kv: kv[0]) for g, c in groups.items()},
            "sideboard": sorted(Counter(_fix_name(c["cardName"]) for c in d["sideboard"]).items()),
        })
    print(f"[premodernmagic] {len(decks)} decks")
    return decks


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def text_export(deck: dict) -> str:
    """Same content and layout as the site's 'Download text file of deck' button."""
    rule = "-" * 48
    main_total = sum(q for cards in deck["main"].values() for _, q in cards)
    side_total = sum(q for _, q in deck["sideboard"])
    lines = ["Deck downloaded from - http://premodernmagic.com", rule, "", deck["name"], rule, "",
             f"MAIN DECK ({main_total})"]
    for group, cards in deck["main"].items():
        lines.append(f"{group}: {sum(q for _, q in cards)}")
        lines += [f"{q}\t{n}" for n, q in cards]
    lines += ["", f"SIDEBOARD ({side_total})"] + [f"{q}\t{n}" for n, q in deck["sideboard"]]
    lines += [rule, "", "Deck downloaded from - http://premodernmagic.com"]
    return "\r\n".join(lines) + "\r\n"


def decklist_card(deck: dict):
    """Return a function that draws the decklist into one 63 × 88 mm card cell."""
    main_total = sum(q for cards in deck["main"].values() for _, q in cards)
    side_total = sum(q for _, q in deck["sideboard"])
    # (kind, left text, right text): kind is "h" for headers, "c" for cards, "gap" for spacing
    rows = [("h", "Main deck", str(main_total))]
    for group, cards in deck["main"].items():
        rows.append(("g", group, str(sum(q for _, q in cards))))
        rows += [("c", str(q), n) for n, q in cards]
    rows += [("gap", "", ""), ("h", "Sideboard", str(side_total))]
    rows += [("c", str(q), n) for n, q in deck["sideboard"]]

    def draw(c, x, y, w, h):
        border, pad = 2.6 * mm, 2.2 * mm
        c.setFillColorRGB(0.1, 0.1, 0.1)               # black border, cut like any other card
        c.rect(x, y, w, h, stroke=0, fill=1)
        ix, iy, iw, ih = x + border, y + border, w - 2 * border, h - 2 * border
        c.setFillColorRGB(0.97, 0.95, 0.89)
        c.roundRect(ix, iy, iw, ih, 2 * mm, stroke=0, fill=1)

        # title
        c.setFillColorRGB(0.1, 0.1, 0.1)
        title_size = 10
        while stringWidth(deck["name"], "Times-Bold", title_size) > iw - 2 * pad and title_size > 6:
            title_size -= 0.5
        top = iy + ih - pad - title_size
        c.setFont("Times-Bold", title_size)
        c.drawCentredString(ix + iw / 2, top, deck["name"])
        sub = f"{deck['type']} · Premodern · premodernmagic.com"
        c.setFont("Helvetica", 4.6)
        c.setFillColorRGB(0.35, 0.35, 0.35)
        c.drawCentredString(ix + iw / 2, top - 6.5, sub)
        rule_y = top - 9.5
        c.setStrokeColorRGB(0.6, 0.55, 0.45)
        c.setLineWidth(0.4)
        c.line(ix + pad, rule_y, ix + iw - pad, rule_y)
        footer_h = 7
        c.setFont("Helvetica", 3.8)
        c.drawCentredString(ix + iw / 2, iy + 2.6, "Proxy – not for sale")

        # body: flow rows over two columns, using the largest font size that fits
        col_gap = 2 * mm
        col_w = (iw - 2 * pad - col_gap) / 2
        avail = rule_y - 3 - (iy + footer_h)
        qty_w = lambda s: stringWidth("4", "Helvetica-Bold", s) + 2.2

        def layout(size):
            lead = size * 1.22
            heights = [lead * (0.6 if k == "gap" else 1.15 if k in ("h", "g") else 1) for k, _, _ in rows]
            cols, cur, used = [[]], 0, 0.0
            for i, (row, rh) in enumerate(zip(rows, heights)):
                # don't leave a header alone at the bottom of a column
                need = rh + (heights[i + 1] if row[0] in ("h", "g") and i + 1 < len(rows) else 0)
                if used + need > avail:
                    if row[0] == "gap":
                        continue
                    cur += 1
                    if cur > 1:
                        return None
                    cols.append([])
                    used = 0.0
                cols[cur].append((row, rh))
                used += rh
            for (kind, a, b), _ in (r for col in cols for r in col):
                # group headings shrink on their own when drawn, so they don't limit the list size
                text_w = (stringWidth(b, "Helvetica", size) + qty_w(size)) if kind == "c" else \
                    stringWidth(f"{a.upper()} ({b})", "Helvetica-Bold", size) if kind == "h" else 0
                if text_w > col_w:
                    return None
            return cols

        size = 7.0
        while size > 3.6 and not (cols := layout(size)):
            size -= 0.1
        cols = cols or layout(3.6) or [[(r, 4.4) for r in rows]]
        for ci, col in enumerate(cols):
            cx = ix + pad + ci * (col_w + col_gap)
            cy = rule_y - 3
            for (kind, a, b), rh in col:
                cy -= rh
                if kind == "h":
                    c.setFont("Helvetica-Bold", size)
                    c.setFillColorRGB(0.1, 0.1, 0.1)
                    c.drawString(cx, cy, f"{a.upper()} ({b})")
                elif kind == "g":
                    gsize = size * 0.92
                    while stringWidth(f"{a} ({b})", "Helvetica-Oblique", gsize) > col_w and gsize > 3:
                        gsize -= 0.1
                    c.setFont("Helvetica-Oblique", gsize)
                    c.setFillColorRGB(0.4, 0.33, 0.2)
                    c.drawString(cx, cy, f"{a} ({b})")
                elif kind == "c":
                    c.setFillColorRGB(0.1, 0.1, 0.1)
                    c.setFont("Helvetica-Bold", size)
                    c.drawRightString(cx + qty_w(size) - 2.2, cy, a)
                    c.setFont("Helvetica", size)
                    c.drawString(cx + qty_w(size), cy, b)
    return draw
