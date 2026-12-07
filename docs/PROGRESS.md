# Development progress

## Current status

- **Phase:** 14 — Release quality
- **Sub-phase:** Gameplay balance and release verification
- **Status:** IN_PROGRESS

## Completed

- Audited the current source, tests, configuration and packaging.
- Confirmed the configured 20 × 15 maze (seed 51854) has a valid 68-cell
  solution.
- Added a versioned active-run save envelope with a SHA-256 integrity check.
- Added migration of the existing unversioned run JSON format.
- Added same-directory temporary writes with flush, `fsync` and atomic replace.
- Retained the previous valid checkpoint as a `.bak` recovery copy.
- Added backup recovery and preservation of damaged primary files as `.corrupt`
  copies when a recovered save is rewritten.
- Kept the existing run-save path and resume-state validation.
- Added tests covering legacy migration, integrity-failure recovery with exact
  RNG state restoration, unsupported versions and preservation of an
  unrecoverable primary save.
- Added three selectable run slots; slot 1 retains the legacy path, and a
  populated slot requires a second explicit confirmation before replacement.
- Added versioned, checksummed preferences and a settings-menu autosave mode:
  save after each changed action or at floor checkpoints.
- Kept a checkpoint at run start, floor transitions, explicit menu return and
  quit regardless of the autosave mode.
- Added tests for independent slots, continue-slot selection, overwrite
  confirmation and persisted autosave behavior.
- Added versioned, checksummed, atomic profile and recent-history records.
- Migrated existing profile objects and history lists on load while preserving
  their previous contents as recovery backups.
- Added backup recovery and preservation of damaged profile records.
- Added tests for both legacy migrations, corruption recovery, malformed
  profile fields, failed atomic writes and clearing only the selected run.
- Added a deterministic terminal-adventure characterization test proving that
  entering a treasure cell opens the reward interaction and returns to movement.
- Moved profile/history migration and validation behind the persistence module
  while retaining the existing application-level APIs and error reporting.
- Moved active-run validation and RNG restoration into `save_manager.py`.
- Fixed legacy-save migration to write back to the slot that was resumed.
- Completed Phase 1 acceptance checks and started Phase 2.
- Added five selectable classes with distinct starting health, armor, weapon,
  potion or bomb loadouts; class choice and identity persist across resume.
- Added deterministic XP thresholds, encounter/chest/boss awards, character
  levels and skill-point accumulation. Level-ups increase maximum health and
  heal by the gained levels; progression is stored in run checkpoints.
- Kept older checkpoints compatible with default class and progression values.
- Moved class definitions, progression, stat calculations, combat intents and
  status-effect processing into `gameplay/`, following `docs/TREETEMPLATE.md`.
- Added class-specific skill trees with level and prerequisite validation,
  persistent ranks, and passive effects applied to run stats.
- Added turn-based enemy intents displayed before player actions, with
  biome-specific telegraph intervals and scaled boss damage.
- Added temporary poison processing, refresh/expiry behavior and combat log
  entries for normal enemies and bosses.
- Applied armor mitigation to incoming combat damage while retaining a
  minimum one-point hit.
- Added focused tests for skill-tree behavior, damage mitigation, enemy
  telegraphs, status-effect processing and battle-screen rendering.
- Added stable, namespaced floor sub-seeds and biome selection without changing
  the maze generator or the combat RNG state.
- Added room markers, hidden dead-end caches and deterministic event placements
  as an overlay on the generated maze.
- Added click/keyboard event choices with XP, healing or credits, cache rewards
  and save-backed completion IDs; older runs default to no completed features.
- Added biome colors and room/event/nearby-secret indicators to the map.
- Added regression coverage for determinism, feature separation, rewards,
  battle rendering and active-run save compatibility.
- Added biome-specific common monster families and rare variants that begin
  appearing on floor four, with scaled health and bonus credits.
