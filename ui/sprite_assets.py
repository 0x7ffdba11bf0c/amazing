"""Sprite catalog and cached pixel-art rendering helpers."""

import importlib
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from typing import Any


pygame: Any = None
try:
    pygame = importlib.import_module("pygame")
except ImportError:
    pass


ASSET_ROOT = Path(__file__).resolve().parents[1] / "assets"
CAVE_ROOT = ASSET_ROOT / "cave"
ENEMY_ROOT = ASSET_ROOT / "ennemies"
PLAYER_ROOT = ASSET_ROOT / "players"
ITEM_ROOT = ASSET_ROOT / "items"
UI_ROOT = ASSET_ROOT / "ui"


@dataclass(frozen=True)
class SpriteSpec:
    path: Path
    frame_width: int = 16
    frame_height: int = 16
    frames: int = 1
    row: int = 0


def _pixel(category: str, filename: str) -> Path:
    if category in ("floors", "walls"):
        return CAVE_ROOT / category / "pixel_dungeon" / filename
    if category == "chests":
        return ITEM_ROOT / category / filename
    if category == "doors":
        return CAVE_ROOT / category / filename
    raise ValueError(f"Unknown pixel dungeon sprite category: {category}")


def _mines(*parts: str) -> Path:
    if parts[0] == "01_Cave_Terrain":
        return CAVE_ROOT / "floors" / "mines_caves" / parts[-1]
    if parts[0] == "03_Depth_Biomes":
        return CAVE_ROOT / "floors" / "mines_caves" / parts[1] / parts[-1]
    if parts[0] == "10_Cave_Creatures":
        return ENEMY_ROOT.joinpath("mines_caves", *parts[1:])
    if parts[0] == "11_Light_Atmosphere":
        if parts[1] == "Atmosphere":
            return CAVE_ROOT / "atmosphere" / parts[-1]
        if parts[1] == "Light_Sources":
            return CAVE_ROOT / "lighting" / parts[-1]
        raise ValueError(
            f"Unknown cave atmosphere sprite category: {parts[1]}"
        )
    raise ValueError(f"Unknown mines and caves sprite category: {parts[0]}")


def _castle(*parts: str) -> Path:
    if parts[0] == "02_Towers_Gatehouse":
        return CAVE_ROOT / "structures" / "gatehouse" / parts[-1]
    if parts[0] == "04_Castle_Interiors":
        if parts[1] == "Floors":
            category = "floors"
        elif parts[1] == "Walls":
            category = "walls"
        else:
            raise ValueError(
                f"Unknown castle interior sprite category: {parts[1]}"
            )
        return CAVE_ROOT.joinpath(category, "castle", *parts[2:])
    if parts[0] == "11_Pack11_Kingdom_Layers":
        return PLAYER_ROOT / "npcs" / parts[-1]
    raise ValueError(f"Unknown castle sprite category: {parts[0]}")


def _fantasy(*parts: str) -> Path:
    if parts[0] == "UI":
        return UI_ROOT.joinpath(*parts[1:])
    if parts[0] == "FunctionIcons":
        if parts[1] == "Equipment":
            return ITEM_ROOT / "equipment" / parts[-1]
        if parts[1] == "Items&Resources":
            return ITEM_ROOT / "resources" / parts[-1]
        raise ValueError(f"Unknown function icon sprite category: {parts[1]}")
    if parts[0] == "SceneObjects":
        return ITEM_ROOT / "events" / parts[-1]
    if parts[0] == "Tiles":
        return CAVE_ROOT / "tiles" / parts[-1]
    raise ValueError(f"Unknown fantasy sprite category: {parts[0]}")


def _static(
        path: Path, width: int = 16, height: int = 16,
        frames: int = 1, row: int = 0) -> SpriteSpec:
    return SpriteSpec(path, width, height, frames, row)


def _strip(
        path: Path, width: int = 16, height: int = 16,
        frames: int = 4) -> SpriteSpec:
    return SpriteSpec(path, width, height, frames)


PIXEL_MONSTERS = ENEMY_ROOT / "pixel_dungeon"
PIXEL_PROPS = PIXEL_MONSTERS

