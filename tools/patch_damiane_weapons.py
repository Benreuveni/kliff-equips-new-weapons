"""Add Damiane's weapon types to Kliff's equipslotinfo config.

Inserts OneHandRapier, OneHandMusket, OneHandPistol, OneHandShotgun,
and OneHandShieldRight into the appropriate arrays in Kliff's equip
slot configuration (Key=1).

Extracts directly from game PAZ archives — no pre-extraction needed.

Usage:
    python patch_damiane_weapons.py <game_dir>                # Discover arrays + patch
    python patch_damiane_weapons.py <game_dir> --discover     # Discovery only (dry run)

Requires: paz_parse.py (from lib/), lz4

Output: Modified equipslotinfo.pabgb + .pabgh in mod_output/
"""

import os
import struct
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from paz_parse import parse_pamt

try:
    import lz4.block
except ImportError:
    print("ERROR: lz4 not installed. Run: pip install lz4")
    sys.exit(1)


GAME_PAZ_FOLDER = "0008"
KLIFF_KEY = 1

# Damiane's weapon types to add to Kliff
DAMIANE_WEAPONS = {
    "OneHandRapier":      0x46C1BBDE,
    "OneHandMusket":      0x87A95A22,
    "OneHandPistol":      0x01E2F397,
    "OneHandShotgun":     0xEBD7E813,
    "OneHandShieldRight": 0x1EDAD8DB,
}

# Oongka's 2H weapon types (--include-2h)
TWOHAND_WEAPONS = {
    "TwoHandAxe":         0x22E47DDD,
    "TwoHandGiantAxe":    0x14518269,
    "TwoHandWarHammer":   0xBBC201F5,
    "TwoHandHammer":      0x24060457,
    "TwoHandGiantHammer": 0x3951830B,
}

# Full hash->name map for all 110 known equip types (from decode output)
HASH_TO_NAME = {
    0x01E2F397: "OneHandPistol",
    0x0275685F: "Necklace",
    0x05526C56: "ToolPotHead",
    0x05BC0813: "OneHandBola",
    0x0A2A8BE8: "ToolPickaxe",
    0x0B4545C7: "HorseStirrup",
    0x0B6108CA: "OneHandCannon",
    0x0E7132D2: "ToolRecorder",
    0x0ED8D272: "OneHandBow",
    0x0F51EFD8: "OneHandShield",
    0x0F97A49E: "RobotWelding",
    0x12E0EB73: "RobotFoot",
    0x14518269: "TwoHandGiantAxe",
    0x1598C151: "TwoHandScythe",
    0x166FD1CD: "HiddenEquip",
    0x1730F7FD: "OneHandCrossBow",
    0x1E003A73: "Glass",
    0x1EDAD8DB: "OneHandShieldRight",
    0x2183514B: "ToolFireCan",
    0x22E47DDD: "TwoHandAxe",
    0x24060457: "TwoHandHammer",
    0x24C88C23: "TwoHandFlag",
    0x265E46C6: "TwoHandGiantSword",
    0x26D56888: "TwoHandLightningthrower",
    0x28485C4E: "OneHandDrill",
    0x2EE1B6AB: "RobotFist",
    0x30819465: "ToolAxe",
    0x3249321B: "Gauntlet",
    0x3338361E: "OneHandFist",
    0x3353F7EA: "PetHelm",
    0x33E39AC3: "TwoHandBlowPipe",
    0x34A5D908: "Wheel",
    0x3951830B: "TwoHandGiantHammer",
    0x3A1D8290: "TwoHandCannon",
    0x3F90399B: "RobotGatling",
    0x40C9FFE9: "TwoHandSword",
    0x46C1BBDE: "OneHandRapier",
    0x47D63EEA: "SprayBag",
    0x4A02EE45: "Cloak",
    0x4F18243E: "GhostWeapon",
    0x4F872F9B: "OneHandTowerShield",
    0x4FD46120: "ToolDrum",
    0x52006FDA: "DragonArmor",
    0x5E703280: "OneHandSword",
    0x5FF7AECC: "ToolBasketSide",
    0x61785094: "ToolSythe",
    0x643DCC72: "ToolHayfork",
    0x69F5661E: "ToolShovel",
    0x6AC27C72: "TwoHandIcethrower",
    0x6D4D3C83: "BackPack",
    0x728833A5: "OneHandDagger",
    0x74EE4A67: "RobotBody",
    0x750BE4D5: "Helm",
    0x75CC7CCE: "ToolFishingRod",
    0x7D93E56A: "TwoHandGiantMace",
    0x8146C08C: "Earring",
    0x8202E35F: "ToolHammer",
    0x86657C00: "ToolBasketHead",
    0x874C8C32: "OneHandTorch",
    0x87A95A22: "OneHandMusket",
    0x87B219D4: "ToolStick",
    0x8ABF57BD: "OneHandMace",
    0x8C398334: "ToolRake",
    0x8C7800B8: "ToolPriestWandBig",
    0x97C2FAE8: "Lantern",
    0x97E78510: "OneHandFan",
    0x983475F8: "Bracelet",
    0x9AA51C79: "OneHandAxe",
    0x9E059769: "ToolPotSide",
    0x9EFCCE6C: "Upperbody",
    0xA607DD11: "ToolCrutch",
    0xA8EC88C6: "Ring",
    0xA9617043: "HorseHelm",
    0xADBE7BEC: "TwoHandSpear",
    0xAE3B4381: "Battery",
    0xAED7C012: "ToolSaw",
    0xBBC201F5: "TwoHandWarHammer",
    0xBC2F3F29: "TwoHandGiantSpear",
    0xBDE9F580: "RobotTongs",
    0xBDF190E2: "TwoHandFlail",
    0xC5866CD6: "OneHandFlail",
    0xC7018C6A: "PetArmor",
    0xC8E6257B: "RobotFlameThrower",
    0xCA340DA8: "RobotCannon",
    0xCA91C1C7: "ToolParachute",
    0xCCEDA11E: "Foot",
    0xCDC67976: "RobotLaser",
    0xCE08E69C: "TwoHandHalberd",
    0xD45298F6: "ToolPriestWandSmall",
    0xD8434271: "Hand",
    0xD99EC80E: "HorseArmor",
    0xDA1D5D1A: "RobotBackPack",
    0xDC610591: "ToolBucketHeavy",
    0xDE6128EF: "OneHandHammer",
    0xDF58AB11: "HorseShoe",
    0xE1E75A94: "ToolBucketLight",
    0xE46FB8BC: "TwoHandFlamethrower",
    0xE7024B30: "Ammo",
    0xE794F5F2: "TwoHandPike",
    0xEB98A5A8: "OneHandBomb",
    0xEBD7E813: "OneHandShotgun",
    0xF2A3A388: "OneHandSaw",
    0xF4376D9A: "Tooltrumpet",
    0xF85AAD42: "Cushion",
    0xF88EA627: "ToolHoe",
    0xF9946CC1: "Mask",
    0xFA99728D: "TwoHandMace",
    0xFB312A27: "ToolBroom",
    0xFEBB574A: "TwoHandRod",
    0xFF49E4CD: "HorseSaddle",
}


