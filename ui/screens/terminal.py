"""Terminal adventure and maze presentation helpers."""

from __future__ import annotations

from maze_generator import MazeGenerator, Grid, Cell
from typing import Optional, TypedDict
import importlib
import random
import sys
import time


class LevelTheme(TypedDict):
    name: str
    accent: str
    wall: int
    monster: str
    boss: str


LEVEL_THEMES: tuple[LevelTheme, ...] = (
    {
        "name": "CRYPTES DE PIXEL",
        "accent": "36",
        "wall": 44,
        "monster": "Fantome 404",
        "boss": "ROITELET NULL",
    },
    {
        "name": "JARDIN DU NEANT",
        "accent": "32",
        "wall": 42,
        "monster": "Ronces Cycliques",
        "boss": "MATRICE VIVANTE",
    },
    {
        "name": "TRONE INFINI",
        "accent": "35",
        "wall": 45,
        "monster": "Dragon de Segfault",
        "boss": "ROI DU LABYRINTHE",
    },
)


def paint(code: int) -> str:
    """Return one ANSI-colored wall tile."""
    return f"\033[{code}m  \033[0m"


def render(grid: Grid, entry: Cell, exit_: Cell,
           pattern: set[Cell], wall_color: int,
           path: Optional[list[Cell]] = None,
           player: Optional[Cell] = None,
           monsters: Optional[set[Cell]] = None,
           treasures: Optional[set[Cell]] = None) -> str:
    """Render the maze as colored terminal tiles."""
    height, width = len(grid), len(grid[0])
    canvas = [["wall"] * (2 * width + 1) for _ in range(2 * height + 1)]

    for y in range(height):
        for x in range(width):
            cx, cy = 2 * x + 1, 2 * y + 1
            if (cx + cy) % 7 == 0:
                canvas[cy][cx] = "wall-light"
            if (x, y) in pattern:
                canvas[cy][cx] = "pattern"
                if (x + 1, y) in pattern:
                    canvas[cy][cx + 1] = "pattern"
                if (x, y + 1) in pattern:
                    canvas[cy + 1][cx] = "pattern"
                continue
            canvas[cy][cx] = "path"
            if not grid[y][x] & MazeGenerator.E:
                canvas[cy][cx + 1] = "path"
            if not grid[y][x] & MazeGenerator.S:
                canvas[cy + 1][cx] = "path"

    if path:
        for (x1, y1), (x2, y2) in zip(path, path[1:]):
            canvas[y1 + y2 + 1][x1 + x2 + 1] = "solution"
        for x, y in path:
            canvas[2 * y + 1][2 * x + 1] = "solution"

    canvas[2 * entry[1] + 1][2 * entry[0] + 1] = "entry"
    canvas[2 * exit_[1] + 1][2 * exit_[0] + 1] = "exit"

    for x, y in monsters or set():
        canvas[2 * y + 1][2 * x + 1] = "monster"
    for x, y in treasures or set():
        canvas[2 * y + 1][2 * x + 1] = "treasure"

    if player is not None:
        px, py = player
        canvas[py][px] = "player"

    tiles = {
        "wall": paint(wall_color),
        "wall-light": paint(100 if wall_color == 47 else wall_color + 1),
        "pattern": paint(100),
        "path": "  ",
        "solution": paint(43),
        "entry": paint(105),
        "exit": paint(41),
        "monster": "\033[1;97;45m M\033[0m",
        "treasure": "\033[1;30;103m $\033[0m",
        "player": "\033[1;97;41m @\033[0m",
    }
    return "\n".join("".join(tiles[tile] for tile in row) for row in canvas)