DARK_PANEL = _static(_fantasy("UI", "Panel1.png"), 64, 64)
DARK_BUTTON = _static(_fantasy("UI", "Button1.png"), 48, 20)
DARK_SLOT_FRAME = _static(_fantasy("UI", "Frame1.png"), 48, 48)
DARK_PROGRESS_TRACK = _static(
    _fantasy("UI", "ProgressTrack.png"), 48, 12
)
DARK_PROGRESS_FILL = _static(
    _fantasy("UI", "ProgressBar.png"), 42, 6
)

DARK_ARMOR = _static(
    _fantasy("FunctionIcons", "Equipment", "BroadBreastplate.png"), 32, 32
)
DARK_HELMET = _static(
    _fantasy("FunctionIcons", "Equipment", "EnclosedHelmet.png"), 32, 32
)
DARK_MASK = _static(
    _fantasy("FunctionIcons", "Equipment", "InscribedMask.png"), 32, 32
)
DARK_BOOTS = _static(
    _fantasy("FunctionIcons", "Equipment", "HeavyBoots.png"), 32, 32
)
DARK_GREAVES = _static(
    _fantasy("FunctionIcons", "Equipment", "BroadGreaves.png"), 32, 32
)
DARK_GAUNTLETS = _static(
    _fantasy("FunctionIcons", "Equipment", "BoneScaleGauntlets.png"),
    32, 32,
)
DARK_SHIELD = _static(
    _fantasy("FunctionIcons", "Equipment", "RoundShield.png"), 32, 32
)
DARK_CLOAK = _static(
    _fantasy("FunctionIcons", "Equipment", "RaggedCloak.png"), 32, 32
)
DARK_RING = _static(
    _fantasy("FunctionIcons", "Equipment", "GemstoneRing.png"), 32, 32
)
DARK_AMULET = _static(
    _fantasy("FunctionIcons", "Equipment", "SealedAmulet.png"), 32, 32
)
DARK_BRACER = _static(
    _fantasy("FunctionIcons", "Equipment", "ThornWristband.png"), 32, 32
)
DARK_PAULDRON = _static(
    _fantasy("FunctionIcons", "Equipment", "ChainPauldron.png"), 32, 32
)
DARK_BELT = _static(
    _fantasy("FunctionIcons", "Equipment", "SquareBuckleBelt.png"),
    32, 32,
)
DARK_DAGGER = _static(
    _fantasy("FunctionIcons", "Equipment", "RingedDagger.png"), 32, 32
)
DARK_SWORD = _static(
    _fantasy("FunctionIcons", "Equipment", "Broadsword.png"), 32, 32
)
DARK_GREATSWORD = _static(
    _fantasy(
        "FunctionIcons", "Equipment", "DoubleEdgedGreatsword.png"
    ),
    32, 32,
)
DARK_SPEAR = _static(
    _fantasy("FunctionIcons", "Equipment", "BroadSpear.png"), 32, 32
)
DARK_HALBERD = _static(
    _fantasy("FunctionIcons", "Equipment", "BroadHalberd.png"), 32, 32
)
DARK_AXE = _static(
    _fantasy("FunctionIcons", "Equipment", "BarbedAxe.png"), 32, 32
)
DARK_MACE = _static(
    _fantasy("FunctionIcons", "Equipment", "ChainedMace.png"), 32, 32
)
DARK_CLUB = _static(
    _fantasy("FunctionIcons", "Equipment", "SpikedClub.png"), 32, 32
)
DARK_RUNIC_SIGIL = _static(
    _fantasy("FunctionIcons", "Items&Resources", "RitualScroll.png"),
    32, 32,
)
DARK_WARHAMMER = _static(
    _fantasy("FunctionIcons", "Equipment", "SpikedWarhammer.png"),
    32, 32,
)
DARK_SCYTHE = _static(
    _fantasy("FunctionIcons", "Equipment", "CrescentScythe.png"), 32, 32
)
DARK_STAFF = _static(
    _fantasy("FunctionIcons", "Equipment", "FacetedStaff.png"), 32, 32
)
DARK_BOW = _static(
    _fantasy("FunctionIcons", "Equipment", "Shortbow.png"), 32, 32
)
DARK_CROSSBOW = _static(
    _fantasy("FunctionIcons", "Equipment", "HeavyCrossbow.png"), 32, 32
)

