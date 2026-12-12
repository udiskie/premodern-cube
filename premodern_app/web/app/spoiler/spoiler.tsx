"use client";
import Link from "next/link";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { useBookmarks, type Bookmark } from "@/lib/bookmarks";
import type { SpoilerCard, SpoilerSet } from "@/lib/spoiler";
import { BASE, STATIC } from "@/lib/env";

const GAP = 14, HEAD = 72, BAR = 64, SCROLL_KEY = "spoiler-scroll";

type Marks = ReturnType<typeof useBookmarks>;
type Grid = { cols: number; cell: number; row: number };
type Placed = SpoilerSet & { top: number; height: number };
type View = { top: number; bottom: number };

function BookmarkIcon({ on }: { on: boolean }) {
  return <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h12v18l-6-5-6 5z" fill={on ? "currentColor" : "none"} stroke="currentColor" strokeWidth="2" strokeLinejoin="round" /></svg>;
}

/**
 * Mounted only while part of the set is on screen. It fetches that set's card list, renders just the visible
 * rows, and everything (card list, DOM nodes, images) is released when it unmounts.
 */
function SetSection({ set, grid, view, marks, toggle }: { set: Placed; grid: Grid; view: View; marks: Marks["marks"]; toggle: Marks["toggle"] }) {
  const [cards, setCards] = useState<SpoilerCard[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const ctl = new AbortController();
    setFailed(false);
    fetch(`${BASE}/api/spoiler/${set.code}`, { signal: ctl.signal })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setCards)
      .catch(() => { if (!ctl.signal.aborted) setFailed(true); });
    return () => ctl.abort();
  }, [set.code, attempt]);

  const rows = Math.ceil(set.count / grid.cols);
  const first = Math.max(0, Math.floor((view.top - set.top - HEAD) / grid.row));
  const last = Math.min(rows - 1, Math.floor((view.bottom - set.top - HEAD) / grid.row));
  const cells = [];
  for (let i = first * grid.cols; i < Math.min(set.count, (last + 1) * grid.cols); i++) {
    const card = cards?.[i];
    const on = !!card && marks.has(card.slug);
    const style = { width: grid.cell, left: (i % grid.cols) * (grid.cell + GAP), top: HEAD + Math.floor(i / grid.cols) * grid.row };
    cells.push(
      <div key={i} className="cell" style={style}>
        {card && <>
          <Link className="mtg" href={`/cards/${card.slug}`} prefetch={false}><img src={card.src} alt={card.name} decoding="async" /></Link>
          <button type="button" className="mark-btn" aria-pressed={on} aria-label={`Mark ${card.name}`} onClick={() => toggle(card)}><BookmarkIcon on={on} /></button>
        </>}
      </div>,
    );
  }
  return (
    <section className="set" style={{ top: set.top, height: set.height }} aria-label={set.name}>
      <header><h2>{set.name}</h2><span className="sub">{set.released.slice(0, 4)}, {set.count} cards</span>
        {failed && <button type="button" onClick={() => setAttempt((n) => n + 1)}>Couldn&apos;t load. Try again</button>}</header>
      {cells}
    </section>
  );
}

function SaveDialog({ marks, toggle, clear, onClose }: Marks & { onClose: () => void }) {
  const ref = useRef<HTMLDialogElement>(null);
  const [name, setName] = useState("");
  const [state, setState] = useState<{ busy?: boolean; exists?: boolean; error?: string; saved?: string }>({});
  const [confirmClear, setConfirmClear] = useState(false);
  useEffect(() => { ref.current?.showModal(); }, []);
  const list: Bookmark[] = [...marks.values()];

  async function save(replace: boolean) {
    setState({ busy: true });
    try {
      const res = await fetch("/api/collections", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name, replace, cards: list.map(({ slug, image }) => ({ slug, image })) }),
      });
      const data = await res.json();
      setState(res.ok ? { saved: `Saved ${data.count} cards to ${data.file}` } : { error: data.error, exists: res.status === 409 });
    } catch {
      setState({ error: "The app's server didn't respond. Your marks are still in this browser." });
    }
  }

  return (
    <dialog ref={ref} className="save" onClose={onClose} aria-labelledby="save-title">
      <h2 id="save-title">Marked cards ({list.length})</h2>
      {list.length ? <>
        <ul>{list.map((b) => (
          <li key={b.slug}><Link href={`/cards/${b.slug}`} prefetch={false}>{b.name}</Link><button type="button" aria-label={`Remove ${b.name}`} onClick={() => toggle(b)}>Remove</button></li>
        ))}</ul>
        {!STATIC && <form onSubmit={(e) => { e.preventDefault(); void save(false); }}>
          <label>Collection name<input value={name} maxLength={80} required autoFocus onChange={(e) => { setName(e.target.value); setState({}); }} /></label>
          <button type="submit" className="primary" disabled={state.busy}>{state.busy ? "Saving" : "Save collection"}</button>
        </form>}
      </> : <p className="sub">Use the bookmark on any card to mark it.</p>}
      <div role="status">
        {state.saved && <p>{state.saved}</p>}
        {state.error && <p><b>{state.error}</b> {state.exists && <button type="button" onClick={() => save(true)}>Replace it</button>}</p>}
      </div>
      <div className="actions">
        {list.length > 0 && (confirmClear
          ? <button type="button" onClick={() => { void clear(); setConfirmClear(false); }}>Remove all {list.length} marks?</button>
          : <button type="button" onClick={() => setConfirmClear(true)}>Clear marks</button>)}
        <button type="button" onClick={() => ref.current?.close()}>Close</button>
      </div>
    </dialog>
  );
}

