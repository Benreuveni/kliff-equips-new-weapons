"""Build a JSON patch mod that allows Kliff to equip Damiane weapons.

Same approach as build_armor_mod.py: scans iteminfo.pabgb for weapon items
whose tribe_gender_list contains only Damiane-exclusive hashes, generates a
mod-manager-compatible JSON file that replaces those hashes with Kliff's
equivalents.

This works alongside the equipslotinfo patch (patch_damiane_weapons.py) which
adds Damiane's weapon TYPES to Kliff's allowed equip slots. Both patches are
needed: equipslotinfo allows the type, iteminfo allows the specific items.

Usage:
    python build_weapon_mod.py <game_dir> --list          # List all Damiane-exclusive items
    python build_weapon_mod.py <game_dir> --list-weapons  # List only weapon items
    python build_weapon_mod.py <game_dir> --build         # Build the weapon mod
    python build_weapon_mod.py <game_dir> --test <name>   # Test a single item

Requires: lz4  (pip install lz4)
"""

import json
import os
import struct
import sys

import lz4.block

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'lib'))
from paz_parse import parse_pamt

GAME_PAZ_FOLDER = "0008"

DAMIANE_TO_KLIFF = {
    0x26BE971F: 0xFC66D914,
    0xF96C1DD4: 0xBFA1F64B,
    0x8BF46446: 0x13FB2B6E,
    0xABFCD791: 0xD0A2E1EF,
    0x6CC4A721: 0xFE7169E2,
}

DAMIANE_HASHES = set(DAMIANE_TO_KLIFF.keys())

# Equip type hashes for Damiane's weapon types
DAMIANE_WEAPON_EQUIP_TYPES = {
    0x46C1BBDE: "OneHandRapier",
    0x87A95A22: "OneHandMusket",
    0x01E2F397: "OneHandPistol",
    0xEBD7E813: "OneHandShotgun",
    0x1EDAD8DB: "OneHandShieldRight",
}

# Known armor keywords (to EXCLUDE from weapon mod)
ARMOR_KEYWORDS = (
    "PlateArmor", "Plate_Boots", "Pure_White_Plate",
    "Leather_Armor", "Leather_Boots", "Leather_Cloak", "Leather_Gloves",
    "Fabric_Armor", "Fabric_Cloak", "Skirt_Fabric", "Greyfur_Fabric",
    "_Helm", "_Earring", "_Necklace", "_Ring", "_Bracelet",
)

# Substrings indicating NPC items
NPC_INDICATORS = (
    "Npc_", "Enemy_", "Monster_", "Boss_",
)

EXCLUDED_ITEMS = set()


# ── Binary reader (same as build_armor_mod.py) ──────────────────────────────

class ParseError(Exception):
    pass


class Reader:
    __slots__ = ("data", "off")

    def __init__(self, data, off=0):
        self.data = data
        self.off = off

    def u8(self):
        v = self.data[self.off]; self.off += 1; return v

    def i8(self):
        v = struct.unpack_from('<b', self.data, self.off)[0]; self.off += 1; return v

    def u16(self):
        v = struct.unpack_from('<H', self.data, self.off)[0]; self.off += 2; return v

    def u32(self):
        v = struct.unpack_from('<I', self.data, self.off)[0]; self.off += 4; return v

    def i64(self):
        v = struct.unpack_from('<q', self.data, self.off)[0]; self.off += 8; return v

    def u64(self):
        v = struct.unpack_from('<Q', self.data, self.off)[0]; self.off += 8; return v

    def f32(self):
        v = struct.unpack_from('<f', self.data, self.off)[0]; self.off += 4; return v

    def f32x3(self):
        v = struct.unpack_from('<3f', self.data, self.off); self.off += 12; return list(v)

    def u32x4(self):
        v = struct.unpack_from('<4I', self.data, self.off); self.off += 16; return list(v)

    def cstring(self):
        n = self.u32()
        s = self.data[self.off:self.off + n].decode('utf-8', errors='replace')
        self.off += n
        return s

    def carray(self, read_fn):
        count = self.u32()
        return [read_fn() for _ in range(count)]

    def coptional(self, read_fn):
        present = self.u8()
        return read_fn() if present else None


