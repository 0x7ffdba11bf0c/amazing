# A-Maze-ing - Architecture and implementation audit

Date: 2026-12-05
Scope: repository audit performed before any implementation changes.

## Revalidation — 2026-12-06

This document records the initial 2026-12-05 baseline. Implementation has
advanced since then; treat the detailed inventory below as historical wherever
it conflicts with the current source:

- Validated JSON catalogs and loaders now cover monsters, bosses, equipment,
  events, chests, biomes, classes, rarities, skills, attacks and run upgrades.
- The balance tool now compares regular and boss encounters; separate
  campaign/balance tests exist. The campaign test exercises deterministic
  floor generation and checkpoint restoration, not a complete interactive
  campaign. An opt-in prepared profile models skills, seeded upgrades, rolled
  equipment and supplies; neither profile simulates floor population or a
  complete campaign.
- `saves/` contains schema, migration and atomic-record helpers; `core/` has
  typed run-state and settings modules. Other files in those packages remain
  placeholders.
- The primary regression module remains large, but tests are no longer all in
  one file. Current suite size is 159 tests.
- Combat accepts mouse input; number keys are ignored by battle actions.
- The baseline balance profile still excludes active skills, consumables,
  acquired gear and run upgrades; the prepared profile adds those estimates
  but still excludes floor population and campaign progression.
- Current verification passes: 159 unit tests, Flake8, strict Mypy across 94
  Python files, and the content validator.
- The Veille de verre content pack adds a sixth biome, 15 monsters, one
  four-phase boss, 20 regional events and six pieces in a matching set.
- A fresh wheel build succeeds and contains all 19 content JSON files, but no
  sprites. This remains intentional until redistribution rights are confirmed.
- The balance simulation confirms a serious boss difficulty drop at higher
  floors: with the heavy-attack strategy, several classes reach 0-10% win rate
  by floor 4; the quick-attack strategy is usually unsuccessful against bosses.

## Audit result

The project is a stable, incrementally extended Python/Pygame roguelite rather
than a placeholder. The historical maze generator and export contract remain
intact, save and profile migrations are extensively covered, and most gameplay
rules have been extracted from the historical entry module. The central remaining
architectural risk is concentration: `a_maze_ing.py` still orchestrates CLI,
terminal play, Pygame screens, game state, persistence calls and most run loops;
`save_manager.py` remains the compatibility owner of several persistence formats;
and `core/` and `saves/` remain mostly placeholders.

The baseline verification passed:

- 69 unit tests passed.
- Flake8 passed.
- mypy passed for 57 source files.
- Pygame CE initialized successfully during tests.

No source files were changed during this audit.

## System inventory

### 1. Maze generation

Current state:

- `maze_generator.py` owns seeded DFS and Prim generation, the 42 pattern,
  perfect and looped modes, no-dead-ends validation, import/export parsing,
  shortest paths and export validation.
- `a_maze_ing.py` retains the terminal and Pygame entry flow.
- `ui/generator.py` owns generator viewport layout and preview rendering.

Quality:

- Strongest isolated subsystem in the repository.
- Pure-enough algorithms, explicit validation and stable hexadecimal semantics.
- Determinism is explicitly characterized.

Problems and limits:

- Some rendering and import interaction remains in the application module.
- Public maze behavior is split between `MazeGenerator` and terminal helpers.
- Pattern, no-dead-ends geometry and export parsing are coupled in one module.

Dependencies:

- Used by terminal output, Pygame exploration, dungeon overlays and generator UI.
- Saves store generated grids and entry/exit coordinates.
- `ui/generator.py` imports rendering globals from `game_ui.py`.

Rework recommendation:

- Preserve `maze_generator.py` as the compatibility facade.
- Move terminal-only rendering and UI state out incrementally.
- Extract import/export records and pattern rules only when a clear need emerges.

Difficulty: Low to medium. Risk: Low. Required tests: export/import round trips,
spanning-tree edge counts, seeds, pattern incompatibility and save compatibility.

### 2. CLI and application orchestration

Current state:

- `main.py` forwards to `a_maze_ing.main()`.
- `a_maze_ing.py` remains the canonical compatibility implementation.
- It is 145 KB and contains 61 named functions plus Pygame orchestration,
  terminal play, menus, combat, map rendering and persistence wrappers.

Quality:

- Compatibility is excellent and existing behavior is heavily tested.
- Functions are mostly explicit and pass static checks.

