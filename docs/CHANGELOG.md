# Changelog

## Unreleased

- Added the Veille de verre region, an arcane coast with 15 progressive
  monster families, a four-phase lighthouse boss, 20 biome-locked stories, and
  a six-piece mirror equipment set.
- Gave regional events their own content catalog and guaranteed one local
  narrative among generated floor discoveries without displacing the merchant.
- Defined affinity precedence as immunity, then strength, then resistance;
  strong hits now correctly override conflicting defensive resistance entries.
- Guaranteed a merchant event on every generated floor and made the
  `first_hit_ward` effect consume one charge per absorbed hit, including
  cumulatively unlocked upgrade/synergy charges.
- Expanded `make balance` into seeded regular- and boss-encounter comparisons
  by class, mode, floor and quick/heavy strategy, reporting win rate, mean
  turns-to-kill for victories and post-armor damage received, including
  overkill.
- Added data-driven boss telegraph intervals and distinct health-phase
  thresholds/bonuses for each biome boss, reusing the shared intent rules.
- Added biome-specific telegraph intervals for regular enemies while retaining
  the shared intent rules.
- Added opt-in prepared-build balance reports using unlocked class skills,
  seeded upgrade choices, floor-rolled equipment and replenished supplies.
- Added distinct biome-specific epilogues to floor and hidden-cache events.
- Extracted deterministic campaign-floor generation and next-floor recovery
  into `gameplay/campaign.py`; replaced synthetic map snapshots with seeded
  generated floors and deterministic save/resume checks across story levels.
- Moved battle energy constants and recovery into `gameplay/combat.py` so the
  balance simulator uses the same energy rules as live combat.
- Added seeded, strictly increasing square dungeon sizes: 20 × 20 at floor 1
  and 50 × 50 at floor 10 by default, with further growth on endless floors.
- Made the floor boss an explicit fight-or-explore choice; returning to the
  exit lets the player challenge it later.
- Added a brief dark-fantasy congratulations scene after boss victories, before
  XP level-up choices and floor transitions.
- Reworked narrative event rewards to match their descriptions; cartographer
  clues reveal the route to the boss and other map events reveal nearby cells.
- Rebuilt the inventory as a sprite-backed 24-cell grid with armor/weapon
  equipment slots, drag-and-drop swapping/reordering, and double-click equip
  or unequip.
- Rebuilt the battle command area as four large dark-fantasy orders
  (attack, items, class talent and tactics), with item/tactical submenus and
  the original 1-7 keyboard actions preserved.
- Fixed attack-button clicks opening the technique menu without consuming that
  same click as a technique selection; boss and regular combat now act on
  mouse release consistently.
- Reframed battle panels and action buttons with iron, bronze and blood tones;
  verified the four-button layout and tactical click path at 800 × 720.
- Fixed merchant placement collisions and made the shop browseable without
  credits; added discovered-minimap shop markers on every floor.
- Moved the character sheet shortcut to `Tab` and refreshed its section-based
  presentation; restored `S` for southward WASD movement.
- Prevented potion waste at full health, capped terminal consumables, corrected
  terminal treasure feedback/death handling, and fixed the boss health display.
- Shortened occupied save-slot labels and refreshed current control/economy
  documentation.
- Added the application settings boundary under `core/settings.py` and routed
  Pygame preference normalization through it.
- Added a typed `RunState` snapshot model under `core/game_state.py` for
  graphical save and resume boundaries.
- Added the first P1 content pipeline: a validated JSON registry and
  `content/monsters.json`, loaded by `entities/monsters.py`.
- Added validated JSON boss definitions and nested phase loading for
  `entities/bosses.py`.
- Added validated JSON equipment names for armor and weapon rarity tiers.
- Added validated JSON dungeon event identities and reward values.
- Added validated JSON chest profiles and reward ranges.
- Added validated JSON biomes, character classes and rarity tiers.
- Added JSON skill trees and a `make validate-content` developer command.
- Added validated JSON battle techniques with reusable damage resolution.
- Added reusable UI theme, animation, tooltip and keyboard-choice components.
- Added deterministic combat and loot balance reporting with
  `make balance`.
- Added `make inspect-content` and documented the JSON content pipeline.
- Started P0 persistence extraction: `saves/` now owns schema constants,
  legacy-run migration helpers, save-slot paths and atomic write helpers while
  `save_manager.py` remains a compatibility facade.
- Added permanent progression, class unlocks, achievements, audio controls and
  Daily, Story, Nightmare and Exploration game modes.
- Added responsive keyboard navigation and a generator workspace with zoom,
  pan, coordinates, DFS/Prim selection, validated legacy import, seed
  comparison and room-marker export.
- Preserved the hexadecimal maze export and legacy save migrations while
  expanding game systems.
- Fixed Prim's frontier initialization and added regression checks for
  deterministic spanning trees and export/import compatibility.