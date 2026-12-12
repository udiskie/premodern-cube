import Link from "next/link";
import { notFound } from "next/navigation";
import { CopyDeck, DeckGallery, ManaCurve, total } from "@/components/deck";
import { ProxyButton } from "@/components/client";
import { archHref, CardImage, Facts, Pips } from "@/components/ui";
import { getBrews, getDecks } from "@/lib/data";
import { closest, pct } from "@/lib/stats";

export const generateStaticParams = () => getBrews().map((b) => ({ slug: b.slug }));
type Props = { params: Promise<{ slug: string }> };
const find = async (p: Props["params"]) => { const { slug } = await p; return getBrews().find((b) => b.slug === slug); };

export async function generateMetadata({ params }: Props) {
  return { title: (await find(params))?.name ?? "Brew not found" };
}

const Archetypes = ({ names }: { names: string[] }) => names.map((n, i) => <span key={n}>{i ? ", " : ""}<Link href={archHref(n)}>{n}</Link></span>);

export default async function Page({ params }: Props) {
  const b = await find(params);
  if (!b) notFound();
  const near = closest(b.main, getDecks());
  return (
    <>
      <div className="intro">
        <h1>{b.name} <Pips colors={b.colors} /></h1>
        <p>{b.tagline}</p>
        <p className="sub">Untested brew.{near && <> Closest tournament deck: <Link href={`/decks/${near.deck.id}`}>{near.deck.archetype} by {near.deck.player}</Link>, {pct(near.overlap)} overlap.</>}</p>
      </div>
      <div className="two">
        <section>
          <h2>Plan</h2>
          <p>{b.plan}</p>
          <ul style={{ margin: 0, paddingLeft: 20, display: "grid", gap: 6 }}>{b.keys.map((k) => <li key={k}>{k}</li>)}</ul>
          <p><b>Built to beat:</b> <Archetypes names={b.good} /></p>
          <p><b>Likely to struggle against:</b> <Archetypes names={b.bad} /></p>
        </section>
        <div style={{ display: "grid", gap: 20, alignContent: "start", justifyItems: "start" }}>
          <Facts items={[["Main deck", String(total(b.main))], ["Sideboard", String(total(b.side))]]} />
          <CopyDeck main={b.main} side={b.side} />
          <ProxyButton slug={b.slug} cards={total(b.main) + total(b.side) + total(b.pool)} />
          <ManaCurve main={b.main} />
        </div>
      </div>
      <DeckGallery main={b.main} side={b.side} />
      {b.pool.length > 0 && (
        <section>
          <h2>Testing pool ({total(b.pool)})</h2>
          <ul style={{ margin: "0 0 16px", paddingLeft: 20, display: "grid", gap: 6 }}>{b.poolNotes.map((n) => <li key={n}>{n}</li>)}</ul>
          <div className="gallery">{b.pool.map((e) => <CardImage key={e.card.slug} card={e.card} qty={e.qty} />)}</div>
        </section>
      )}
    </>
  );
}
