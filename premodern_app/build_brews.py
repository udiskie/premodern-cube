"""Validate the brews below and write them to datalake/brews/*.md.

    ../.venv/bin/python build_brews.py

Every list must be 60 + 15 cards, respect the 4-copy limit and use only Premodern-legal cards.
The good/bad matchups are design intent, not results: none of these decks has been played.
"""
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

from fetch_decks import card_index
from populate import DATALAKE, slug
from premodern_cube.names import normalize

BREWS = DATALAKE / "brews"

# (name, tagline, plan, key interactions, good against, bad against, main deck, sideboard[, testing pool, pool notes])
DECKS = [
    ("Worship Knights", "White weenie built to make red decks miserable",
     "Protection from red, shadow and Worship attack the two most played decks from three sides. Land a knight, make it hard to remove, then stop dying.",
     ["Worship with Silver Knight or Soltari Priest: red has almost no way to remove the creature, so damage can't finish you.",
      "Parallax Wave clears blockers, and can hold off a Phyrexian Dreadnought. A Dreadnought that returns has to face its sacrifice trigger again.",
      "Mother of Runes protects whichever creature is keeping Worship on."],
     ["Goblins", "Sligh", "Mono Black Control"], ["Landstill", "Replenish", "Enchantress"],
     "4 Mother of Runes, 4 Silver Knight, 4 Soltari Priest, 4 Soltari Monk, 4 Exalted Angel, 4 Swords to Plowshares, 3 Worship, 3 Parallax Wave, 2 Seal of Cleansing, 2 Disenchant, 2 Enlightened Tutor, 18 Plains, 4 Wasteland, 2 Rishadan Port",
     "3 Phyrexian Furnace, 3 Aura of Silence, 3 Orim's Chant, 2 Absolute Law, 2 Tormod's Crypt, 2 Sacred Ground"),
    ("Nether Pox", "Trade everything, then win with a Spirit that won't stay dead",
     "Symmetrical sacrifice isn't symmetrical when your only creature comes back every upkeep. Built for decks that lean on one or two threats.",
     ["Innocent Blood and Pox with Nether Spirit: the creature you sacrifice comes back. Pox still costs you life and lands.",
      "Powder Keg with one counter destroys Phyrexian Dreadnought, Goblin Lackey, Jackal Pup and Mogg Fanatic.",
      "Only three Spirits, because two in the graveyard switch each other off."],
     ["Stiflenought", "Terrageddon", "Gro-A-Tog"], ["Enchantress", "Replenish", "Sligh"],
     "3 Nether Spirit, 4 Pox, 4 Innocent Blood, 4 Smother, 4 Duress, 3 Cabal Therapy, 4 Dark Ritual, 4 Cursed Scroll, 3 Powder Keg, 3 Phyrexian Arena, 17 Swamp, 4 Mishra's Factory, 3 Wasteland",
     "4 Engineered Plague, 3 Tormod's Crypt, 3 Perish, 3 Drain Life, 2 Haunting Echoes"),
    ("Nishoba Oath", "Counterspells, Oath of Druids and a 7/7 that gains life",
     "A control deck that punishes anyone for playing creatures. Against red, the first Phantom Nishoba hit usually puts the game out of reach.",
     ["Oath of Druids finds Phantom Nishoba or Akroma; there are no other creatures to hit.",
      "Gaea's Blessing shuffles the graveyard back if Oath mills it.",
      "Enlightened Tutor finds Oath, Powder Keg or a sideboard Furnace."],
     ["Goblins", "Sligh", "Terrageddon"], ["Landstill", "Replenish", "Enchantress"],
     "4 Oath of Druids, 1 Phantom Nishoba, 1 Akroma, Angel of Wrath, 2 Gaea's Blessing, 4 Counterspell, 4 Mana Leak, 4 Impulse, 3 Fact or Fiction, 4 Swords to Plowshares, 2 Wrath of God, 2 Powder Keg, 2 Seal of Cleansing, 2 Enlightened Tutor, 4 Flooded Strand, 3 Windswept Heath, 4 Adarkar Wastes, 3 Yavimaya Coast, 2 Brushland, 4 Island, 2 Plains, 2 Forest, 1 Dust Bowl",
     "3 Hydroblast, 2 Blue Elemental Blast, 3 Naturalize, 3 Annul, 2 Phyrexian Furnace, 2 Stifle"),
    ("Wildfire Dragons", "Artifact mana, then burn down the lands and the board",
     "Ramp with Diamonds and Dynamos, stick a Dragon, then Wildfire. Opponents lose four lands and their team while your mana rocks stay.",
     ["Covetous Dragon has 5 toughness, so it survives Wildfire's 4 damage.",
      "Tangle Wire buys the turns needed to reach six mana, and your own rocks can be tapped for it.",
      "Masticore regenerates through Wildfire and kills small creatures."],
     ["Goblins", "Terrageddon", "Landstill"], ["Stiflenought", "Replenish", "Sligh"],
     "4 Covetous Dragon, 3 Masticore, 4 Wildfire, 4 Lightning Bolt, 3 Pyroclasm, 4 Fire Diamond, 3 Thran Dynamo, 2 Worn Powerstone, 4 Tangle Wire, 3 Cursed Scroll, 2 Phyrexian Processor, 13 Mountain, 4 Ancient Tomb, 4 City of Traitors, 3 Rishadan Port",
     "4 Pyroblast, 3 Rack and Ruin, 3 Boil, 3 Phyrexian Furnace, 2 Anarchy"),
    ("Squirrel Opposition", "Every squirrel taps a land",
     "Make bodies, land Opposition and stop the opponent from taking turns. Static Orb makes the lock tighter.",
     ["Squirrel Nest makes a new tapper each turn. Opposition can use creatures with summoning sickness.",
      "Tap your own Static Orb with Opposition at the end of the opponent's turn, so only they are held to two untaps.",
      "Deranged Hermit brings five creatures at once. Gilded Drake steals a Dreadnought or Terravore."],
     ["Stiflenought", "Terrageddon", "Landstill"], ["Goblins", "Sligh", "Mono Black Control"],
     "4 Birds of Paradise, 4 Llanowar Elves, 3 Merfolk Looter, 3 Wall of Blossoms, 2 Gilded Drake, 3 Deranged Hermit, 4 Squirrel Nest, 4 Opposition, 3 Static Orb, 4 Counterspell, 4 Impulse, 4 Yavimaya Coast, 9 Forest, 7 Island, 2 Treetop Village",
     "4 Hydroblast, 3 Naturalize, 3 Annul, 3 Ravenous Baloth, 2 Tormod's Crypt"),
    ("Rebel Life", "The Task Force combo, with a chain of Rebels to find it",
     "Inspired by the unlabelled en-Kor life decks, one of which finished 4th. Task Force is a Rebel, so Lieutenant, Falcon and Lin Sivvi can fetch half the combo straight into play.",
     ["Target Task Force with an en-Kor's free ability as often as you like for enormous toughness, then sacrifice it to Worthy Cause and gain that much life.",
      "Worthy Cause has buyback, so it can be done again.",
      "Without the combo it is still a Rebel deck that adds a creature every turn and plays around counterspells."],
     ["Sligh", "Goblins", "Landstill"], ["Stiflenought", "Replenish", "Enchantress"],
     "4 Mother of Runes, 4 Ramosian Sergeant, 3 Ramosian Lieutenant, 2 Defiant Falcon, 3 Lin Sivvi, Defiant Hero, 3 Task Force, 4 Nomads en-Kor, 2 Shaman en-Kor, 2 Whipcorder, 1 Defiant Vanguard, 1 Ramosian Sky Marshal, 3 Worthy Cause, 4 Swords to Plowshares, 2 Parallax Wave, 17 Plains, 3 Wasteland, 2 Dust Bowl",
     "3 Orim's Chant, 3 Seal of Cleansing, 3 Phyrexian Furnace, 2 Aura of Silence, 2 Absolute Law, 2 Wrath of God"),
    ("Suspicion Bridge", "An empty hand is the safest place to be",
     "Built from the unlabelled Dark Suspicions prison deck. Dump your hand, hide behind Ensnaring Bridge and charge the opponent for every card they hold.",
     ["Grafted Skullcap discards your hand each turn, which powers both Ensnaring Bridge and Dark Suspicions.",
      "Winter Orb and Tangle Wire keep cards stuck in the opponent's hand, where Suspicions punishes them.",
      "Bridge stops Dreadnought and Terravore for as long as your hand is empty."],
     ["Stiflenought", "Landstill", "Terrageddon"], ["Sligh", "Enchantress", "Goblins"],
     "4 Dark Suspicions, 4 Ensnaring Bridge, 3 Grafted Skullcap, 3 Tangle Wire, 3 Winter Orb, 3 Powder Keg, 3 Cursed Scroll, 2 Duress, 3 Smother, 4 Dark Ritual, 4 Charcoal Diamond, 14 Swamp, 4 Ancient Tomb, 4 Rishadan Port, 2 City of Traitors",
     "4 Engineered Plague, 3 Defense Grid, 3 Cursed Totem, 3 Tormod's Crypt, 2 Perish"),
    ("Dreadnought Slide", "Cycling cards that answer a 12/12 for free",
     "Astral Slide and Lightning Rift turn every cycling card into removal. Creature decks struggle to keep anything on the table.",
     ["Slide a Phyrexian Dreadnought: it returns at end of turn and its sacrifice trigger happens again.",
      "Slide your own face-down Exalted Angel and it comes back face up.",
      "Eternal Dragon is a land early and a repeatable cycling trigger late."],
     ["Goblins", "Stiflenought", "Terrageddon"], ["Replenish", "Enchantress", "Landstill"],
     "4 Astral Slide, 4 Lightning Rift, 4 Swords to Plowshares, 3 Renewed Faith, 3 Slice and Dice, 2 Starstorm, 2 Decree of Justice, 2 Akroma's Vengeance, 2 Wrath of God, 2 Seal of Cleansing, 3 Exalted Angel, 2 Eternal Dragon, 4 Secluded Steppe, 4 Forgotten Cave, 3 Drifting Meadow, 1 Smoldering Crater, 4 Battlefield Forge, 7 Plains, 4 Mountain",
     "3 Pyroblast, 2 Red Elemental Blast, 3 Orim's Chant, 3 Disenchant, 2 Phyrexian Furnace, 2 Circle of Protection: Red"),
    ("Counter-Slivers", "A fast clock that can't be targeted, backed by counterspells",
     "Crystalline Sliver blanks targeted removal, the others make the team fly and grow, and cheap counters protect the lead.",
     ["Crystalline Sliver gives every Sliver shroud, so Swords, Smother and Lightning Bolt do nothing.",
      "Hibernation Sliver saves the team from Wrath of God for 2 life each.",
      "Winged Sliver and Muscle Sliver turn two-mana creatures into a short clock."],
     ["Landstill", "Mono Black Control", "Replenish"], ["Goblins", "Sligh", "Enchantress"],
     "4 Crystalline Sliver, 4 Muscle Sliver, 4 Winged Sliver, 2 Hibernation Sliver, 2 Meddling Mage, 4 Swords to Plowshares, 4 Counterspell, 4 Daze, 3 Mana Leak, 4 Impulse, 2 Seal of Cleansing, 4 City of Brass, 4 Gemstone Mine, 4 Flooded Strand, 3 Adarkar Wastes, 2 Yavimaya Coast, 1 Brushland, 4 Island, 1 Plains",
     "3 Hydroblast, 2 Blue Elemental Blast, 3 Annul, 3 Absolute Law, 2 Tormod's Crypt, 2 Disenchant"),
    ("Armadillo Phantoms", "Creatures that damage can't kill, wearing a lifelink cloak",
     "Green-white creatures that beat red and black at their own game. Accelerate into a Phantom, put a Cloak on it and race.",
     ["Phantoms prevent damage even with no counters left. Armadillo Cloak's +2/+2 keeps them alive, so damage can't kill them.",
      "Phantom Centaur has protection from black, so black's targeted removal can't touch it. Edicts still work.",
      "Ravenous Baloth can sacrifice itself for 4 life in response to removal."],
     ["Sligh", "Mono Black Control", "Goblins"], ["Replenish", "Landstill", "Stiflenought"],
     "4 Birds of Paradise, 4 Llanowar Elves, 2 Phantom Nomad, 3 Phantom Tiger, 4 Phantom Centaur, 4 Ravenous Baloth, 1 Phantom Nishoba, 4 Call of the Herd, 3 Armadillo Cloak, 4 Swords to Plowshares, 2 Sylvan Library, 2 Naturalize, 4 Windswept Heath, 4 Brushland, 8 Forest, 3 Plains, 4 Treetop Village",
     "2 Naturalize, 3 Compost, 3 Ray of Revelation, 3 Tormod's Crypt, 2 Absolute Law, 2 Winter Orb"),
    ("Vortex Infestation", "Psychic Vortex throws your hand away, so spend it first",
     "Play Zombie Infestation, then Psychic Vortex. The Vortex draws more cards every upkeep and takes a land and your hand every end step, but Infestation turns the hand into Zombies for no mana. Once the engine runs, losing lands hardly matters.",
     ["Zombie Infestation with Psychic Vortex: respond to the end step trigger by discarding your hand two cards at a time. The next four turns draw 2, 3, 4 and 5 cards, enough for 6 Zombies without spending mana. An odd card is lost each turn unless Squee pairs with it.",
      "Squee, Goblin Nabob returns every upkeep, so each copy is half a Zombie per turn and is never really lost to the Vortex.",
      "Psychatog is the backup outlet. It eats the same hand, then the graveyard, and Wonder in the graveyard makes the whole team fly while you control an Island.",
      "Gush puts two Islands in hand to feed Infestation or Psychatog. Circular Logic and Deep Analysis still work after being discarded.",
      "With no lands left, the Vortex has nothing to take and keeps drawing. Watch your library: the draws add up, and you can let the Vortex go at any upkeep by not paying.",
      "Infestation's ability isn't a spell, so it makes Zombies under Standstill without breaking it."],
     ["Landstill", "Mono Black Control", "Gro-A-Tog"], ["Sligh", "Goblins", "Enchantress"],
     "4 Psychic Vortex, 4 Zombie Infestation, 3 Squee, Goblin Nabob, 3 Psychatog, 1 Wonder, 4 Portent, 2 Intuition, 1 Deep Analysis, 4 Gush, 3 Foil, 3 Counterspell, 2 Circular Logic, 2 Duress, 2 Smother, 11 Island, 4 Polluted Delta, 4 Underground River, 3 Swamp",
     "3 Hydroblast, 2 Blue Elemental Blast, 3 Engineered Plague, 3 Annul, 2 Coffin Purge, 2 Tormod's Crypt"),
    ("Howling Bond", "Everyone draws, only the opponent is stuck holding the cards",
     "Howling Mine fills both hands. Manabond empties yours into play every turn while Mana Breach and Sunder stop the opponent from spending theirs. Dark Suspicions, Black Vise and Iron Maiden then charge them for every card they can't cast.",
     ["Sunder with Manabond: cast it in response to Manabond's end step trigger. Your lands go to hand and come straight back untapped; the opponent's stay in hand.",
      "The damage lands at the opponent's very next upkeep, before they can discard down to seven. Five cards in hand plus five lands is 10 from Dark Suspicions and 6 from Black Vise.",
      "Mana Breach bounces a land for every spell. Manabond puts yours back, while the opponent's return to the hand you are taxing.",
      "Ensnaring Bridge with no cards in hand stops every creature that has any power.",
      "Psychic Vortex with Manabond: both trigger at your end step and you choose the order. Let Manabond resolve first, so the extra lands are in play before the Vortex takes one.",
      "Gemstone Mine gets fresh counters each time it is bounced and replayed, and Undiscovered Paradise returns to hand by itself.",
      "Manabond is optional each turn. Don't throw away a Sunder or Dark Suspicions you could cast next turn just to add one land."],
     ["Landstill", "Azorius Control", "Mono Blue Control"], ["Sligh", "Goblins", "Mono Black Control"],
     "4 Manabond, 4 Howling Mine, 4 Dark Suspicions, 4 Black Vise, 1 Iron Maiden, 3 Sunder, 3 Mana Breach, 3 Ensnaring Bridge, 1 Psychic Vortex, 4 Enlightened Tutor, 3 Mox Diamond, 4 City of Brass, 4 Gemstone Mine, 4 Undiscovered Paradise, 4 Underground River, 3 Yavimaya Coast, 2 Llanowar Wastes, 2 Swamp, 2 Island, 1 Forest",
     "4 Engineered Plague, 3 Hydroblast, 2 Blue Elemental Blast, 3 Naturalize, 2 Tormod's Crypt, 1 Zuran Orb"),
    ("Buffered Bond", "Howling Bond with a safe: hide your spells on top of the library",
     "A branch of Howling Bond. Scroll Rack stores your good spells on top of the library before Manabond or Psychic Vortex discards your hand, and Howling Mine and the Vortex draw them back next turn. It is a little slower than the original in simulation, but it throws away fewer key cards.",
     ["Scroll Rack with Manabond: with the end step trigger on the stack, swap your spells for the same number of new cards. Lands among them go straight into play and only the unknown spells are discarded.",
      "Psychic Vortex and Howling Mine empty the buffer. Store about as many cards as you will draw next turn: one, plus one per Howling Mine, plus the Vortex's next upkeep.",
      "Put the card you need first on top, and spells you can't cast yet deeper down.",
      "Flush with a fetchland: in your main phase, use the Rack to put dead cards on top, then crack Polluted Delta or Windswept Heath to shuffle them away. Manabond puts fetchlands into play for free, so keep one uncracked until you need it.",
      "Voltaic Key untaps the Rack, so you can flush in the main phase and still store good spells at end step. That costs 3 mana in total.",
      "Always shuffle before storing, never after: fetchlands and Enlightened Tutor both lose the buffer. With the Key, you can tutor and then Rack one card to draw it immediately.",
      "Stored cards are safe from Duress and Cabal Therapy, and your empty hand keeps Ensnaring Bridge and Dark Suspicions at full strength.",
      "Sunder still works in response to Manabond's trigger. Keep one extra mana for the Rack, and use the Rack first."],
     ["Landstill", "Azorius Control", "Mono Blue Control"], ["Sligh", "Goblins", "Enchantress"],
     "4 Manabond, 4 Howling Mine, 2 Scroll Rack, 1 Voltaic Key, 2 Psychic Vortex, 4 Dark Suspicions, 4 Black Vise, 1 Iron Maiden, 3 Sunder, 1 Mana Breach, 2 Ensnaring Bridge, 3 Enlightened Tutor, 3 Mox Diamond, 4 Polluted Delta, 2 Windswept Heath, 4 City of Brass, 4 Gemstone Mine, 4 Undiscovered Paradise, 2 Underground River, 3 Island, 2 Swamp, 1 Forest",
     "4 Engineered Plague, 3 Hydroblast, 2 Blue Elemental Blast, 3 Naturalize, 2 Tormod's Crypt, 1 Zuran Orb"),
    ("Mind Over Dagger", "Discard a card, untap, ping, draw a card, repeat until dead",
     "Assemble Mind Over Matter, Quicksilver Dagger and any untapped creature without summoning sickness. Each ping draws the card that pays for the next untap, so 20 damage costs no mana. Show and Tell puts Mind Over Matter into play for three mana.",
     ["Mind Over Matter with Quicksilver Dagger: tap the creature for 1 damage and a card, discard that card to untap it, repeat. You need 20 cards in your library to deal 20 damage.",
      "Arcanis the Omnipotent with Mind Over Matter draws three cards for every one discarded, which finds the Dagger. Stop while at least 20 cards are left in the library.",
      "Everything in the loop works at instant speed. If the opponent tries to kill the creature, win in response.",
      "Merfolk Looter and Waterfront Bouncer are useful before the combo and carry the Dagger during it.",
      "Discard spare cards in the opponent's upkeep to tap their lands, or tap your own Howling Mine before their draw step so only you get the extra card.",
      "Show and Tell also lets the opponent put something into play. Check what they could have before casting it."],
     ["Terrageddon", "Elves", "Replenish"], ["Stiflenought", "Mono Black Control", "Enchantress"],
     "4 Mind Over Matter, 4 Quicksilver Dagger, 4 Show and Tell, 4 Merfolk Looter, 3 Waterfront Bouncer, 2 Arcanis the Omnipotent, 4 Impulse, 3 Intuition, 2 Howling Mine, 4 Foil, 2 Daze, 2 Chain of Vapor, 4 Ancient Tomb, 2 City of Traitors, 4 Shivan Reef, 4 City of Brass, 8 Island",
     "3 Hydroblast, 2 Blue Elemental Blast, 4 Pyroblast, 3 Annul, 2 Fire // Ice, 1 Stroke of Genius"),
    ("Smokestack Enchantress", "Feed the Smokestack auras that come straight back",
     "Smokestack makes both players sacrifice permanents every upkeep. Yours are auras that return to hand, and the Enchantresses turn each trip into cards, while the opponent runs out of lands and creatures.",
     ["Smokestack with Rancor: sacrifice Rancor, it returns to your hand, Femeref Enchantress draws a card. Recast it for {G} and Argothian Enchantress or Enchantress's Presence draws another. Two cards a turn for one mana, and no permanent lost.",
      "Cessation stops an attacker. If the opponent sacrifices that creature to Smokestack, Cessation still returns to you and Femeref Enchantress still draws.",
      "Flickering Ward costs {W} to cast and {W} to pick up, so with Serra's Sanctum and a cast trigger it draws a card for every two mana. It can also protect Femeref Enchantress.",
      "Argothian Enchantress has shroud, so auras can't target it. Put them on Femeref Enchantress, a token or an opposing creature.",
      "Squirrel Nest and Sacred Mesa make bodies to sacrifice, and a token wearing Rancor is how you win.",
      "Start Smokestack at one soot counter. Only go to two when you can feed it and the opponent can't."],
     ["Stiflenought", "Terrageddon", "Landstill"], ["Goblins", "Sligh", "Replenish"],
     "4 Argothian Enchantress, 4 Femeref Enchantress, 3 Enchantress's Presence, 3 Smokestack, 3 Rancor, 3 Cessation, 3 Flickering Ward, 3 Squirrel Nest, 3 Enlightened Tutor, 4 Wild Growth, 2 Exploration, 2 Sterling Grove, 1 Sacred Mesa, 1 Replenish, 1 Seal of Cleansing, 3 Serra's Sanctum, 4 Windswept Heath, 4 Brushland, 7 Forest, 2 Plains",
     "3 Elephant Grass, 2 Solitary Confinement, 2 Circle of Protection: Red, 2 Seal of Cleansing, 2 Aura of Silence, 2 Spreading Algae, 2 Tormod's Crypt"),
    ("Scorched Toll", "Sligh with no creatures, where developing the game costs life",
     "Cheap static damage replaces the creatures. Ankh of Mishra charges for playing lands, Pyrostatic Pillar for cheap spells, Black Vise for holding cards and Sulfuric Vortex for every turn that passes. Howling Mine fills both hands: theirs feeds Black Vise, yours finds the burn that finishes the game.",
     ["Howling Mine with the statics: extra lands trigger Ankh, extra cheap spells trigger Pillar, and cards kept in hand feed Black Vise. The opponent gets the first extra card, so have a static in play first. Side the Mines out against fast creature decks.",
      "Black Vise charges for each card above four at their upkeep. It is best on turn one, and Howling Mine keeps it useful later.",
      "Ankh of Mishra charges 2 life for each land. A fetchland costs them 5 in total, counting the life paid to crack it.",
      "Burn is most of your damage: 20 burn spells, with the statics adding pressure on top. Once the opponent is at 8 or less, count your Fireblasts and burn before casting another static.",
      "Fireblast has mana value 6, so it never triggers Pyrostatic Pillar, even when you sacrifice two Mountains for it. Seal of Fire played before the Pillar can be used later for free.",
      "Sulfuric Vortex stops all life gain and hits both players. On an even board they take the first hit, so it is best when you are level or ahead, or when the burn in your hand finishes the race.",
      "Scent of Cinder deals damage equal to the red cards you reveal from your hand, and they stay in your hand. Every burn spell, Fireblast, Pillar and Vortex counts. Howling Mine fills your hand for it, so cast it when you hold 3 or more red cards, or as the last points of damage.",
      "Phyrexian Dreadnought: the answers are in the sideboard. Overload costs one mana, and Mogg Salvage is free if the opponent controls an Island and you control a Mountain. Casting either costs you 2 life with Pillar out. In game one, race it.",
      "Sequencing: usually Black Vise, Seals and land drops first, then Ankh or Pillar, then Vortex. Hold extra lands once Ankh is out unless you need them.",
      "Sequencing: before each static, compare what each player will lose over the next two turns, then add the burn in your hand. If you don't come out ahead, hold it. Against fast creatures, burn the creatures first.",
      "Trap: Pillar triggers resolve before the spell. At 2 life with Pillar out, casting a lethal Lightning Bolt kills you first.",
      "Trap: your own upkeep can kill you. Before passing the turn, count Sulfuric Vortex.",
      "Trap: extra statics can hurt you more than them, and nothing in the main deck removes them. After sideboarding, Overload can destroy your own Ankh, Vise or Howling Mine.",
      "Scald comes in against Islands: each one tapped for mana costs them 1, and it never hurts you.",
      "With no creatures, the opponent's Swords to Plowshares, Smother and Wrath of God have nothing to hit."],
     ["Landstill", "Azorius Control", "Gro-A-Tog"], ["Goblins", "Elves", "Enchantress"],
     "4 Lightning Bolt, 4 Seal of Fire, 4 Incinerate, 4 Volcanic Hammer, 4 Fireblast, 4 Black Vise, 4 Ankh of Mishra, 3 Howling Mine, 3 Pyrostatic Pillar, 3 Sulfuric Vortex, 1 Scent of Cinder, 22 Mountain",
     "2 Scald, 2 Ensnaring Bridge, 3 Pyroclasm, 2 Pyroblast, 2 Overload, 2 Mogg Salvage, 2 Anarchy",
     "2 Gamble, 1 Scorched Earth, 1 Pillage, 1 Howling Mine, 1 Pyrostatic Pillar, 1 Power Surge, 1 Sonic Burst, 1 Price of Glory, 1 Price of Progress, 1 Cursed Scroll, 2 Tangle Wire, 1 Winter Orb, 1 Tormod's Crypt",
     ["Gamble, Scorched Earth, Pillage: these scored worse in simulation, Gamble by the most. Test them to see whether real games agree.",
      "Howling Mine: the fourth copy, for opponents who hold cards. Watch whether it feeds Black Vise or finds them answers.",
      "Pyrostatic Pillar: the fourth copy, for decks full of cheap spells.",
      "Power Surge, Price of Glory: the tapping pair. Surge alone can be dodged by tapping unused lands in your end step, and Price of Glory destroys each land tapped that way.",
      "Sonic Burst: 4 damage for 2 mana at instant speed, and it can kill a creature with 4 toughness. It tested level with Scent of Cinder. The discard is random, and about a third of the time it's a land you'd have held anyway.",
      "Price of Progress: for decks with many nonbasic lands. It never hurts you, because all your lands are basic.",
      "Cursed Scroll: repeatable damage against small creatures. Weak with a big hand.",
      "Tangle Wire, Winter Orb: the prison package. Watch whether the extra time wins games or only slows your burn.",
      "Tormod's Crypt: for Reanimator and Replenish, since the sideboard has no graveyard hate."]),
    ("Tollkeeper", "Scorched Toll as a toolbox: choose the punishment, then stop paying it",
     "A red-white branch of Scorched Toll that leaves Sligh behind. Enlightened Tutor finds the static that hurts the current board most, Howling Mine pushes the opponent to act, and Sphere of Law makes the red damage nearly one-sided.",
     ["Sphere of Law prevents 2 damage each time a red source would damage you. You take nothing from Pyrostatic Pillar, Sulfuric Vortex or Manabarbs, and 2 less from each Power Surge trigger. It doesn't stop Ankh of Mishra, which is colourless.",
      "Enlightened Tutor at the end of the opponent's turn: you draw the card next turn, and Howling Mine draws one more. With Price of Glory out, cast it in your own upkeep instead.",
      "What to find: Ankh against fetchlands and land-heavy hands, Pillar against cheap spells, Power Surge or Price of Glory against counterspells, Manabarbs against big mana, Ensnaring Bridge against large creatures, Sphere of Law when you are the one bleeding.",
      "Sulfuric Vortex stops the life gain from Swords to Plowshares.",
      "Seal of Cleansing can destroy your own static when it starts hurting you more than them.",
      "Ensnaring Bridge and Howling Mine pull in opposite directions. Empty your hand first, or leave the Mine out."],
     ["Sligh", "Landstill", "Gro-A-Tog"], ["Enchantress", "Replenish", "Elves"],
     "4 Enlightened Tutor, 4 Ankh of Mishra, 4 Black Vise, 3 Howling Mine, 3 Sphere of Law, 2 Pyrostatic Pillar, 2 Power Surge, 2 Sulfuric Vortex, 2 Manabarbs, 1 Price of Glory, 1 Ensnaring Bridge, 1 Seal of Cleansing, 4 Swords to Plowshares, 3 Lightning Bolt, 9 Mountain, 7 Plains, 4 Battlefield Forge, 4 Gemstone Mine",
     "3 Pyroblast, 2 Scald, 2 Seal of Cleansing, 2 Aura of Silence, 2 Wrath of God, 2 Tormod's Crypt, 1 Cursed Totem, 1 Karma"),
    ("Mono Blue Mill", "Bury the opponent in cards, then bury their library",
     "A mono blue storm deck. Mana artifacts and free spells make one huge turn, Brain Freeze mills three cards per spell cast, and Ambassador Laquatus turns spare mana into more mill. Howling Mine and Words of Wisdom fill every hand, then Dreamborn Muse mills the opponent's full hand each upkeep.",
     ["Sapphire Medallion makes Frantic Search cost 1U and still untap three lands, so each copy nets one mana, two cards and one storm. Lotus Petal and Snap also add storm for free.",
      "Brain Freeze copies itself once for every spell cast before it that turn, opponent's spells included. Each copy mills 3, so ten spells mill 33 cards.",
      "Dreamborn Muse mills each player on their own upkeep, as many cards as they hold. Howling Mine, Words of Wisdom and Stroke of Genius cast on the opponent give them a big hand, and the Muse mills all of it. Empty your own hand on your turn.",
      "Thran Dynamo with Voltaic Key makes 5 mana for one card's worth of setup. Spare mana goes into Ambassador Laquatus: 3 cards milled per 3 mana, at instant speed."],
     ["Landstill", "Enchantress", "Terrageddon"], ["Goblins", "Sligh", "Stiflenought"],
     "4 Brain Freeze, 4 Dreamborn Muse, 3 Ambassador Laquatus, 1 Stroke of Genius, 4 Sapphire Medallion, 4 Lotus Petal, 3 Thran Dynamo, 2 Voltaic Key, 3 Howling Mine, 4 Frantic Search, 2 Snap, 2 Turnabout, 2 Words of Wisdom, 2 Intuition, 4 Counterspell, 13 Island, 3 Ancient Tomb",
     "3 Hydroblast, 2 Blue Elemental Blast, 3 Annul, 3 Mana Leak, 2 Upheaval, 2 Capsize",
     "2 Palinchron, 2 Peregrine Drake, 2 Prosperity, 1 Helm of Awakening",
     ["Palinchron and Peregrine Drake untap seven and five lands. With Medallion and a Key on Dynamo, they nearly pay for themselves and add storm.",
      "Prosperity is another symmetrical draw for the Muse, and a mana sink for big turns.",
      "Helm of Awakening makes every spell cheaper, the opponent's too. It may be too risky against Goblins and Sligh."]),
]