def animate_path(grid: Grid, entry: Cell, exit_: Cell,
                 pattern: set[Cell], wall_color: int) -> None:

    path = MazeGenerator.shortest_path(grid, entry, exit_)

    if not path:
        print("No path found!")
        return

    positions = []

    for i in range(len(path) - 1):
        x1, y1 = path[i]
        x2, y2 = path[i + 1]

        start = (2 * x1 + 1, 2 * y1 + 1)
        end = (2 * x2 + 1, 2 * y2 + 1)

        # Position intermédiaire dans le couloir
        middle = (
            (start[0] + end[0]) // 2,
            (start[1] + end[1]) // 2
        )

        positions.append(start)
        positions.append(middle)

    x, y = path[-1]
    positions.append((2 * x + 1, 2 * y + 1))

    for position in positions:
        print("\033[2J\033[H", end="")
        print(render(
            grid, entry, exit_, pattern,
            wall_color, path, position
        ))
        time.sleep(0.03)

    print("\nDestination reached!")


def can_move(grid: Grid, position: Cell, direction: str) -> bool:
    """Return whether a direction is open from the given cell."""
    x, y = position
    moves = {
        "N": (MazeGenerator.N, (0, -1)),
        "E": (MazeGenerator.E, (1, 0)),
        "S": (MazeGenerator.S, (0, 1)),
        "W": (MazeGenerator.W, (-1, 0)),
    }
    if direction not in moves:
        return False
    wall, (dx, dy) = moves[direction]
    nx, ny = x + dx, y + dy
    if not (0 <= ny < len(grid) and 0 <= nx < len(grid[0])):
        return False
    return not bool(grid[y][x] & wall)


def move_position(position: Cell, direction: str) -> Cell:
    """Return the neighboring cell for a valid movement direction."""
    dx, dy = {"N": (0, -1), "E": (1, 0),
              "S": (0, 1), "W": (-1, 0)}[direction]
    return position[0] + dx, position[1] + dy


def read_key(prompt: str = "") -> str:
    """Read one character from a terminal without requiring Enter."""
    if prompt:
        print(prompt, end="", flush=True)
    try:
        import msvcrt
        return msvcrt.getwch().lower()
    except ImportError:
        pass

    try:
        termios = importlib.import_module("termios")
        tty = importlib.import_module("tty")

        settings = termios.tcgetattr(sys.stdin)
        try:
            tty.setraw(sys.stdin.fileno())
            key = sys.stdin.read(1)
        finally:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
    except (AttributeError, OSError):
        return input().strip().upper()
    return key.lower()


def show_monster_art(name: str) -> None:
    """Display original ASCII art for an encounter."""
    print("\033[1;35m")
    print(r"""
        /\_/\
       ( o.o )  RENCONTRE
        > ^ <
       /|   |\
      """)
    print(f"  [{name}]\033[0m")


def show_treasure_art() -> None:
    """Display an original ASCII treasure chest."""
    print("\033[1;33m")
    print(r"""
        _____________________
       /|  .-~~~~~~~~-.    /|
      / | /  $ $ $ $  \  / |
     /  | \  $  !!  $ / |  \
    |   |  '----------'  |   |
    |   |  | *  ◆  * |  |   |
    |   |  |_________|  |   |
    |  /'---------------'\  |
     \|___________________|/
""")
    print("  COFFRE LEGENDARIUM\033[0m")


