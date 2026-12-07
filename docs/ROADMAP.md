# A-Maze-ing 2.0 roadmap

This roadmap is staged to preserve the existing maze generator, export format,
terminal adventure, and Pygame run while expanding the game incrementally.
Do not mark a phase complete until its acceptance checks and tests pass.

Status values: `TODO`, `IN_PROGRESS`, `TESTING`, `DONE`, `BLOCKED`.

| Phase | Status | Scope |
|---|---|---|
| 1. Save safety and architecture | DONE | Versioned run, profile and history persistence, legacy migration, integrity checks, atomic writes, recovery, selectable slots, configurable autosave, characterization tests, and gradual module extraction. |
| 2. Character progression | DONE | Five playable classes, central stats, run XP/levels, class skills and skill trees. |
| 3. Tactical combat | IN_PROGRESS | Status effects, enemy AI, telegraphed attacks, explicit affinity/ward stacking rules, balance simulations and combat tests. |
| 4. Dungeon generation | DONE | Biomes, room layer, secrets, procedural events, per-floor merchants and deterministic sub-seeds while preserving the maze export. |
| 5. Monsters and bosses | IN_PROGRESS | Distinct monster families, rare encounters and rewards; biome-specific regular-enemy telegraphs and configurable boss phases are in place, with further tactics still open. |
| 6. Inventory and equipment | DONE | Equipment slots, rarity, item effects, comparisons and usable inventory actions. |
| 7. Loot and economy | DONE | Balanced chest types, vendors, prices and rewards integrated with progression. |
| 8. Events and narrative | IN_PROGRESS | Short lore events with choices and persistent consequences; biome epilogues add cross-floor context, while repeated base descriptions still need a broader rewrite. |
| 9. Meta-progression | DONE | Balanced permanent unlocks, achievements, classes and content unlocks. |
| 10. Art and interface | DONE | Distinct biome presentation, responsive screens, animation and accessible controls. |
| 11. Audio | DONE | Central audio manager, original/licensed assets, independent saved volumes and graceful missing-asset behavior. |
| 12. Game modes | DONE | Canonical UTC daily challenge plus fully implemented story, nightmare and exploration modes. |
| 13. Maze generator UI | DONE | Zoom, pan, coordinates, DFS/Prim selection, validated import, seed comparison and room tools. |
| 14. Release quality | IN_PROGRESS | Regression and compatibility checks pass; finish campaign simulation, asset licensing/packaging, and remaining architecture/documentation audit. |

## Phase 1 acceptance checks

- Read existing raw JSON run saves and migrate them without losing run state.
- Reject unsupported or invalid save data without silently deleting it.
- Verify checksums and recover from the last known-good backup.
- Write checkpoints using a same-directory temporary file and atomic replace.
- Preserve exact random-generator state on resume.
- Keep the legacy save file as slot one; require confirmation to overwrite any
  occupied slot.
- Persist autosave mode and guarantee a save on explicit menu return or quit.
- Add characterization tests for existing gameplay before extracting further
  responsibilities.
- Keep profile and run-history migration/validation in the persistence module;
  cover the terminal treasure interaction before separating more game logic.
- Version profile and run-history data and complete the remaining I/O and
  corruption-path tests.

The generator's existing hexadecimal export remains a compatibility boundary.
New dungeon layout features should be layered on top of it rather than changing
its cell encoding or seed behavior.

## Architecture target

Use [`TREETEMPLATE.md`](TREETEMPLATE.md) as the target layout, not as a mandate
for a risky one-shot move. Keep the existing root entry points working while
extracting tested responsibilities into the matching packages:

- `core/`: application orchestration, game state, events, settings and constants.
- `gameplay/`: player/classes/stats, run progression, combat, abilities, effects
  and loot.
- `dungeon/` and `entities/`: room/secret/biome generation and monsters/bosses.
- `inventory/` and `progression/`: item systems and permanent meta-progression.
- `ui/` and `audio/`: screens/components and centralized sound/settings.
- `saves/`: schemas, migrations and persistence manager.
- `tests/`, `docs/` and `assets/`: regression coverage, project records and
  licensed/original game resources.