def parse(text: str) -> list[tuple[int, str]]:
    return [(int(q), n) for q, n in re.findall(r"(\d+) (.+?)(?=, \d+ |$)", text)]


def check(name: str, main: list, side: list, pool: list, index: dict[str, Path]) -> list[str]:
    errors = []
    for label, cards, size in (("main deck", main, 60), ("sideboard", side, 15)):
        total = sum(q for q, _ in cards)
        if total != size:
            errors.append(f"{name}: {label} has {total} cards, not {size}")
    copies = Counter()
    for qty, card in main + side + pool:
        copies[card] += qty
    for card, qty in copies.items():
        path = index.get(normalize(card))
        if not path:
            errors.append(f"{name}: {card!r} is not in the datalake")
            continue
        text = path.read_text("utf-8")
        if 'premodern: "legal"' not in text:
            errors.append(f"{name}: {card} is not Premodern-legal")
        if qty > 4 and 'type_line: "Basic' not in text:
            errors.append(f"{name}: {qty} copies of {card}")
    return errors


def render(brew: tuple, main: list, side: list, pool: list, index: dict[str, Path]) -> str:
    name, tagline, plan, keys, good, bad, *_ = brew
    notes = brew[9] if pool else []
    meta = {"brew_id": slug(name), "name": name, "tagline": tagline, "plan": plan, "keys": keys,
            "good_against": good, "bad_against": bad, "status": "untested"}
    if pool:
        meta["pool_notes"] = notes

    def board(title: str, cards: list) -> list[str]:
        return [f"## {title} ({sum(q for q, _ in cards)})", "",
                *(f"- {q} [{n}]({Path(os.path.relpath(index[normalize(n)], BREWS)).as_posix()})" for q, n in cards), ""]

    return "\n".join([
        "---", *(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in meta.items()), "---", "",
        f"# {name}", "", f"{tagline}. Untested.", "", plan, "", *(f"- {k}" for k in keys), "",
        f"- **Built to beat:** {', '.join(good)}", f"- **Likely to struggle against:** {', '.join(bad)}", "",
        *board("Mainboard", main), *board("Sideboard", side),
        *(board("Testing pool", pool) + [*(f"- {n}" for n in notes), ""] if pool else [])])


def main() -> int:
    index = card_index()
    parsed = [(b, parse(b[6]), parse(b[7]), parse(b[8]) if len(b) > 8 else []) for b in DECKS]
    errors = [e for b, m, s, p in parsed for e in check(b[0], m, s, p, index)]
    if errors:
        print("\n".join(errors))
        return 1
    BREWS.mkdir(exist_ok=True)
    for b, m, s, p in parsed:
        (BREWS / f"{slug(b[0])}.md").write_text(render(b, m, s, p, index), "utf-8")
    print(f"[brews] {len(parsed)} valid brews written to {BREWS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