DARK_HEALTH_POTION = _static(
    _fantasy("FunctionIcons", "Items&Resources", "HealthPotion.png"),
    32, 32,
)
DARK_BOMB = _static(
    _fantasy("FunctionIcons", "Items&Resources", "BurningOilFlask.png"),
    32, 32,
)
DARK_COIN = _static(
    _fantasy("FunctionIcons", "Items&Resources", "OldKingGoldCoin.png"),
    32, 32,
)
DARK_KEY = _static(
    _fantasy("FunctionIcons", "Items&Resources", "AncientTombKey.png"),
    32, 32,
)
DARK_EXIT = _static(
    _fantasy(
        "SceneObjects", "AlchemyForbidden",
        "LM_demon_bone_door_64x64.png"
    ),
    64, 64,
)
DARK_ALTAR = _static(
    _fantasy(
        "SceneObjects", "AlchemyForbidden",
        "LM_forbidden_seal_altar_64x64.png"
    ),
    64, 64,
)
EVENT_ALTAR = _static(
    _fantasy(
        "SceneObjects", "AlchemyForbidden",
        "L_forbidden_seal_altar_96x96.png"
    ),
    96, 96,
)
EVENT_BLOOD_ALTAR = _static(
    _fantasy(
        "SceneObjects", "AlchemyForbidden",
        "L_blood_trough_altar_96x96.png"
    ),
    96, 96,
)
EVENT_FORBIDDEN_TOME = _static(
    _fantasy(
        "SceneObjects", "AlchemyForbidden",
        "M_floating_forbidden_tome_64x64.png"
    ),
    64, 64,
)
EVENT_OFFERING_TABLE = _static(
    _fantasy(
        "SceneObjects", "AlchemyForbidden",
        "M_ritual_offering_table_64x64.png"
    ),
    64, 64,
)
EVENT_DIVINING_ORB = _static(
    _fantasy(
        "SceneObjects", "AlchemyForbidden",
        "S_obsidian_divining_orb_32x32.png"
    ),
    32, 32,
)
EVENT_RITUAL_BELL = _static(
    _fantasy(
        "SceneObjects", "AlchemyForbidden",
        "S_ritual_bell_32x32.png"
    ),
    32, 32,
)
EVENT_MERCHANT = _strip(
    _castle(
        "11_Pack11_Kingdom_Layers", "Example_Heroes",
        "hero_merchant_kingdom.png"
    ),
    32, 32, 4,
)

RAT = _static(PIXEL_MONSTERS / "rat_1.png")
SKELETON = _static(PIXEL_MONSTERS / "skeleton.png")
ZOMBIE = _static(PIXEL_MONSTERS / "zombie.png")
GHOST = _static(PIXEL_MONSTERS / "ghost_1.png")
MIMIC = _static(PIXEL_MONSTERS / "mimic.png")
BAT = _static(PIXEL_MONSTERS / "bat_1.png")
STONE_GOLEM = _static(PIXEL_MONSTERS / "stone_golem.png")
SPIDER = _static(PIXEL_MONSTERS / "spider_1.png")
SLIME_GREEN = _static(PIXEL_MONSTERS / "slime_green_1.png")
SLIME_RED = _static(PIXEL_MONSTERS / "slime_red_1.png")
GARGOYLE = _static(PIXEL_PROPS / "statue_gargoyle.png")

CHEST_CLOSED = _static(_pixel("chests", "chest_closed.png"))
CHEST_IRON = _static(_pixel("chests", "chest_iron_closed.png"))
CHEST_OPEN = _static(_pixel("chests", "chest_open.png"))
STAIRS_UP = _static(_pixel("doors", "stairs_up.png"))
STAIRS_DOWN = DARK_EXIT
POTION = DARK_HEALTH_POTION
BOMB = DARK_BOMB
COIN = DARK_COIN
RING = DARK_RING
SWORD = DARK_SWORD
KEY = DARK_KEY
ALTAR = DARK_ALTAR
GATEHOUSE = _static(
    _castle(
        "02_Towers_Gatehouse", "Gatehouse", "gatehouse_light_80x64.png"
    ),
    80, 64,
)
WALL_TORCH = _strip(
    _mines(
        "11_Light_Atmosphere", "Light_Sources", "sconce_18x18_6f.png"
    ),
    18, 18, 6,
)
DUST_MOTES = _strip(
    _mines(
        "11_Light_Atmosphere", "Atmosphere", "dust_motes_16x16_6f.png"
    ),
    16, 16, 6,
)
CAVE_FOG = _strip(
    _mines(
        "11_Light_Atmosphere", "Atmosphere", "cave_fog_32x16_4f.png"
    ),
    32, 16, 4,
)
DUNGEON_EVENT_SPRITES: dict[str, SpriteSpec] = {
    "echo": CAVE_FOG,
    "shrine": EVENT_ALTAR,
    "traveler": EVENT_MERCHANT,
    "01": WALL_TORCH,
    "02": DARK_RUNIC_SIGIL,
    "03": EVENT_RITUAL_BELL,
    "04": DARK_MASK,
    "05": EVENT_OFFERING_TABLE,
    "06": EVENT_DIVINING_ORB,
    "07": DARK_KEY,
    "08": EVENT_FORBIDDEN_TOME,
    "09": EVENT_BLOOD_ALTAR,
    "10": CAVE_FOG,
}

