import "server-only";
import { getCards } from "./data";
import { cardSrc } from "./env";

export type SpoilerSet = { code: string; name: string; released: string; count: number };
export type SpoilerCard = { slug: string; name: string; image: string; src: string };

type Spoiler = { set: SpoilerSet; cards: SpoilerCard[] }[];

const numeric = new Intl.Collator("en", { numeric: true });
const built = new WeakMap<object, Spoiler>(); // one sorted copy per loaded card database

/** Every printing in release order, Fourth Edition to Scourge, by collector number within each set. */
export function getSpoiler(): Spoiler {
  const db = getCards();
  const done = built.get(db);
  if (done) return done;
  const sets = new Map<string, { set: SpoilerSet; rows: (SpoilerCard & { number: string })[] }>();
  for (const card of db.bySlug.values()) for (const p of card.printings) {
    let s = sets.get(p.set);
    if (!s) sets.set(p.set, (s = { set: { code: p.set, name: p.setName, released: p.released, count: 0 }, rows: [] }));
    s.rows.push({ slug: card.slug, name: card.name, image: p.image, src: cardSrc(p.image, p.scryfallId), number: p.number });
    s.set.count++;
  }
  const out = [...sets.values()]
    .sort((a, b) => a.set.released.localeCompare(b.set.released))
    .map(({ set, rows }) => ({
      set,
      cards: rows.sort((a, b) => numeric.compare(a.number, b.number)).map(({ slug, name, image, src }) => ({ slug, name, image, src })),
    }));
  built.set(db, out);
  return out;
}
