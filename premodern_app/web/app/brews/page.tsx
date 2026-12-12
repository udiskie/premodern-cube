import type { Metadata } from "next";
import Link from "next/link";
import { CardImage, DeckTable, Pips, plural } from "@/components/ui";
import { getBrews, getDecks } from "@/lib/data";
import { archetypeStats, closest, isLand, pct } from "@/lib/stats";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Brews" };

export default function Page() {
  const decks = getDecks();
  const share = new Map(archetypeStats(decks).map((a) => [a.name, a.share]));
  const unlabelled = decks.filter((d) => d.unlabelled).sort((a, b) => a.finish - b.finish);
  return (
    <>
      <div className="intro">
        <h1>Brews</h1>
        <p className="sub">New deck ideas aimed at the stored metagame, and the tournament decks nobody had a name for.</p>
      </div>
      <section>
        <h2>Built against the field</h2>
        <p className="sub">These lists are legal and complete but have never been played. Matchups are what each deck was designed for, not results. Overlap compares non-basic main-deck cards with the most similar tournament deck; lower means more unusual.</p>
        <div className="combos">{getBrews().map((b) => {
          const near = closest(b.main, decks);
          const notes = b.keys.join(" ");
          const faces = b.main.filter((e) => !isLand(e.card) && notes.includes(e.card.name))
            .sort((x, y) => notes.indexOf(x.card.name) - notes.indexOf(y.card.name)).slice(0, 2);
          return (
            <article className="combo" key={b.slug}>
              <div className="pair">{faces.map((e) => <CardImage key={e.card.slug} card={e.card} />)}</div>
              <div className="txt">
                <h3><Link href={`/brews/${b.slug}`}>{b.name}</Link> <Pips colors={b.colors} /></h3>
                <p>{b.tagline}</p>
                <p className="sub">Aimed at {b.good.join(", ")} ({pct(b.good.reduce((n, g) => n + (share.get(g) ?? 0), 0))} of stored decks)</p>
                {near && <p className="sub">{pct(near.overlap)} overlap with <Link href={`/decks/${near.deck.id}`}>{near.deck.archetype}</Link></p>}
              </div>
            </article>
          );
        })}</div>
      </section>
      <section>
        <h2>Unlabelled tournament decks</h2>
        <p className="sub">{plural(unlabelled.length, "deck")} that TopDeck.gg lists without an archetype, best finish first. The names were added here after reading each list.</p>
        <DeckTable decks={unlabelled} />
      </section>
    </>
  );
}
