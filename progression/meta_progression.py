"""Permanent progression shared between independent game runs."""

from typing import Any


META_DEFAULTS: dict[str, Any] = {
    "shards": 0,
    "unlocked_upgrades": [],
    "unlocked_classes": [],
    "unlocked_modes": [],
    "achievements": [],
    "boss_claims": [],
    "bestiary": [],
}

UPGRADES = {
    "veteran_vitality": ("VITALITE DU VETERAN", 4, "+1 PV max au debut"),
    "field_rations": ("RATIONS DE TERRAIN", 3, "+1 potion au debut"),
    "powder_pouch": ("SAC DE POUDRE", 3, "+1 bombe au debut"),
}

CLASS_UNLOCKS = {
    "occultiste": ("OCCULTISTE", 8),
}

MODE_UNLOCKS = {
    "nightmare": "NIGHTMARE",
}

ACHIEVEMENTS = {
    "first_boss": "Premier boss vaincu",
    "reach_floor_5": "Atteindre l'etage 5",
    "reach_floor_10": "Atteindre l'etage 10",
    "story_complete": "Terminer le mode histoire",
}


def validate_meta_progress(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a normalized, validated permanent-progression payload."""
    shards = payload.get("shards", 0)
    if type(shards) is not int or shards < 0:
        raise ValueError("meta field shards must be a non-negative integer")

    unlocked = payload.get("unlocked_upgrades", [])
    if (not isinstance(unlocked, list)
            or any(not isinstance(item, str) for item in unlocked)
            or len(set(unlocked)) != len(unlocked)
            or any(item not in UPGRADES for item in unlocked)):
        raise ValueError("meta field unlocked_upgrades is invalid")

    unlocked_classes = payload.get("unlocked_classes", [])
    if (not isinstance(unlocked_classes, list)
            or any(not isinstance(item, str) for item in unlocked_classes)
            or len(set(unlocked_classes)) != len(unlocked_classes)
            or any(item not in CLASS_UNLOCKS for item in unlocked_classes)):
        raise ValueError("meta field unlocked_classes is invalid")

    unlocked_modes = payload.get("unlocked_modes", [])
    if (not isinstance(unlocked_modes, list)
            or any(not isinstance(item, str) for item in unlocked_modes)
            or len(set(unlocked_modes)) != len(unlocked_modes)
            or any(item not in MODE_UNLOCKS for item in unlocked_modes)):
        raise ValueError("meta field unlocked_modes is invalid")

    achievements = payload.get("achievements", [])
    if (not isinstance(achievements, list)
            or any(not isinstance(item, str) for item in achievements)
            or len(set(achievements)) != len(achievements)):
        raise ValueError("meta field achievements is invalid")

    boss_claims = payload.get("boss_claims", [])
    if (not isinstance(boss_claims, list)
            or any(not isinstance(item, str) or not item
                   for item in boss_claims)
            or len(set(boss_claims)) != len(boss_claims)):
        raise ValueError("meta field boss_claims is invalid")

    bestiary = payload.get("bestiary", [])
    if (not isinstance(bestiary, list)
            or any(not isinstance(item, str) or not item
                   for item in bestiary)
            or len(set(bestiary)) != len(bestiary)):
        raise ValueError("meta field bestiary is invalid")

    return {
        "shards": shards,
        "unlocked_upgrades": list(unlocked),
        "unlocked_classes": list(unlocked_classes),
        "unlocked_modes": list(unlocked_modes),
        "achievements": list(achievements),
        "boss_claims": list(boss_claims),
        "bestiary": list(bestiary),
    }


def record_monster_discovery(
        meta: dict[str, Any], monster_key: str
        ) -> tuple[dict[str, Any], bool]:
    """Remember a monster family in permanent progress exactly once."""
    if not isinstance(monster_key, str) or not monster_key:
        raise ValueError("monster_key must be a non-empty string")
    updated = validate_meta_progress(meta)
    if monster_key in updated["bestiary"]:
        return updated, False
    updated["bestiary"].append(monster_key)
    return updated, True


def award_boss_progress(
        meta: dict[str, Any], boss_floor: int,
        claim_id: str) -> tuple[dict[str, Any], int]:
    """Grant boss rewards once per run/floor claim identifier."""
    if type(boss_floor) is not int or boss_floor < 1:
        raise ValueError("boss_floor must be a positive integer")
    if not isinstance(claim_id, str) or not claim_id:
        raise ValueError("claim_id must be a non-empty string")
    updated = validate_meta_progress(meta)
    if claim_id in updated["boss_claims"]:
        return updated, 0
    updated["boss_claims"].append(claim_id)
    updated["boss_claims"] = updated["boss_claims"][-256:]
    reward = 1 + boss_floor // 5
    updated["shards"] += reward
    achievements = updated["achievements"]
    if "first_boss" not in achievements:
        achievements.append("first_boss")
    reached_floor = boss_floor + 1
    if reached_floor >= 5 and "reach_floor_5" not in achievements:
        achievements.append("reach_floor_5")
    if reached_floor >= 10 and "reach_floor_10" not in achievements:
        achievements.append("reach_floor_10")
    return updated, reward


def purchase_upgrade(
        meta: dict[str, Any], upgrade_id: str) -> dict[str, Any]:
    """Purchase one permanent starting bonus or raise ValueError if invalid."""
    updated = validate_meta_progress(meta)
    if upgrade_id not in UPGRADES:
        raise ValueError(f"unknown meta upgrade: {upgrade_id}")
    if upgrade_id in updated["unlocked_upgrades"]:
        raise ValueError("meta upgrade is already unlocked")
    cost = UPGRADES[upgrade_id][1]
    if updated["shards"] < cost:
        raise ValueError("not enough shards for this meta upgrade")
    updated["shards"] -= cost
    updated["unlocked_upgrades"].append(upgrade_id)
    return updated


def purchase_class_unlock(
        meta: dict[str, Any], class_id: str) -> dict[str, Any]:
    """Unlock a new playable class using permanent shards."""
    updated = validate_meta_progress(meta)
    if class_id not in CLASS_UNLOCKS:
        raise ValueError(f"unknown class unlock: {class_id}")
    if class_id in updated["unlocked_classes"]:
        raise ValueError("class is already unlocked")
    cost = CLASS_UNLOCKS[class_id][1]
    if updated["shards"] < cost:
        raise ValueError("not enough shards for this class unlock")
    updated["shards"] -= cost
    updated["unlocked_classes"].append(class_id)
    return updated


def award_story_completion(
        meta: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Grant the story achievement and nightmare access once per profile."""
    updated = validate_meta_progress(meta)
    if "story_complete" in updated["achievements"]:
        return updated, 0
    updated["achievements"].append("story_complete")
    updated["unlocked_modes"].append("nightmare")
    reward = 5
    updated["shards"] += reward
    return updated, reward


def starting_bonuses(meta: dict[str, Any]) -> dict[str, int]:
    """Resolve permanent upgrades into bonuses for a newly-created run."""
    unlocked = validate_meta_progress(meta)["unlocked_upgrades"]
    return {
        "health": int("veteran_vitality" in unlocked),
        "potions": int("field_rations" in unlocked),
        "bombs": int("powder_pouch" in unlocked),
    }
