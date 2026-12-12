import type { Deck } from "./data";

export type Search = Record<string, string | string[] | undefined>;
export type Filters = { range: string; site: string; finish: string };

export const RANGES = [["all", "All dates"], ["365", "Last 12 months"], ["180", "Last 6 months"], ["90", "Last 90 days"], ["30", "Last 30 days"]];
export const SITES = [["all", "All sources"], ["TopDeck.gg", "TopDeck.gg"], ["MTGTop8", "MTGTop8"]];
export const FINISHES = [["all", "All finishes"], ["8", "Top 8"], ["1", "Winners"]];

export const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";

export function readFilters(s: Search): Filters {
  const pick = (opts: string[][], v: string) => (opts.some(([k]) => k === v) ? v : "all");
  return { range: pick(RANGES, one(s.range)), site: pick(SITES, one(s.site)), finish: pick(FINISHES, one(s.finish)) };
}

export function daysBefore(iso: string, days: number): string {
  return new Date(Date.parse(iso) - days * 86_400_000).toISOString().slice(0, 10);
}

/** Ranges count back from the newest stored deck, not from today. */
export function applyFilters(decks: Deck[], f: Filters): Deck[] {
  const newest = decks[0]?.date;
  const from = f.range === "all" || !newest ? "" : daysBefore(newest, Number(f.range));
  return decks.filter((d) =>
    d.date >= from && (f.site === "all" || d.site === f.site) && (f.finish === "all" || d.finish <= Number(f.finish)));
}

/** Query string for links that keep the current filters. */
export function qs(f: Filters, extra: Record<string, string> = {}): string {
  const p = new URLSearchParams();
  for (const [k, v] of Object.entries({ ...f, ...extra })) if (v && v !== "all") p.set(k, v);
  const s = p.toString();
  return s ? `?${s}` : "";
}