Problems and limits:

- Excessive responsibility and very large change surface.
- UI, run state, save I/O and gameplay decisions are difficult to separate.
- Refactoring it would risk many historical and Pygame behaviors.

Dependencies:

- Imports nearly every gameplay, dungeon, inventory, progression, persistence,
  rendering and audio subsystem.
- Every Pygame screen and run loop depends on this module.

Rework recommendation:

- Introduce explicit scene/game orchestration under `core/` incrementally.
- First extract pure run-state snapshots and scene transition functions.
- Then move Pygame run loop and menus only behind characterization tests.

Difficulty: High. Risk: High. Required tests: CLI compatibility, menu transitions,
all run modes, resume, quit/checkpoint behavior and rendering smoke tests.

### 3. Core state and events

Current state:

- `core/constants.py`, `core/events.py`, `core/game.py`, `core/game_state.py`
  and `core/settings.py` exist as package placeholders.
- The real application state is represented by local variables in
  `play_graphical_adventure()`.
- The real settings and event behavior are in `a_maze_ing.py` and save/audio
  helpers.

Quality:

- No meaningful implementation burden currently exists, but no orchestration
  boundary is present.

Problems and limits:

- The target-layout package is not yet an architectural owner.
- No event bus, scene manager or input manager is implemented.

Dependencies:

- Conceptually all screens and gameplay systems.

Rework recommendation:

- Do not create generic framework abstractions prematurely.
- Add a small run-state model and explicit scene transitions first.
- Only add an event dispatcher if multiple systems need loose event delivery.

Difficulty: Medium. Risk: Medium. Required tests: state transitions, settings,
checkpoint/resume and menu-to-run-to-pause behavior.

### 4. Dungeon generation

Current state:

- `dungeon/biomes.py` selects stable biome themes and sub-seeds.
- `dungeon/generator.py` combines rooms, secrets and events over a legacy grid.
- `dungeon/rooms.py`, `dungeon/secrets.py` and `dungeon/events.py` provide
  placement and deterministic event resolution.

Quality:

- The overlay approach preserves maze topology and seed behavior.
- Sub-seed namespaces prevent dungeon presentation from advancing combat RNG.

Problems and limits:

- Events are hardcoded tuples and two reward branches.
- Room geometry is marker-only rather than true room geometry.
- Placement has no reusable condition/effect system.
- Overlay feature identity is position- and kind-based.

Dependencies:

- Maze grid, monster placement, Pygame map rendering and active-run saves.

Rework recommendation:

- Move events and room definitions toward validated data definitions.
- Keep placement and resolution APIs stable while replacing hardcoded catalogs.

Difficulty: Medium. Risk: Medium. Required tests: determinism, collisions,
completion persistence, old saves, event conditions/effects and secrets.

### 5. Monster and boss definitions

Current state:

- `entities/monsters.py` holds frozen monster-family definitions and rare rolls.
- `entities/bosses.py` holds boss definitions, phases and phase damage scaling.
- `gameplay/combat.py` owns turn-number enemy intents.

Quality:

- Clean, typed, easily imported, and behavior is tested.
- Monsters are biome-filtered and rare variants have bounded rules.

Problems and limits:

- Definitions are Python constants, not external content.
- AI remains generic: intents are turn-based rather than per-profile behavior.
- Bosses share one phase table and generic combat processing.
- Adding an enemy or boss is currently low-complexity but still requires module
  edits and central runner integration if rewards or special abilities differ.

Dependencies:

- Combat, dungeon floors, loot and boss meta-rewards.

Rework recommendation:

- Preserve dataclass definitions and registries.
- Add reusable AI profiles and composable abilities before external serialization.
- Migrate content to JSON/TOML only after schemas and validation exist.

Difficulty: Medium. Risk: Medium. Required tests: family rolls, rarity, health
scaling, intents, phases, poison and boss rewards.

### 6. Combat

Current state:

- `gameplay/combat.py` owns enemy intents.
- `gameplay/status_effects.py` owns poison application, ticking and expiry.
- `gameplay/stats.py` owns damage mitigation and level skill effects.
- Pygame combat orchestration remains in `a_maze_ing.py`.

Quality:

- Strategic enough to include attack costs, rest, telegraphs and armor.
- Poison is deterministic and testable.

Problems and limits:

- Status types, resistances, weaknesses and interruptions are absent.
- Boss and normal monsters use the same runner.
- Combat balance values and moves are centralized but partly hardcoded in UI code.
- No combat simulation or balance tooling exists.

