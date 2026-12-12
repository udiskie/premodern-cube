import { spawn } from "node:child_process";
import { readFile, stat } from "node:fs/promises";
import path from "node:path";
import { BREWS_DIR, REPO_ROOT } from "@/lib/data";

const PYTHON = process.env.PREMODERN_PYTHON ?? path.join(/*turbopackIgnore: true*/ REPO_ROOT, ".venv", "bin", "python");
const fail = (status: number, error: string, log?: string) => Response.json({ error, log }, { status });

// One generation per brew at a time; a second click waits for the first run.
const running = new Map<string, Promise<{ ok: boolean; log: string }>>();

function generate(slug: string, brewFile: string) {
  let run = running.get(slug);
  if (!run) {
    run = new Promise<{ ok: boolean; log: string }>((resolve) => {
      let log = "";
      const child = spawn(PYTHON, ["-m", "premodern_cube", "--brew", brewFile], { cwd: REPO_ROOT });
      child.stdout.on("data", (d) => (log += d));
      child.stderr.on("data", (d) => (log += d));
      child.on("error", (e) => resolve({ ok: false, log: String(e) }));
      child.on("close", (code) => resolve({ ok: code === 0, log }));
    }).finally(() => running.delete(slug));
    running.set(slug, run);
  }
  return run;
}

/** Builds (or reuses) output/brews/<slug>.pdf: main deck, sideboard and testing pool as printable proxies. */
export async function POST(req: Request, { params }: { params: Promise<{ slug: string }> }) {
  // Only this app's own pages may start a build.
  const origin = req.headers.get("origin");
  if (!origin || !URL.canParse(origin) || new URL(origin).host !== req.headers.get("host")) return fail(403, "Request came from another site.");

  const { slug } = await params;
  if (!/^[a-z0-9-]+$/.test(slug)) return fail(404, "Unknown brew."); // also blocks path traversal
  const brewFile = path.join(/*turbopackIgnore: true*/ BREWS_DIR, `${slug}.md`);
  const brew = await stat(brewFile).catch(() => null);
  if (!brew) return fail(404, "Unknown brew.");

  const pdf = path.join(/*turbopackIgnore: true*/ REPO_ROOT, "output", "brews", `${slug}.pdf`);
  const made = await stat(pdf).catch(() => null);
  if (!made || made.mtimeMs < brew.mtimeMs) {
    const { ok, log } = await generate(slug, brewFile);
    if (!ok) {
      console.error(log);
      const last = log.trim().split("\n").filter((l) => l.includes("!")).pop();
      return fail(500, last ? `The PDF couldn't be made: ${last.replace(/^\[\w+\]\s*!\s*/, "")}` : "The PDF couldn't be made. See the server log.", log.slice(-4000));
    }
  }
  const data = await readFile(pdf);
  return new Response(new Uint8Array(data), {
    headers: { "Content-Type": "application/pdf", "Content-Disposition": `attachment; filename="${slug}-proxies.pdf"`, "Cache-Control": "no-store" },
  });
}
