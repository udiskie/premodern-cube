import type { Metadata } from "next";
import { getSpoiler } from "@/lib/spoiler";
import { Spoiler } from "./spoiler";

export const dynamic = "force-dynamic";
export const metadata: Metadata = { title: "Visual spoiler" };

export default function Page() {
  return <Spoiler sets={getSpoiler().map((s) => s.set)} />;
}
