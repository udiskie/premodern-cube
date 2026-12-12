import type { Metadata } from "next";
import Link from "next/link";
import { archHref, CardImage, FilterBar, plural } from "@/components/ui";
import { getCards, getDecks, slugify } from "@/lib/data";
import { STATIC } from "@/lib/env";
import { applyFilters, qs, readFilters, type Search } from "@/lib/filters";
import { comboStats, packages, pct, topFamilies } from "@/lib/stats";

export const metadata: Metadata = { title: "Combos" };

export default async function Page({ searchParams }: { searchParams: Promise<Search> }) {
  const f = readFilters(STATIC ? {} : await searchParams);
  const decks = applyFilters(getDecks(), f);
  const { bySlug } = getCards();
  const combos = comboStats(decks);
  const groups = packages(decks);
  return (
    <>
      <div className="intro"><h1>Combos</h1><p className="sub">Which known interactions people play, and which cards keep appearing together.</p></div>
      <FilterBar f={f} action="/combos" />
      <section>
        <h2>Known combos</h2>
        <p className="sub">Decks with every piece in the main deck or sideboard. Having both pieces doesn&apos;t prove the combo is the main plan. Win rates use TopDeck.gg records.</p>
        {combos.length ? <div className="combos">{combos.map((c) => (
          <article className="combo" key={c.name}>
            <div className="pair">{c.cards.map((n) => { const card = bySlug.get(slugify(n)); return card && <CardImage key={n} card={card} />; })}</div>
            <div className="txt">
              <h3>{c.name}</h3>
              <p><b>{plural(c.decks.length, "deck")}</b> ({pct(c.decks.length / decks.length, 1)}){c.win && c.win.matches >= 50 ? `, ${pct(c.win.rate)} match wins` : ""}</p>
              <p>{c.how}</p>
              <p className="sub">{topFamilies(c.decks).map((n, i) => <span key={n}>{i ? ", " : "Mostly "}<Link href={archHref(n) + qs(f)}>{n}</Link></span>)}</p>
            </div>
          </article>
        ))}</div> : <p className="empty">None of the listed combos appear with these filters.</p>}
      </section>
      <section>
        <h2>Cards that travel together</h2>
        <p className="sub">Found from the decklists, not from a fixed list. Overlap is the average, over each pair in the group, of decks playing both cards out of decks playing either. Main decks only, lands excluded.</p>
        {groups.length ? <div className="combos">{groups.map((g) => (
          <article className="pkg" key={g.cards[0].slug}>
            <div className="row">{g.cards.map((c) => <CardImage key={c.slug} card={c} />)}</div>
            <p><b>{plural(g.decks.length, "deck")}</b> with {g.cards.length === 2 ? "both" : `all ${g.cards.length}`}, {pct(g.overlap)} overlap</p>
            <p className="sub">{g.cards.map((c) => c.name).join(" · ")}</p>
          </article>
        ))}</div> : <p className="empty">Not enough decks to find groups with these filters.</p>}
      </section>
    </>
  );
}
