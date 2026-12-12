import { mkdir, writeFile } from "node:fs/promises";
import path from "node:path";
import { COLLECTION_DIR, getCards, slugify } from "@/lib/data";

const fail = (status: number, error: string) => Response.json({ error }, { status });

/** Writes datalake/collection/<name>.md. Body: { name, cards: [{ slug, image }], replace? } */
export async function POST(req: Request) {
  // Only this app's own pages may write: other sites can't send JSON here without a matching Origin.
  const origin = req.headers.get("origin");
  if (!origin || !URL.canParse(origin) || new URL(origin).host !== req.headers.get("host")) return fail(403, "Request came from another site.");
  if (!req.headers.get("content-type")?.startsWith("application/json")) return fail(415, "Expected JSON.");

  const body = await req.json().catch(() => null);
  const name = typeof body?.name === "string" ? body.name.replace(/\s+/g, " ").trim().slice(0, 80) : "";
  const slug = slugify(name);
  if (!slug) return fail(400, "Give the collection a name with letters or numbers.");
  if (!Array.isArray(body.cards) || !body.cards.length) return fail(400, "Mark at least one card first.");

  const { bySlug } = getCards();
  const rows = new Map<string, string>();
  for (const c of body.cards) {
    const card = bySlug.get(c?.slug);
    if (!card) return fail(400, `Unknown card: ${String(c?.slug).slice(0, 80)}`);
    const p = card.printings.find((x) => x.image === c.image) ?? card.printings[0];
    rows.set(card.slug, `- [${card.name}](../${p.path}) (${p.setName})`);
  }
  const meta = { name, created_at: new Date().toISOString(), card_count: rows.size, cards: [...rows.keys()] };
  const text = ["---", ...Object.entries(meta).map(([k, v]) => `${k}: ${JSON.stringify(v)}`), "---", "", `# ${name}`, "", ...rows.values(), ""].join("\n");

  await mkdir(COLLECTION_DIR, { recursive: true });
  try {
    await writeFile(path.join(COLLECTION_DIR, `${slug}.md`), text, { flag: body.replace === true ? "w" : "wx" });
  } catch (e) {
    if ((e as NodeJS.ErrnoException).code === "EEXIST") return fail(409, `A collection named “${name}” already exists.`);
    console.error(e);
    return fail(500, "The file couldn't be written.");
  }
  return Response.json({ file: `datalake/collection/${slug}.md`, count: rows.size }, { status: 201 });
}
