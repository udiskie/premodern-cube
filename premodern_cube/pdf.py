"""Step 5: lay the cards out at exact physical size with crop marks."""
from pathlib import Path

from reportlab import rl_config
from reportlab.lib.units import inch, mm
from reportlab.pdfgen import canvas

rl_config.useA85 = 0  # store image streams as raw binary (ASCII85 would inflate them by 25%)

CARD_W = 63 * mm   # 178.58 pt
CARD_H = 88 * mm   # 249.45 pt

# name -> (page width pt, page height pt, columns, rows)
PAPERS = {
    "tabloid": (17 * inch, 11 * inch, 6, 3),   # 11x17 in, landscape
    "letter": (8.5 * inch, 11 * inch, 3, 3),
    "a4": (210 * mm, 297 * mm, 3, 3),
}

MARK_OFFSET = 1 * mm      # gap between the card edge and the start of a crop mark
MARK_MAX_LEN = 5 * mm
EDGE_SAFE = 3 * mm        # keep marks out of the outermost strip most printers can't reach
MIN_MARGIN = MARK_OFFSET + 1.5 * mm


def grid(paper: str, gap_mm: float):
    page_w, page_h, cols, rows = PAPERS[paper]
    gap = gap_mm * mm
    grid_w = cols * CARD_W + (cols - 1) * gap
    grid_h = rows * CARD_H + (rows - 1) * gap
    margin_x, margin_y = (page_w - grid_w) / 2, (page_h - grid_h) / 2
    if min(margin_x, margin_y) < MIN_MARGIN:
        raise SystemExit(f"--gap-mm {gap_mm} is too large for {paper}: the grid no longer fits with room for crop marks")
    return page_w, page_h, cols, rows, gap, margin_x, margin_y


def _crop_marks(c: canvas.Canvas, xs, ys, x0, y0, x1, y1, page_w, page_h) -> None:
    c.setLineWidth(0.25)
    c.setStrokeColorRGB(0, 0, 0)
    len_v = max(min(MARK_MAX_LEN, y0 - MARK_OFFSET - EDGE_SAFE), 1 * mm)
    len_h = max(min(MARK_MAX_LEN, x0 - MARK_OFFSET - EDGE_SAFE), 1 * mm)
    for x in xs:  # vertical cut lines: marks above and below the grid
        c.line(x, y0 - MARK_OFFSET, x, y0 - MARK_OFFSET - len_v)
        c.line(x, y1 + MARK_OFFSET, x, y1 + MARK_OFFSET + len_v)
    for y in ys:  # horizontal cut lines: marks left and right of the grid
        c.line(x0 - MARK_OFFSET, y, x0 - MARK_OFFSET - len_h, y)
        c.line(x1 + MARK_OFFSET, y, x1 + MARK_OFFSET + len_h, y)


def build(images: list, out_path: Path, paper: str = "tabloid", gap_mm: float = 0.0, title: str = "") -> int:
    page_w, page_h, cols, rows, gap, x0, y0 = grid(paper, gap_mm)
    x1, y1 = page_w - x0, page_h - y0
    xs = sorted({round(x0 + i * (CARD_W + gap) + d, 4) for i in range(cols) for d in (0, CARD_W)})
    ys = sorted({round(y0 + j * (CARD_H + gap) + d, 4) for j in range(rows) for d in (0, CARD_H)})
    per_page = cols * rows
    n_pages = (len(images) + per_page - 1) // per_page

    c = canvas.Canvas(str(out_path), pagesize=(page_w, page_h), pageCompression=1)
    c.setTitle(title or "Premodern proxy cube")
    c.setCreator("premodern_cube")
    # Footer sits under the middle of a column (never under a cut line) so it can't touch a crop mark.
    footer_x = x0 + ((cols - 1) // 2) * (CARD_W + gap) + CARD_W / 2
    footer_y = max(min(y0 / 2 - 2, EDGE_SAFE), 2 * mm)
    for p in range(n_pages):
        batch = images[p * per_page:(p + 1) * per_page]
        for i, img in enumerate(batch):
            col, row = i % cols, i // cols
            x = x0 + col * (CARD_W + gap)
            y = y1 - (row + 1) * CARD_H - row * gap  # fill from the top row down
            if callable(img):  # a card drawn in code, e.g. a decklist
                c.saveState()
                img(c, x, y, CARD_W, CARD_H)
                c.restoreState()
            else:
                c.drawImage(str(img), x, y, width=CARD_W, height=CARD_H)
        _crop_marks(c, xs, ys, x0, y0, x1, y1, page_w, page_h)
        c.setFont("Helvetica", 6)
        c.setFillColorRGB(0.35, 0.35, 0.35)
        c.drawCentredString(footer_x, footer_y, f"Sheet {p + 1} / {n_pages}  ·  Proxy – not for sale")
        c.showPage()
    c.save()
    return n_pages