Dependencies:

- Player stats, equipment, enemy definitions, inventory and Pygame rendering.

Rework recommendation:

- Extract a reusable combat action/result model next.
- Add resistance/weakness and ability hooks after save migration coverage.

Difficulty: Medium. Risk: Medium. Required tests: turn order, status refresh,
expiry, armor, resistances, boss phases, flee and attack costs.

### 7. Classes and run progression

Current state:

- `gameplay/classes.py` defines six classes and starting loadouts.
- `gameplay/progression.py` defines skill trees, XP thresholds and level rules.
- `gameplay/stats.py` applies level and skill effects.

Quality:

- Strong separation and validation.
- Skill prerequisites, level requirements and skill-point totals are checked.

Problems and limits:

- Stats and skills are a small fixed schema.
- No generalized passive or conditional build effect system.
- Class and skill catalogs are Python constants.

Dependencies:

- Save validation, Pygame class/skill screens and permanent unlocks.

Rework recommendation:

- Generalize existing `stat + amount` effects into reusable effect definitions.
- Do not add a broad rule engine until data-driven content requires it.

Difficulty: Medium. Risk: Medium. Required tests: unlocks, skill ranks, XP carry,
level health gains, class starting stats and save migration.

### 8. Inventory and equipment

Current state:

- `inventory/inventory.py` bounds consumable stacks.
- `inventory/equipment.py` compares armor and weapons.
- `inventory/items.py` and `inventory/rarity.py` define item rolls.

Quality:

- Typed, compact and integrated with legacy scalar save fields.

Problems and limits:

- Item catalog is fixed and has only armor/weapon slots.
- No passive effects, artifacts, relics, unique items or slots beyond existing.
- Pygame chest and inventory UI is still in the root application module.

Dependencies:

- Chest drops, Pygame popups, player state and save snapshots.

Rework recommendation:

- Preserve `EquipmentItem` and `Inventory` APIs.
- Introduce item instances and passive effect hooks as separate layers.
- Migrate only after the core item schema and validator exist.

Difficulty: Medium. Risk: Medium. Required tests: stack limits, rarity, upgrades,
weaker-drop comparison, save compatibility and future item effects.

### 9. Loot and economy

Current state:

- `gameplay/loot.py` defines chest reward profiles and one potion vendor action.

Quality:

- Compact and tested, with bounded credit, potion and XP rewards.

Problems and limits:

- Only one vendor stock and fixed price.
- No sell, upgrade, service, merchant specialization or dynamic economy.
- Chest profiles are Python constants.

Dependencies:

- Inventory, XP, equipment, Pygame reward dialogs and run credits.

Rework recommendation:

- Extract a shop/catalog service after economy behavior expands.
- Define reusable reward objects instead of adding ad hoc branches.

Difficulty: Medium. Risk: Medium. Required tests: bounds, funds, inventory
capacity, rarity, seed behavior and persistence.

### 10. Permanent progression

Current state:

- `progression/meta_progression.py` owns shards, achievements, upgrades, class
  unlocks and mode unlocks.
- Persistence is currently implemented in `save_manager.py`.

Quality:

- Independent record and once-only boss/story claims are deliberate.
- Validation prevents unknown records and duplicate list entries.

Problems and limits:

- Persistence and domain validation are split across packages/root modules.
- Claim IDs are only bounded in boss storage, not globally modeled.
- Achievement and unlock catalogs are Python dictionaries.

Dependencies:

- Boss victories, story completion, Pygame progression menu and profile loads.

Rework recommendation:

- Move permanent progression I/O under `saves/`.
- Retain the domain validation module and compatibility wrappers.

Difficulty: Medium. Risk: Medium. Required tests: migration, corruption,
atomic writes, duplicate claims, purchases and unsupported values.

### 11. Save and migration subsystem

Current state:

- `save_manager.py` owns run envelopes, profile, history, preferences and
  meta-progression records.
- `saves/` contains package placeholders.

Quality:

- Strong recovery behavior: checksums, backups, atomic replacement,
  corrupt-primary preservation and legacy migration.
- Exact RNG state, grid, discovery and run state are characterized.

Problems and limits:

- One module owns five persistence formats.
- Active-run validation is large and run-schema-specific.
- Profile/history/meta record logic is not independently replaceable.
- The package boundary is misleading until `saves/` contains real modules.