`gameplay/` now contains class definitions, run progression, stat calculations,
enemy intents and status-effect processing. `save_manager.py` remains
transitional until `saves/` can be introduced with compatibility imports and
migration tests. Preserve `a_maze_ing.py` as the compatibility entry point and
`maze_generator.py`'s current export contract.

The `x.sh` tree-creation script provides empty package placeholders for the
remaining target modules. Treat those placeholders as structure only; populate
them with tested responsibilities incrementally rather than assuming they are
implemented.

## Phase 2 acceptance checks

- Offer five distinct classes when starting a new endless or daily run.
- Apply and persist each class's starting loadout; old saves default safely.
- Add run XP, repeatable level thresholds and skill points; award XP for
  existing encounters and floor bosses.
- Implement class-specific skills and skill trees with validated unlock rules.
- Keep run serialization, combat effects and UI consistent across save/resume.

## Phase 3 acceptance checks

- Show the upcoming enemy attack before the player chooses an action.
- Vary enemy attacks deterministically by combat turn, including boss scaling.
- Apply, refresh, tick and expire temporary combat effects with event-log output.
- Mitigate incoming damage through armor without allowing a hit below one PV.
- Exercise the combat rules and the battle-screen rendering in automated tests.

## Phase 4 acceptance checks

- Select a stable biome and accent color from the run seed and floor.
- Derive independent sub-seeds for room, secret and event placement without
  consuming the combat RNG stream.
- Layer room markers and hidden dead-end caches on top of the maze grid.
- Offer persistent accept/decline choices for deterministic floor events.
- Keep old saves valid and leave maze generation and hexadecimal export intact.

## Phase 5 acceptance checks

- Select distinct monster families from the floor biome and scale health by
  floor without changing maze generation.
- Introduce rare variants only on later floors, with a bounded appearance rate
  and explicit bonus rewards.
- Match each biome to a boss with multiple health-threshold phases.
- Scale and telegraph boss attacks as phases change; grant explicit boss
  credits and XP bonuses.

## Phase 6 acceptance checks

- Represent armor and weapons as typed, rarity-tagged items with separate slots.
- Compare chest drops against the equipped slot and explain upgrades or
  rejected weaker gear before closing the reward popup.
- Keep potion/bomb stacks bounded and route existing consume/gain actions
  through the inventory model.
- Preserve the saved armor/weapon stat fields and accept old item-name strings.

## Phase 7 acceptance checks

- Offer supply, ancient and gilded chest profiles with bounded floor-scaled
  credits, consumables, XP and equipment chances.
- Add a traveler trade that checks credits and potion capacity before charging.
- Reuse the inventory and progression systems for all chest and shop rewards.

## Phase 8 acceptance checks

- Present short, distinct narrative choices at deterministic event locations.
- Apply event effects once and persist completion across checkpoint/resume.
- Keep declined events safe and allow leaving the event without a purchase.

## Phase 9 acceptance checks

- Store permanent progression separately from run XP and run checkpoints, in a
  validated versioned record with legacy migration and atomic recovery.
- Award permanent shards for boss victories, protect awards against repeat
  claims, and record floor milestone achievements.
- Offer persistent starting-stat upgrades and a shard-purchased unlockable
  class with its own skill tree.
- Apply permanent starting bonuses only to new runs and retain them across
  application restarts.

## Phase 10 acceptance checks

- Keep biome accents, procedural stone textures and ambient particles active
  without affecting deterministic gameplay.
- Render the maze and battle screens at the supported 800 × 720 minimum size.
- Allow keyboard arrow navigation with a visible focus and Enter/Space
  activation in every action menu while preserving number and mouse controls.

## Phase 11 acceptance checks

- Generate original ambient music and key gameplay effects without external
  copyrighted or missing sound assets.
- Persist independent music/effects volumes and an audio enable switch with
  backwards-compatible defaults.
- Report mixer initialization errors and keep the game playable without audio.
- Play combat, chest-open and boss-victory effects through the shared manager.

