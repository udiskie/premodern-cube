import "server-only";
import fs from "node:fs";
import path from "node:path";
import { family, LABELS, UNKNOWN } from "./archetypes";

// The datalake's markdown files are the database; nothing is copied or exported.
const APP_ROOT = path.resolve(/*turbopackIgnore: true*/ process.env.PREMODERN_ROOT ?? path.join(process.cwd(), ".."));
const DATALAKE = path.join(APP_ROOT, "datalake");
const DECKS_DIR = path.join(DATALAKE, "decks");
export const BREWS_DIR = path.join(DATALAKE, "brews");
/** The parent repo, where the premodern_cube proxy tool and its .venv live. */
export const REPO_ROOT = path.dirname(APP_ROOT);
export const COLLECTION_DIR = path.join(DATALAKE, "collection");
const NOT_SETS = new Set(["decks", "brews", "collection"]);
export const IMAGES_DIR = path.join(APP_ROOT, "card_imgs");

export type Printing = { set: string; setName: string; released: string; image: string; scryfallId: string; gatherer: string; scryfall: string; number: string; /** Relative to the datalake. */ path: string };
export type Card = {
  slug: string; name: string; type: string; manaCost: string; manaValue: number; colors: string[];
  banned: boolean; text: string; printings: Printing[];
};
export type Entry = { qty: number; card: Card };
export type Deck = {
  id: string; archetype: string; family: string; player: string; event: string; eventId: string; date: string;
  rank: string; finish: number; record: [number, number, number] | null; source: string;
  site: "TopDeck.gg" | "MTGTop8"; colors: string[]; main: Entry[]; side: Entry[];
  /** The source site had no archetype for it. */
  unlabelled: boolean;
};
export type Brew = {
  slug: string; name: string; tagline: string; plan: string; keys: string[]; good: string[]; bad: string[];
  colors: string[]; main: Entry[]; side: Entry[];
  /** Extra cards to swap in while playtesting. */
  pool: Entry[]; poolNotes: string[];
};