# ── PAZ helpers ──────────────────────────────────────────────────────────────

def find_entry(entries, name):
    exact = [e for e in entries if os.path.basename(e.path).lower() == name.lower()]
    if exact:
        return exact[0]
    partial = [e for e in entries if name.lower() in e.path.lower()]
    return partial[0] if len(partial) == 1 else None


def extract_raw(entry):
    read_size = entry.comp_size if entry.compressed else entry.orig_size
    with open(entry.paz_file, 'rb') as f:
        f.seek(entry.offset)
        data = f.read(read_size)
    if entry.compressed and entry.compression_type == 2:
        data = lz4.block.decompress(data, uncompressed_size=entry.orig_size)
    return bytearray(data)


# ── Array discovery ──────────────────────────────────────────────────────────

def discover_arrays(data, start, end):
    """Find all u32-count + hash-list arrays within a config region.

    Scans for sequences where a u32 count field is followed by exactly
    that many consecutive u32 values that are all known equip type hashes.
    """
    arrays = []
    pos = start
    while pos < end - 8:
        count = struct.unpack_from('<I', data, pos)[0]
        if count < 1 or count > 80:
            pos += 1
            continue

        hashes_start = pos + 4
        hashes_end = hashes_start + count * 4
        if hashes_end > end:
            pos += 1
            continue

        all_known = True
        hash_list = []
        for i in range(count):
            h = struct.unpack_from('<I', data, hashes_start + i * 4)[0]
            if h not in HASH_TO_NAME:
                all_known = False
                break
            hash_list.append(h)

        if all_known and len(hash_list) == count:
            names = [HASH_TO_NAME[h] for h in hash_list]
            arrays.append({
                "count_offset": pos,
                "hashes_offset": hashes_start,
                "count": count,
                "hashes": hash_list,
                "names": names,
            })
            pos = hashes_end
        else:
            pos += 1

    return arrays


