"""Step 4: download card PNGs and make corner-filled copies for printing."""
import statistics
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from PIL import Image

from .config import IMAGE_DIR, PREPARED_DIR
from .net import PoliteSession
from .scryfall import image_uris


def _download(sess: PoliteSession, card: dict) -> tuple[str, str | None]:
    dest = IMAGE_DIR / f"{card['id']}.png"
    if dest.exists():
        return card["name"], None
    uris = image_uris(card) or {}
    url = uris.get("png") or uris.get("large")
    if not url:
        return card["name"], "no image URI"
    try:
        resp = sess.get(url)
        tmp = dest.with_suffix(".part")
        tmp.write_bytes(resp.content)
        tmp.replace(dest)
        return card["name"], None
    except Exception as exc:
        return card["name"], str(exc)


def download_all(cards: list[dict], workers: int = 4) -> list[str]:
    todo = [c for c in cards if not (IMAGE_DIR / f"{c['id']}.png").exists()]
    print(f"[images] {len(cards) - len(todo)} cached, {len(todo)} to download")
    # *.scryfall.io isn't rate-limited, but keep it gentle: small delay, ~4 parallel downloads.
    sess = PoliteSession(delay=0.05)
    failed = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_download, sess, c) for c in todo]
        for i, fut in enumerate(as_completed(futures), 1):
            name, err = fut.result()
            if err:
                failed.append(name)
                print(f"  ! {name}: {err}")
            elif i % 25 == 0 or i == len(todo):
                print(f"  downloaded {i}/{len(todo)}")
    return failed


def _border_color(im: Image.Image) -> tuple[int, int, int] | None:
    """Median colour of the opaque left/right border strip around mid-height."""
    w, h = im.size
    px = im.load()
    samples = [px[x, y] for y in range(int(h * 0.35), int(h * 0.65), 4)
               for x in list(range(3, 12)) + list(range(w - 12, w - 3)) if px[x, y][3] == 255]
    if not samples:
        return None
    return tuple(int(statistics.median(s[i] for s in samples)) for i in range(3))


def prepare(card: dict, lossless: bool = False) -> Path | None:
    """Fill transparent corners with the border colour. Originals stay untouched."""
    src = IMAGE_DIR / f"{card['id']}.png"
    dest = PREPARED_DIR / f"{card['id']}.{'png' if lossless else 'jpg'}"
    if dest.exists():
        return dest
    if not src.exists():
        return None
    im = Image.open(src).convert("RGBA")
    # Use the scan's actual border colour (a "black" border is really ~RGB 25-30), and treat the
    # anti-aliased, semi-transparent rim as corner too, so the result has square corners with no seam.
    default = (0, 0, 0) if card.get("border_color") == "black" else (255, 255, 255)
    color = _border_color(im) or default
    out = Image.new("RGB", im.size, color)
    out.paste(im, mask=im.getchannel("A").point(lambda a: 255 if a >= 250 else 0))
    tmp = dest.with_suffix(".part")
    if lossless:
        out.save(tmp, "PNG", optimize=True)
    else:
        out.save(tmp, "JPEG", quality=95, subsampling=0, dpi=(300, 300))
    tmp.replace(dest)
    return dest