Dependencies:

- Gameplay classes/modes/progression and permanent progression domain rules.

Rework recommendation:

- Extract `saves/schemas.py`, `saves/migrations.py` and `saves/manager.py`
  incrementally behind existing `save_manager.py` compatibility imports.
- Keep envelope/checksum rules and slot-path behavior stable.

Difficulty: Medium. Risk: Medium to high. Required tests: all migration,
corruption, backup, unsupported-version, slot and failed-write paths.

### 12. Pygame UI and rendering

Current state:

- `game_ui.py` owns cached stone/wood textures and reusable panels.
- `ui/themes.py`, `animations.py` and `tooltips.py` exist.
- Most actual screens remain in `a_maze_ing.py`.

Quality:

- Consistent palette and caching are established.
- Minimum 800x720 and keyboard navigation are tested.

Problems and limits:

- `game_ui.py` and root application code still contain many presentation paths.
- UI components/screens packages are mostly placeholders.
- Some visual behavior is coupled to application state dictionaries.
- Content and presentation feedback are not generalized.

Dependencies:

- Every Pygame gameplay state and Pygame itself.

Rework recommendation:

- Introduce a design system and shared component contracts.
- Extract screens one at a time, beginning with inventory/settings/main menu.
- Keep root compatibility wrappers until tests cover each screen.

Difficulty: High. Risk: Medium. Required tests: minimum resolution, focus,
mouse/keyboard parity, all Pygame screens and cache behavior.

### 13. Audio

Current state:

- `audio/manager.py` synthesizes ambience and effects.
- `audio/settings.py` validates independent persisted volumes.

Quality:

- Optional, graceful and tested against unavailable mixers.

Problems and limits:

- Three fixed events and one fixed ambient track.
- No asset/track registry or biome/boss transition system.

Dependencies:

- Pygame mixer and application settings.

Rework recommendation:

- Preserve the manager API and add a track/effect registry.
- Move asset names and triggers to validated data definitions.

Difficulty: Low to medium. Risk: Low. Required tests: mixer failure,
enable/disable, settings migration, volume and playback triggers.

### 14. Tests and documentation

Current state:

- All regression coverage is consolidated in `tests/test_maze.py`.
- 69 tests cover maze algorithms, persistence, UI smoke tests and gameplay rules.
- Documentation describes architecture and completed phases.

Quality:

- Broad baseline and compatibility coverage.
- Static checks pass.

Problems and limits:

- One very large test file makes ownership and isolation weaker.
- No direct full-run Pygame automation or balance simulation is visible.
- No content validator or data loader exists.

Rework recommendation:

- Split tests by subsystem before the suite grows further.
- Add save compatibility, content loading and headless full-run characterization.

## Cross-cutting dependencies and circular risks

- `a_maze_ing.py` is the integration hub for almost every subsystem.
- `save_manager.py` imports gameplay/progression and progression/meta classes,
  while root application code imports `save_manager.py`; this is a transitional
  dependency rather than a direct import cycle today.
- `gameplay.progression` imports `gameplay.classes`; save validation imports both.
- UI modules import root Pygame globals and game state; there is no independent
  renderer state API.
- Dungeon overlays depend on maze topology but are intentionally not allowed to
  modify it.

There is no immediate evidence of an import cycle. The main risk is accidental
cycle creation as persistence and orchestration are extracted.

## Extensibility hotspots

Adding the following currently requires edits in multiple places:

### New item or weapon

Edit required today:

- Add an equipment definition or name in `inventory/items.py`.
- Update rarity/slot logic if the item is not a simple armor/weapon stat item.
- Update chest roll integration in `gameplay/loot.py` or the Pygame popup.
- Extend inventory/equipment UI and save snapshots for extra fields.
- Add tests in `tests/test_maze.py`.

Main friction: no external item catalog or instance/effect schema.

### New enemy

Edit required today:

- Add a `MonsterDefinition` in `entities/monsters.py`.
- Ensure biome/floor selection and rare rules map to it.
- Optionally add a special ability or AI profile in `gameplay/combat.py`.
- Add Pygame reward/log handling if the behavior differs.
- Add tests and possibly save validation.

Main friction: enemies are not completely data-driven and AI/abilities are
generic rather than profile-based.

### New boss

Edit required today:

- Add a `BossDefinition` in `entities/bosses.py`.
- Extend boss rendering/combat checks in `a_maze_ing.py`.
- Add meta claim/reward handling if it differs from existing boss rules.
- Add tests for health, phases and victory behavior.