def classify_array(names):
    """Heuristic: what kind of equip slot does this array represent?"""
    has_onehand_weapon = any(n.startswith("OneHand") and n not in
                            ("OneHandShield", "OneHandTowerShield", "OneHandShieldRight")
                            for n in names)
    has_shield = any(n in ("OneHandShield", "OneHandTowerShield", "OneHandShieldRight")
                     for n in names)
    has_twohand = any(n.startswith("TwoHand") for n in names)
    has_armor = any(n in ("Helm", "Upperbody", "Foot", "Hand", "Cloak") for n in names)
    has_accessory = any(n in ("Ring", "Necklace", "Earring", "Bracelet") for n in names)
    has_tool = any(n.startswith("Tool") for n in names)

    if has_onehand_weapon and not has_twohand and not has_armor:
        return "1H_WEAPONS"
    if has_shield and not has_onehand_weapon:
        return "SHIELDS"
    if has_twohand and not has_onehand_weapon:
        return "2H_WEAPONS"
    if has_onehand_weapon and has_twohand:
        return "ALL_WEAPONS"
    if has_armor:
        return "ARMOR"
    if has_accessory:
        return "ACCESSORY"
    if has_tool:
        return "TOOLS"
    return "UNKNOWN"


# ── Patching ─────────────────────────────────────────────────────────────────

def find_best_arrays(arrays, include_2h=False, only_2h=False):
    """Identify which arrays to insert each weapon type into.

    Returns a list of (array_index, hashes_to_insert) tuples.
    """
    damiane_weapon_hashes = {
        h for name, h in DAMIANE_WEAPONS.items()
        if name != "OneHandShieldRight"
    }
    shield_hash = DAMIANE_WEAPONS["OneHandShieldRight"]
    twohand_hashes = set(TWOHAND_WEAPONS.values()) if include_2h else set()

    weapon_array_idx = None
    shield_array_idx = None
    twohand_array_idx = None

    for i, arr in enumerate(arrays):
        category = classify_array(arr["names"])
        existing = set(arr["hashes"])

        if category in ("1H_WEAPONS", "ALL_WEAPONS") and weapon_array_idx is None:
            if not damiane_weapon_hashes & existing:
                weapon_array_idx = i

        if category == "SHIELDS" and shield_array_idx is None:
            if shield_hash not in existing:
                shield_array_idx = i

        if category in ("1H_WEAPONS", "ALL_WEAPONS") and shield_array_idx is None:
            if "OneHandShield" in arr["names"] or "OneHandTowerShield" in arr["names"]:
                if shield_hash not in existing:
                    shield_array_idx = i

        if include_2h and category in ("2H_WEAPONS", "ALL_WEAPONS") and twohand_array_idx is None:
            has_melee_2h = any(n in ("TwoHandGiantSword", "TwoHandSword", "TwoHandSpear",
                                     "TwoHandHalberd", "TwoHandPike")
                               for n in arr["names"])
            if has_melee_2h and not twohand_hashes.issubset(existing):
                twohand_array_idx = i

    patches = []

    if not only_2h:
        if weapon_array_idx is not None:
            to_insert = [h for h in damiane_weapon_hashes if h not in set(arrays[weapon_array_idx]["hashes"])]
            if to_insert:
                patches.append((weapon_array_idx, to_insert))
        else:
            print("  WARNING: Could not find a 1H weapon array for Rapier/Musket/Pistol/Shotgun")

        if shield_array_idx is not None:
            if shield_hash not in set(arrays[shield_array_idx]["hashes"]):
                if shield_array_idx == weapon_array_idx:
                    patches[0] = (patches[0][0], patches[0][1] + [shield_hash])
                else:
                    patches.append((shield_array_idx, [shield_hash]))
        else:
            print("  WARNING: Could not find a shield array for OneHandShieldRight")
            if weapon_array_idx is not None:
                patches[0] = (patches[0][0], patches[0][1] + [shield_hash])
                print("  Falling back: inserting OneHandShieldRight into weapon array")

    if include_2h and twohand_array_idx is not None:
        existing_2h = set(arrays[twohand_array_idx]["hashes"])
        to_insert_2h = [h for h in twohand_hashes if h not in existing_2h]
        if to_insert_2h:
            existing_patch = next(((idx, p) for idx, p in enumerate(patches) if p[0] == twohand_array_idx), None)
            if existing_patch:
                pi = existing_patch[0]
                patches[pi] = (patches[pi][0], patches[pi][1] + to_insert_2h)
            else:
                patches.append((twohand_array_idx, to_insert_2h))
    elif include_2h:
        print("  WARNING: Could not find a 2H/ALL weapon array for hammer/axe types")

    return patches


