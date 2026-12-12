"use client";
import { useRouter } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import { STATIC } from "@/lib/env";

/** One tooltip for the whole app: any element with data-tip (text) or data-img (card image) gets it. */
export function Tooltip() {
  const [tip, setTip] = useState<{ text?: string; img?: string; x: number; y: number } | null>(null);
  useEffect(() => {
    const find = (e: Event) => (e.target instanceof Element ? e.target.closest<HTMLElement | SVGElement>("[data-tip],[data-img]") : null);
    const show = (e: PointerEvent | FocusEvent) => {
      const el = find(e);
      if (!el || (e instanceof PointerEvent && e.pointerType === "touch")) return setTip(null);
      const r = el.getBoundingClientRect();
      const [x, y] = e instanceof PointerEvent ? [e.clientX, e.clientY] : [r.left, r.bottom];
      setTip({ text: el.dataset.tip, img: el.dataset.img, x, y });
    };
    const hide = () => setTip(null);
    document.addEventListener("pointermove", show);
    document.addEventListener("focusin", show);
    document.addEventListener("focusout", hide);
    document.addEventListener("click", hide);
    document.addEventListener("scroll", hide, true);
    return () => {
      document.removeEventListener("pointermove", show);
      document.removeEventListener("focusin", show);
      document.removeEventListener("focusout", hide);
      document.removeEventListener("click", hide);
      document.removeEventListener("scroll", hide, true);
    };
  }, []);
  if (!tip) return null;
  const w = tip.img ? 210 : 270, h = tip.img ? 290 : 90;
  const left = Math.max(8, tip.x + 16 + w > innerWidth ? tip.x - w - 12 : tip.x + 16);
  const top = Math.max(8, Math.min(tip.y + 14, innerHeight - h));
  return (
    <div id="tip" role="tooltip" className={tip.img ? "pic" : ""} style={{ left, top }}>
      {tip.img ? <img src={tip.img} alt="" /> : tip.text}
    </div>
  );
}

/** GET form that applies itself when a select changes; the old content dims while the new one loads. */
export function AutoForm({ children, action }: { children: React.ReactNode; action: string }) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const go = (form: HTMLFormElement) => {
    const p = new URLSearchParams();
    for (const [k, v] of new FormData(form)) if (v && v !== "all") p.set(k, String(v));
    start(() => router.push(p.size ? `${action}?${p}` : action, { scroll: false }));
  };
  return (
    <form className="filters" action={action} aria-busy={pending} style={{ opacity: pending ? 0.6 : 1 }}
      onSubmit={(e) => { e.preventDefault(); go(e.currentTarget); }}
      onChange={(e) => { if (e.target instanceof HTMLSelectElement) go(e.currentTarget); }}>
      {children}
    </form>
  );
}

export function CopyButton({ text }: { text: string }) {
  const [label, setLabel] = useState("Copy decklist");
  const copy = () => navigator.clipboard.writeText(text).then(() => setLabel("Copied"), () => setLabel("Copy failed"));
  return <button type="button" onClick={copy}>{label}</button>;
}

/** Asks the server to build the brew's proxy PDF (main deck, sideboard, testing pool), then downloads it. */
export function ProxyButton({ slug, cards }: { slug: string; cards: number }) {
  if (STATIC) return null;
  return <ProxyButtonInner slug={slug} cards={cards} />;
}

function ProxyButtonInner({ slug, cards }: { slug: string; cards: number }) {
  const [state, setState] = useState<{ busy: boolean; error?: string }>({ busy: false });
  const make = async () => {
    setState({ busy: true });
    try {
      const res = await fetch(`/api/brews/${slug}/proxies`, { method: "POST" });
      if (!res.ok) {
        const body = await res.json().catch(() => null);
        return setState({ busy: false, error: body?.error ?? `The PDF couldn't be made (error ${res.status}).` });
      }
      const url = URL.createObjectURL(await res.blob());
      const a = Object.assign(document.createElement("a"), { href: url, download: `${slug}-proxies.pdf` });
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 60_000);
      setState({ busy: false });
    } catch {
      setState({ busy: false, error: "The server couldn't be reached." });
    }
  };
  return (
    <div style={{ display: "grid", gap: 6, justifyItems: "start" }}>
      <button type="button" onClick={make} disabled={state.busy} aria-busy={state.busy}>
        {state.busy ? "Making the PDF…" : `Download proxy PDF (${cards} cards)`}
      </button>
      {state.error && <p role="alert" className="sub" style={{ margin: 0 }}>{state.error}</p>}
    </div>
  );
}