## Phase 12 acceptance checks

- Derive the daily run seed from the UTC calendar date so it is shared across
  local time zones and stable for the whole day.
- Provide a five-floor story campaign with chapter notes and a completion
  reward that permanently unlocks nightmare mode.
- Scale nightmare enemy encounters and floor population above endless mode.
- Provide a three-floor exploration mode with fewer monsters and more chests.
- Save/resume every mode without changing the existing run-save format.

## Phase 13 acceptance checks

- Keep the legacy hexadecimal export readable and validate imported dimensions,
  wall reciprocity, boundaries, connectivity and solution data.
- Offer deterministic DFS and Prim algorithms and verify perfect-maze
  connectivity and spanning-tree edge counts.
- Support viewport zoom, bounded pan, coordinate overlays and cell hit tests.
- Compare the current seed with the next seed and allow room markers to be
  exported separately from the legacy maze file.
- Render the generator and its input layout at the 800 × 720 minimum size.

## Phase 14 acceptance checks

- Run the complete automated regression suite, type checks and lint.
- Verify the legacy CLI entry point and canonical CLI entry point remain
  usable, and keep historical maze exports and legacy save migrations tested.
- Exercise maximum supported maze dimensions for both algorithms and check
  deterministic output, connectivity and valid exports.
- Update user and developer documentation to match implemented controls,
  module boundaries, compatibility guarantees and known limitations.
- Do not change the legacy save schema or hexadecimal export contract as part
  of release validation.

## Follow-up player-experience audit (2026-12-05)

Status: IN_PROGRESS. The following gameplay/UI defects are fixed and covered:

- Generate a merchant on every floor, reserve its cell against entity
  placement, show a coin marker on the discovered minimap, and let the player
  browse stock before earning credits.
- Use `Tab` for the paginated character sheet so `S` remains southward movement.
- Keep save-slot labels short and explain overwrite behavior outside the buttons.
- Preserve potions at full health across exploration, inventory, normal/boss
  combat and terminal combat.
- Enforce consumable stack limits in the terminal shop and treasure rewards;
  report actual reward amounts and end a run immediately after fatal damage.
- Show the current maximum health in the terminal boss HUD.
- Resolve affinities in the order immunity, super-effective strength, then
  resistance, so a defender's resistance does not cancel a declared weakness.
- Place a merchant event on every floor and apply stacked first-hit ward
  charges individually in normal and boss combat.
- Compare seeded baseline encounters across classes, supported modes, floors
  and quick/heavy strategies; this does not model a complete run.

Remaining release follow-ups:

1. Cover an actual Pygame interruption at boss completion; use the measured
   baseline/prepared divergence to calibrate a campaign-level balance model.
2. Verify licensing and intentional inclusion of runtime art before adding
   sprites to the currently asset-free wheel.
3. Split the consolidated regression module and incrementally extract scene
   orchestration from `a_maze_ing.py`.
4. Continue diversifying repeated event descriptions and boss/enemy decision
   patterns without hard-coded one-off exceptions.

## Combat interface refresh

Status: DONE. The Pygame battle screen now presents four large primary
commands—attack, items, class talent and tactics—with item/tactical submenus
for the existing actions. Combat actions are mouse-selected; number keys do
not trigger battle commands.
The iron-and-bronze frame, restrained blood accents and command layout were
rendered and tested at the 800 × 720 minimum window size.

## Inventory interface refresh

Status: DONE. The inventory uses a sprite-backed 24-cell grid and explicit
armor/weapon slots. Players can equip by double-click or drag-and-drop,
unequip into the backpack, reorder backpack items, and still use the existing
keyboard and action-button controls.

## XP HUD, randomized exits and Dark Fantasy art

Status: DONE. The exploration HUD shows level progress directly below
vitality. Each new floor gets a seeded, well-separated exit outside the 42
pattern, while loaded runs keep their saved exit. Dark Fantasy UI frames,
buttons, progress bars, equipment/resource icons, dungeon walls, altars and
the floor exit are integrated from the supplied asset pack.
