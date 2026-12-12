import type { Entry } from "@/lib/data";
import { isLand } from "@/lib/stats";
import { CopyButton } from "./client";
import { CardImage } from "./ui";

const GROUPS = ["Creatures", "Instants", "Sorceries", "Enchantments", "Artifacts", "Lands"];
const TYPES = ["Creature", "Instant", "Sorcery", "Enchantment", "Artifact"];
const groupOf = (e: Entry) => (isLand(e.card) ? "Lands" : GROUPS[TYPES.findIndex((t) => e.card.type.includes(t))]);
export const total = (es: Entry[]) => es.reduce((n, e) => n + e.qty, 0);
const byCost = (a: Entry, b: Entry) => a.card.manaValue - b.card.manaValue || a.card.name.localeCompare(b.card.name);

export function CopyDeck({ main, side }: { main: Entry[]; side: Entry[] }) {
  const lines = (es: Entry[]) => es.map((e) => `${e.qty} ${e.card.name}`).join("\n");
  return <CopyButton text={`${lines(main)}\n\nSideboard\n${lines(side)}`} />;
}

export function ManaCurve({ main }: { main: Entry[] }) {
  const spells = main.filter((e) => !isLand(e.card));
  const curve = Array.from({ length: 8 }, (_, i) => total(spells.filter((e) => Math.min(7, e.card.manaValue) === i)));
  const max = Math.max(...curve, 1);
  return (
        <section>
          <h3>Mana curve</h3>
          <svg viewBox="0 0 400 120" role="img" aria-label={`Mana curve: ${curve.map((n, i) => `${n} at ${i}${i === 7 ? "+" : ""}`).join(", ")}`} style={{ maxWidth: 460 }}>
            {curve.map((n, i) => {
              const h = (n / max) * 80, x = i * 50 + 13, r = Math.min(4, h);
              return (
                <g key={i} className="col" data-tip={`${n} cards with mana value ${i}${i === 7 ? " or more" : ""}`}>
                  <rect className="hit" x={i * 50} y={0} width={50} height={102} />
                  {h > 0 && <path className="mark" d={`M${x},102v${-(h - r)}q0,${-r} ${r},${-r}h${24 - 2 * r}q${r},0 ${r},${r}v${h - r}z`} />}
                  {n > 0 && <text x={x + 12} y={98 - h} textAnchor="middle">{n}</text>}
                  <text x={x + 12} y={116} textAnchor="middle">{i}{i === 7 ? "+" : ""}</text>
                </g>
              );
            })}
            <line className="grid" x1={0} x2={400} y1={102} y2={102} />
          </svg>
        </section>
  );
}

export function DeckGallery({ main, side }: { main: Entry[]; side: Entry[] }) {
  const sections = [...GROUPS.map((g) => [g, main.filter((e) => groupOf(e) === g)] as const), ["Sideboard", side] as const].filter(([, es]) => es.length);
  return (
    <>
      {sections.map(([title, es]) => (
        <section key={title}>
          <h2>{title} ({total(es)})</h2>
          <div className="gallery">{[...es].sort(byCost).map((e) => <CardImage key={e.card.slug} card={e.card} qty={e.qty} />)}</div>
        </section>
      ))}
    </>
  );
}