# ── Struct readers (identical to build_armor_mod.py) ─────────────────────────

def read_localizable_string(r):
    r.u8(); r.u64(); return r.cstring()

def read_occupied_equip_slot_data(r):
    r.u32(); r.carray(r.u8)

def read_item_icon_data(r):
    r.u32(); r.u8(); r.carray(r.u32)

def read_passive_skill_level(r):
    r.u32(); r.u32()

def read_reserve_slot_target_data(r):
    r.u32(); r.u32()

def read_sub_item(r):
    t = r.u8()
    if t in (0, 3, 9):
        r.u32()
    elif t == 14:
        pass
    else:
        raise ParseError(f"unknown SubItem type: {t} at 0x{r.off - 1:X}")

def read_price_floor(r):
    r.u64(); r.u32(); r.u32()

def read_enchant_stat_data(r):
    r.carray(lambda: (r.u32(), r.i64()))
    r.carray(lambda: (r.u32(), r.i64()))
    r.carray(lambda: (r.u32(), r.i64()))
    r.carray(lambda: (r.u32(), r.i8()))

def read_enchant_data(r):
    r.u16()
    read_enchant_stat_data(r)
    r.carray(lambda: (r.u32(), read_price_floor(r)))
    r.carray(lambda: (r.u32(), r.u32()))

def read_drop_default_data(r):
    r.u16()
    r.carray(r.u32)
    r.carray(lambda: (r.u32(), r.u64()))
    read_sub_item(r)
    r.u8(); r.u8()

def read_sealable_item_info(r):
    tag = r.u8(); r.u32(); r.u64()
    if tag in (0, 1, 3, 4):
        r.u32()
    elif tag == 2:
        r.cstring()
    else:
        raise ParseError(f"unknown SealableItemInfo type: {tag}")

def read_gimmick_visual_prefab_data(r):
    r.u32(); r.f32x3(); r.carray(r.u32); r.carray(r.u32); r.u8()

def read_docking_child_data(r):
    r.u32(); r.u32(); r.u32(); r.cstring(); r.cstring()
    r.u32x4(); r.u16(); r.u32()
    for _ in range(9):
        r.u8()
    r.u32(); r.u8(); r.u8(); r.u8(); r.u8(); r.u8(); r.u8(); r.cstring()

def read_game_event_execute_data(r):
    r.u8(); r.u32(); r.u32(); r.u32()

def read_inventory_change_data(r):
    read_game_event_execute_data(r); r.u16()

def read_page_data(r):
    r.cstring(); r.cstring(); r.u32(); r.u32()

def read_inspect_data(r):
    r.u32(); r.u32(); r.u32(); r.u32(); r.cstring(); r.u32(); r.u32(); r.u8()
    r.u32(); read_localizable_string(r); r.u32(); r.u8(); r.u32(); r.u32()
    r.u8(); r.u32(); r.u8(); r.u8(); r.u32(); r.u32()

def read_inspect_action(r):
    r.u32(); r.u32(); r.cstring(); r.cstring()

def read_sharpness_data(r):
    r.u16(); r.u16(); read_enchant_stat_data(r)

def read_repair_data(r):
    r.u32(); r.u16(); r.u8(); r.u64()

def read_unit_data(r):
    r.cstring(); r.u32(); r.u32()
    read_localizable_string(r); read_localizable_string(r)

def read_money_type_define(r):
    r.u64()
    r.carray(lambda: (r.u32(), read_unit_data(r)))


def read_prefab_data_with_offsets(r):
    r.carray(r.u32)   # prefab_names
    r.carray(r.u16)   # equip_slot_list
    count = r.u32()    # tribe_gender_list count
    tribe_gender = []
    for _ in range(count):
        pos = r.off
        h = r.u32()
        tribe_gender.append({"hash": h, "abs_offset": pos})
    r.u8()  # is_craft_material
    return tribe_gender


