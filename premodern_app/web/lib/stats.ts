import { COMBOS } from "./archetypes";
import type { Card, Deck, Entry } from "./data";
import { daysBefore } from "./filters";

export const pct = (x: number, digits = 0) => `${(x * 100).toFixed(digits)}%`;
export const isBasic = (c: Card) => c.type.startsWith("Basic");
export const isLand = (c: Card) => c.type.includes("Land");

export function groupBy<T>(items: T[], key: (t: T) => string): Map<string, T[]> {
  const m = new Map<string, T[]>();
  for (const i of items) {
    const k = key(i);
    const list = m.get(k);
    if (list) list.push(i);
    else m.set(k, [i]);
  }
  return m;
}

export const eventCount = (decks: Deck[]) => new Set(decks.map((d) => d.site + d.eventId)).size;

/** Match win rate (draws count half) with a 95% Wilson interval. Null without recorded matches. */
export function winRate(decks: Deck[]) {
  let w = 0, n = 0;
  for (const { record } of decks) {
    if (!record) continue;
    w += record[0] + record[2] / 2;
    n += record[0] + record[1] + record[2];
  }
  if (!n) return null;
  const p = w / n, z = 1.96, d = 1 + (z * z) / n;
  const mid = (p + (z * z) / (2 * n)) / d;
  const half = (z * Math.sqrt((p * (1 - p)) / n + (z * z) / (4 * n * n))) / d;
  return { rate: p, low: mid - half, high: mid + half, matches: n };
}

export function archetypeStats(decks: Deck[]) {
  return [...groupBy(decks, (d) => d.family)]
    .map(([name, ds]) => ({
      name, decks: ds, count: ds.length, share: ds.length / decks.length,
      top8: ds.filter((d) => d.finish <= 8).length, wins: ds.filter((d) => d.finish === 1).length, win: winRate(ds),
    }))
    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
}

export const MIN_MONTH_DECKS = 15;

export type Month = { key: string; total: number; events: number; decks: Deck[] };

/** Every calendar month in the range. Months with too few decks stay as gaps. */
export function months(decks: Deck[]): Month[] {
  const by = groupBy(decks, (d) => d.date.slice(0, 7));
  const usable = [...by].filter(([, ds]) => ds.length >= MIN_MONTH_DECKS).map(([k]) => k).sort();
  const out: Month[] = [];
  if (!usable.length) return out;
  let [y, m] = usable[0].split("-").map(Number);
  for (;;) {
    const key = `${y}-${String(m).padStart(2, "0")}`;
    const ds = by.get(key) ?? [];
    const ok = ds.length >= MIN_MONTH_DECKS;
    out.push({ key, total: ok ? ds.length : 0, events: ok ? eventCount(ds) : 0, decks: ok ? ds : [] });
    if (key === usable[usable.length - 1]) return out;
    if (++m > 12) { m = 1; y++; }
  }
}

export type CardStat = { card: Card; decks: number; share: number; avg: number };

export function cardStats(decks: Deck[], board: "main" | "side" = "main"): CardStat[] {
  const m = new Map<Card, { decks: number; copies: number }>();
  for (const d of decks) for (const { card, qty } of d[board]) {
    const s = m.get(card) ?? { decks: 0, copies: 0 };
    s.decks++;
    s.copies += qty;
    m.set(card, s);
  }
  return [...m]
    .map(([card, s]) => ({ card, decks: s.decks, share: s.decks / decks.length, avg: s.copies / s.decks }))
    .sort((a, b) => b.decks - a.decks || b.avg - a.avg || a.card.name.localeCompare(b.card.name));
}

/** Change in mainboard share between the newest 90 days and everything before them. */
export function movers(decks: Deck[], take = 8) {
  if (!decks.length) return null;
  const cut = daysBefore(decks[0].date, 90);
  const recent = decks.filter((d) => d.date >= cut), before = decks.filter((d) => d.date < cut);
  if (recent.length < 30 || before.length < 30) return null;
  const old = new Map(cardStats(before).map((s) => [s.card, s.share]));
  const now = new Map(cardStats(recent).map((s) => [s.card, s.share]));
  const rows = [...new Set([...old.keys(), ...now.keys()])].filter((c) => !isBasic(c))
    .map((card) => ({ card, before: old.get(card) ?? 0, now: now.get(card) ?? 0 }))
    .map((r) => ({ ...r, change: r.now - r.before }))
    .sort((a, b) => b.change - a.change);
  const top8 = (ds: Deck[]) => ds.filter((d) => d.site === "MTGTop8").length / ds.length;
  return {
    up: rows.slice(0, take).filter((r) => r.change > 0), down: rows.slice(-take).reverse().filter((r) => r.change < 0),
    recent: recent.length, before: before.length, cut, mixShift: [top8(before), top8(recent)],
  };
}

