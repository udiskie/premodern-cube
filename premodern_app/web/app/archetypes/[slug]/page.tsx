import Link from "next/link";
import { notFound } from "next/navigation";
import { CardImage, CardLink, DeckTable, Facts, FilterBar, MonthColumns, niceMax, plural } from "@/components/ui";
import { getDecks, slugify } from "@/lib/data";
import { STATIC } from "@/lib/env";
import { applyFilters, qs, readFilters, type Search } from "@/lib/filters";
import { cardStats, groupBy, isBasic, months, pct, winRate } from "@/lib/stats";

export const generateStaticParams = () => [...new Set(getDecks().map((d) => slugify(d.family)))].map((slug) => ({ slug }));
type Props = { params: Promise<{ slug: string }>; searchParams: Promise<Search> };

export async function generateMetadata({ params }: Props) {
  const { slug } = await params;
  return { title: getDecks().find((d) => slugify(d.family) === slug)?.family ?? "Archetype not found" };
}

export default async function Page({ params, searchParams }: Props) {
  const { slug } = await params;
  const f = readFilters(STATIC ? {} : await searchParams);
  const name = getDecks().find((d) => slugify(d.family) === slug)?.family;
  if (!name) notFound();
  const all = applyFilters(getDecks(), f);
  const decks = all.filter((d) => d.family === name);
  const head = <><div className="intro"><h1>{name}</h1></div><FilterBar f={f} action={`/archetypes/${slug}`} /></>;
  if (!decks.length) return <>{head}<p className="empty">No {name} decks match these filters.</p></>;
  const win = winRate(decks), ms = months(all);
  const count = (m: (typeof ms)[number]) => m.decks.filter((d) => d.family === name).length;
  const main = cardStats(decks).filter((c) => !isBasic(c.card));
  const side = cardStats(decks, "side").slice(0, 15);
  const labels = [...groupBy(decks, (d) => d.archetype)].sort((a, b) => b[1].length - a[1].length);
  return (
    <>
      {head}
      <Facts items={[["Decks", String(decks.length)], ["Share", pct(decks.length / all.length, 1)], ["Top 8s", String(decks.filter((d) => d.finish <= 8).length)],
        ["Wins", String(decks.filter((d) => d.finish === 1).length)], ...(win ? [["Match win rate", pct(win.rate, 1)] as [string, string]] : [])]} />
      {labels.length > 1 && <p className="sub">Includes decks labelled {labels.map(([l, ds]) => `${l} (${ds.length})`).join(", ")}.</p>}
      <div className="two">
        {ms.length > 0 && <section>
          <h2>Share by month</h2>
          <div className="panel"><MonthColumns months={ms} count={count} label={name} max={niceMax(Math.max(...ms.map((m) => (m.total ? count(m) / m.total : 0))))} /></div>
        </section>}
        <section>
          <h2>Sideboard staples</h2>
          <div className="panel scroll"><table>
            <thead><tr><th>Card</th><th className="num">Decks</th><th className="num">Copies</th></tr></thead>
            <tbody>{side.map((c) => <tr key={c.card.slug}><td><CardLink card={c.card} /></td><td className="num">{pct(c.share)}</td><td className="num">{c.avg.toFixed(1)}</td></tr>)}</tbody>
          </table></div>
        </section>
      </div>
      <section>
        <h2>Main-deck cards</h2>
        <p className="sub">Basic lands excluded. Based on {plural(decks.length, "deck")}.</p>
        <div className="gallery">{main.slice(0, 32).map((c) => <CardImage key={c.card.slug} card={c.card} caption={`${pct(c.share)}, ${c.avg.toFixed(1)} copies`} />)}</div>
      </section>
      <section><h2>Decks</h2><DeckTable decks={STATIC ? decks : decks.slice(0, 25)} />
        {!STATIC && decks.length > 25 && <p><Link href={`/decks${qs(f, { q: name })}`}>Show all {decks.length} decks</Link></p>}</section>
    </>
  );
}
