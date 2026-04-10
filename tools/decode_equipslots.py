"""Decode equipslotinfo to compare weapon types across all characters.

Extracts directly from game PAZ archives — no pre-extraction needed.
Produces a comparison showing what each character can equip and
highlights differences vs Kliff (Key=1).

Usage:
    python decode_equipslots.py <game_dir>

Requires: paz_parse.py (from lib/), lz4

Output: equipslot_comparison.txt in the same directory as this script.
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


# ── PAZ extraction helpers ──────────────────────────────────────────────────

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
    return data


# ── Decoders ─────────────────────────────────────────────────────────────────

def decode_equiptypeinfo(body, header):
    """Build hash -> name mapping from equiptypeinfo."""
    count = struct.unpack_from('<H', header, 0)[0]
    hash_to_name = {}

    for i in range(count):
        off = 2 + i * 8
        h = struct.unpack_from('<I', header, off)[0]
        body_off = struct.unpack_from('<I', header, off + 4)[0]

        if body_off < len(body):
            h_check = struct.unpack_from('<I', body, body_off)[0]
            if h_check == h:
                name_len = struct.unpack_from('<I', body, body_off + 4)[0]
                name_start = body_off + 8
                name_end = name_start + name_len
                if name_end <= len(body):
                    name = body[name_start:name_end].decode('ascii', errors='replace').rstrip('\x00')
                    hash_to_name[h] = name

    return hash_to_name


def extract_equip_types(entry_data, body_off, hash_to_name):
    """Scan an entry's raw bytes for recognized equip type hashes.

    Returns a deduplicated list of (abs_offset, hash, name) tuples,
    keeping only the first occurrence of each hash.
    """
    results = []
    seen = set()
    pos = 0
    while pos < len(entry_data) - 3:
        h = struct.unpack_from('<I', entry_data, pos)[0]
        if h in hash_to_name and h not in seen:
            results.append((pos + body_off, h, hash_to_name[h]))
            seen.add(h)
        pos += 1
    return results


def decode_all_configs(body, header, hash_to_name):
    """Decode all equipslotinfo entries. Returns dict of key -> set of type names."""
    count = struct.unpack_from('<H', header, 0)[0]

    entries = []
    for i in range(count):
        off = 2 + i * 8
        key = struct.unpack_from('<I', header, off)[0]
        body_off = struct.unpack_from('<I', header, off + 4)[0]
        entries.append((key, body_off))

    entries.sort(key=lambda x: x[1])

    configs = {}
    raw_details = {}

    for idx, (key, body_off) in enumerate(entries):
        next_off = entries[idx + 1][1] if idx + 1 < len(entries) else len(body)
        entry_data = body[body_off:next_off]
        entry_size = next_off - body_off

        types_found = extract_equip_types(entry_data, body_off, hash_to_name)
        type_names = {name for _, _, name in types_found}
        configs[key] = type_names
        raw_details[key] = {
            "offset": body_off,
            "size": entry_size,
            "types": types_found,
        }

    return configs, raw_details


# ── Report generation ────────────────────────────────────────────────────────

def build_report(configs, raw_details, hash_to_name):
    lines = []

    kliff_types = configs.get(KLIFF_KEY, set())

    lines.append("=" * 80)
    lines.append("EQUIP SLOT COMPARISON — All Characters vs Kliff (Key=1)")
    lines.append("=" * 80)

    lines.append(f"\nTotal configs: {len(configs)}")
    lines.append(f"Total known equip type names: {len(hash_to_name)}")

    # ── Kliff's config ──
    lines.append(f"\n{'─' * 80}")
    lines.append(f"KLIFF (Key={KLIFF_KEY})")
    lines.append(f"{'─' * 80}")
    detail = raw_details.get(KLIFF_KEY)
    if detail:
        lines.append(f"  Offset: 0x{detail['offset']:04X}  |  Size: {detail['size']} bytes")
        lines.append(f"  Weapon types ({len(kliff_types)}):")
        for _, h, name in sorted(detail["types"], key=lambda x: x[2]):
            lines.append(f"    {name:35s} (0x{h:08X})")
    else:
        lines.append("  NOT FOUND — Key=1 missing from equipslotinfo!")

    # ── Every other config ──
    for key in sorted(configs.keys()):
        if key == KLIFF_KEY:
            continue
        other_types = configs[key]
        detail = raw_details[key]

        only_in_other = sorted(other_types - kliff_types)
        only_in_kliff = sorted(kliff_types - other_types)
        shared = sorted(kliff_types & other_types)

        lines.append(f"\n{'─' * 80}")
        lines.append(f"CONFIG Key={key} (0x{key:04X})")
        lines.append(f"{'─' * 80}")
        lines.append(f"  Offset: 0x{detail['offset']:04X}  |  Size: {detail['size']} bytes")
        lines.append(f"  Total weapon types: {len(other_types)}")
        lines.append(f"  Shared with Kliff: {len(shared)}")

        if only_in_other:
            lines.append(f"\n  UNIQUE to this config (Kliff CANNOT use these — {len(only_in_other)}):")
            for name in only_in_other:
                lines.append(f"    + {name}")

        if only_in_kliff:
            lines.append(f"\n  MISSING from this config (Kliff CAN but this config CANNOT — {len(only_in_kliff)}):")
            for name in only_in_kliff:
                lines.append(f"    - {name}")

        if not only_in_other and not only_in_kliff:
            lines.append(f"  [Identical weapon set to Kliff]")

    # ── Summary: all types Kliff is missing ──
    all_other_types = set()
    for key, types in configs.items():
        if key != KLIFF_KEY:
            all_other_types |= types

    kliff_missing = sorted(all_other_types - kliff_types)

    lines.append(f"\n\n{'=' * 80}")
    lines.append(f"SUMMARY: Weapon types Kliff is missing ({len(kliff_missing)})")
    lines.append(f"{'=' * 80}")
    if kliff_missing:
        for name in kliff_missing:
            owners = sorted(key for key, types in configs.items()
                            if key != KLIFF_KEY and name in types)
            owner_str = ", ".join(f"Key={k}" for k in owners)
            lines.append(f"  {name:35s}  found in: {owner_str}")
    else:
        lines.append("  Kliff already has every weapon type! Nothing to add.")

    # ── Full hash-to-name table ──
    lines.append(f"\n\n{'=' * 80}")
    lines.append(f"HASH -> NAME MAPPING ({len(hash_to_name)} equip types)")
    lines.append(f"{'=' * 80}")
    for h in sorted(hash_to_name.keys()):
        name = hash_to_name[h]
        in_kliff = "  [Kliff]" if name in kliff_types else ""
        lines.append(f"  0x{h:08X} = {name}{in_kliff}")

    return '\n'.join(lines)


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) < 2:
        print("Usage: python decode_equipslots.py <game_dir>")
        print("  <game_dir> = folder containing 0008/")
        sys.exit(1)

    game_dir = sys.argv[1]
    paz_dir = os.path.join(game_dir, GAME_PAZ_FOLDER)
    pamt_path = os.path.join(paz_dir, "0.pamt")

    if not os.path.exists(pamt_path):
        print(f"ERROR: {pamt_path} not found")
        print(f"Make sure <game_dir> contains {GAME_PAZ_FOLDER}/0.pamt")
        sys.exit(1)

    print("[1] Parsing PAMT index...")
    entries = parse_pamt(pamt_path, paz_dir=paz_dir)
    print(f"    {len(entries)} entries")

    print("[2] Extracting equiptypeinfo...")
    eti_body_e = find_entry(entries, "equiptypeinfo.pabgb")
    eti_head_e = find_entry(entries, "equiptypeinfo.pabgh")
    if not eti_body_e or not eti_head_e:
        print("ERROR: Could not find equiptypeinfo files in PAMT")
        sys.exit(1)
    eti_body = extract_raw(eti_body_e)
    eti_head = extract_raw(eti_head_e)
    print(f"    body: {len(eti_body):,} bytes, header: {len(eti_head):,} bytes")

    print("[3] Extracting equipslotinfo...")
    esi_body_e = find_entry(entries, "equipslotinfo.pabgb")
    esi_head_e = find_entry(entries, "equipslotinfo.pabgh")
    if not esi_body_e or not esi_head_e:
        print("ERROR: Could not find equipslotinfo files in PAMT")
        sys.exit(1)
    esi_body = extract_raw(esi_body_e)
    esi_head = extract_raw(esi_head_e)
    print(f"    body: {len(esi_body):,} bytes, header: {len(esi_head):,} bytes")

    print("[4] Decoding equip types...")
    hash_to_name = decode_equiptypeinfo(eti_body, eti_head)
    print(f"    {len(hash_to_name)} named types")

    print("[5] Decoding all slot configs...")
    configs, raw_details = decode_all_configs(esi_body, esi_head, hash_to_name)
    print(f"    {len(configs)} character configs")

    print("[6] Building comparison report...")
    report = build_report(configs, raw_details, hash_to_name)

    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "equipslot_comparison.txt")
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(report)

    print(f"\nDone! Report written to:")
    print(f"  {os.path.abspath(out_path)}")
    print(f"\nPlease share this file so we can plan the weapon patch.")


if __name__ == "__main__":
    main()