CAVE_BAT = _strip(
    _mines(
        "10_Cave_Creatures", "Bats", "bat_long_eared_fly_18x18_4f.png"
    ),
    18, 18,
)
CAVE_SPIDER = _strip(
    _mines(
        "10_Cave_Creatures", "Spider", "cave_spider_walk_down_16x16_4f.png"
    )
)
CRYSTAL_BEETLE = _strip(
    _mines(
        "10_Cave_Creatures", "Crystal_Beetle",
        "crystal_beetle_walk_down_16x16_4f.png"
    )
)
GLOW_WORM = _strip(
    _mines(
        "10_Cave_Creatures", "Glow_Worms", "glow_worm_crawl_16x16_4f.png"
    )
)
LAVA_SALAMANDER = _strip(
    _mines(
        "10_Cave_Creatures", "Lava_Salamander",
        "lava_salamander_walk_34x18_4f.png"
    ),
    34, 18,
)
MAGMA_SLIME = _strip(
    _mines(
        "10_Cave_Creatures", "Slimes", "magma_slime_bounce_18x18_4f.png"
    ),
    18, 18,
)
MUSHROOM = _strip(
    _mines(
        "10_Cave_Creatures", "Mushroom_Critter",
        "mushroom_critter_hop_16x16_4f.png"
    )
)
ORE_SNAIL = _strip(
    _mines(
        "10_Cave_Creatures", "Ore_Snail", "ore_snail_crawl_18x18_4f.png"
    ),
    18, 18,
)
PEBBLE_GOLEM = _strip(
    _mines(
        "10_Cave_Creatures", "Pebble_Golem",
        "pebble_golem_walk_down_16x16_4f.png"
    )
)


BIOME_FLOORS: dict[str, tuple[SpriteSpec, ...]] = {
    "catacombs": (
        _static(_pixel("floors", "floor_crypt_1.png")),
        _static(_pixel("floors", "floor_crypt_2.png")),
        _static(_castle(
            "04_Castle_Interiors", "Floors", "interior_floor_tiles_16x16.png"
        ), frames=2, row=0),
        _static(_castle(
            "04_Castle_Interiors", "Floors", "interior_floor_tiles_16x16.png"
        ), frames=2, row=1),
    ),
    "blackwood": (
        _static(_pixel("floors", "floor_wood_1.png")),
        _static(_pixel("floors", "floor_wood_2.png")),
        _static(_mines(
            "01_Cave_Terrain", "Floors", "cave_floor_tiles_16x16.png"
        ), frames=6),
        _static(_mines(
            "01_Cave_Terrain", "Floors", "cave_floor_tiles_16x16.png"
        ), frames=6, row=1),
    ),
    "ashlands": (
        _static(_pixel("floors", "floor_obsidian_1.png")),
        _static(_pixel("floors", "floor_sandstone_1.png")),
        _static(_mines(
            "03_Depth_Biomes", "6_Magma_Depths",
            "magma_floor_variants_16x16.png"
        ), frames=3),
        _static(_mines(
            "03_Depth_Biomes", "6_Magma_Depths",
            "magma_floor_variants_16x16.png"
        ), frames=3, row=0),
    ),
    "frostcrypt": (
        _static(_pixel("floors", "floor_ice_1.png")),
        _static(_pixel("floors", "floor_ice_2.png")),
        _static(_mines(
            "03_Depth_Biomes", "4_Frozen_Cave",
            "frozen_floor_variants_16x16.png"
        ), frames=3),
        _static(_mines(
            "03_Depth_Biomes", "4_Frozen_Cave",
            "frozen_floor_variants_16x16.png"
        ), frames=3, row=0),
    ),
    "abyss": (
        _static(_pixel("floors", "floor_obsidian_1.png")),
        _static(_pixel("floors", "floor_obsidian_2.png")),
        _static(_mines(
            "03_Depth_Biomes", "7_Ancient_Ruins_Abyss",
            "ruins_floor_variants_16x16.png"
        ), frames=3),
    ),
    "glasswake": (
        _static(_pixel("floors", "floor_ice_2.png")),
        _static(_pixel("floors", "floor_obsidian_2.png")),
        _static(_pixel("floors", "floor_cracked.png")),
    ),
}

