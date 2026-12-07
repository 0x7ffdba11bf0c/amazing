*This project has been created as part of the 42 curriculum by swaville and adugue.*
 
<div align="center">
 
# 🧩 A-Maze-ing
 
**A reproducible Python maze generator, an interactive terminal viewer, and a dark-fantasy roguelite built on top of it.**
 
![Python](https://img.shields.io/badge/python-3.10%2B-blue?logo=python&logoColor=white)
![Pygame CE](https://img.shields.io/badge/pygame--ce-adventure-green)
![Algorithms](https://img.shields.io/badge/algorithms-DFS%20%7C%20Prim-orange)
![Output](https://img.shields.io/badge/output-hexadecimal-lightgrey)
![42](https://img.shields.io/badge/school-42-black)
 
[Quick start](#-quick-start) · [Configuration](#-configuration) · [Output format](#-output-format) · [Library usage](#-use-as-a-library) · [Controls](#-controls) · [The game](#-the-adventure-game) · [Docs](#-documentation)
 
</div>
 
---
 
## 📖 Table of contents
 
1. [Description](#-description)
2. [Quick start](#-quick-start)
3. [Configuration](#-configuration)
4. [Algorithms](#-algorithms)
5. [Output format](#-output-format)
6. [Use as a library](#-use-as-a-library)
7. [Controls](#-controls)
8. [The adventure game](#-the-adventure-game)
9. [Tools and quality](#-tools-and-quality)
10. [Persistence and saves](#-persistence-and-saves)
11. [Documentation](#-documentation)
12. [Team and project management](#-team-and-project-management)
13. [Resources](#-resources)
 
---
 
## ✨ Description
 
**A-Maze-ing** generates mazes, writes them to a file, and lets you explore them.
 
| Layer | What it does |
|---|---|
| 🧠 **Generator** | Reusable `MazeGenerator` class (`maze_generator.py`): seeded, reproducible, DFS or Prim, perfect or looped. |
| 🖥️ **Terminal UI** | Interactive viewer: regenerate, show/animate the shortest path, rotate wall colors. |
| 🎮 **Pygame adventure** | Dark-fantasy roguelite on top of generated mazes: textured dungeons, fog of war, HUD, records, run journal. |
| 🛠️ **Maze editor** | Graphical generator: pan, zoom, seed comparison, room markers, import/export. |
 
Cached visual components live in `ui/components/`; `game_ui.py` is kept as a compatibility facade.
 
---
 
## 🚀 Quick start
 
**Requirements:** Python **3.10+**. Terminal mode has **no third-party runtime dependency**. The graphical adventure needs **Pygame CE** (it provides the `pygame` API).
 
```bash
make install          # install dependencies (Pygame CE)
make run              # launch with config.txt
```
 
| Command | Purpose |
|---|---|
| `make run` | Run the program |
| `python3 main.py config.txt` | Run with an explicit config file |
| `python3 a_maze_ing.py config.txt` | Legacy entry point (still supported) |
| `make test` | Run the test suite |
| `make lint` | Run the linters |
 
> 💡 **Tip:** the same seed always produces the same maze. Share a `SEED` to share a maze.
 
---
 
## ⚙️ Configuration
 
`config.txt` contains one `KEY=VALUE` pair per line. Lines starting with `#` are ignored.
 
| Key | Required | Meaning |
|---|:---:|---|
| `WIDTH` | ✅ | Number of cells horizontally |
| `HEIGHT` | ✅ | Number of cells vertically |
| `ENTRY` | ✅ | Entry coordinates, `x,y` |
| `EXIT` | ✅ | Exit coordinates, `x,y` |
| `OUTPUT_FILE` | ✅ | Output filename |
| `PERFECT` | ✅ | `True` = spanning-tree maze, `False` = looped mode |
| `SEED` | ➖ | Integer seed (default: `42`) |
| `NO_DEAD_ENDS` | ➖ | `True` attempts the no-dead-ends bonus (non-perfect mode only) |
 
**Example**
 
```text
# A 20x15 looped maze
WIDTH=20
HEIGHT=15
ENTRY=0,0
EXIT=19,14
OUTPUT_FILE=maze.txt
PERFECT=False
SEED=42
NO_DEAD_ENDS=False
```
 
---
 
## 🧮 Algorithms
 
| Algorithm | Notes |
|---|---|
| **Randomized DFS** (recursive backtracker) | Long, winding corridors |
| **Randomized Prim** | Shorter dead ends, more branching |
 
- **Perfect mode** (`PERFECT=True`): either algorithm yields a connected **spanning tree** over all traversable cells, so there is exactly one path between any two cells.
- **Non-perfect mode** (`PERFECT=False`): extra reciprocal openings create **cycles**.
- **No dead ends** (`NO_DEAD_ENDS=True`): adds further openings where the grid geometry allows it.
 
### The "42" pattern
 
A centered **42** is drawn with **fully closed cells**.
 
- Very small mazes omit the pattern.
- Some dimensions are incompatible, because the pattern would disconnect the remaining grid. Such configurations are **rejected**.
 
---
 
## 📄 Output format
 
Each maze row is a line of hexadecimal digits, **one digit per cell**. A set bit means the wall is **closed**.
 
| Bit | Value | Wall |
|:---:|:---:|:---:|
| 0 | `1` | North |
| 1 | `2` | East |
| 2 | `4` | South |
| 3 | `8` | West |
 
Example: `F` = all four walls closed (`1+2+4+8`), `A` = East and West closed (`2+8`).
 
After the grid, a blank line is followed by:
 
1. the **entry** coordinates,
2. the **exit** coordinates,
3. a **shortest path** encoded with `N`, `E`, `S`, `W`.
 
---
 
## 🧰 Use as a library
 
`maze_generator.py` contains the standalone `MazeGenerator` class.
 
```python
from maze_generator import MazeGenerator
 
grid, entry, exit_ = MazeGenerator.generate(
    20, 15, seed=42, perfect=True
)
solution = MazeGenerator.shortest_path(grid, entry, exit_)
```
 
### Build the wheel
 
```bash
python3 -m pip install build
python3 -m build --wheel
python3 -m pip install dist/mazegen-1.0.0-py3-none-any.whl
```
 
> ⚠️ **Known limitation:** the wheel contains the game code and content JSON but **not** the `assets/` directory. It is therefore **not** a complete sprite-backed game distribution. Run the graphical adventure **from the source checkout** until asset licensing and packaging are resolved.
 
---
 
## 🎛️ Controls
 
### Terminal menu
 
| Key | Action |
|:---:|---|
| `1` | Generate a new maze with the next seed |
| `2` | Show / hide the shortest path |
| `3` | Rotate wall colors |
| `4` | Animate the shortest path |
| `5` | Play the Pygame monster adventure |
| `6` | Quit |
 
### Graphical maze editor
 
| Key / mouse | Action |
|---|---|
| Arrow keys | Change dimensions |
| `T` | Edit the seed |
| `G` | Regenerate |
| `R` | Random seed |
| `A` | Switch DFS / Prim |
| `V` | Compare current seed with the next one |
| `Space` | Toggle the solution |
| `C` | Show coordinates |
| Right mouse (hold) | Pan |
| Wheel or `+` / `-` | Zoom |
| `O` | Toggle room marking (then click cells) |
| `S` | Export `generated_maze.txt` |
| `B` | Export `generated_maze.rooms.txt` |
| `I` | Prompt for an import path |
 
Imports of legacy hexadecimal exports are validated for dimensions, wall consistency, a valid solution and reachable entry/exit. The hexadecimal encoding is unchanged.
 
---
 
## 🗡️ The adventure game
 
A roguelite played on procedurally generated mazes. The in-game interface is in French.
 
### Game modes
 
| Mode | Description |
|---|---|
| ♾️ **Endless** | Roguelite with ever-growing floors |
| 📅 **Daily challenge** | Seed follows the **UTC** calendar date |
| 📖 **Story** | Five-floor campaign |
| 💀 **Nightmare** | Unlocked after completing the story once; stronger encounters, more monsters |
| 🧭 **Exploration** | Three floors, fewer monsters, extra treasure |
 
### Exploration controls
 
| Key | Action |
|---|---|
| `←` `↑` `↓` `→` or `W` `A` `S` `D` | Move (hold) |
| `Tab` | Character sheet: stats, XP, talents, upgrades, synergies, bonuses |
| `T` | Skill tree (spend skill points) |
| `I` | Inventory |
| `H` | Use a potion |
| `M` | Enlarge the explored map |
| `C` | Toggle high contrast |
| `Esc` | Pause menu (or close the enlarged map) |
 
The menus work with the mouse **or** the keyboard (arrows to focus, `Enter` / `Space` to activate). The window adapts down to **800 × 720**.
 
### Combat
 
Combat uses a classic JRPG command/status layout with dedicated enemy and player health bars. **Everything is done with large clickable buttons**; number keys do not trigger combat actions. `Esc` goes back from a submenu.
 
| Order | What it does |
|---|---|
| ⚔️ **ATTAQUE** | Opens four techniques (below) |
| 🎒 **OBJETS** | Potions and bombs |
| ✨ **TALENT** | Class active skill |
| 🧠 **TACTIQUE** | Escape / challenge, rest, guard |
 
| Technique | Energy |
|---|:---:|
| `FRAPPE RAPIDE` | 2 |
| `COUP PUISSANT` | 4 |
| `ONDE RUNIQUE` | 5 |
| `ESTOC CRITIQUE` | 7 |
 
- 🔋 Energy: **+2** after each turn, **+4 more** with `REPOS`. Use `REPOS` when energy is low.
- 👁️ Enemies **telegraph** their next move. The heavy-charge cadence varies by biome; bosses use their own data-driven cadence and phases.
- ☠️ Some hits **poison** you for two turns.
- 🛡️ **Armor** reduces incoming damage (minimum 1 per hit). `DEFENDRE` halves the next incoming hit.
- 🔥 **Affinities** (fire, nature, ice, shadow, …) modify damage on typed enemies. Priority: **immunity > strength > resistance**. Effective hits and criticals are called out.
- 🎯 Each class can unlock an active `COMPETENCE` via its matching skill-tree talent. It costs energy and may inflict a status, heal, or strengthen your guard.
- 🔊 Damage popups and distinct procedural sounds for hit, critical, heal, guard and victory.
 
### Classes
 
Five classes are available at the start, each with a distinct loadout. The selector previews the sprite and stats; the choice is saved with the run.
 
| Class | Starting edge |
|---|---|
| 🛡️ **Sentinelle** | Health and armor |
| ⚔️ **Duelliste** | Weapon |
| 🔮 **Arcaniste** | Health and potions |
| 🏹 **Ranger** | Extra bomb |
| ⚗️ **Alchimiste** | Extra potion |
| 🕯️ **Occultiste** | *Unlockable with shards*; own skill tree |
 
### Progression
 
- **Run XP** comes from monsters, chests and floor bosses. Thresholds grow nonlinearly.
- **Levels** grant skill points and more max health.
- **Level-up upgrades:** three distinct random choices; ranks combine into **conditional synergies** that affect attacks, skills, defense, healing and rewards for the run.
- **Permanent shards** (boss victories, achievements, completing the story): spend them in the progression menu for a permanent starting health / potion / bomb bonus, or to unlock the Occultiste. These live in a **separate versioned profile** and only affect **new** runs.
 
### Floors, biomes and bosses
 
- Floors start at **20 × 20** and grow strictly with depth: **50 × 50 at floor 10**, then keep growing in endless mode.
- Each **biome** has its own common monsters and boss. **Rare variants** appear from floor 4. Bosses change phase as their health falls.
- Biomes, junction rooms, secret caches and one-off narrative events are **seed-stable**. Resolved features stay resolved after resuming.
- **Boss gate:** you choose to fight or keep exploring; declining leaves the boss available. A short congratulatory scene follows a victory, before XP choices and the next floor.
- Monsters in discovered areas **wander** roughly once per second, even while you stand still.
 
### Events and secrets
 
- Cartographer fragments reveal the **route to the boss**; other map clues reveal **nearby rooms**.
- Restorative, scholarly and dangerous encounters grant matching supplies, experience or costs.
- Each event has a short biome-specific epilogue, including events found in hidden caches.
 
### Treasure, merchants and gear
 
<details>
<summary><b>Chests</b></summary>
 
- Supply, ancient and gilded chests have different reward profiles and grant floor-scaled XP.
- Chests open in a reward popup; you may open them now or leave them for later.
- Chests can also hold floor-tiered armor or weapons.
 
</details>
 
<details>
<summary><b>Merchants</b></summary>
 
- A merchant appears on **every floor**, marked by a coin on the map.
- A traveler offers three items: a potion, a bomb and a floor-tiered equipment piece (graphical runs).
- The shop can be browsed without credits. Prices are fixed for the visit, from **30% to 70%** of the opening balance (two-credit minimum pricing basis).
- Other merchants: **alchemist**, **blacksmith**, **mysterious merchant**, and from deeper floors a **rare-artifact dealer**. Their three-item stocks are specialized, with up to **two paid refreshes** per visit at increasing cost.
 
</details>
 
<details>
<summary><b>Equipment and inventory</b></summary>
 
- Rarity: **common**, **rare**, **epic**, appearing as floors advance.
- Better gear is **equipped automatically**; weaker drops show a comparison and are left alone.
- Armor reduces incoming combat damage; weapons add damage to each selected attack.
- Consumable stacks cap at **5**. Counts and equipment stats persist in saved runs.
- **Inventory:** 24-slot pixel-art grid, separate armor and weapon slots, sprite counters for potions, bombs and credits.
  - Drag gear to its matching slot to equip it, or double-click to equip / unequip.
  - Drag between backpack cells to reorder.
  - `E` equips the selected item, `D` discards it.
- Potions can be used outside combat; bombs are combat-only.
 
</details>
 
### 🗺️ Map
 
The minimap marks discovered walls, monsters, treasures, the entrance and the exit. `M` enlarges it.
 
### 🎵 Audio
 
Music and procedural sound effects can be adjusted or disabled **independently** in settings. To use your own soundtrack, put MP3 files directly in `audio/` and choose one under `PARAMETRES` → `MUSIQUE DE FOND`. The procedural loop remains the fallback.
 
---
 
## 🧪 Tools and quality
 
```bash
make validate-content   # validate the JSON content
make inspect-content    # list content identifiers
make balance            # combat / chest balance report
make test
make lint
```
 
### Balance report
 
Runs seeded regular-encounter samples across classes, modes, floors and quick/heavy strategies, plus equivalent boss samples. It reports **mean turns-to-kill** for victories and **post-armor damage received** (including overkill).
 
```bash
python3 -m tools.balance --seeds 100 --max-floor 10
python3 -m tools.balance --seeds 100 --max-floor 10 --prepared
```
 
`--prepared` adds progressed-build samples (unlocked class skills, seeded upgrades, floor-rolled equipment, replenished consumables). It is an **optimistic, isolated-encounter estimate**, not a full-campaign model and not a simulation of resource depletion between fights.
 
---
 
## 💾 Persistence and saves
 
| Data | Behavior |
|---|---|
| **Active run** | Versioned JSON, integrity check, atomic writes, one recovery backup. Old unversioned saves are migrated on a successful resume. |
| **Run slots** | **3** independent slots. Slot 1 uses the historical save path. Replacing an occupied slot requires confirmation. |
| **Autosave** | Setting: after every changed action (default) or at floor checkpoints. Leaving a run always checkpoints. |
| **Resume** | `CONTINUER` in the main menu. |
| **Preferences** | Versioned, stored separately. |
| **Profile and journal** | Versioned, checksummed, atomically written; old objects and history lists are migrated, with backup recovery for damaged records. |
| **Permanent progress** | Shards, achievements, class unlocks and starting bonuses use a separate versioned record and **never alter** active-run serialization. |
 
Treasure and combat events appear in the on-screen **journal**.
 
---
 
## 📚 Documentation
 
| Document | Content |
|---|---|
| [docs/ROADMAP.md](docs/ROADMAP.md) | Development phases |
| [docs/PROGRESS.md](docs/PROGRESS.md) | Current status and next task |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Module boundaries and compatibility contracts |
| [docs/CHANGELOG.md](docs/CHANGELOG.md) | Feature notes |
 
---
 
## 👥 Team and project management
 
> ✏️ **TODO:** replace the login placeholders at the top with the real team login(s), then fill in this section.
 
| Login | Role | Responsibilities |
|---|---|---|
| `<login1>` | _e.g. generator & algorithms_ | _…_ |
| `<login2>` | _e.g. UI & game_ | _…_ |
 
- **Planning:** _how work was split and scheduled_
- **Process:** _tools, reviews, meetings, git workflow_
- **What worked / what could be improved:** _…_
 
---
 
## 🔗 Resources
 
- [Python documentation](https://docs.python.org/3/)
- [`collections.deque`](https://docs.python.org/3/library/collections.html)
- [`random`](https://docs.python.org/3/library/random.html)
 
### 🤖 Use of AI
 
AI was used to assist with **code review, implementation planning and test design**. The submitted team has reviewed, understood and tested the code, and takes responsibility for all generated content.
 
