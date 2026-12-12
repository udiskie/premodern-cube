import type { Metadata } from "next";
import Link from "next/link";
import { DeckTable, FilterBar, plural } from "@/components/ui";
import { getDecks, slugify } from "@/lib/data";
import { STATIC } from "@/lib/env";
import { applyFilters, one, qs, readFilters, type Search } from "@/lib/filters";

export const metadata: Metadata = { title: "Decks" };
const SIZE = 50;

export default async function Page({ searchParams }: { searchParams: Promise<Search> }) {
  const s: Search = STATIC ? {} : await searchParams;
  const f = readFilters(s);
  const q = one(s.q).trim(), card = one(s.card).trim();
  const nq = slugify(q), nc = slugify(card);
  const decks = applyFilters(getDecks(), f).filter((d) =>
    (!nq || [d.archetype, d.family, d.player, d.event].some((t) => slugify(t).includes(nq))) &&
    (!nc || [...d.main, ...d.side].some((e) => e.card.slug.includes(nc))));
  const size = STATIC ? decks.length || 1 : SIZE;
  const pages = Math.max(1, Math.ceil(decks.length / size));
  const page = Math.min(pages, Math.max(1, parseInt(one(s.page), 10) || 1));
  const href = (p: number) => `/decks${qs(f, { q, card, page: String(p) })}`;
  return (
    <>
      <div className="intro"><h1>Decks</h1><p className="sub">{plural(decks.length, "deck")}, newest first.</p></div>
      <FilterBar f={f} action="/decks">
        <label>Archetype, player or event<input key={`q${q}`} name="q" type="search" defaultValue={q} /></label>
        <label>Contains card<input key={`c${card}`} name="card" type="search" defaultValue={card} /></label>
        <button type="submit">Search</button>
      </FilterBar>
      <DeckTable decks={decks.slice((page - 1) * size, page * size)} />
      {pages > 1 && (
        <nav className="pager" aria-label="Pages">
          {page > 1 && <Link href={href(page - 1)}>Previous</Link>}<span>Page {page} of {pages}</span>{page < pages && <Link href={href(page + 1)}>Next</Link>}
        </nav>
      )}
    </>
  );
}