def show_shop(credits: int, inventory: dict[str, int],
              max_health: int) -> tuple[int, dict[str, int], int]:
    """Open the inter-level shop and return updated resources."""
    print("\n\033[1;93m╔════════════ MARCHAND TUNNEL ════════════╗")
    print("║  1. Potion       3 $  +3 PV            ║")
    print("║  2. Bombe runique 4 $  4 degats        ║")
    print("║  3. Armure pixel 5 $  +1 armure/PV max  ║")
    print("║  4. Relique chance 6 $  20% critique    ║")
    print("╚════════════════════════════════════════╝\033[0m")
    print(f"Credits: {credits} | Inventaire: "
          f"{inventory['potions']} potion(s), "
          f"{inventory['bombes']} bombe(s), "
          f"armure {inventory['armure']}, "
          f"relique {inventory['relique']}")

    choice = read_key("Acheter (1-4) ou Q: ")
    if choice == "1" and credits >= 3:
        if inventory["potions"] < 5:
            credits -= 3
            inventory["potions"] += 1
        else:
            print("Le stock de potions est deja plein.")
    elif choice == "2" and credits >= 4:
        if inventory["bombes"] < 5:
            credits -= 4
            inventory["bombes"] += 1
        else:
            print("Le stock de bombes est deja plein.")
    elif choice == "3" and credits >= 5:
        credits -= 5
        inventory["armure"] += 1
        max_health += 1
    elif choice == "4" and credits >= 6:
        credits -= 6
        inventory["relique"] = 1
    elif choice != "q":
        print("Achat impossible.")
    return credits, inventory, max_health


def show_level_art(level: int, name: str) -> None:
    """Display an original title card for a level."""
    print(f"\n\033[1;{LEVEL_THEMES[level - 1]['accent']}m")
    print("╔════════════════════════════════════╗")
    print(f"║  NIVEAU {level}: {name:<24}║")
    print("╚════════════════════════════════════╝\033[0m")


def show_victory() -> None:
    """Display the final victory screen."""
    print("\n" + r"""
              |>>>  COURAGEUX EXPLORATEUR  <<<|
                         /|_____|\
                        / |     | \
                       /__|__O__|__\
                          /|  |\\
                         /_|__|_\
                   VICTOIRE LEGENDAIRE!
              Tu as vaincu le Seigneur du Labyrinthe!

       .================================================.
       |       *   *       /\\_/\\       *   *          |
       |  *       \______/ ( o.o ) \______/       *     |
       |      *        (  > ^ <  )        *             |
       |================================================|
       |   TOUS LES SECRETS DU LABYRINTHE SONT TACIENS |
       '================================================'
""")


