import Link from "next/link";
import { notFound } from "next/navigation";
import { archHref, Bars, CardImage, DeckTable, Facts, imgUrl } from "@/components/ui";
import { getCards, getDecks } from "@/lib/data";
import { qs } from "@/lib/filters";
import { STATIC } from "@/lib/env";
import { archetypeStats, cardStats, isBasic, pct } from "@/lib/stats";

export const generateStaticParams = () => [...getCards().bySlug.keys()].map((slug) => ({ slug }));
type Props = { params: Promise<{ slug: string }> };

export async function generateMetadata({ params }: Props) {
  return { title: getCards().bySlug.get((await params).slug)?.name ?? "Card not found" };
}

export default async function Page({ params }: Props) {
  const card = getCards().bySlug.get((await params).slug);
  if (!card) notFound();
  const all = getDecks();
  const has = (b: "main" | "side") => all.filter((d) => d[b].some((e) => e.card === card));
  const main = has("main"), side = has("side"), either = all.filter((d) => main.includes(d) || side.includes(d));
  const arch = archetypeStats(either).slice(0, 10);
  const totals = new Map(archetypeStats(all).map((a) => [a.name, a.count]));
  const partners = cardStats(main).filter((c) => c.card !== card && !isBasic(c.card)).slice(0, 12);
  return (
    <>
      <div className="cardpage">
        <img className="art" src={imgUrl(card)} alt={card.name} />
        <div style={{ display: "grid", gap: 18, alignContent: "start" }}>
          <div className="intro"><h1>{card.name}</h1><p>{card.type}{card.manaCost && `, ${card.manaCost}`}</p>{card.banned && <p><b>Banned in Premodern</b></p>}</div>
          <p className="rules">{card.text}</p>
          <Facts items={[["Main decks", pct(main.length / all.length, 1)], ["Sideboards", pct(side.length / all.length, 1)], ["Decks in total", String(either.length)]]} />
          <details><summary>{card.printings.length} Premodern printing{card.printings.length === 1 ? "" : "s"}</summary>
            <ul>{card.printings.map((p) => <li key={p.image}>{p.setName} #{p.number}: <a href={p.gatherer}>Gatherer</a>, <a href={p.scryfall}>Scryfall</a></li>)}</ul>
          </details>
        </div>
      </div>
      {either.length === 0 ? <p className="empty">No stored deck plays this card.</p> : <>
        {arch.length > 0 && <section>
          <h2>Archetypes playing it</h2><p className="sub">Share of each archetype&apos;s decks with the card in the main deck or sideboard, for the ten archetypes that play it most.</p>
          <div className="panel"><Bars rows={arch.map((a) => ({ key: a.name, label: <Link href={archHref(a.name)}>{a.name}</Link>, value: a.count / totals.get(a.name)!, tip: `${a.count} of ${totals.get(a.name)} decks` }))} /></div>
        </section>}
        {partners.length > 0 && <section><h2>Played alongside</h2>
          <div className="gallery">{partners.map((c) => <CardImage key={c.card.slug} card={c.card} caption={`in ${pct(c.share)} of these decks`} />)}</div></section>}
        <section><h2>Latest decks</h2><DeckTable decks={STATIC ? either : either.slice(0, 15)} />
          {!STATIC && either.length > 15 && <p><Link href={`/decks${qs({ range: "all", site: "all", finish: "all" }, { card: card.name })}`}>Show all decks</Link></p>}</section>
      </>}
    </>
  );
}
