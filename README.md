# Kliff Equips New Weapons

A **Crimson Desert** mod that allows Kliff to equip weapon types from other characters (Oongka and Damiane). Uses insertion-based JSON patches compatible with the [Better JSON Mod Manager](https://www.nexusmods.com/crimsondesert/mods/6) (JMM format 2).

## Quick Start

Copy one of the JSON files from `mods/` into JMM's `Mods/` folder and enable it.

| Mod File | Weapon Types Added | Notes |
|---|---|---|
| `kliff_oongka_weapons.json` | TwoHandAxe, TwoHandGiantAxe, TwoHandWarHammer, TwoHandHammer, TwoHandGiantHammer | Use standalone |
| `kliff_damiane_weapons.json` | OneHandRapier, OneHandMusket, OneHandPistol, OneHandShotgun, OneHandShieldRight | Use standalone |
| `kliff_all_weapons.json` | All 10 weapon types above | **Use this instead of both files above** |

**Important:** `kliff_oongka_weapons.json` and `kliff_damiane_weapons.json` cannot be enabled simultaneously — they both patch the same offsets in `equipslotinfo.pabgb` and will conflict. If you want both, use `kliff_all_weapons.json`.

## How It Works

Crimson Desert stores per-character equip type allowlists in `equipslotinfo.pabgb`. Each character config contains arrays of u32 hashes representing the weapon types they can equip. Kliff's config (Key=1) doesn't include Oongka's 2H weapon types or Damiane's 1H weapon types.

These mods use JMM format 2 **insert** operations to add new weapon type hashes into Kliff's existing arrays without removing any originals. Two arrays are patched:

- **Array #0** (1H weapons): Kliff's primary weapon slot — receives Damiane's weapon types + 2H axes
- **Array #13** (all weapons): A comprehensive weapon list — receives all new types

## Known Limitations

### Oongka Weapons
- **2H Axes** (TwoHandAxe, TwoHandGiantAxe): Full moveset. Equip in LH/RH slots.
- **2H Hammers** (TwoHandWarHammer, TwoHandHammer, TwoHandGiantHammer): Basic combo only. Equip in 2H slot. This matches Oongka's native behavior when played as Kliff — it is a game limitation, not a mod bug.

### Damiane Weapons
- **Rapier**: Moveset transfers, but Damiane is left-handed with the rapier. Kliff is right-handed. This causes visual glitches (jittery movement, weapon appearing in the wrong hand, sometimes invisible). Equipping in LH+Shield gives the best results, though still imperfect.
- **Musket / Pistol / Shotgun**: Equippable. Animation behavior depends on Damiane's unlock status and model swap mods.
- **ShieldRight**: Equippable but may lock Kliff in the draw animation without a Damiane skeleton swap.

### General
- These mods only unlock the **weapon type** in the equip slot system. Individual weapon **items** still need their own `tribe_gender_list` patches to be equippable (see [kliff-wears-damiane-armor](https://github.com/Benreuveni/kliff-wears-damiane-armor) for how item-level patching works).
- Patches use absolute byte offsets and must be regenerated after game updates that modify `equipslotinfo.pabgb`.

## Tools

The `tools/` directory contains scripts for discovering equip type hashes and analyzing the game data. All require Python 3.10+ and `lz4` (`pip install lz4`).

### decode_equipslots.py

Decodes and compares equip configs across all characters. Produces a report showing what each character can equip and what Kliff is missing.

```bash
python tools/decode_equipslots.py "C:\SteamLibrary\steamapps\common\Crimson Desert"
```

### patch_damiane_weapons.py

Discovers weapon arrays in Kliff's equipslotinfo config and plans insertions. Contains the full 110-entry equip type hash-to-name table.

```bash
python tools/patch_damiane_weapons.py "C:\SteamLibrary\steamapps\common\Crimson Desert" --discover
```

### build_weapon_mod.py

Scans `iteminfo.pabgb` for Damiane-exclusive weapon items (items whose `tribe_gender_list` contains only Damiane hashes). Useful for identifying which specific weapons need item-level patches.

```bash
python tools/build_weapon_mod.py "C:\SteamLibrary\steamapps\common\Crimson Desert" --list-weapons
```

## Equip Type Hashes

### Oongka's Weapon Types
| Type | Hash |
|---|---|
| TwoHandAxe | `0x22E47DDD` |
| TwoHandGiantAxe | `0x14518269` |
| TwoHandWarHammer | `0xBBC201F5` |
| TwoHandHammer | `0x24060457` |
| TwoHandGiantHammer | `0x3951830B` |

### Damiane's Weapon Types
| Type | Hash |
|---|---|
| OneHandRapier | `0x46C1BBDE` |
| OneHandMusket | `0x87A95A22` |
| OneHandPistol | `0x01E2F397` |
| OneHandShotgun | `0xEBD7E813` |
| OneHandShieldRight | `0x1EDAD8DB` |

## Related Mods

- **[kliff-wears-damiane-armor](https://github.com/Benreuveni/kliff-wears-damiane-armor)** — Allows Kliff to equip Damiane-exclusive armor items (patches `iteminfo.pabgb` tribe_gender hashes).
- **[crimson-desert-companion-namer](https://github.com/Benreuveni/crimson-desert-companion-namer)** — Rename pets, mounts, and companions in save files.

## Acknowledgements

- **[potter420/crimson-rs](https://github.com/potter420/crimson-rs)** — Reverse-engineered binary schemas.
- **[Better JSON Mod Manager](https://www.nexusmods.com/crimsondesert/mods/6)** — The mod manager these patches target. Format 2 insertion support made this approach possible.
- **Balerathon** — Original Oongka weapon mod author whose work validated the equipslotinfo patching approach.