def scan_item(r):
    """Parse one ItemInfo entry. Returns (string_key, display_name, equip_type_hash, item_start, tribe_gender_entries)."""
    start = r.off

    r.u32()  # key
    string_key = r.cstring()
    r.u8()   # is_blocked
    r.u64()  # max_stack_count
    display_name = read_localizable_string(r)  # item_name
    r.u32()  # broken_item_prefix_string
    r.u16()  # inventory_info
    equip_type_hash = r.u32()  # equip_type_info — THIS tells us the weapon type
    r.carray(lambda: read_occupied_equip_slot_data(r))
    r.carray(r.u32)  # item_tag_list
    r.u32()  # equipable_hash
    r.carray(r.u32)  # consumable_type_list
    r.carray(r.u32)  # item_use_info_list
    r.carray(lambda: read_item_icon_data(r))
    r.u32()  # map_icon_path
    r.u32()  # money_icon_path
    r.u8()   # use_map_icon_alert
    r.u8()   # item_type
    r.u32()  # material_key
    r.u32()  # material_match_info
    read_localizable_string(r)  # item_desc
    read_localizable_string(r)  # item_desc2
    r.u32()  # equipable_level
    r.u16()  # category_info
    r.u32()  # knowledge_info
    r.u8()   # knowledge_obtain_type
    r.u32()  # destroy_effect_info
    r.carray(lambda: read_passive_skill_level(r))
    r.u8()   # use_immediately
    r.u8()   # apply_max_stack_cap
    r.u32()  # extract_multi_change_info
    r.cstring()  # item_memo
    r.cstring()  # filter_type
    r.u32()  # gimmick_info
    r.carray(r.cstring)  # gimmick_tag_list
    r.u32()  # max_drop_result_sub_item_count
    r.u8()   # use_drop_set_target
    r.u8()   # is_all_gimmick_sealable
    r.carray(lambda: read_sealable_item_info(r))
    r.carray(lambda: read_sealable_item_info(r))
    r.carray(lambda: read_sealable_item_info(r))
    r.carray(lambda: read_sealable_item_info(r))
    r.carray(lambda: read_sealable_item_info(r))
    r.carray(r.u32)  # sealable_money_info_list
    r.u8()   # delete_by_gimmick_unlock
    r.u32()  # gimmick_unlock_message_local_string_info
    r.u8()   # can_disassemble
    r.carray(r.u32)  # transmutation_material_gimmick_list
    r.carray(r.u32)  # transmutation_material_item_list
    r.carray(r.u16)  # transmutation_material_item_group_list
    r.u8()   # is_register_trade_market
    r.carray(r.u32)  # multi_change_info_list
    r.u8()   # is_editor_usable
    r.u8()   # discardable
    r.u8()   # is_dyeable
    r.u8()   # is_editable_grime
    r.u8()   # is_destroy_when_broken
    r.u8()   # quick_slot_index
    r.carray(lambda: read_reserve_slot_target_data(r))
    r.u8()   # item_tier
    r.u8()   # is_important_item
    r.u8()   # apply_drop_stat_type
    read_drop_default_data(r)

    prefab_count = r.u32()
    all_tg = []
    for _ in range(prefab_count):
        tg_entries = read_prefab_data_with_offsets(r)
        all_tg.extend(tg_entries)

    r.carray(lambda: read_enchant_data(r))
    r.carray(lambda: read_gimmick_visual_prefab_data(r))
    r.carray(lambda: (r.u32(), read_price_floor(r)))
    r.coptional(lambda: read_docking_child_data(r))
    r.coptional(lambda: read_inventory_change_data(r))
    r.cstring()  # unk_texture_path
    r.carray(lambda: read_page_data(r))
    r.carray(lambda: read_page_data(r))
    r.carray(lambda: read_inspect_data(r))
    read_inspect_action(r)
    read_sub_item(r)
    r.i64()  # cooltime
    r.u8()   # item_charge_type
    read_sharpness_data(r)
    r.u32()  # max_charged_useable_count
    r.carray(r.u16)  # hackable_character_group_info_list
    r.carray(r.u16)  # item_group_info_list
    r.f32()  # discard_offset_y
    r.u8()   # hide_from_inventory_on_pop_item
    r.u8()   # is_shield_item
    r.u8()   # is_tower_shield_item
    r.u8()   # is_wild
    r.u32()  # packed_item_info
    r.u32()  # unpacked_item_info
    r.u32()  # convert_item_info_by_drop_npc
    r.u32()  # look_detail_game_advice_info_wrapper
    r.u32()  # look_detail_mission_info
    r.u8()   # enable_alert_system_to_ui
    r.u8()   # usable_alert
    r.u8()   # is_save_game_data_at_use_item
    r.u8()   # is_logout_at_use_item
    r.u32()  # shared_cool_time_group_name_hash
    r.carray(lambda: (r.u64(), r.u32()))  # item_bundle_data_list
    r.coptional(lambda: read_money_type_define(r))
    r.cstring()  # emoji_texture_id
    r.u8()   # enable_equip_in_clone_actor
    r.u8()   # is_blocked_store_sell
    r.u8()   # is_preorder_item
    r.i64()  # respawn_time_seconds
    r.u16()  # max_endurance
    r.carray(lambda: read_repair_data(r))

    return string_key, display_name, equip_type_hash, start, all_tg


