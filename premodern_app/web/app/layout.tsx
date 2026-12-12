import type { Metadata } from "next";
import { Libre_Franklin, Sorts_Mill_Goudy } from "next/font/google";
import Link from "next/link";
import { Tooltip } from "@/components/client";
import "./globals.css";

const head = Sorts_Mill_Goudy({ weight: "400", subsets: ["latin"], variable: "--font-head" });
const body = Libre_Franklin({ subsets: ["latin"], variable: "--font-body" });

export const metadata: Metadata = { title: { default: "Premodern metagame", template: "%s · Premodern" } };

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${head.variable} ${body.variable}`}>
      <body>
        <header className="top"><div>
          <Link href="/" className="brand">Premodern</Link>
          <nav style={{ display: "flex", flexWrap: "wrap", gap: "4px 24px" }}>
            <Link href="/">Metagame</Link><Link href="/combos">Combos</Link><Link href="/decks">Decks</Link><Link href="/brews">Brews</Link><Link href="/spoiler">Spoiler</Link>
          </nav>
        </div></header>
        <main>{children}</main>
        <footer>
          Deck data provided by <a href="https://topdeck.gg">TopDeck.gg</a> and <a href="https://www.mtgtop8.com">MTGTop8</a>.
          Card data and images from <a href="https://scryfall.com">Scryfall</a>. Magic: The Gathering is © Wizards of the Coast; this is an unofficial fan project.
        </footer>
        <Tooltip />
      </body>
    </html>
  );
}