const holds = (d: Deck, names: string[]) => names.every((n) => d.main.some((e) => e.card.name === n) || d.side.some((e) => e.card.name === n));

export function comboStats(decks: Deck[]) {
  return COMBOS.map((c) => ({ ...c, decks: decks.filter((d) => holds(d, c.cards)) }))
    .filter((c) => c.decks.length)
    .map((c) => ({ ...c, win: winRate(c.decks) }))
    .sort((a, b) => b.decks.length - a.decks.length);
}

/**
 * Groups of cards that travel together: start from the pair with the highest overlap (decks with both /
 * decks with either) and keep adding the card with the best average overlap while it stays above a threshold.
 */
export function packages(decks: Deck[], { threshold = 0.6, maxSize = 8, take = 18 } = {}) {
  const minDecks = Math.max(5, Math.ceil(decks.length * 0.01));
  const sets = new Map<Card, Set<string>>();
  for (const d of decks) for (const { card } of d.main) {
    if (isLand(card)) continue;
    const s = sets.get(card);
    if (s) s.add(d.id);
    else sets.set(card, new Set([d.id]));
  }
  const pool = [...sets].filter(([, s]) => s.size >= minDecks);
  const sim = pool.map(() => new Float32Array(pool.length));
  const pairs: [number, number, number][] = [];
  for (let i = 0; i < pool.length; i++) for (let j = i + 1; j < pool.length; j++) {
    let both = 0;
    for (const id of pool[i][1]) if (pool[j][1].has(id)) both++;
    const v = both / (pool[i][1].size + pool[j][1].size - both);
    sim[i][j] = sim[j][i] = v;
    if (v >= threshold) pairs.push([i, j, v]);
  }
  pairs.sort((a, b) => b[2] - a[2]);
  const used = new Set<number>();
  const out: { cards: Card[]; decks: Deck[]; overlap: number }[] = [];
  for (const [a, b] of pairs) {
    if (used.has(a) || used.has(b)) continue;
    const group = [a, b];
    while (group.length < maxSize) {
      let best = -1, bestAvg = threshold;
      for (let k = 0; k < pool.length; k++) {
        if (used.has(k) || group.includes(k)) continue;
        const avg = group.reduce((s, g) => s + sim[g][k], 0) / group.length;
        if (avg >= bestAvg) { best = k; bestAvg = avg; }
      }
      if (best < 0) break;
      group.push(best);
    }
    group.forEach((g) => used.add(g));
    const together = decks.filter((d) => group.every((g) => pool[g][1].has(d.id)));
    let total = 0, n = 0;
    group.forEach((g, i) => group.slice(i + 1).forEach((h) => { total += sim[g][h]; n++; }));
    if (together.length >= 3) out.push({ cards: group.map((g) => pool[g][0]), decks: together, overlap: total / n });
  }
  // Favour tight groups, but not ones that only a handful of decks play.
  const score = (g: (typeof out)[number]) => g.overlap * Math.sqrt(g.decks.length);
  return out.sort((a, b) => score(b) - score(a)).slice(0, take);
}

export function topFamilies(decks: Deck[], n = 2): string[] {
  return [...groupBy(decks, (d) => d.family)].sort((a, b) => b[1].length - a[1].length).slice(0, n).map(([k]) => k);
}

/** The stored deck whose non-basic main deck overlaps most, as shared copies / combined copies. */
export function closest(main: Entry[], decks: Deck[]) {
  const mine = new Map(main.filter((e) => !isBasic(e.card)).map((e) => [e.card, e.qty]));
  const size = [...mine.values()].reduce((a, b) => a + b, 0);
  let best: { deck: Deck; overlap: number } | null = null;
  for (const deck of decks) {
    let both = 0, theirs = 0;
    for (const { card, qty } of deck.main) {
      if (isBasic(card)) continue;
      theirs += qty;
      both += Math.min(qty, mine.get(card) ?? 0);
    }
    const overlap = both / (size + theirs - both || 1);
    if (!best || overlap > best.overlap) best = { deck, overlap };
  }
  return best;
}
