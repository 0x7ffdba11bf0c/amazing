# Content pipeline

## JSON catalogs

The live JSON catalogs are in `content/`:

- `monsters.json`: monster families and rare variants (115 total).
- `bosses.json`: biome bosses and nested phase definitions.
- `equipment.json`: armor and weapon definitions, traits and matching sets
  (106 total).
- `events.json`: dungeon event rewards, consumables and acceptance penalties
  (103 total).
- `chests.json`: chest thresholds and reward ranges.
- `biomes.json`: deterministic biome names, accents, distinct event epilogues
  and regular-enemy telegraph intervals.
- `classes.json`: playable and unlockable class loadouts.
- `rarities.json`: rarity labels, powers and accents.
- `skills.json`: class skill trees and prerequisites.
- `attacks.json`: combat techniques, energy costs and damage ranges.

## Validation

Run:

```bash
make validate-content
make inspect-content
make balance
```

`validate-content` loads every catalog through the typed registries and fails
on malformed JSON, missing fields, invalid types, duplicate identifiers or
invalid nested definitions. `inspect-content` provides a quick identifier
summary, and `balance` reports deterministic combat and chest values.

## Adding content

1. Add or update the relevant JSON array.
2. Preserve unique `key` values.
3. Use the existing field names and integer/boolean/float types.
4. Run `make validate-content`.
5. Add focused tests for behavior affected by the new definition.

Gameplay rules remain in Python. JSON owns definitions and bounded numeric
parameters, not save migration or Pygame orchestration.

Equipment traits affect combat: armor can ward poison, reflect damage, or
regenerate health; weapons can poison, siphon health, or restore energy.
Matching armor and weapons from one relic set add one attack damage.

Dungeon events show their outcome before the player accepts. Rewards can grant
health, credits, experience, potions or bombs; risky events can also cost
health or credits. Extra potions and bombs convert to credits when their
stacks are full. Map rewards use `reveal_path` to uncover the route to the boss
or `reveal_area` to uncover a wider nearby sector. Event descriptions and
effects should agree; ignoring an event avoids both its reward and penalty.

The permanent profile records monster keys in its `bestiary` field. New
discoveries are saved when an encounter begins and accumulate across runs;
open **BESTIAIRE** from the main menu to browse known and undiscovered
families.
