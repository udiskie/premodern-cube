"""Shared paths and constants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CACHE = ROOT / "cache"
HTML_DIR = CACHE / "html"
SCRYFALL_DIR = CACHE / "scryfall"
IMAGE_DIR = CACHE / "images"          # untouched originals from Scryfall
PREPARED_DIR = CACHE / "images_prepared"  # corner-filled copies used in the PDF
DATA = ROOT / "data"
OUTPUT = ROOT / "output"
OVERRIDES = ROOT / "overrides.csv"

SITE = "https://premodernchronicles.com"
USER_AGENT = "premodern-cube-builder/0.1 (personal home-use proxy cube; python-requests)"

BASIC_LANDS = {
    "plains", "island", "swamp", "mountain", "forest", "wastes",
    "snow-covered plains", "snow-covered island", "snow-covered swamp",
    "snow-covered mountain", "snow-covered forest",
}


def ensure_dirs() -> None:
    for d in (HTML_DIR, SCRYFALL_DIR, IMAGE_DIR, PREPARED_DIR, DATA, OUTPUT):
        d.mkdir(parents=True, exist_ok=True)