BIOME_WALLS: dict[str, SpriteSpec] = {
    "catacombs": _static(_pixel("walls", "wall_crypt_face.png")),
    "blackwood": _strip(_castle(
        "04_Castle_Interiors", "Walls", "castle_stone",
        "castle_stone_wall_faces_16x32.png"
    ), 16, 32, 3),
    "ashlands": _static(_pixel("walls", "wall_sandstone_face.png")),
    "frostcrypt": _static(_pixel("walls", "wall_ice_face.png")),
    "abyss": _static(
        _fantasy("Tiles", "map_16x16.png"), 16, 16
    ),
    "glasswake": _static(_pixel("walls", "wall_ice_face.png")),
}

MAP_MONSTERS: dict[str, tuple[SpriteSpec, ...]] = {
    "catacombs": (RAT, SKELETON, ZOMBIE, GARGOYLE, GLOW_WORM),
    "blackwood": (CAVE_SPIDER, MUSHROOM, CAVE_BAT, GLOW_WORM, ORE_SNAIL),
    "ashlands": (LAVA_SALAMANDER, MAGMA_SLIME, PEBBLE_GOLEM, BAT, GHOST),
    "frostcrypt": (
        GHOST, CRYSTAL_BEETLE, PEBBLE_GOLEM, GLOW_WORM, SKELETON
    ),
    "abyss": (MIMIC, GHOST, CAVE_SPIDER, CRYSTAL_BEETLE, SLIME_RED),
    "glasswake": (
        CRYSTAL_BEETLE, GLOW_WORM, GHOST, CAVE_BAT, MIMIC
    ),
}

PLAYER_SPRITES: dict[str, SpriteSpec] = {}
for class_key, width, height in (
        ("sentinelle", 153, 183),
        ("duelliste", 127, 178),
        ("arcaniste", 169, 182),
        ("ranger", 144, 182),
        ("alchimiste", 137, 178),
        ("occultiste", 145, 187)):
    PLAYER_SPRITES[class_key] = _static(
        PLAYER_ROOT / "classes" / f"{class_key}.png", width, height
    )

BOSS_BAT = _strip(
    ENEMY_ROOT / "bosses" / "Bat-IdleFly.png",
    64, 64, 9,
)


def floor_sprite(biome: str, variant: int) -> SpriteSpec:
    """Choose a deterministic biome floor texture."""
    choices = BIOME_FLOORS.get(biome, BIOME_FLOORS["catacombs"])
    return choices[variant % len(choices)]


def wall_sprite(biome: str) -> SpriteSpec:
    """Choose the wall texture for a biome."""
    return BIOME_WALLS.get(biome, BIOME_WALLS["catacombs"])


def map_monster_sprite(biome: str, x: int, y: int) -> SpriteSpec:
    """Select a stable creature sprite for an unengaged map marker."""
    choices = MAP_MONSTERS.get(biome, MAP_MONSTERS["catacombs"])
    return choices[(x * 7 + y * 11) % len(choices)]


