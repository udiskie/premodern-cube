# Premodern proxy cube → printable tabloid PDF

Collects the most-played cards from the decklists on premodernchronicles.com, picks one
original-looking printing per card on Scryfall, and lays them out at exact card size
(63 × 88 mm) on 11 × 17 in landscape sheets, 18 cards per sheet, with crop marks.
For a home-use proxy cube only.

## Setup

```bash
python3 -m venv .venv          # on Debian/Ubuntu: apt install python3-venv, or use --without-pip
.venv/bin/pip install -r requirements.txt
```

## Run

```bash
.venv/bin/python -m premodern_cube --count 360 --paper tabloid
```

Output: `output/premodern_cube_tabloid.pdf`

| Option                        | Default              | Meaning                                                                        |
| ----------------------------- | -------------------- | ------------------------------------------------------------------------------ |
| `--count N`                   | 360                  | cards in the cube                                                              |
| `--paper tabloid\|letter\|a4` | tabloid              | tabloid = 17×11 in, 6×3 cards; letter/a4 = 3×3 cards (test prints)             |
| `--gap-mm X`                  | 0                    | space between cards; at 0 one straight cut serves two cards                    |
| `--order color\|rank`         | color                | W, U, B, R, G, multicolour, colourless, lands (then by name), or by popularity |
| `--no-include-sideboard`      | (sideboards counted) | rank on mainboards only                                                        |
| `--pages N`                   | all                  | only output the first N sheets                                                 |
| `--lossless`                  | off                  | embed PNGs instead of quality-95 JPEGs (same 745×1040 px, ~4× larger PDF)      |
| `--refresh-listing`           | off                  | re-fetch the /decks list to pick up new decklists                              |
| `--preview`                   | off                  | also save a PNG of sheet 1 next to each PDF                                    |

### Basic lands

```bash
.venv/bin/python -m premodern_cube --lands
```

Writes `output/lands.pdf`, with every distinct basic-land artwork printed in a Premodern edition: the
29 sets from Fourth Edition through Scourge, Ice Age snow-covered basics included. Portal and the
Starter sets are not Premodern editions, so their basics are left out. When an artwork was reprinted,
the black-bordered printing wins, then the earliest. That gives 226 artworks on 13 tabloid sheets,
listed in `data/lands.csv`. `--paper`, `--gap-mm`, `--pages` and `--lossless` work here too.

### Decks from premodernmagic.com

```bash
.venv/bin/python -m premodern_cube --premodernmagic-decks
```

Writes one tabloid PDF per decklist on premodernmagic.com/decks (17 decks) to `output/decks/`.
Each PDF has 5 sheets:

- The first slot on sheet 1 is a decklist card, 63 × 88 mm like the rest, listing the main deck (by group)
  and the sideboard. The font size adjusts to fill the card.
- Then come all 60 main-deck and 15 sideboard cards, one image per copy.
- Basic lands rotate through the black-bordered Premodern artworks, so a deck's 23 Islands are 23 different Islands.

The site's "Download text file of deck" button builds its file in the browser from
`_serverside/get-decks.php`. That JSON is cached in `cache/premodernmagic/`; `--refresh-listing` fetches it again.
The same text files are saved next to the PDFs as `premodernmagic.com__<deck>__.txt`.

### Brews from the app

```bash
.venv/bin/python -m premodern_cube --brew premodern_app/datalake/brews/scorched-toll.md
```

Writes `output/brews/<brew>.pdf` with the main deck, then the sideboard, then the brew's testing pool (if it has one),
one image per copy and with no decklist card. Basic lands rotate through the Premodern artworks, as in the deck PDFs.
The "Download proxy PDF" button on a brew's page in the app runs the same command, and rebuilds the PDF only when
the brew's file is newer than it. `--paper`, `--gap-mm`, `--pages` and `--lossless` work here too.

Files written to `data/`:

- `decks.json`: every deck with its placement, event, date, mainboard and sideboard
- `card_ranking.csv`: every non-basic card, ranked by number of decks, then total copies
- `cube.csv`: the cards in the PDF, in print order, with the printing chosen for each
- `unmatched.txt`: names that couldn't be found on Scryfall

## Re-running and caching

Everything is cached, so a run that fails partway can just be started again:

- `cache/html/`: every page fetched from the site. Deck pages never change, so they are fetched once.
  The listing is also cached; pass `--refresh-listing` to pick up decks added since.
- `cache/scryfall/default_cards.json`: Scryfall's bulk file, downloaded again only when it is more than 7 days old.
- `cache/images/`: original PNGs from Scryfall (never modified).
- `cache/images_prepared/`: copies with the rounded corners filled with the border colour.
  Delete this folder if you switch `--lossless` on or off, or change an override.

## Overrides

To force a particular printing, add a row to `overrides.csv` with either the Scryfall ID or the set code plus collector number:

```csv
name,scryfall_id,set,collector_number
Swords to Plowshares,,ice,54
Brainstorm,3d1b7b5d-...,,
```

Look up IDs and collector numbers on scryfall.com (the ID is in the card page's "Copy-pasteable JSON" link).
Then delete that card's file in `cache/images_prepared/`, or the whole folder, and run again.

The automatic choice is: Premodern-legal → paper, high-res PNG → black border → 1997 frame, then 1993 →
not a promo, full-art, textless or memorabilia printing → earliest release. Black border is ranked above
frame so that white-bordered core-set and gold-bordered World Championship reprints never win.

## Printing tips

- **Print at 100% / "Actual size".** Never "Fit to page" or "Shrink oversized pages". Those quietly scale everything by a few percent.
- **Do a test first:** `--paper letter --pages 1` (or `a4`), print it, and measure a card with a ruler: it must be **63 × 88 mm**.
- Tabloid sheets have about 7.7 mm of margin top and bottom. Most tabloid printers manage that, but check the crop marks print on your test.
- With `--gap-mm 0`, cut along the crop marks with a paper trimmer: 7 vertical cuts and 4 horizontal cuts per sheet.
- Heavier matte card stock (about 200–250 g/m²) or regular paper slipped into a sleeve in front of a basic land both work well.
- Every sheet has a "Proxy – not for sale" footer.