def play_adventure(grid: Grid, entry: Cell, exit_: Cell,
                   pattern: set[Cell], wall_color: int,
                   seed: int) -> None:
    """Run a small action-adventure in the generated maze."""
    height, width = len(grid), len(grid[0])
    available = {
        (x, y)
        for y in range(height)
        for x in range(width)
        if (x, y) not in pattern and (x, y) not in (entry, exit_)
    }
    rng = random.Random(seed * 7919)
    monster_count = min(len(available), max(5, min(8, len(available) // 12)))
    monsters = set(rng.sample(sorted(available), k=monster_count))
    available -= monsters
    treasure_count = min(len(available), max(4, min(6, len(available) // 20)))
    treasures = set(rng.sample(sorted(available), k=treasure_count))
    available -= treasures
    monster_names = (
        "Blob Dimensionnel",
        "Gardien de Pixel",
        "Araignee 404",
        "Spectre Algorithme",
        "Mimic Electronique",
        "Slime Hexadecimal",
        "Serpent de Boucle",
    )

    level = 1
    position = entry
    max_health = 5
    health = max_health
    credits = 0
    inventory = {"potions": 1, "bombes": 1, "armure": 0, "relique": 0}

    while True:
        theme = LEVEL_THEMES[level - 1]
        print("\033[2J\033[H", end="")
        level_wall = theme["wall"] if level > 1 else wall_color
        print(render(grid, entry, exit_, pattern, level_wall,
                     player=(2 * position[0] + 1, 2 * position[1] + 1),
                     monsters=monsters, treasures=treasures))
        show_level_art(level, theme["name"])
        hearts = "♥" * health + "♡" * (max_health - health)
        print(f"\n\033[1;{theme['accent']}m╔════════ AVENTURE ═══════╗\033[0m")
        print(f"\033[1;91m  PV {hearts}\033[0m  "
              f"\033[1;95m◆ {inventory['potions']}\033[0m  "
              f"\033[1;96m✹ {inventory['bombes']}\033[0m  "
              f"\033[1;93m$ {credits}\033[0m")
        print("\033[36m  M monstre   $ tresor   @ vous   ■ sortie\033[0m")
        print("\033[2m  WASD: bouger | Q: quitter | touches: 1-4\033[0m")

        if position == exit_:
            theme = LEVEL_THEMES[level - 1]
            print(f"\nVous avez atteint la salle de {theme['boss']}!")
            boss_health = 8 + level * 4
            print("\n\033[1;35m  ╔══════════════════════════╗")
            print(f"  ║ {theme['boss']:<24} ║")
            print("  ╚══════════════════════════╝\033[0m")
            print(r"""
               .-^^^^^^^^-.
             .'          '.
            /   (0)  (0)   \
           |       <>       |
           |      /  \      |
            \    /____\    /
             '._/|    |\_.'
                /      \
               /|  ||  |\
              /_|__||__|_\
""")
            while boss_health > 0 and health > 0:
                print(
                    f"\nBoss: {boss_health} PV  | "
                    f"Vous: {health}/{max_health} PV"
                )
                print("1. Frappe critique")
                print("2. Potion supreme")
                print("3. Defi mythique (2 credits)")
                action = read_key("Choix? ")

                if action == "1":
                    damage = 3 if rng.random() < 0.55 else 2
                    boss_health -= damage
                    print(f"\nVous frappez pour {damage} degats!")
                elif action == "2":
                    if inventory["potions"]:
                        if health >= max_health:
                            print("\nPV deja au maximum; potion conservee.")
                            continue
                        inventory["potions"] -= 1
                        health = max_health
                        boss_health -= 1
                        print("\nPotion supreme! PV au maximum!")
                    else:
                        print("\nVous n'avez plus de potion.")
                elif action == "3":
                    if credits >= 2:
                        credits -= 2
                        damage = 5 if rng.random() < 0.65 else 1
                        boss_health -= damage
                        print(f"\nDefi mythique: {damage} degats!")
                    else:
                        print("\nIl faut 2 credits pour ce defi.")
                else:
                    print("\nChoix invalide.")
                    continue

                if boss_health > 0:
                    damage = rng.randint(1, 3)
                    damage = max(1, damage - inventory["armure"])
                    health -= damage
                    print(f"Le boss contre-attaque: -{damage} PV")

            if health <= 0:
                print("\nLe Labyrinthe vous engloutit...")
                read_key("Appuyez sur une touche pour quitter.")
                return

            if level < 3:
                level += 1
                position = entry
                health = min(max_health, health + 2)
                inventory["potions"] = min(5, inventory["potions"] + 1)
                level_available = available - treasures
                monster_count = min(len(level_available), 6 + level)
                monsters = set(rng.sample(sorted(level_available),
                                          k=monster_count))
                level_available -= monsters
                treasure_count = min(len(level_available), 4 + level)
                treasures = set(rng.sample(sorted(level_available),
                                           k=treasure_count))
                print(f"\nNiveau {level} debloque: "
                      f"{LEVEL_THEMES[level - 1]['name']}")
                credits, inventory, max_health = show_shop(
                    credits, inventory, max_health
                )
                health = min(max_health, health)
                read_key("Appuyez sur une touche pour continuer.")
                continue

            show_victory()
            read_key("Appuyez sur une touche pour quitter.")
            return

        if position in monsters:
            monster = rng.choice(monster_names)
            if level == 2:
                monster = rng.choice(("Ronces Cycliques", "Chevalier Binaire",
                                      "Golem de Donnees"))
            elif level == 3:
                monster = rng.choice(("Dragon de Segfault", "Garde Corrompu",
                                      "Ombre du Kernel", "Hydre OpenGL",
                                      "Titan de Memoire"))
            show_monster_art(monster)
            monster_health = rng.choice((2, 3, 4))
            print(f"\nUn {monster} bloque le couloir! ({monster_health} PV)")
            while monster_health > 0 and health > 0:
                print("1. Attaque heroique")
                print("2. Utiliser une potion")
                print("3. Negocier avec des credits")
                print("4. Tentative de fuite inverse")
                print("5. Bomboclat runique" if inventory["bombes"] else
                      "5. Aucune bomboclat disponible")
                action = read_key("Choix? ")

                if action == "1":
                    chance = 0.75 + (0.20 * inventory["relique"])
                    damage = 2 if rng.random() < chance else 1
                    monster_health -= damage
                    print(f"Vous infligez {damage} degats.")
                elif action == "2":
                    if inventory["potions"]:
                        if health >= max_health:
                            print("PV deja au maximum; potion conservee.")
                            continue
                        inventory["potions"] -= 1
                        health = min(max_health, health + 3)
                        print("Potion du tonnerre: +3 PV!")
                    else:
                        print("Plus aucune potion...")
                elif action == "3":
                    if credits >= 2:
                        credits -= 2
                        monster_health = 0
                        print("Le monstre accepte vos credits et s'en va.")
                    else:
                        print(
                            "Il veut au moins 2 credits. "
                            "Votre negociateur est nul."
                        )
                elif action == "4":
                    if rng.random() < 0.55:
                        print("Vous vous echappez dans une brume violette.")
                        monsters.remove(position)
                        monster_health = 0
                    else:
                        print("La fuite echoue!")
                elif action == "5":
                    if inventory["bombes"]:
                        inventory["bombes"] -= 1
                        monster_health -= 4
                        print("Bombe runique: -4 PV au monstre!")
                    else:
                        print("Inventaire vide.")
                else:
                    print("Choix invalide.")
                    continue

                if monster_health > 0:
                    damage = rng.randint(1, 2)
                    damage = max(1, damage - inventory["armure"])
                    health -= damage
                    print(f"Le monstre contre-attaque: -{damage} PV")

            if health <= 0:
                print("\nVous devenez une statistique legendaire.")
                print("Partie terminee.")
                read_key("Appuyez sur une touche pour revenir au menu.")
                return
            if position not in monsters:
                continue
            monsters.remove(position)
            credits += rng.randint(2, 5)
            print("Monstre vaincu! Credits recuperes.")

        if position in treasures:
            show_treasure_art()
            print("\nUn coffre ancien murmure: 'OPEN, PEASANT?' ")
            print("1. Ouvrir normalement")
            print("2. Lui demander la permission")
            print("3. Le laisser tranquille")
            choice = read_key("Choix? ")
            if choice == "1":
                if rng.random() < 0.7:
                    credit_reward = rng.randint(3, 7)
                    credits += credit_reward
                    if inventory["potions"] < 5:
                        inventory["potions"] += 1
                        print(
                            f"Tresor: +{credit_reward} credits et +1 potion."
                        )
                    else:
                        print(
                            f"Trésor: +{credit_reward} credits; "
                            "stock de potions plein."
                        )
                else:
                    health -= 1
                    print("Le coffre mordait. -1 PV")
            elif choice == "2":
                if rng.random() < 0.5:
                    credits += 12
                    print("Le coffre est impressionne. +12 credits!")
                else:
                    if inventory["potions"] < 5:
                        inventory["potions"] += 1
                        print("Il accepte et vous donne une potion.")
                    else:
                        print("Il refuse: votre stock de potions est plein.")
            treasures.discard(position)

        if health <= 0:
            print("\nLe labyrinthe vous a vaincu.")
            print("Partie terminee.")
            read_key("Appuyez sur une touche pour revenir au menu.")
            return

        command = read_key("Direction: ").upper()
        directions = {"W": "N", "D": "E", "S": "S", "A": "W"}
        if command == "Q":
            return
        if command not in directions:
            continue
        command = directions[command]
        if not can_move(grid, position, command):
            continue
        position = move_position(position, command)
