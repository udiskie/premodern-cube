"""Step 3: match card names to one Scryfall printing each, using the cached bulk file."""
import csv
import gzip
import json
import time
from pathlib import Path

from .config import DATA, OVERRIDES, SCRYFALL_DIR
from .names import normalize
from .net import PoliteSession

BULK_INDEX = "https://api.scryfall.com/bulk-data"
BULK_NAMES = ("default_cards.jsonl.gz", "default_cards.jsonl", "default_cards.json")
MAX_AGE = 7 * 24 * 3600
SKIP_LAYOUTS = {"token", "double_faced_token", "emblem", "art_series", "vanguard", "scheme", "planar"}
ODD_SET_TYPES = {"memorabilia", "funny", "token", "minigame", "alchemy"}


def api_session() -> PoliteSession:
    # Scryfall asks for 50–100 ms between requests and explicit UA/Accept headers.
    return PoliteSession(delay=0.1, headers={"Accept": "application/json;q=0.9,*/*;q=0.8"})


def _cached_bulk() -> Path | None:
    files = [SCRYFALL_DIR / n for n in BULK_NAMES if (SCRYFALL_DIR / n).exists()]
    return max(files, key=lambda p: p.stat().st_mtime) if files else None


def ensure_bulk(force: bool = False) -> Path:
    cached = _cached_bulk()
    if cached and not force and time.time() - cached.stat().st_mtime < MAX_AGE:
        print(f"[scryfall] using cached bulk file {cached.name} ({cached.stat().st_size / 1e6:.0f} MB)")
        return cached
    sess = api_session()
    try:
        meta = sess.get(BULK_INDEX).json()
        entry = next(d for d in meta["data"] if d["type"] == "default_cards")
        # Scryfall has served both a plain JSON array (download_uri) and gzipped JSON Lines (jsonl_download_uri).
        url = entry.get("jsonl_download_uri") or entry.get("download_uri")
        if not url:
            raise RuntimeError(f"no download URI in bulk-data entry: {sorted(entry)}")
        name = url.rsplit("/", 1)[-1]
        dest = SCRYFALL_DIR / next(n for n in BULK_NAMES if name.endswith(n.split(".", 1)[1]))
        size = entry.get("compressed_size") or entry.get("size") or 0
        print(f"[scryfall] downloading {name} ({size / 1e6:.0f} MB)…")
        tmp = dest.with_name(dest.name + ".part")
        with sess.get(url, stream=True, timeout=300) as r, open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
        tmp.replace(dest)
        for other in BULK_NAMES:  # drop older files in another format
            if other != dest.name:
                (SCRYFALL_DIR / other).unlink(missing_ok=True)
        return dest
    except Exception as exc:
        if cached:
            print(f"[scryfall] ! refresh failed ({exc}); using stale bulk file")
            return cached
        raise


def iter_bulk(path: Path):
    """Stream card objects one line at a time (JSON Lines, or Scryfall's one-object-per-line JSON array)."""
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rb") as f:
        for line in f:
            line = line.strip().lstrip(b"[").rstrip(b"]").rstrip(b",").strip()
            if not line:
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError:
                break
        else:
            return
    print("[scryfall] bulk file is not line-delimited; loading it whole (slow, memory hungry)")
    with opener(path, "rt", encoding="utf-8") as f:
        yield from json.load(f)


def image_uris(card: dict) -> dict | None:
    if card.get("image_uris"):
        return card["image_uris"]
    faces = card.get("card_faces") or []
    return faces[0].get("image_uris") if faces else None


def name_keys(card: dict) -> tuple[str, list[str]]:
    """Full-name key plus per-face keys (for split / double-faced cards)."""
    full = normalize(card["name"])
    faces = [normalize(f["name"]) for f in card.get("card_faces") or []]
    return full, [k for k in faces if k != full]


def is_usable(card: dict) -> bool:
    img = image_uris(card) or {}
    return ("paper" in card.get("games", []) and not card.get("digital") and not card.get("oversized")
            and bool(card.get("highres_image")) and "png" in img)