Main friction: boss orchestration and reward presentation remain in the root
application module.

### New event

Edit required today:

- Add a hardcoded event tuple in `dungeon/events.py`.
- Add a reward branch in `resolve_event_reward`.
- Update Pygame event-choice handling in `a_maze_ing.py`.
- Extend save-backed feature completion IDs if needed.
- Add tests.

Main friction: no external event definitions, conditions or composable effects.

### New class or skill

Edit required today:

- Add a class or skill constant.
- Update unlock validation and Pygame pickers.
- Update save defaults/validation for new state.
- Update permanent unlock validation if applicable.
- Add tests.

Main friction: class and skill catalogs are centralized but UI/save integration
is still manually coordinated.

## Prioritized roadmap

### P0 - Stability and architecture foundation

1. Extract active-run, profile, history, preferences and meta-progression I/O
   into real `saves/` modules while preserving `save_manager.py` wrappers.
2. Split `a_maze_ing.py` orchestration incrementally: run-state model, scene
   transitions, Pygame run loop and menus.
3. Stabilize and document compatibility contracts for save slots, legacy saves,
   RNG restoration and hexadecimal maze exports.
4. Split the consolidated test file into subsystem-focused test modules.

P0 acceptance: root entry points remain compatible, save and migration tests
remain green, and each extracted module has a single responsibility.

### P1 - Essential gameplay architecture

1. Add a validated content registry base and data classes for items, monsters,
   bosses, events and skills.
2. Extract combat state and action resolution from Pygame orchestration.
3. Generalize loot as typed reward results used by chests and shops.
4. Introduce reusable inventory item instances/equipment slots.
5. Complete true room metadata and secret/trap interactions without changing
   maze export topology.

P1 acceptance: adding a numeric item, monster or event can be done through
registered definitions plus tests, not by editing combat/UI loops.

### P2 - Gameplay depth and replayability

1. Add reusable AI profiles and composable abilities.
2. Add resistances, weaknesses, interruptions and more status types.
3. Add item passives, synergies, unique/curse artifacts and conditional builds.
4. Expand events with conditions and composable effects.
5. Build a varied shop with stock, prices and services.
6. Add run modifiers, branching paths and alternative boss sets.

P2 acceptance: deterministic combat simulations and build combinations are
testable, and content additions do not require central combat branches.

### P3 - Interface and polish

1. Populate `ui/components/` and `ui/screens/` with reusable interfaces.
2. Define named theme, typography, rarity and feedback components.
3. Extract progression, inventory, shop and event screens.
4. Add meaningful transitions, damage/heal acquisition feedback and particles.
5. Improve accessibility and resolution scaling without changing controls.

P3 acceptance: no new game screen depends on a private root-module state shape,
and screen rendering is covered at 800x720.

### P4 - Developer tools and advanced extension

1. Add JSON/TOML content loaders and one command that validates all content.
2. Add content inspector and seed explorer.
3. Add debug mode for player state, dungeon placement and boss testing.
4. Add combat and loot simulators plus balance reports.
5. Add tutorials for items, weapons, enemies, bosses, skills, events and biomes.

P4 acceptance: a new developer can validate a content definition, preview it,
and run it in a test scenario from documented commands.

## Recommended first implementation

Start P0 with real `saves/` extraction. It has clear compatibility boundaries,
existing recovery tests and less gameplay UX risk than extracting Pygame screens.
The compatibility sequence should be:

1. Move or wrap run-envelope helpers in `saves/`.
2. Move profile/history/meta schemas and migration helpers behind
   `save_manager.py`.
3. Replace internal calls one at a time while keeping public imports stable.
4. Add package-level tests, then split `tests/test_maze.py`.
5. Only afterward extract `core/game_state.py` and application scene boundaries.

Do not begin broad content migration or Pygame screen rewrites until P0 save
extraction and tests are complete.

## P0 continuation status

The first P0 extraction was started without changing save formats or public
imports. `saves/schemas.py` now owns persistence schema constants and record
metadata, `saves/migrations.py` owns legacy-run and RNG-state migration helpers,
and `saves/manager.py` owns slot resolution and atomic writes. `save_manager.py`
retains compatibility wrappers and the existing checksummed recovery behavior. Generic record writes and backup/corrupt preservation now
also live in `saves/manager.py`.