def equipment_sprite(slot: str, name: str = "") -> SpriteSpec:
    """Resolve equipment names to the closest Dark Fantasy icon."""
    normalized = name.casefold()
    if slot == "armor":
        if any(word in normalized for word in ("casque", "helmet")):
            return DARK_HELMET
        if any(word in normalized for word in ("masque", "mask")):
            return DARK_MASK
        if any(word in normalized for word in ("botte", "boot")):
            return DARK_BOOTS
        if any(word in normalized for word in ("greave", "jambiere")):
            return DARK_GREAVES
        if any(word in normalized for word in ("gant", "gauntlet")):
            return DARK_GAUNTLETS
        if any(word in normalized for word in ("bouclier", "shield")):
            return DARK_SHIELD
        if any(word in normalized for word in ("cape", "cloak")):
            return DARK_CLOAK
        if any(word in normalized for word in ("anneau", "ring")):
            return DARK_RING
        if any(word in normalized for word in ("amulette", "amulet")):
            return DARK_AMULET
        if any(word in normalized for word in ("bracelet", "bracer")):
            return DARK_BRACER
        if any(word in normalized for word in ("pauldron", "epaule")):
            return DARK_PAULDRON
        if any(word in normalized for word in ("ceinture", "belt")):
            return DARK_BELT
        return DARK_ARMOR
    if any(word in normalized for word in ("dague", "dagger")):
        return DARK_DAGGER
    if any(word in normalized for word in ("hallebarde", "halberd")):
        return DARK_HALBERD
    if any(word in normalized for word in ("lance", "spear")):
        return DARK_SPEAR
    if any(word in normalized for word in ("arbalete", "crossbow")):
        return DARK_CROSSBOW
    if any(word in normalized for word in ("arc", "bow")):
        return DARK_BOW
    if any(word in normalized for word in ("baton", "staff", "sceptre")):
        return DARK_STAFF
    if any(word in normalized for word in ("hache", "axe")):
        return DARK_AXE
    if any(word in normalized for word in ("faux", "scythe")):
        return DARK_SCYTHE
    if any(word in normalized for word in ("marteau", "warhammer")):
        return DARK_WARHAMMER
    if any(word in normalized for word in ("masse", "mace")):
        return DARK_MACE
    if any(word in normalized for word in ("gourdin", "club")):
        return DARK_CLUB
    if any(word in normalized for word in ("greatsword", "grand espadon")):
        return DARK_GREATSWORD
    return DARK_SWORD


def monster_sprite(name: str, biome: str = "catacombs") -> SpriteSpec:
    """Resolve encounter and boss names to the closest supplied sprite."""
    normalized = name.casefold()
    if "mimic" in normalized or "mimique" in normalized:
        return MIMIC
    if "rat" in normalized:
        return RAT
    if "squelette" in normalized or "skeleton" in normalized:
        return SKELETON
    if "gargouille" in normalized or "gargoyle" in normalized:
        return GARGOYLE
    if "ghoul" in normalized or "zombie" in normalized:
        return ZOMBIE
    if "ver" in normalized or "larve" in normalized or "worm" in normalized:
        return GLOW_WORM
    if "limier" in normalized or "spider" in normalized:
        return CAVE_SPIDER
    if ("dryade" in normalized or "racines" in normalized
            or normalized.endswith(" ent")):
        return MUSHROOM
    if "corbeau" in normalized or "chouette" in normalized:
        return CAVE_BAT
    if "sangsue" in normalized or "serpent" in normalized:
        return ORE_SNAIL
    if "salamandre" in normalized:
        return LAVA_SALAMANDER
    if "scorpion" in normalized or "araignee" in normalized:
        return SPIDER
    if "golem" in normalized or "geant" in normalized or "ours" in normalized:
        return PEBBLE_GOLEM
    if "charognard" in normalized:
        return CAVE_BAT
    if "cult" in normalized or "mage" in normalized:
        return PLAYER_SPRITES["arcaniste"]
    if ("spectre" in normalized or "liche" in normalized
            or "horreur" in normalized):
        return GHOST
    if "djinn" in normalized or "demon" in normalized:
        return GHOST
    if "slime" in normalized or "gel" in normalized:
        return MAGMA_SLIME if biome == "ashlands" else SLIME_GREEN
    choices = MAP_MONSTERS.get(biome, MAP_MONSTERS["catacombs"])
    index = sum(ord(character) for character in normalized) % len(choices)
    return choices[index]


def player_sprite(class_key: str) -> SpriteSpec:
    """Return a supplied character sheet, with a robust default."""
    return PLAYER_SPRITES.get(class_key, PLAYER_SPRITES["sentinelle"])