export function Spoiler({ sets }: { sets: SpoilerSet[] }) {
  const box = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  const [view, setView] = useState<View>({ top: 0, bottom: 0 });
  const [open, setOpen] = useState(false);
  const bm = useBookmarks();

  const cols = Math.max(2, Math.floor((width + GAP) / (200 + GAP)));
  const cell = (width - GAP * (cols - 1)) / cols;
  const grid: Grid = { cols, cell, row: (cell * 88) / 63 + GAP };
  let total = 0;
  const placed: Placed[] = sets.map((s) => {
    const height = HEAD + Math.ceil(s.count / cols) * grid.row;
    total += height;
    return { ...s, top: total - height, height };
  });

  useLayoutEffect(() => {
    const el = box.current!;
    const measure = () => {
      const top = -el.getBoundingClientRect().top;
      setView({ top, bottom: top + innerHeight });
    };
    let frame = 0;
    const onScroll = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => { measure(); sessionStorage.setItem(SCROLL_KEY, String(scrollY)); });
    };
    const ro = new ResizeObserver(() => { setWidth(el.clientWidth); measure(); });
    ro.observe(el);
    setWidth(el.clientWidth);
    measure();
    addEventListener("scroll", onScroll, { passive: true });
    addEventListener("resize", onScroll);
    return () => { cancelAnimationFrame(frame); ro.disconnect(); removeEventListener("scroll", onScroll); removeEventListener("resize", onScroll); };
  }, []);

  // Return to the same place after opening a card. Runs once, when the full height is known.
  const restored = useRef(false);
  const start = useRef<number | null>(null);
  useLayoutEffect(() => { start.current ??= Number(sessionStorage.getItem(SCROLL_KEY)) || 0; }, []);
  useEffect(() => {
    if (!width || restored.current) return;
    restored.current = true;
    if (start.current) scrollTo({ top: start.current, behavior: "instant" });
  }, [width]);

  // Keep the same spot in the same set when the window is resized or a phone is rotated.
  const anchor = useRef<{ width: number; code: string; part: number } | null>(null);
  useLayoutEffect(() => {
    if (!width) return;
    const old = anchor.current;
    const el = box.current!;
    if (old && old.width !== width) {
      const s = placed.find((p) => p.code === old.code)!;
      scrollTo({ top: el.getBoundingClientRect().top + scrollY + s.top + old.part * s.height, behavior: "instant" });
    }
    const top = -el.getBoundingClientRect().top;
    const s = placed.find((p) => p.top + p.height > top);
    anchor.current = s && top >= 0 ? { width, code: s.code, part: (top - s.top) / s.height } : null;
  }, [width, view]); // eslint-disable-line react-hooks/exhaustive-deps

  const visible = width ? placed.filter((s) => s.top < view.bottom && s.top + s.height > view.top) : [];
  const current = placed.find((s) => s.top + s.height > view.top + BAR + 1) ?? placed[0];
  const jump = (code: string) => {
    const s = placed.find((p) => p.code === code);
    if (s && box.current) scrollTo({ top: box.current.getBoundingClientRect().top + scrollY + s.top - BAR, behavior: "instant" });
  };

  return (
    <>
      <div className="intro">
        <h1>Visual spoiler</h1>
        <p className="sub">Every card from Fourth Edition to Scourge, in release order. Marks stay in this browser until you save them as a collection.</p>
      </div>
      <div className="spoiler">
        <div className="bar">
          <select aria-label="Jump to set" value={current?.code} onChange={(e) => jump(e.target.value)}>
            {sets.map((s) => <option key={s.code} value={s.code}>{s.name} ({s.released.slice(0, 4)})</option>)}
          </select>
          <button type="button" onClick={() => setOpen(true)}>{STATIC ? "Marked" : "Save marked"} ({bm.marks.size})</button>
          {bm.error && <span role="alert">{bm.error}</span>}
        </div>
        <div ref={box} className="canvas" style={{ height: width ? total : "100vh" }}>
          {visible.map((s) => <SetSection key={s.code} set={s} grid={grid} view={view} marks={bm.marks} toggle={({ slug, name, image }) => bm.toggle({ slug, name, image })} />)}
        </div>
      </div>
      {open && <SaveDialog {...bm} onClose={() => setOpen(false)} />}
    </>
  );
}
