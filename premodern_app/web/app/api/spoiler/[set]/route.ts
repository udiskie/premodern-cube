import { getSpoiler } from "@/lib/spoiler";

export const dynamic = "force-static";
export const generateStaticParams = () => getSpoiler().map((s) => ({ set: s.set.code }));

export async function GET(_: Request, { params }: { params: Promise<{ set: string }> }) {
  const { set } = await params;
  const found = getSpoiler().find((s) => s.set.code === set);
  return found ? Response.json(found.cards) : Response.json({ error: "Unknown set" }, { status: 404 });
}