# ── Helpers ──────────────────────────────────────────────────────────────────

def find_entry(entries, name):
    matches = [e for e in entries if name.lower() in e.path.lower()]
    exact = [e for e in matches
             if os.path.basename(e.path).lower() == name.lower()]
    return exact[0] if exact else (matches[0] if len(matches) == 1 else None)


def extract_raw(entry):
    read_size = entry.comp_size if entry.compressed else entry.orig_size
    with open(entry.paz_file, 'rb') as f:
        f.seek(entry.offset)
        data = f.read(read_size)
    if entry.compressed and entry.compression_type == 2:
        data = lz4.block.decompress(data, uncompressed_size=entry.orig_size)
    return data


def hash_hex_le(h):
    return struct.pack('<I', h).hex()


def read_pabgh_offsets(header, item_count):
    entries = []
    for i in range(item_count):
        base = 2 + i * 8
        key_hash = struct.unpack_from('<I', header, base)[0]
        body_off = struct.unpack_from('<I', header, base + 4)[0]
        entries.append((key_hash, body_off))
    return entries


def is_damiane_exclusive(tg_entries):
    """True if tribe_gender_list contains ONLY Damiane hashes."""
    if not tg_entries:
        return False
    hashes = {e["hash"] for e in tg_entries}
    return hashes <= DAMIANE_HASHES and len(hashes) > 0


def is_weapon_item(equip_type_hash, string_key):
    """True if this item is a weapon (not armor/accessory/tool/misc)."""
    if equip_type_hash in DAMIANE_WEAPON_EQUIP_TYPES:
        return True
    if any(kw in string_key for kw in ARMOR_KEYWORDS):
        return False
    return False


