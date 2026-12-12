import Link from "next/link";
import type { Card, Deck } from "@/lib/data";
import { FINISHES, RANGES, SITES, type Filters } from "@/lib/filters";
import { slugify } from "@/lib/data";
import { pct, type Month } from "@/lib/stats";
import { AutoForm } from "./client";
import { cardSrc, STATIC } from "@/lib/env";

export const imgUrl = (c: Card) => cardSrc(c.printings[0].image, c.printings[0].scryfallId);
export const archHref = (name: string) => `/archetypes/${slugify(name)}`;
export const plural = (n: number, word: string) => `${n.toLocaleString("en")} ${word}${n === 1 ? "" : "s"}`;
export const monthLabel = (key: string) =>
  new Date(`${key}-01T00:00:00Z`).toLocaleDateString("en", { month: "short", year: "numeric", timeZone: "UTC" });

function Select({ name, label, value, options }: { name: string; label: string; value: string; options: string[][] }) {
  return (
    <label>{label}
      <select key={value} name={name} defaultValue={value}>{options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>
    </label>
  );
}

export function FilterBar({ f, action, children }: { f: Filters; action: string; children?: React.ReactNode }) {
  if (STATIC) return null; // no server to apply filters on the static site
  return (
    <AutoForm action={action}>
      <Select name="range" label="Dates" value={f.range} options={RANGES} />
      <Select name="site" label="Source" value={f.site} options={SITES} />
      <Select name="finish" label="Finish" value={f.finish} options={FINISHES} />
      {children}
    </AutoForm>
  );
}

export function Facts({ items }: { items: [string, string][] }) {
  return <dl className="facts">{items.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>;
}

export function CardLink({ card }: { card: Card }) {
  return <Link href={`/cards/${card.slug}`} data-img={imgUrl(card)}>{card.name}</Link>;
}

export function CardImage({ card, qty, caption }: { card: Card; qty?: number; caption?: string }) {
  return (
    <Link className="mtg" href={`/cards/${card.slug}`}>
      <img src={imgUrl(card)} alt={card.name} loading="lazy" />
      {qty ? <span className="qty">{qty}×</span> : null}
      {caption ? <span className="cap"><b>{card.name}</b>{caption}</span> : null}
    </Link>
  );
}

export function Pips({ colors }: { colors: string[] }) {
  const list = colors.length ? colors : ["C"];
  return <span className="pips" role="img" aria-label={`Colours: ${list.join(", ")}`}>{list.map((c) => <span key={c} className={`pip ${c}`} aria-hidden>{c}</span>)}</span>;
}

export function Bars({ rows }: { rows: { key: string; label: React.ReactNode; value: number; tip: string }[] }) {
  const max = Math.max(...rows.map((r) => r.value), 0.0001);
  return (
    <ul className="bars">
      {rows.map((r) => (
        <li key={r.key}>
          <span className="name">{r.label}</span>
          <span className="plot" data-tip={r.tip}>
            <span className="bar" style={{ width: `${(r.value / max) * 100}%` }} />
            <span className="val">{pct(r.value, r.value < 0.1 ? 1 : 0)}</span>
          </span>
        </li>
      ))}
    </ul>
  );
}

/** Share per month. Months without enough decks are left empty rather than joined up. */
export function MonthColumns({ months, count, max, label }: { months: Month[]; count: (m: Month) => number; max: number; label: string }) {
  const W = 300, H = 110, L = 30, B = 18, T = 6;
  const step = (W - L) / Math.max(months.length, 1), bar = Math.min(step - 2, 24);
  const y = (v: number) => T + (H - B - T) * (1 - v / max);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${label}: share of decks by month`}>
      {[0, max / 2, max].map((v) => (
        <g key={v}><line className="grid" x1={L} x2={W} y1={y(v)} y2={y(v)} /><text x={L - 5} y={y(v) + 3} textAnchor="end">{pct(v)}</text></g>
      ))}
      {months.map((m, i) => {
        const n = count(m), v = m.total ? n / m.total : 0, x = L + i * step + (step - bar) / 2, h = y(0) - y(v), r = Math.min(4, h, bar / 2);
        const tip = m.total ? `${pct(v, 1)}\n${monthLabel(m.key)}: ${n} of ${plural(m.total, "deck")}, ${plural(m.events, "event")}` : `${monthLabel(m.key)}: too few decks`;
        return (
          <g key={m.key} className="col" data-tip={tip}>
            <rect className="hit" x={L + i * step} y={T} width={step} height={H - B - T} />
            {h > 0 && <path className="mark" d={`M${x},${y(0)}v${-(h - r)}q0,${-r} ${r},${-r}h${bar - 2 * r}q${r},0 ${r},${r}v${h - r}z`} />}
          </g>
        );
      })}
      {months.length > 0 && <text x={L} y={H - 4}>{monthLabel(months[0].key)}</text>}
      {months.length > 1 && <text x={W} y={H - 4} textAnchor="end">{monthLabel(months[months.length - 1].key)}</text>}
    </svg>
  );
}

export const niceMax = (v: number) => [0.02, 0.04, 0.1, 0.2, 0.3, 0.4, 0.6, 0.8, 1].find((s) => s >= v) ?? 1;

export function DeckTable({ decks }: { decks: Deck[] }) {
  if (!decks.length) return <p className="empty">No decks match. Try a wider date range or a different search.</p>;
  return (
    <div className="panel scroll">
      <table>
        <thead><tr><th>Deck</th><th>Colours</th><th>Player</th><th>Event</th><th className="num">Finish</th><th className="num">Date</th></tr></thead>
        <tbody>
          {decks.map((d) => (
            <tr key={d.id}>
              <td><Link href={`/decks/${d.id}`}>{d.archetype}</Link></td>
              <td><Pips colors={d.colors} /></td>
              <td>{d.player}</td><td>{d.event}</td><td className="num">{d.rank}</td><td className="num">{d.date}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
