"""Step 6: check the PDF's physical dimensions and render a preview of sheet 1."""
from pathlib import Path

import pymupdf

from .pdf import CARD_H, CARD_W, PAPERS

TOL = 0.05  # pt


def verify(pdf_path: Path, paper: str, preview_path: Path | None = None) -> bool:
    exp_w, exp_h = PAPERS[paper][:2]
    ok = True
    doc = pymupdf.open(pdf_path)
    bad_pages = [i + 1 for i, p in enumerate(doc) if abs(p.rect.width - exp_w) > TOL or abs(p.rect.height - exp_h) > TOL]
    page = doc[0]
    print(f"[verify] page size {page.rect.width:.2f} × {page.rect.height:.2f} pt (expected {exp_w:.2f} × {exp_h:.2f})"
          f"{'' if not bad_pages else f' — MISMATCH on pages {bad_pages}'}")
    ok &= not bad_pages

    infos = page.get_image_info()
    bad_cells = [i for i in infos
                 if abs((i["bbox"][2] - i["bbox"][0]) - CARD_W) > TOL or abs((i["bbox"][3] - i["bbox"][1]) - CARD_H) > TOL]
    if infos:
        b = infos[0]["bbox"]
        print(f"[verify] sheet 1: {len(infos)} card images, first cell {b[2] - b[0]:.2f} × {b[3] - b[1]:.2f} pt"
              f" (expected {CARD_W:.2f} × {CARD_H:.2f}), source {infos[0]['width']}×{infos[0]['height']} px"
              f" ≈ {infos[0]['width'] / (63 / 25.4):.0f} DPI")
    clipped = [i for i in infos if i["bbox"][0] < 0 or i["bbox"][1] < 0
               or i["bbox"][2] > page.rect.width or i["bbox"][3] > page.rect.height]
    if bad_cells or clipped:
        print(f"[verify] ! {len(bad_cells)} wrongly sized and {len(clipped)} off-page images on sheet 1")
        ok = False

    if preview_path:
        page.get_pixmap(dpi=100).save(preview_path)
        print(f"[verify] preview of sheet 1 written to {preview_path}")
    doc.close()
    return ok