- Added five biome bosses with three health-threshold phases that increase
  telegraphed damage and poison chance.
- Added boss credit and XP bonuses, with phase transitions reported in the log.
- Added `main.py` as the canonical CLI entry point while retaining the
  historical `a_maze_ing.py` entry point and updating `make run`.
- Added rarity-tagged armor and weapons with common/rare/epic floor tiers,
  upgrade comparison and saved rarity labels in the existing equipment slots.
- Added a reusable inventory model that caps consumable gains and handles
  potion/bomb use without changing legacy scalar save fields.
- Kept the original chest-equipment tuple helper compatible while routing new
  chest drops through typed equipment items.
- Added supply, ancient and gilded chest profiles with floor-scaled credits,
  potions, XP and equipment chances.
- Turned the deterministic traveler event into a priced potion vendor that
  checks credits and stack capacity before completing the event.
- Kept narrative event choices persistent across run checkpoints.
- Completed Phase 2 through Phase 8 acceptance checks; started Phase 9.
- Added a separate, versioned permanent-progression record with validation,
  legacy migration, atomic writes and backup recovery.
- Awarded permanent shards and floor achievements for boss victories, with
  run/floor claim IDs preventing repeat rewards after checkpoint recovery.
- Added three permanent starting bonuses and a shard-unlocked Occultiste class
  with its own skill tree; purchases persist separately from run saves.
- Added the progression menu, achievements page and new-run-only bonus
  application without changing old run checkpoints.
- Completed Phase 9 acceptance checks and started Phase 10.
- Kept biome color themes, cached stone visuals and ambient particles as
  presentation-only effects.
- Added visible keyboard focus and arrow-key navigation to all action menus;
  Enter/Space activate the focused choice and numeric/mouse selection remains.
- Reduced the supported window minimum to 800 × 720 and verified both maze and
  combat scenes render at that size.
- Completed Phase 10 acceptance checks and started Phase 11.
- Added a centralized audio manager that generates original ambient music and
  combat, chest-opening and boss-victory tones without external assets.
- Added persisted audio enable, music-volume and effects-volume settings and
  wired them into the settings screen.
- Made mixer startup failures visible and optional, allowing play to continue
  with no audio device or installed mixer.
- Completed Phase 11 acceptance checks and started Phase 12.
- Changed daily seeds to use the UTC calendar date for consistent challenges.
- Added a five-floor story run with chapter log entries, completion rewards and
  a permanent nightmare-mode unlock.
- Added an endless nightmare mode with higher effective encounter floors and
  denser monster populations; access unlocks after completing the story.
- Added a three-floor exploration mode with fewer monsters and more treasure.
- Extended active-run validation to preserve and resume every supported mode.
- Completed Phase 12 acceptance checks and started Phase 13.
- Added this roadmap and progress record.
- Added a zoomable, pannable generator viewport with cell coordinates, seed
  comparison, room markers and separate marker export.
- Added deterministic Prim generation and validated import of the historical
  hexadecimal maze format without changing its encoding.
- Added a generator preview smoke test at 800 × 720 and tested viewport cell
  hit-testing and room-marker serialization.
- Corrected Prim's initial frontier to use the entry cell, then verified
  connectivity, deterministic generation and the spanning-tree edge count.
- Completed Phase 13 acceptance checks and started the Phase 14 audit.
- Completed the Phase 14 regression, compatibility, performance and
  documentation checks.
- Extracted seeded campaign-floor generation and next-floor recovery into
  `gameplay/campaign.py`, shared by the Pygame run loop and integration tests.
- Replaced synthetic story snapshots with actual generated floors; the
  five-floor test resumes each checkpoint and verifies deterministic next-floor
  layouts, RNG state and recovery resources.
- Integrated the Pixel Dungeon, MinesCaves and CastleKingdom spritesets into
  biome floors and walls, player and monster actors, map markers, menu and
  combat scenes, chests and consumable icons.