def score(card: dict) -> tuple:
    """Lower is better, in the priority order from the spec."""
    legal = card.get("legalities", {}).get("premodern") == "legal"
    frame = {"1997": 0, "1993": 1}.get(card.get("frame"), 2)
    border = 0 if card.get("border_color") == "black" else 1
    oddness = (bool(card.get("promo")) + bool(card.get("full_art")) + bool(card.get("textless"))
               + (card.get("set_type") in ODD_SET_TYPES) + (card.get("lang") != "en"))
    # Black border outranks frame: otherwise white-bordered core-set or gold World Championship
    # reprints (1997 frame) beat black-bordered originals (1993 frame), which looks wrong when cut.
    return (not legal, not is_usable(card), border, frame, oddness,
            card.get("released_at", "9999"), card.get("collector_number", ""))


def load_overrides() -> dict[str, dict]:
    if not OVERRIDES.exists():
        return {}
    with open(OVERRIDES, newline="", encoding="utf-8") as f:
        rows = csv.DictReader(line for line in f if line.strip() and not line.lstrip().startswith("#"))
        return {normalize(r["name"]): r for r in rows if r.get("name")}


def match(names: list[str]) -> tuple[dict[str, dict], list[str]]:
    """Return ({normalised name: chosen card}, unmatched names)."""
    wanted = {normalize(n): n for n in names}
    overrides = load_overrides()
    by_id = {r["scryfall_id"].strip().lower(): k for k, r in overrides.items() if r.get("scryfall_id", "").strip()}
    by_set = {(r["set"].strip().lower(), r["collector_number"].strip()): k for k, r in overrides.items()
              if r.get("set", "").strip() and r.get("collector_number", "").strip()}

    exact: dict[str, list] = {}
    by_face: dict[str, list] = {}
    forced: dict[str, dict] = {}
    for card in iter_bulk(ensure_bulk()):
        if card.get("layout") in SKIP_LAYOUTS:
            continue
        key = by_id.get(card["id"]) or by_set.get((card.get("set"), card.get("collector_number")))
        if key:
            forced[key] = card
        full, faces = name_keys(card)
        if full in wanted:
            exact.setdefault(full, []).append(card)
        for f in faces:
            if f in wanted:
                by_face.setdefault(f, []).append(card)

    chosen, unmatched = {}, []
    for key, display in wanted.items():
        if key in forced:
            chosen[key] = forced[key]
            continue
        if key in overrides:
            print(f"  ! override for {display!r} did not match any Scryfall card; falling back to auto choice")
        candidates = exact.get(key) or by_face.get(key)
        if not candidates:
            unmatched.append(display)
            continue
        best = min(candidates, key=score)
        if best.get("legalities", {}).get("premodern") != "legal":
            print(f"  ! {display!r} is not Premodern-legal on Scryfall ({best['legalities'].get('premodern')}); keeping it")
        if not is_usable(best):
            print(f"  ! {display!r}: no high-res paper PNG printing; using {best['set'].upper()} #{best['collector_number']}")
        chosen[key] = best

    (DATA / "unmatched.txt").write_text("".join(f"{n}\n" for n in unmatched), "utf-8")
    print(f"[scryfall] matched {len(chosen)}/{len(wanted)} names"
          f"{f', {len(unmatched)} unmatched (see data/unmatched.txt)' if unmatched else ''}"
          f"{f', {len(forced)} via overrides' if forced else ''}")
    return chosen, unmatched


def color_group(card: dict) -> int:
    """0-4 WUBRG, 5 multicolour, 6 colourless/artifact, 7 lands."""
    face = (card.get("card_faces") or [card])[0]
    type_line = card.get("type_line") or face.get("type_line", "")
    front_type = type_line.split("//")[0]
    if "Land" in front_type:
        return 7
    colors = card.get("colors")
    if colors is None:
        colors = face.get("colors", [])
    if not colors:
        return 6
    if len(colors) > 1:
        return 5
    return "WUBRG".index(colors[0])
