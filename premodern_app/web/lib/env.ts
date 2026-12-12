/** Set by the GitHub Pages build: no server, so pages render once with default filters and images come from Scryfall. */
export const STATIC = process.env.NEXT_PUBLIC_STATIC === "1";
/** Prefix for URLs that next/link doesn't rewrite, such as fetch() calls. */
export const BASE = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

/** Card image: the local copy in card_imgs when a server runs, Scryfall's CDN on the static site. */
export const cardSrc = (image: string, scryfallId: string) =>
  STATIC && scryfallId ? `https://cards.scryfall.io/normal/front/${scryfallId[0]}/${scryfallId[1]}/${scryfallId}.jpg` : `/card-img/${image}`;