export function slugify(s: string): string {
  return s.replace(/æ/gi, "ae").replace(/['’]/g, "").normalize("NFKD").replace(/[̀-ͯ]/g, "")
    .toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
}

function parse(file: string): { meta: Record<string, any>; body: string } {
  const text = fs.readFileSync(file, "utf8");
  const end = text.indexOf("\n---", 3);
  const meta: Record<string, any> = {};
  for (const line of text.slice(4, end).split("\n")) {
    const i = line.indexOf(": ");
    if (i > 0) meta[line.slice(0, i)] = JSON.parse(line.slice(i + 2));
  }
  return { meta, body: text.slice(end + 4) };
}

const dirs = (d: string) => fs.readdirSync(d, { withFileTypes: true }).filter((e) => e.isDirectory()).map((e) => e.name);
const mdFiles = (d: string) => fs.readdirSync(d).filter((f) => f.endsWith(".md"));

type CardDb = { bySlug: Map<string, Card>; byPath: Map<string, Card> };

function loadCards(): CardDb {
  const bySlug = new Map<string, Card>();
  const byPath = new Map<string, Card>();
  for (const set of dirs(DATALAKE)) {
    if (NOT_SETS.has(set)) continue;
    for (const color of dirs(path.join(DATALAKE, set))) {
      for (const f of mdFiles(path.join(DATALAKE, set, color))) {
        const { meta, body } = parse(path.join(DATALAKE, set, color, f));
        const slug = slugify(meta.name);
        let card = bySlug.get(slug);
        if (!card) {
          const rules = [...body.matchAll(/\*\*Oracle text\*\*\n\n([\s\S]*?)(?=\n\n\*\*Flavor|\n+## |\n*$)/g)].map((m) => m[1].trim());
          card = {
            slug, name: meta.name, type: meta.type_line, manaCost: meta.mana_cost, manaValue: meta.mana_value,
            colors: meta.colors, banned: meta.premodern === "banned", text: rules.join("\n\n//\n\n"), printings: [],
          };
          bySlug.set(slug, card);
        }
        card.printings.push({
          set: meta.set, setName: meta.set_name, released: meta.released_at, number: meta.collector_number,
          image: path.basename(meta.image ?? ""), scryfallId: meta.scryfall_id ?? "", gatherer: meta.gatherer, scryfall: meta.scryfall, path: `${set}/${color}/${f}`,
        });
        byPath.set(`${set}/${color}/${f}`, card);
      }
    }
  }
  for (const c of bySlug.values()) c.printings.sort((a, b) => a.released.localeCompare(b.released));
  return { bySlug, byPath };
}

function parseBoard(body: string, title: string, cards: CardDb): Entry[] {
  const section = body.split(`## ${title} (`)[1]?.split("\n## ")[0] ?? "";
  const out = new Map<string, Entry>();
  for (const m of section.matchAll(/^- (\d+) \[.*?\]\((?:\.\.\/)+(.+?\.md)\)$/gm)) {
    const card = cards.byPath.get(m[2]);
    if (!card) continue;
    const prev = out.get(card.slug);
    if (prev) prev.qty += Number(m[1]);
    else out.set(card.slug, { qty: Number(m[1]), card });
  }
  return [...out.values()];
}

function deckColors(main: Entry[]): string[] {
  const used = new Set(main.filter((e) => !e.card.type.includes("Land")).flatMap((e) => e.card.colors));
  return [..."WUBRG"].filter((c) => used.has(c));
}

export function getBrews(): Brew[] {
  if (!fs.existsSync(BREWS_DIR)) return [];
  return mdFiles(BREWS_DIR).map((f) => {
    const { meta, body } = parse(path.join(BREWS_DIR, f));
    const main = parseBoard(body, "Mainboard", getCards());
    return {
      slug: meta.brew_id, name: meta.name, tagline: meta.tagline, plan: meta.plan, keys: meta.keys,
      good: meta.good_against, bad: meta.bad_against, colors: deckColors(main), main, side: parseBoard(body, "Sideboard", getCards()),
      pool: parseBoard(body, "Testing pool", getCards()), poolNotes: meta.pool_notes ?? [],
    };
  });
}

function loadDecks(cards: CardDb): Deck[] {
  const decks: Deck[] = [];
  for (const folder of dirs(DECKS_DIR)) {
    for (const f of mdFiles(path.join(DECKS_DIR, folder))) {
      const { meta, body } = parse(path.join(DECKS_DIR, folder, f));
      const main = parseBoard(body, "Mainboard", cards);
      const unlabelled = meta.archetype === UNKNOWN;
      const archetype = (unlabelled && LABELS[meta.deck_id]) || meta.archetype;
      decks.push({
        id: String(meta.deck_id), archetype, family: family(archetype), unlabelled, player: meta.player,
        event: meta.event, eventId: String(meta.event_id), date: meta.date, rank: meta.rank,
        finish: parseInt(meta.rank, 10) || 999,
        record: meta.record ? (meta.record.split("-").map(Number) as [number, number, number]) : null,
        source: meta.source, site: String(meta.deck_id).startsWith("td") ? "TopDeck.gg" : "MTGTop8",
        colors: deckColors(main), main, side: parseBoard(body, "Sideboard", cards),
      });
    }
  }
  return decks.sort((a, b) => b.date.localeCompare(a.date) || a.event.localeCompare(b.event) || a.finish - b.finish);
}

// Cards are read once per server process; decks are re-read at most every 30 s so newly fetched ones show up.
const DECK_TTL = 30_000;
const cache = globalThis as unknown as { __cards?: CardDb; __decks?: { at: number; decks: Deck[] } };

export function getCards(): CardDb {
  return (cache.__cards ??= loadCards());
}

export function getDecks(): Deck[] {
  if (!cache.__decks || Date.now() - cache.__decks.at > DECK_TTL) {
    cache.__decks = { at: Date.now(), decks: loadDecks(getCards()) };
  }
  return cache.__decks.decks;
}