- Regrouped the referenced sprites by role under `assets/cave/`,
  `assets/ennemies/`, `assets/players/`, `assets/items/` and `assets/ui/`;
  retained the supplied pack notes under `assets/credits/`.
- Added cached sprite-sheet frame extraction, nearest-neighbour scaling and
  texture tiling; verified all 61 configured sprite definitions and frame
  bounds against the supplied assets.
- Completed a follow-up player-experience audit:
  - Guaranteed a merchant event on every floor and excluded occupied entity
    cells before selecting its position, so monsters/treasures cannot erase it.
  - Added a shop marker to the discovered minimap and allowed stock browsing
    without credits; purchases remain balance-checked.
  - Moved the character sheet from `S` to `Tab`, keeping `S` for southward WASD
    movement, and restyled the sheet into readable, paginated sections.
  - Shortened occupied save-slot labels to avoid button overflow.
  - Prevented potion consumption at full health in exploration, inventory,
    normal/boss combat and terminal combat.
  - Bounded terminal consumable stock, corrected the treasure reward message,
    and ended terminal runs immediately when a treasure trap is fatal.
  - Corrected the terminal boss HUD to use the current maximum health.
- Refreshed the battle command area into four large orders: attack, items,
  class talent and tactics. Item/tactical choices now open focused submenus,
  with combat actions selected by mouse; number keys do not trigger battle
  commands.
- Fixed attack-menu click-through by opening primary commands on mouse
  release, so the opening click cannot also choose an attack; covered with a
  distinct open-then-select input sequence.
- Reworked the inventory into a sprite-backed 24-slot grid with dedicated
  armor/weapon targets, double-click equip/unequip, drag-to-equip and
  drag-to-reorder. Unequipped items retain their recorded stats and effects
  and cannot be dropped when the backpack is full.
- Reframed battle panels, health bars and command buttons in a restrained
  iron/bronze/blood palette; checked the layout and tactical click path at the
  800 × 720 minimum window size.

## Main implementation areas

- `a_maze_ing.py` and `main.py`: compatible application entry points.
- `maze_generator.py` and `ui/generator.py`: maze algorithms, legacy export
  parsing and the interactive generator.
- `gameplay/`, `dungeon/`, `entities/`, `inventory/`, `progression/` and
  `audio/`: extracted, tested game systems.
- `save_manager.py`: versioned persistence and legacy migration.
- `tests/test_maze.py`, `tests/test_balance.py`, `tests/test_campaign.py` and
  `tests/test_events.py`: regression, balance, campaign and narrative tests,
  split incrementally.
- `docs/`: roadmap, progress, architecture and changelog.

## Tests and checks

- All 140 unit tests passed, including five generated-floor checkpoint/resume
  transitions after deterministic boss victories, seeded balance scenarios,
  biome-specific floor and hidden-cache event epilogues, inventory
  grid/double-click/drag,
  equipment return and full-backpack cases, attack click-through, 800 × 720
  rendering, shop visibility, potion conservation and terminal combat cases.
- Flake8 and mypy passed for the changed simulation, event and application
  modules. Content validation passed for all biomes, classes, monsters,
  equipment and events.
- The seeded baseline report compares regular and boss encounters by class,
  mode, floor and quick/heavy strategy, reporting win rate, mean turns-to-kill
  for victories and post-armor damage received including overkill. The opt-in
  `--prepared` report adds active skills, seeded upgrades and equipment, and
  replenished consumables. In a 20-seed sample across 23 mode/floor pairs, six
  classes and two strategies (5,520 encounters per category), baseline win
  rates were 55.3% regular / 18.9% boss, while prepared rates were 98.9% /
  96.7%. Mean TTK for victories was 2.61 / 3.44 turns baseline and 1.38 /
  2.46 prepared; mean damage taken was 3.67 / 4.96 and 0.57 / 2.02,
  respectively. The prepared profile is optimistic: it resets to an estimated
  progressed build and floor supplies for each isolated encounter. Neither
  report simulates floor population, resource depletion or a full campaign,
  so these results motivate campaign-level calibration rather than a balance
  conclusion.