class SpriteLibrary:
    """Load, crop, scale and tile source art without redrawing its pixels."""

    def __init__(self) -> None:
        self._images: dict[Path, Any] = {}
        self._frames: OrderedDict[tuple[Path, int, int], Any] = (
            OrderedDict()
        )
        self._scaled: OrderedDict[
            tuple[Path, int, int, int, int, tuple[int, int]], Any
        ] = OrderedDict()
        self._tiled: OrderedDict[
            tuple[Path, int, int, int, tuple[int, int], tuple[int, int]], Any
        ] = OrderedDict()

    def _image(self, path: Path) -> Any:
        if pygame is None:
            raise RuntimeError("Pygame is required to load sprites")
        image = self._images.get(path)
        if image is None:
            if not path.is_file():
                raise FileNotFoundError(f"Sprite asset is missing: {path}")
            image = pygame.image.load(str(path))
            self._images[path] = image
        return image

    def frame(self, sprite: SpriteSpec, index: int = 0) -> Any:
        """Return a cached frame from a horizontal or directional sheet."""
        frame_index = index % sprite.frames
        key = (sprite.path, frame_index, sprite.row)
        cached = self._frames.get(key)
        if cached is not None:
            self._frames.move_to_end(key)
            return cached
        image = self._image(sprite.path)
        rect = pygame.Rect(
            frame_index * sprite.frame_width,
            sprite.row * sprite.frame_height,
            sprite.frame_width,
            sprite.frame_height,
        )
        if not image.get_rect().contains(rect):
            raise ValueError(f"Invalid frame definition for {sprite.path}")
        frame = image.subsurface(rect).copy()
        self._frames[key] = frame
        if len(self._frames) > 256:
            self._frames.popitem(last=False)
        return frame

    def scaled(
            self, sprite: SpriteSpec, size: tuple[int, int],
            index: int = 0) -> Any:
        """Scale one source frame with nearest-neighbour pixel filtering."""
        frame_index = index % sprite.frames
        key = (
            sprite.path, sprite.frame_width, sprite.frame_height,
            sprite.row, frame_index, size,
        )
        cached = self._scaled.get(key)
        if cached is not None:
            self._scaled.move_to_end(key)
            return cached
        frame = self.frame(sprite, frame_index)
        surface = (
            frame if frame.get_size() == size
            else pygame.transform.scale(frame, size)
        )
        self._scaled[key] = surface
        if len(self._scaled) > 512:
            self._scaled.popitem(last=False)
        return surface

    def tiled(
            self, sprite: SpriteSpec, size: tuple[int, int],
            index: int = 0,
            tile_size: tuple[int, int] | None = None) -> Any:
        """Tile a sprite texture into a cached wall or floor segment."""
        tile_size = tile_size or (
            sprite.frame_width, sprite.frame_height
        )
        key = (
            sprite.path, sprite.frame_width, sprite.frame_height,
            index % sprite.frames, size, tile_size,
        )
        cached = self._tiled.get(key)
        if cached is not None:
            self._tiled.move_to_end(key)
            return cached
        tile = self.frame(sprite, index)
        if tile.get_size() != tile_size:
            tile = pygame.transform.scale(tile, tile_size)
        surface = pygame.Surface(size, pygame.SRCALPHA)
        for y in range(0, size[1], tile_size[1]):
            for x in range(0, size[0], tile_size[0]):
                surface.blit(tile, (x, y))
        self._tiled[key] = surface
        if len(self._tiled) > 512:
            self._tiled.popitem(last=False)
        return surface

    def draw(
            self, screen: Any, sprite: SpriteSpec,
            center: tuple[int, int], size: tuple[int, int],
            index: int = 0) -> None:
        """Blit a centered sprite frame at the requested display size."""
        surface = self.scaled(sprite, size, index)
        screen.blit(surface, (center[0] - size[0] // 2,
                              center[1] - size[1] // 2))

    def fitted_size(self, sprite: SpriteSpec, maximum: int) -> tuple[int, int]:
        """Fit a frame inside a square while preserving its source ratio."""
        factor = maximum / max(sprite.frame_width, sprite.frame_height)
        return (
            max(1, round(sprite.frame_width * factor)),
            max(1, round(sprite.frame_height * factor)),
        )
