import Link from "next/link";
import { archHref, Bars, CardImage, CardLink, Facts, FilterBar, MonthColumns, monthLabel, niceMax, plural } from "@/components/ui";
import { getDecks } from "@/lib/data";
import { STATIC } from "@/lib/env";
import { applyFilters, one, qs, readFilters, type Search } from "@/lib/filters";
import { archetypeStats, cardStats, eventCount, isBasic, isLand, MIN_MONTH_DECKS, months, movers, pct } from "@/lib/stats";


const MIN_WIN_DECKS = 10;

export default async function Page({ searchParams }: { searchParams: Promise<Search> }) {
  const s: Search = STATIC ? {} : await searchParams;
  const f = readFilters(s);
  const board = one(s.board) === "side" ? "side" : "main";
  const lands = one(s.lands) === "no" ? "no" : "all";
  const decks = applyFilters(getDecks(), f);
  const head = (
    <>
      <div className="intro">
        <h1>Premodern metagame</h1>
        <p className="sub">Tournament decks stored in the datalake. Similar archetype names from the two sources are grouped together.</p>
      </div>
      <FilterBar f={f} action="/">
        <label>Cards from
          <select key={board} name="board" defaultValue={board}><option value="all">Main deck</option><option value="side">Sideboard</option></select>
        </label>
        <label>Lands
          <select key={lands} name="lands" defaultValue={lands}><option value="all">Show lands</option><option value="no">Hide lands</option></select>
        </label>
      </FilterBar>
    </>
  );
  if (!decks.length) return <>{head}<p className="empty">No decks match these filters.</p></>;

  const arch = archetypeStats(decks);
  const ms = months(decks);
  const top = arch.slice(0, 8);
  const share = (name: string) => (m: (typeof ms)[number]) => m.decks.filter((d) => d.family === name).length;
  const max = niceMax(Math.max(0, ...top.flatMap((a) => ms.map((m) => (m.total ? share(a.name)(m) / m.total : 0)))));
  const win = arch.filter((a) => a.win && a.decks.filter((d) => d.record).length >= MIN_WIN_DECKS).sort((a, b) => b.win!.rate - a.win!.rate);
  const x = (v: number) => `${Math.min(100, Math.max(0, ((v - 0.25) / 0.5) * 100))}%`;
  const cards = cardStats(decks, board).filter((c) => !isBasic(c.card) && (lands === "all" || !isLand(c.card)));
  const mv = movers(decks);
  const mvMax = mv ? Math.max(...[...mv.up, ...mv.down].map((r) => Math.abs(r.change))) : 1;

  return (
    <>
      {head}
      <Facts items={[
        ["Decks", decks.length.toLocaleString("en")], ["Events", String(eventCount(decks))], ["Archetypes", String(arch.length)],
        ["Dates", `${monthLabel(decks[decks.length - 1].date.slice(0, 7))} – ${monthLabel(decks[0].date.slice(0, 7))}`],
      ]} />

      <div className="two">
        <section>
          <h2>Most played archetypes</h2>
          <p className="sub">Share of all decks.</p>
          <div className="panel">
            <Bars rows={arch.slice(0, 18).map((a) => ({
              key: a.name, value: a.share, label: <Link href={archHref(a.name) + qs(f)}>{a.name}</Link>,
              tip: `${pct(a.share, 1)}\n${plural(a.count, "deck")}, ${a.top8} in the top 8, ${plural(a.wins, "win")}`,
            }))} />
          </div>
        </section>
        <section>
          <h2>Match win rate</h2>
          <p className="sub">TopDeck.gg records only; draws count half. The line is the 95% range: if it crosses 50%, the result could be chance. At least {MIN_WIN_DECKS} decks.</p>
          <div className="panel scroll">
            {win.length ? (
              <table className="win">
                <thead><tr><th>Archetype</th><th className="wide"><span style={{ display: "flex", justifyContent: "space-between" }}><span>25%</span><span>50%</span><span>75%</span></span></th><th className="num">Win rate</th><th className="num">Matches</th></tr></thead>
                <tbody>{win.map((a) => (
                  <tr key={a.name}>
                    <td><Link href={archHref(a.name) + qs(f)}>{a.name}</Link></td>
                    <td><div className="range" data-tip={`${pct(a.win!.rate, 1)}\n95% range ${pct(a.win!.low)} to ${pct(a.win!.high)}`}>
                      <span className="mid" style={{ left: "50%" }} />
                      <span className="ci" style={{ left: x(a.win!.low), right: `calc(100% - ${x(a.win!.high)})` }} />
                      <span className="dot" style={{ left: x(a.win!.rate) }} />
                    </div></td>
                    <td className="num">{pct(a.win!.rate, 1)}</td><td className="num">{a.win!.matches}</td>
                  </tr>
                ))}</tbody>
              </table>
            ) : <p className="sub">Not enough recorded matches for these filters.</p>}
          </div>
        </section>
      </div>

      <section>
        <h2>Archetype trends</h2>
        <p className="sub">Monthly share of the eight most played archetypes, all on the same scale. Months with fewer than {MIN_MONTH_DECKS} decks are blank. Some months are a single event, so one tournament can cause a spike.</p>
        {ms.length ? (
          <div className="panel">
            <div className="multiples">{top.map((a) => (
              <figure key={a.name}>
                <figcaption><Link href={archHref(a.name) + qs(f)}>{a.name}</Link><span className="sub">{pct(a.share, 1)} overall</span></figcaption>
                <MonthColumns months={ms} count={share(a.name)} max={max} label={a.name} />
              </figure>
            ))}</div>
            <details style={{ marginTop: 16 }}>
              <summary>Show as table</summary>
              <div className="scroll"><table>
                <thead><tr><th>Month</th><th className="num">Decks</th><th className="num">Events</th>{top.map((a) => <th key={a.name} className="num">{a.name}</th>)}</tr></thead>
                <tbody>{ms.filter((m) => m.total).map((m) => (
                  <tr key={m.key}><td>{monthLabel(m.key)}</td><td className="num">{m.total}</td><td className="num">{m.events}</td>
                    {top.map((a) => <td key={a.name} className="num">{pct(share(a.name)(m) / m.total, 1)}</td>)}</tr>
                ))}</tbody>
              </table></div>
            </details>
          </div>
        ) : <p className="empty">No month has enough decks for these filters.</p>}
      </section>

      <section>
        <h2>Most played cards</h2>
        <p className="sub">{board === "side" ? "Sideboards" : "Main decks"}, basic lands excluded. Percentage of decks with at least one copy, then average copies in those decks.</p>
        <div className="gallery">{cards.slice(0, 24).map((c) => <CardImage key={c.card.slug} card={c.card} caption={`${pct(c.share)} of decks, ${c.avg.toFixed(1)} copies`} />)}</div>
      </section>

      {mv && (
        <section>
          <h2>Cards on the move</h2>
          <p className="sub">Change in main-deck share, in percentage points: the newest 90 days ({plural(mv.recent, "deck")} since {mv.cut}) against everything earlier ({plural(mv.before, "deck")}).{Math.abs(mv.mixShift[0] - mv.mixShift[1]) > 0.2 && <> <b>Read with care:</b> MTGTop8 supplies {pct(mv.mixShift[1])} of the newer decks but {pct(mv.mixShift[0])} of the earlier ones, so some of this is a change of source, not of the metagame.</>}</p>
          <div className="two">{([["Rising", mv.up], ["Falling", mv.down]] as const).map(([title, rows]) => (
            <div className="panel" key={title}>
              <h3 style={{ marginBottom: 10 }}>{title}</h3>
              <ul className="bars div">{rows.map((r) => (
                <li key={r.card.slug}>
                  <span className="name"><CardLink card={r.card} /></span>
                  <span className="track" data-tip={`${pct(r.before, 1)} before, ${pct(r.now, 1)} now`}>
                    <span className={`bar ${r.change < 0 ? "neg" : ""}`} style={{ display: "block", width: `${(Math.abs(r.change) / mvMax) * 100}%` }} />
                  </span>
                  <span className="val num">{r.change > 0 ? "+" : "−"}{(Math.abs(r.change) * 100).toFixed(1)}</span>
                </li>
              ))}</ul>
            </div>
          ))}</div>
        </section>
      )}
    </>
  );
}