def apply_patches(body, header, kliff_start, header_count, arrays, patch_plan):
    """Apply insertions and fix up header offsets. Returns (new_body, new_header)."""
    new_body = body[:]
    new_header = header[:]

    patch_ops = []
    for arr_idx, hashes_to_insert in patch_plan:
        arr = arrays[arr_idx]
        insert_pos = arr["hashes_offset"] + arr["count"] * 4
        insert_bytes = b''.join(struct.pack('<I', h) for h in hashes_to_insert)
        new_count = arr["count"] + len(hashes_to_insert)
        patch_ops.append((insert_pos, insert_bytes, arr["count_offset"], new_count))

    patch_ops.sort(key=lambda x: x[0], reverse=True)

    total_inserted = 0
    for ins_pos, ins_bytes, cnt_pos, new_cnt in patch_ops:
        adjusted_cnt_pos = cnt_pos + total_inserted if cnt_pos > ins_pos else cnt_pos
        new_body[ins_pos + total_inserted: ins_pos + total_inserted] = ins_bytes
        total_inserted += len(ins_bytes)
        struct.pack_into('<I', new_body, adjusted_cnt_pos, new_cnt)

        names = [HASH_TO_NAME.get(struct.unpack_from('<I', ins_bytes, i*4)[0], "???")
                 for i in range(len(ins_bytes) // 4)]
        print(f"  Inserted {len(ins_bytes)} bytes at 0x{ins_pos:04X}: "
              f"{', '.join(names)} (count {new_cnt - len(ins_bytes)//4} -> {new_cnt})")

    for i in range(header_count):
        off = 2 + i * 8
        key = struct.unpack_from('<I', new_header, off)[0]
        body_off = struct.unpack_from('<I', new_header, off + 4)[0]
        if body_off > kliff_start:
            new_off = body_off + total_inserted
            struct.pack_into('<I', new_header, off + 4, new_off)

    print(f"\n  Total bytes inserted: {total_inserted}")
    print(f"  Original body size: {len(body)}")
    print(f"  New body size: {len(new_body)}")

    return new_body, new_header


def verify(body, header, target_hashes):
    """Verify all target hashes appear in Kliff's config."""
    count = struct.unpack_from('<H', header, 0)[0]
    configs = []
    for i in range(count):
        off = 2 + i * 8
        key = struct.unpack_from('<I', header, off)[0]
        body_off = struct.unpack_from('<I', header, off + 4)[0]
        configs.append((key, body_off))

    configs.sort(key=lambda x: x[1])
    for i, (key, off) in enumerate(configs):
        if key == KLIFF_KEY:
            end = configs[i+1][1] if i+1 < len(configs) else len(body)
            kliff_data = body[off:end]
            break
    else:
        print("  ERROR: Kliff config not found!")
        return False

    all_ok = True
    for name, h in target_hashes.items():
        h_bytes = struct.pack('<I', h)
        if h_bytes in kliff_data:
            print(f"  OK: {name} (0x{h:08X})")
        else:
            print(f"  MISSING: {name} (0x{h:08X})")
            all_ok = False
    return all_ok


# ── Logging ──────────────────────────────────────────────────────────────────

class Tee:
    """Write to both stdout and a log file."""
    def __init__(self, log_path):
        self.terminal = sys.stdout
        self.log = open(log_path, 'w', encoding='utf-8')

    def write(self, msg):
        self.terminal.write(msg)
        self.log.write(msg)

    def flush(self):
        self.terminal.flush()
        self.log.flush()

    def close(self):
        self.log.close()
        sys.stdout = self.terminal


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print("Usage: python patch_damiane_weapons.py <game_dir> [--discover] [--include-2h] [--only-2h]")
        print('  <game_dir> = "C:\\SteamLibrary\\steamapps\\common\\Crimson Desert"')
        print("  --include-2h  Also add 2H hammer/axe types (Oongka's weapons)")
        print("  --only-2h     ONLY add 2H hammer/axe types (skip Damiane weapons)")
        sys.exit(1)

    game_dir = sys.argv[1]
    discover_only = "--discover" in sys.argv
    include_2h = "--include-2h" in sys.argv or "--only-2h" in sys.argv
    only_2h = "--only-2h" in sys.argv

    log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "patch_damiane_weapons_log.txt")
    tee = Tee(log_path)
    sys.stdout = tee

    paz_dir = os.path.join(game_dir, GAME_PAZ_FOLDER)
    pamt_path = os.path.join(paz_dir, "0.pamt")

    if not os.path.exists(pamt_path):
        print(f"ERROR: {pamt_path} not found")
        sys.exit(1)

    print("[1] Parsing PAMT index...")
    entries = parse_pamt(pamt_path, paz_dir=paz_dir)

    print("[2] Extracting equipslotinfo...")
    body_entry = find_entry(entries, "equipslotinfo.pabgb")
    head_entry = find_entry(entries, "equipslotinfo.pabgh")
    if not body_entry or not head_entry:
        print("ERROR: equipslotinfo not found in PAMT")
        sys.exit(1)

    body = extract_raw(body_entry)
    header = extract_raw(head_entry)

    header_count = struct.unpack_from('<H', header, 0)[0]
    print(f"    {header_count} configs, body {len(body):,} bytes")

    # Find Kliff's config
    configs = []
    for i in range(header_count):
        off = 2 + i * 8
        key = struct.unpack_from('<I', header, off)[0]
        body_off = struct.unpack_from('<I', header, off + 4)[0]
        configs.append((key, body_off))

    configs_sorted = sorted(configs, key=lambda x: x[1])
    kliff_start = kliff_end = None
    for i, (key, off) in enumerate(configs_sorted):
        if key == KLIFF_KEY:
            kliff_start = off
            kliff_end = configs_sorted[i+1][1] if i+1 < len(configs_sorted) else len(body)
            break

    if kliff_start is None:
        print("ERROR: Kliff config (Key=1) not found!")
        sys.exit(1)

    print(f"    Kliff config: 0x{kliff_start:04X} - 0x{kliff_end:04X} ({kliff_end - kliff_start} bytes)")

    # Discover arrays
    print("\n[3] Discovering weapon arrays in Kliff's config...")
    arrays = discover_arrays(body, kliff_start, kliff_end)
    print(f"    Found {len(arrays)} arrays")

    # Build combined target set
    if only_2h:
        all_targets = dict(TWOHAND_WEAPONS)
        print("\n  --only-2h: ONLY targeting 2H hammer/axe types (skipping Damiane weapons)")
    else:
        all_targets = dict(DAMIANE_WEAPONS)
        if include_2h:
            all_targets.update(TWOHAND_WEAPONS)
            print("\n  --include-2h: Also targeting 2H hammer/axe types")

    for i, arr in enumerate(arrays):
        category = classify_array(arr["names"])
        print(f"\n    Array #{i} [{category}] — count={arr['count']} "
              f"at 0x{arr['count_offset']:04X}")
        for name in arr["names"]:
            marker = ""
            if name in all_targets:
                marker = "  <<<< ALREADY PRESENT"
            print(f"      {name}{marker}")

    # Find insertion targets
    print("\n[4] Planning insertions...")
    patch_plan = find_best_arrays(arrays, include_2h=include_2h, only_2h=only_2h)

    if not patch_plan:
        print("  No insertions needed — all target weapons already present or no target arrays found.")
        tee.close()
        return

    for arr_idx, hashes in patch_plan:
        arr = arrays[arr_idx]
        category = classify_array(arr["names"])
        names = [HASH_TO_NAME.get(h, f"0x{h:08X}") for h in hashes]
        print(f"  Array #{arr_idx} [{category}]: insert {', '.join(names)}")

    if discover_only:
        print("\n  --discover mode: no changes written.")
        print(f"\n  Log saved to: {os.path.abspath(log_path)}")
        tee.close()
        return

    # Apply patches
    print("\n[5] Applying patches...")
    new_body, new_header = apply_patches(
        body, header, kliff_start, header_count, arrays, patch_plan
    )

    # Verify
    print("\n[6] Verification...")
    ok = verify(new_body, new_header, all_targets)

    # Write output
    out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mod_output")
    os.makedirs(out_dir, exist_ok=True)

    body_path = os.path.join(out_dir, "equipslotinfo.pabgb")
    header_path = os.path.join(out_dir, "equipslotinfo.pabgh")

    with open(body_path, 'wb') as f:
        f.write(new_body)
    with open(header_path, 'wb') as f:
        f.write(new_header)

    print(f"\n{'='*70}")
    if ok:
        print("ALL TARGET WEAPONS VERIFIED IN KLIFF'S CONFIG")
    else:
        print("WARNING: Some weapons missing — check output above")
    print(f"{'='*70}")
    print(f"  Output: {os.path.abspath(out_dir)}/")
    print(f"    equipslotinfo.pabgb ({len(new_body):,} bytes)")
    print(f"    equipslotinfo.pabgh ({len(new_header):,} bytes)")
    print(f"\n  Next: deploy with deploy_equipslot_mod.py")


    tee.close()


if __name__ == "__main__":
    main()
