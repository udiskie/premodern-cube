import { readFile } from "node:fs/promises";
import path from "node:path";
import { IMAGES_DIR } from "@/lib/data";

export async function GET(_: Request, { params }: { params: Promise<{ file: string }> }) {
  const { file } = await params;
  if (!/^[a-z0-9-]+\.jpg$/.test(file)) return new Response("Not found", { status: 404 }); // also blocks path traversal
  try {
    const data = await readFile(path.join(/*turbopackIgnore: true*/ IMAGES_DIR, file));
    return new Response(new Uint8Array(data), { headers: { "Content-Type": "image/jpeg", "Cache-Control": "public, max-age=604800" } });
  } catch {
    return new Response("Not found", { status: 404 });
  }
}