- Both `main.py` and the historical `a_maze_ing.py` generated and exported a
  valid maze from a temporary copy of the project configuration.
- The tracked `maze.txt` still matches the configured seed and legacy export.
- At 40 × 30 with seed 51854, both algorithms generated deterministic,
  connected spanning trees and round-tripped the historical export format;
  one local Python 3.14.3 run measured 0.008 seconds for DFS and 0.007 for
  Prim. This is a local observation, not a CI performance threshold.
- The CRLF-aware diff check passed.

## Known limitations

- Autosave offers action-by-action or floor checkpoints, not a configurable
  timer interval.
- Regular enemies use deterministic biome-specific telegraph intervals; biome
  bosses use data-driven intervals and distinct phase thresholds/bonuses.
  Further enemy tactics and status variety remain future work.
- Room geometry is represented by markers on existing junctions; maze cell
  topology is intentionally unchanged.
- Rare monsters currently grant bonus credits; their drop tables are not yet
  part of the inventory system.
- The current 24-slot backpack and dedicated armor/weapon slots are retained
  as the release inventory model; separate helmets, boots or accessories are
  intentionally deferred rather than implied by the RPG label.
- Merchants appear each floor and offer specialized, fixed-price stock. More
  services such as selling equipment and repairing gear remain future work.
- `core/game_state.py`, `core/settings.py` and several `saves/` helpers are
  implemented; other target-layout files remain empty placeholders, while
  application orchestration and several record validators remain in their
  compatible root modules.
- The main Pygame application remains a large entry module; campaign floor
  generation and recovery are extracted, but boss/scene orchestration should
  continue incrementally rather than risk a broad release-time rewrite.
- The `mazegen` wheel builds, but contains no art files. The Pixel Dungeon,
  Castle & Kingdom, and Mines & Caves packs have local license files permitting
  use in a larger game; the DarkFantasy_Free_Pack and class sprites have no
  accompanying license file in this checkout. Do not redistribute those assets
  until their terms are confirmed and wheel packaging is intentionally scoped.

## Release audit result

The release audit remains in progress. Affinity precedence, per-floor merchant
placement and cumulative first-hit wards are covered by regression tests.
Generated story floors now save and resume through deterministic transitions
after simulated boss victories, but an actual Pygame interruption at boss
completion is not yet covered.
The optional prepared balance profile is deliberately optimistic and not a
full-run estimate; its high win rates contrast with weak baseline boss results,
so progression needs calibration in a campaign model. Biome event epilogues
now add context, but repeated base descriptions remain. The wheel builds but
omits sprite assets; asset licensing and packaging, full-run integration
coverage, further AI diversity and incremental scene extraction remain open.
`core/` and `saves/` are documented incremental boundaries, while the
compatibility entry module still owns most orchestration.

## HUD, floor exits and Dark Fantasy assets

- Added a level/XP label and sprite-backed progress bar below vitality; the
  run's current XP remains visible over exploration and combat backgrounds.
- New floors select a reproducible exit based on run seed and floor number,
  avoid the entry and 42-pattern cells, and prefer a distant free cell.
  Restored runs continue using the exit stored in their save.
- Integrated Dark Fantasy panels, buttons, inventory frames, progress tracks,
  equipment and resource icons, plus abyss wall, altar and exit-door sprites.
- Added seeded, strictly increasing square floors (20 × 20 at floor 1 and
  50 × 50 at floor 10 by default), with persisted base dimensions.
- Made bosses optional to engage at the exit, added a congratulations
  interstitial after victory, and aligned map-event rewards with their text.
- Validation: all 127 `unittest` cases pass, including map revelations, floor
  sizing, save compatibility and victory-screen rendering.
