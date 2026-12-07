# Architecture

## Entry points

- `main.py` is the canonical command-line entry point.
- `a_maze_ing.py` is the historical compatibility entry point and re-exports
  the legacy API; graphical run orchestration lives in
  `gameplay/run_session.py`.
- `maze_generator.py` provides reusable, seeded DFS and Prim maze generation,
  pathfinding, legacy export parsing and validation.
- `game_ui.py` is a compatibility facade for the shared Pygame renderer in
  `ui/components/`; screen flows live in `ui/screens/`.

## Game systems

- `gameplay/` contains class rules, combat, run progression, status effects,
  loot, game modes and deterministic campaign-floor generation/advancement.
- `content/` contains validated JSON registries; monster definitions load from
  `content/monsters.json` and biome boss definitions load from
  `content/bosses.json` through the shared registry.
- Armor and weapon display names load from `content/equipment.json`; rarity,
  slots and equipment instance behavior remain in `inventory/`.
- Biomes, playable/unlockable classes and rarity tiers load from
  `content/biomes.json`, `content/classes.json` and `content/rarities.json`.
- Skill trees load from `content/skills.json`; `tools/validate_content.py`
  validates all JSON-backed catalogs from one command.
- Combat techniques load from `content/attacks.json` and resolve through
  `gameplay/combat.py`; battle energy budgets/recovery are shared there while
  Pygame retains compatible attack-name/cost display.
- Dungeon event identities and accepted rewards load from
  `content/events.json`; placement and completion IDs remain deterministic.
- Chest identities, thresholds and reward ranges load from
  `content/chests.json`; floor scaling remains in `gameplay/loot.py`.
- `dungeon/` contains biome selection, deterministic floor overlays, rooms,
  secrets and narrative events.
- `entities/` contains monster and boss definitions.
- `inventory/` owns consumable stacks, equipment and rarity.
- `progression/` owns permanent progression and unlock validation.
- `audio/` provides generated audio and persisted audio settings.
- `core/app_services.py` owns application persistence paths and profile,
  settings, history and active-run services.
- `core/maze_config.py` owns configuration parsing and maze validation/export
  helpers.
- `core/settings.py` owns normalized application preference defaults and
  payload construction.
- `core/game_state.py` owns the typed graphical run snapshot used at
  checkpoint save and resume boundaries.
- `save_manager.py` remains the compatibility facade for active-run, profile,
  history and meta-progression persistence.
- `saves/` owns persistence constants, migration helpers, slot paths and atomic
  file helpers, checksummed envelope encoding, generic record loading and
  generic record backup/corrupt preservation.
  Record validation and compatibility wrappers are still being extracted
  incrementally. `gameplay/campaign.py` owns floor generation and the shared
  next-floor recovery transition; `gameplay/combat_scene.py` coordinates
  graphical combat.

The package boundaries are incremental. `core/game_state.py`,
`core/settings.py`, `core/app_services.py`, `core/maze_config.py` and
`core/events.py` are implemented; `core/constants.py` and `core/game.py` remain
placeholders. `save_manager.py` continues to preserve existing persistence
imports and behavior. The stateful graphical run loop remains a large,
dedicated module in `gameplay/run_session.py` and is the next seam for a
behavior-preserving extraction into smaller transitions.

## UI design system

`ui/themes.py` is the canonical source for interface colors, surface materials,
spacing, typography, borders, shadows, overlays and interaction timing.
`ui/components/` provides the shared Pygame drawing primitives built from
those tokens. `ui/screens/` composes them into battle, maze, menu, popup,
generator and terminal screens.

Every new UI component must use the centralized design tokens and shared
components. Local styling may compose those tokens for layout, but must not
introduce independent colors, fonts, materials or interaction states that
conflict with the dark-fantasy system. When a component needs a new visual
value, add it to `ui/themes.py` first. Preserve existing information,
interactions, keyboard shortcuts and accessibility while changing presentation.

## Compatibility boundaries

- The maze export remains hexadecimal wall bits per row, followed by a blank
  line, entry, exit and `N/E/S/W` shortest-path text. Room markers export to a
  separate file.
- `a_maze_ing.py` remains callable with its historical configuration-file
  argument; `main.py` forwards to it.
- Existing unversioned run saves are migrated on successful load. Versioned
  checkpoints use integrity checks, atomic writes and backup recovery.
- New game systems are layered onto existing run state; old saves receive
  validated defaults for fields they do not contain.

## Validation

The regression suite is `python -m unittest discover -s tests -v`. Static
checks use Flake8 and mypy as configured in the project `Makefile`. The tests
cover deterministic generation, export/import, save migrations, core game
rules and minimum-size Pygame rendering.