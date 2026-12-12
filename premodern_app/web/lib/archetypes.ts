/**
 * MTGTop8 and TopDeck.gg name the same deck differently ("GAT" / "5 Color Gro-A-Tog", "Landstill" /
 * "Azorius Standstill"). Named strategies collapse into one family; generic labels such as
 * "Dimir Control" keep their colours. First match wins, so specific patterns go first.
 */
const FAMILIES: [RegExp, string][] = [
  [/oath ponza/i, "Oath Ponza"],
  [/full english|\bfeb\b/i, "Full English Breakfast"],
  [/hermit druid/i, "Hermit Druid"],
  [/survival madness|madness/i, "Madness"],
  [/stiflenought/i, "Stiflenought"],
  [/standstill|landstill/i, "Landstill"],
  [/gro-a-tog|^gat$/i, "Gro-A-Tog"],
  [/psychatog/i, "Psychatog"],
  [/terraged?don|terrageddon/i, "Terrageddon"],
  [/enchantress/i, "Enchantress"],
  [/replenish/i, "Replenish"],
  [/goblins/i, "Goblins"],
  [/sligh/i, "Sligh"],
  [/burn/i, "Burn"],
  [/elves/i, "Elves"],
  [/tireless tribe/i, "Tireless Tribe"],
  [/deadguy/i, "Deadguy Ale"],
  [/devourer/i, "Devourer Combo"],
  [/aluren/i, "Aluren"],
  [/iggy pop|ill-gotten/i, "Iggy Pop"],
  [/oath of druids/i, "Oath of Druids"],
  [/ponza/i, "Ponza"],
  [/the rock/i, "The Rock"],
  [/\brack$/i, "The Rack"],
  [/welder/i, "Welder Tinker"],
  [/zombie infestation/i, "Zombie Infestation"],
  [/reanimator/i, "Reanimator"],
  [/survival/i, "Survival"],
  [/^bw control$/i, "Orzhov Control"],
];

export const UNKNOWN = "Unknown";

export function family(label: string): string {
  return FAMILIES.find(([re]) => re.test(label))?.[1] ?? label.replace(/^Mono-/, "Mono ");
}

/**
 * Names for decks the source site left as "Unknown", given here after reading each list.
 * The stored files are unchanged; any other unlabelled deck simply shows as "Unknown".
 */
export const LABELS: Record<string, string> = {
  td205e6fe5ca: "Balancing Act", td600c796545: "Balancing Act",
  td6bd634535d: "Fluctuator", td268d453b75: "Fluctuator", td41334c2010: "Fluctuator",
  td3372188786: "Azorius Fliers",
  tdda613eed0d: "Sanctuary Confinement",
  tdd90826de1c: "Merfolk Opposition",
  tdf2896f5a83: "En-Kor Life", tdd1775298a6: "En-Kor Life",
  td5245d8f1f4: "Tinker Upheaval",
  td833f485c96: "Mono Black Nightmare",
  td3451056f5a: "60 Swamps",
  td28105cd978: "Dark Suspicions Prison",
};

/** Well-known Premodern interactions. Only those found in the stored decks are shown. */
export const COMBOS: { name: string; cards: string[]; how: string }[] = [
  { name: "Stiflenought", cards: ["Phyrexian Dreadnought", "Stifle"], how: "Stifle counters Dreadnought's sacrifice trigger, leaving a 12/12 trampler for two mana." },
  { name: "Vision Charm Dreadnought", cards: ["Phyrexian Dreadnought", "Vision Charm"], how: "Phase Dreadnought out with its trigger on the stack; it comes back without triggering again." },
  { name: "Opalescence + Parallax Wave", cards: ["Opalescence", "Parallax Wave"], how: "Wave becomes a creature that can target itself, which lets it remove attackers and blockers again and again." },
  { name: "Replenish", cards: ["Replenish", "Opalescence"], how: "Return every enchantment from the graveyard at once and attack with them." },
  { name: "Survival + Squee", cards: ["Survival of the Fittest", "Squee, Goblin Nabob"], how: "Squee returns every upkeep, so each turn has a free discard for Survival." },
  { name: "Shapeshifter + Devourer", cards: ["Volrath's Shapeshifter", "Phyrexian Devourer"], how: "Shapeshifter copies Devourer's ability from the graveyard to grow very large." },
  { name: "Hermit Druid + Shapeshifter", cards: ["Hermit Druid", "Volrath's Shapeshifter"], how: "With no basics, Druid puts the whole library in the graveyard for Shapeshifter to use." },
  { name: "Devourer + Triskelion", cards: ["Phyrexian Devourer", "Triskelion"], how: "Grow with Devourer, then become Triskelion and shoot the counters at the opponent." },
  { name: "Devourer + Altar", cards: ["Phyrexian Devourer", "Altar of Dementia"], how: "Grow Devourer, then sacrifice it to mill the opponent for its power." },
  { name: "Terrageddon", cards: ["Terravore", "Armageddon"], how: "Destroying every land makes Terravore enormous." },
  { name: "Aluren loop", cards: ["Aluren", "Cavern Harpy"], how: "Harpy returns itself and other cheap creatures for free, repeating their enter triggers." },
  { name: "Confinement lock", cards: ["Solitary Confinement", "Enchantress's Presence"], how: "Extra draws pay Confinement's upkeep while it prevents all damage." },
  { name: "Stasis lock", cards: ["Stasis", "Forsaken City"], how: "Forsaken City untaps by exiling a card, so it keeps paying for Stasis." },
  { name: "Oath + Blessing", cards: ["Oath of Druids", "Gaea's Blessing"], how: "Blessing shuffles the graveyard back when Oath mills it." },
  { name: "Ill-Gotten Gains", cards: ["Ill-Gotten Gains", "Lion's Eye Diamond"], how: "Return Diamonds and rebuild the storm turn." },
  { name: "Contamination lock", cards: ["Contamination", "Nether Spirit"], how: "Nether Spirit returns each upkeep to pay for Contamination; lands only make black mana." },
  { name: "Welder + Tinker", cards: ["Goblin Welder", "Tinker"], how: "Both cheat large artifacts into play." },
  { name: "Cephalid Breakfast", cards: ["Cephalid Illusionist", "Nomads en-Kor"], how: "Target Illusionist for free until the library is in the graveyard." },
  { name: "Infestation + Squee", cards: ["Zombie Infestation", "Squee, Goblin Nabob"], how: "Squee is a repeatable discard for making Zombies." },
];
