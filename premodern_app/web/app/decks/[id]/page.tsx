import Link from "next/link";
import { notFound } from "next/navigation";
import { CopyDeck, DeckGallery, ManaCurve, total } from "@/components/deck";
import { archHref, Facts, Pips } from "@/components/ui";
import { getDecks } from "@/lib/data";

export const generateStaticParams = () => getDecks().map((d) => ({ id: d.id }));
type Props = { params: Promise<{ id: string }> };
const find = async (p: Props["params"]) => { const { id } = await p; return getDecks().find((d) => d.id === id); };

export async function generateMetadata({ params }: Props) {
  const d = await find(params);
  return { title: d ? `${d.archetype} by ${d.player}` : "Deck not found" };
}

export default async function Page({ params }: Props) {
  const d = await find(params);
  if (!d) notFound();
  return (
    <>
      <div className="intro">
        <h1>{d.archetype} <Pips colors={d.colors} /></h1>
        <p>{d.player}, {d.event}, {d.date}</p>
        <p className="sub">Archetype family: <Link href={archHref(d.family)}>{d.family}</Link>. <a href={d.source}>View on {d.site}</a></p>
        {d.unlabelled && <p className="sub">{d.site} has no archetype for this deck; the name was added here.</p>}
      </div>
      <div className="two">
        <div style={{ display: "grid", gap: 20, alignContent: "start", justifyItems: "start" }}>
          <Facts items={[["Finish", d.rank], ...(d.record ? [["Record (W-L-D)", d.record.join("-")] as [string, string]] : []), ["Main deck", String(total(d.main))], ["Sideboard", String(total(d.side))]]} />
          <CopyDeck main={d.main} side={d.side} />
        </div>
        <ManaCurve main={d.main} />
      </div>
      <DeckGallery main={d.main} side={d.side} />
    </>
  );
}