def classify_equip_type(equip_type_hash):
    """Return human-readable equip type if known."""
    if equip_type_hash in DAMIANE_WEAPON_EQUIP_TYPES:
        return DAMIANE_WEAPON_EQUIP_TYPES[equip_type_hash]
    ALL_EQUIP_TYPES = {
        0x5E703280: "OneHandSword", 0x9AA51C79: "OneHandAxe",
        0x8ABF57BD: "OneHandMace", 0xDE6128EF: "OneHandHammer",
        0x728833A5: "OneHandDagger", 0x0ED8D272: "OneHandBow",
        0x0F51EFD8: "OneHandShield", 0x4F872F9B: "OneHandTowerShield",
        0x3338361E: "OneHandFist", 0x0B6108CA: "OneHandCannon",
        0x28485C4E: "OneHandDrill", 0xF2A3A388: "OneHandSaw",
        0x97E78510: "OneHandFan", 0xEB98A5A8: "OneHandBomb",
        0x874C8C32: "OneHandTorch", 0x1730F7FD: "OneHandCrossBow",
        0x05BC0813: "OneHandBola", 0xC5866CD6: "OneHandFlail",
        0x40C9FFE9: "TwoHandSword", 0x22E47DDD: "TwoHandAxe",
        0xADBE7BEC: "TwoHandSpear", 0xBC2F3F29: "TwoHandGiantSpear",
        0xE794F5F2: "TwoHandPike", 0xCE08E69C: "TwoHandHalberd",
        0x24060457: "TwoHandHammer", 0xBBC201F5: "TwoHandWarHammer",
        0x3951830B: "TwoHandGiantHammer", 0x7D93E56A: "TwoHandGiantMace",
        0xFA99728D: "TwoHandMace", 0xBDF190E2: "TwoHandFlail",
        0x265E46C6: "TwoHandGiantSword", 0x14518269: "TwoHandGiantAxe",
        0x1598C151: "TwoHandScythe", 0x24C88C23: "TwoHandFlag",
        0x3A1D8290: "TwoHandCannon", 0xFEBB574A: "TwoHandRod",
        0xE46FB8BC: "TwoHandFlamethrower", 0x6AC27C72: "TwoHandIcethrower",
        0x26D56888: "TwoHandLightningthrower",
        0x33E39AC3: "TwoHandBlowPipe", 0x3249321B: "Gauntlet",
        0x2EE1B6AB: "RobotFist",
    }
    return ALL_EQUIP_TYPES.get(equip_type_hash, f"Unknown(0x{equip_type_hash:08X})")


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print("Usage: python build_weapon_mod.py <game_dir> [options]")
        print("  --list           List ALL Damiane-exclusive items")
        print("  --list-weapons   List only weapon items")
        print("  --build          Build the weapon mod JSON")
        print("  --test <name>    Build mod for a single item")
        sys.exit(1)

    game_dir = sys.argv[1]
    paz_dir = os.path.join(game_dir, GAME_PAZ_FOLDER)
    pamt_path = os.path.join(paz_dir, "0.pamt")

    list_all = "--list" in sys.argv
    list_weapons = "--list-weapons" in sys.argv
    build_mode = "--build" in sys.argv
    test_mode = "--test" in sys.argv
    test_item = None
    if test_mode:
        ti = sys.argv.index("--test")
        if ti + 1 < len(sys.argv) and not sys.argv[ti + 1].startswith("-"):
            test_item = sys.argv[ti + 1]

    script_dir = os.path.dirname(os.path.abspath(__file__))
    log_path = os.path.join(script_dir, "weapon_mod_build.txt")
    log = open(log_path, 'w', encoding='utf-8')

    def out(msg=""):
        print(msg)
        log.write(msg + "\n")

    out("=" * 70)
    out("KLIFF USES DAMIANE WEAPONS — Item Mod Builder")
    out("=" * 70)

    out("\n[1] Parsing PAMT index...")
    entries = parse_pamt(pamt_path, paz_dir=paz_dir)

    out("[2] Extracting iteminfo...")
    body_entry = find_entry(entries, "iteminfo.pabgb")
    header_entry = find_entry(entries, "iteminfo.pabgh")
    body = extract_raw(body_entry)
    header = extract_raw(header_entry)

    item_count = struct.unpack_from('<H', header, 0)[0]
    out(f"    {item_count} items, body {len(body):,} bytes")

    pabgh_table = read_pabgh_offsets(header, item_count)

    out("\n[3] Scanning for Damiane-exclusive items...")
    r = Reader(body)
    all_damiane_items = []
    weapon_items = []
    errors = 0

    for i in range(item_count):
        start = r.off
        try:
            string_key, display_name, equip_type_hash, item_start, tg_entries = scan_item(r)
        except Exception as e:
            errors += 1
            if errors <= 3:
                out(f"    WARN: parse error at item #{i} offset 0x{start:X}: {e}")
            if i + 1 < item_count:
                r.off = pabgh_table[i + 1][1]
            else:
                break
            continue

        if not is_damiane_exclusive(tg_entries):
            continue

        if string_key in EXCLUDED_ITEMS:
            continue

        equip_name = classify_equip_type(equip_type_hash)
        is_weapon = equip_type_hash in DAMIANE_WEAPON_EQUIP_TYPES

        item_info = {
            "idx": i,
            "key": string_key,
            "display_name": display_name,
            "equip_type_hash": equip_type_hash,
            "equip_type_name": equip_name,
            "is_weapon": is_weapon,
            "item_start": item_start,
            "tg_entries": [e for e in tg_entries if e["hash"] in DAMIANE_HASHES],
        }

        all_damiane_items.append(item_info)
        if is_weapon:
            weapon_items.append(item_info)

    out(f"    Total Damiane-exclusive items: {len(all_damiane_items)}")
    out(f"    Of those, weapon items: {len(weapon_items)}")
    if errors:
        out(f"    Parse errors: {errors}")

    # ── List modes ──
    if list_all:
        out(f"\n{'─'*90}")
        out("ALL DAMIANE-EXCLUSIVE ITEMS")
        out(f"{'─'*90}")
        for item in all_damiane_items:
            marker = " [WEAPON]" if item["is_weapon"] else ""
            dn = f" ({item['display_name']})" if item["display_name"] else ""
            out(f"  {item['key']:55s} {item['equip_type_name']:30s} {len(item['tg_entries'])}h{marker}{dn}")
        log.close()
        return

    if list_weapons:
        out(f"\n{'─'*90}")
        out("DAMIANE-EXCLUSIVE WEAPON ITEMS")
        out(f"{'─'*90}")
        for item in weapon_items:
            dn = f" ({item['display_name']})" if item["display_name"] else ""
            out(f"  {item['key']:55s} {item['equip_type_name']:25s} {len(item['tg_entries'])}h{dn}")
        log.close()
        return

    # ── Build mode ──
    if not build_mode and not test_mode:
        out("\nNo action specified. Use --list, --list-weapons, --build, or --test <name>")
        log.close()
        return

    targets = weapon_items
    if test_mode and test_item:
        targets = [t for t in targets if test_item.lower() in t["key"].lower()]
        out(f"\n    Test mode: filtering for '{test_item}' → {len(targets)} items")

    if not targets:
        out("\n    No weapon items to patch.")
        log.close()
        return

    # ── Self-validate offsets ──
    out(f"\n[4] Self-validating {len(targets)} items against raw body data...")
    valid = 0
    invalid = 0
    for target in targets:
        for h_entry in target["tg_entries"]:
            abs_off = h_entry["abs_offset"]
            expected_hash = h_entry["hash"]
            if abs_off + 4 <= len(body):
                actual = struct.unpack_from('<I', body, abs_off)[0]
                if actual == expected_hash:
                    valid += 1
                else:
                    invalid += 1
                    if invalid <= 3:
                        out(f"    MISMATCH: {target['key']} @ 0x{abs_off:X}: "
                            f"expected 0x{expected_hash:08X}, got 0x{actual:08X}")
            else:
                invalid += 1

    out(f"    Validation: {valid} OK, {invalid} MISMATCH")

    if invalid > 0 and valid == 0:
        out("\n    FATAL: ALL offsets fail validation.")
        log.close()
        sys.exit(1)

    # ── Structural context validation ──
    out("\n[5] Structural context validation...")
    context_ok = 0
    context_bad = 0
    clean_targets = []
    for target in targets:
        hashes = sorted(target["tg_entries"], key=lambda e: e["abs_offset"])
        if not hashes:
            continue

        first_off = hashes[0]["abs_offset"]
        last_off = hashes[-1]["abs_offset"]
        passes = True

        count_off = first_off - 4
        if count_off >= 0 and count_off + 4 <= len(body):
            stored_count = struct.unpack_from('<I', body, count_off)[0]
            if stored_count != len(hashes):
                out(f"    CONTEXT FAIL: {target['key']} — "
                    f"count={stored_count}, found {len(hashes)}")
                passes = False
        else:
            passes = False

        craft_off = last_off + 4
        if craft_off < len(body):
            craft_byte = body[craft_off]
            if craft_byte not in (0, 1):
                out(f"    CONTEXT FAIL: {target['key']} — "
                    f"is_craft_material=0x{craft_byte:02X}")
                passes = False
        else:
            passes = False

        if passes:
            context_ok += 1
            clean_targets.append(target)
        else:
            context_bad += 1

    out(f"    Context: {context_ok} OK, {context_bad} REJECTED")
    targets = clean_targets

    if not targets:
        out("\n    No valid targets after validation.")
        log.close()
        return

    # ── Generate JSON patch ──
    out(f"\n[6] Generating JSON patch...")
    changes = []
    seen_offsets = {}
    for target in targets:
        for h_entry in target["tg_entries"]:
            old_hash = h_entry["hash"]
            new_hash = DAMIANE_TO_KLIFF[old_hash]
            abs_off = h_entry["abs_offset"]

            if abs_off + 4 > len(body):
                continue
            actual = struct.unpack_from('<I', body, abs_off)[0]
            if actual != old_hash:
                continue

            if abs_off in seen_offsets:
                continue
            seen_offsets[abs_off] = target["key"]

            changes.append({
                "offset": abs_off,
                "original": hash_hex_le(old_hash),
                "patched": hash_hex_le(new_hash),
                "label": f"{target['key']} ({target['equip_type_name']}) tribe 0x{old_hash:08X}->0x{new_hash:08X}",
            })

    changes.sort(key=lambda c: c["offset"])

    mod = {
        "modinfo": {
            "title": "Kliff Uses Damiane Weapons",
            "version": "1.0",
            "author": "Benreuveni",
            "description": (
                "Allows Kliff to equip Damiane-exclusive weapons (rapier, musket, "
                "pistol, shotgun, right-hand shield). Use alongside the equipslotinfo "
                "patch that adds these weapon types to Kliff's equip slots."
            ),
        },
        "patches": [
            {
                "game_file": "gamedata/binary__/client/bin/iteminfo.pabgb",
                "source_group": GAME_PAZ_FOLDER,
                "changes": changes,
            }
        ],
    }

    out_dir = os.path.join(script_dir, "mod_output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "kliff_uses_damiane_weapons.json")

    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(mod, f, indent=4)

    out(f"\n    Generated {len(changes)} patches across {len(targets)} items:")
    by_type = {}
    for target in targets:
        n = len([h for h in target["tg_entries"]
                 if any(c["offset"] == h["abs_offset"] for c in changes)])
        if n:
            etype = target["equip_type_name"]
            by_type.setdefault(etype, []).append(target["key"])
            dn = f" ({target['display_name']})" if target["display_name"] else ""
            out(f"      {target['key']:50s} {etype:20s} {n}h{dn}")

    out(f"\n    By weapon type:")
    for etype, items in sorted(by_type.items()):
        out(f"      {etype}: {len(items)} items")

    out(f"\n    Mod file: {os.path.abspath(out_path)}")

    out(f"\n{'='*70}")
    out("NEXT STEPS")
    out(f"{'='*70}")
    out("  1. Install kliff_uses_damiane_weapons.json in mod manager (iteminfo patches)")
    out("  2. Also install the equipslotinfo patch from patch_damiane_weapons.py")
    out("  3. Both are needed: equipslotinfo allows the type, iteminfo allows the items")
    out(f"{'='*70}")

    log.close()


if __name__ == "__main__":
    main()
