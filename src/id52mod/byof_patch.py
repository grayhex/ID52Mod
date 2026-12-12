"""Compact, zero-proprietary BYOF binary patch format (.id52patch) for ID52Mod (Issue #54).

Format layout (schema 1):
  - 8 bytes:   Magic b"ID52P01\\x00"
  - 4 bytes:   u32 BE header_json_length
  - N bytes:   UTF-8 JSON header (metadata, source/target SHA-256s, header_versions, safety fields)
  - M bytes:   Gzip-compressed sparse edit stream:
                 u32 BE record_count
                 Repeated record_count times:
                   u8     component_index (0 = component1, 3 = component4; 1 & 2 strictly forbidden)
                   u32 BE byte_offset
                   u32 BE byte_length
                   bytes  replacement_bytes (ONLY changed/authored mod bytes — zero unmodified stock bytes)

Security & copyright invariant:
  - Contains ZERO unmodified stock Icom bytes, ZERO before-bytes, ZERO component 2/3 data,
    and strictly rejects any edit touching the resident boot block (component1[0x1FE000:]).
  - Applying a .id52patch to the verified official stock .dat reproduces the target .dat
    bit-for-bit in both Python and browser-native JavaScript (web/byof-poc/id52_patcher.js).
"""

from __future__ import annotations

import gzip
import json
import struct

from .beta_firmware import COMP1_BOOT_BLOCK_OFFSET
from .container import DAT_TRAILER, digest, extract_stored_blocks, pack, unpack

PATCH_MAGIC = b"ID52P01\x00"
PATCH_SCHEMA = 1
ALLOWED_COMPONENT_INDICES = frozenset({0, 3})  # component1 (index 0) and component4 (index 3) only


def _sparse_diff_runs(stock: bytes, target: bytes) -> list[tuple[int, bytes]]:
    """Return minimal contiguous (offset, new_bytes) runs where target differs from stock."""
    if len(stock) != len(target):
        raise ValueError(f"Component size mismatch: stock={len(stock)}, target={len(target)}")
    runs: list[tuple[int, bytes]] = []
    n = len(stock)
    i = 0
    while i < n:
        if stock[i] == target[i]:
            i += 1
            continue
        start = i
        i += 1
        while i < n and stock[i] != target[i]:
            i += 1
        runs.append((start, target[start:i]))
    return runs


def create_byof_patch(
    stock_dat: bytes,
    target_dat: bytes,
    *,
    mod_version: str,
    release: str,
    native_rx_enabled: bool = False,
    safe_mode_key: str | None = None,
    optional_features: dict | None = None,
) -> tuple[bytes, dict]:
    """Create a compact zero-proprietary .id52patch container from stock and target DAT bytes."""
    stock_imgs, stock_manifest = unpack(stock_dat)
    target_imgs, target_manifest = unpack(target_dat)

    stock_c = [bytes(data) for _, data in stock_imgs]
    target_c = [bytes(data) for _, data in target_imgs]

    # Hard safety invariants: components 2 & 3 and boot block MUST be identical
    if stock_c[1] != target_c[1]:
        raise ValueError("BYOF patch refuses changes to component 2")
    if stock_c[2] != target_c[2]:
        raise ValueError("BYOF patch refuses changes to component 3")
    if stock_c[0][COMP1_BOOT_BLOCK_OFFSET:] != target_c[0][COMP1_BOOT_BLOCK_OFFSET:]:
        raise ValueError("BYOF patch refuses changes to resident boot block (0x1FE000..0x1FFFFF)")

    records: list[tuple[int, int, bytes]] = []
    for comp_idx in (0, 3):
        for off, new_bytes in _sparse_diff_runs(stock_c[comp_idx], target_c[comp_idx]):
            if comp_idx == 0 and off + len(new_bytes) > COMP1_BOOT_BLOCK_OFFSET:
                raise ValueError("Edit overlaps resident boot block")
            records.append((comp_idx, off, new_bytes))

    if not records:
        raise ValueError("Target DAT has no differences from stock DAT")

    raw_stream = bytearray()
    raw_stream.extend(struct.pack(">I", len(records)))
    total_patched = 0
    for comp_idx, off, new_bytes in records:
        raw_stream.extend(struct.pack(">BII", comp_idx, off, len(new_bytes)))
        raw_stream.extend(new_bytes)
        total_patched += len(new_bytes)

    # Deterministic gzip (mtime=0) so repeated builds produce identical .id52patch SHA-256
    payload_gz = gzip.compress(bytes(raw_stream), compresslevel=9, mtime=0)

    header = {
        "schema": PATCH_SCHEMA,
        "format": "id52mod-byof-patch-v1",
        "mod_version": mod_version,
        "release": release,
        "native_rx_enabled": bool(native_rx_enabled),
        "safe_mode_key": safe_mode_key,
        "source_dat_sha256": stock_manifest["input_sha256"],
        "target_dat_sha256": target_manifest["input_sha256"],
        "source_components_sha256": {
            f"component{i + 1}": digest(stock_c[i]) for i in range(4)
        },
        "target_components_sha256": {
            f"component{i + 1}": digest(target_c[i]) for i in range(4)
        },
        "header_versions": target_manifest["header_versions"],
        "trailer_hex": target_manifest["trailer_hex"],
        "edit_count": len(records),
        "total_patched_bytes": total_patched,
        "payload_compressed_bytes": len(payload_gz),
        "payload_sha256": digest(payload_gz),
    }
    if optional_features:
        validated_features = {}
        for feat_name, spec in optional_features.items():
            comp_i = int(spec["component"])
            off_i = int(spec["offset"])
            def_b = int(spec["default_byte"])
            ena_b = int(spec["enabled_byte"])
            if comp_i != 0 or not (0 <= off_i < COMP1_BOOT_BLOCK_OFFSET):
                raise ValueError(f"Optional feature {feat_name!r} targets invalid component/offset")
            if not (0 <= def_b <= 0xFF and 0 <= ena_b <= 0xFF):
                raise ValueError(f"Optional feature {feat_name!r} has invalid byte values")
            if target_c[0][off_i] != def_b:
                raise ValueError(f"Optional feature {feat_name!r} default_byte mismatch at 0x{off_i:x}")
            validated_features[feat_name] = {
                "component": comp_i,
                "offset": off_i,
                "default_byte": def_b,
                "enabled_byte": ena_b,
                "enabled_component1_sha256": str(spec["enabled_component1_sha256"]),
                "enabled_dat_sha256": str(spec["enabled_dat_sha256"]),
                "enabled_dat_size": int(spec["enabled_dat_size"]),
            }
        header["optional_features"] = validated_features
    header_bytes = json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")
    blob = PATCH_MAGIC + struct.pack(">I", len(header_bytes)) + header_bytes + payload_gz
    return blob, header


def parse_byof_patch(patch_bytes: bytes) -> tuple[dict, list[tuple[int, int, bytes]]]:
    """Parse and validate a .id52patch binary container."""
    if len(patch_bytes) < 12 or patch_bytes[:8] != PATCH_MAGIC:
        raise ValueError("Invalid .id52patch magic header")
    (hdr_len,) = struct.unpack_from(">I", patch_bytes, 8)
    if hdr_len == 0 or 12 + hdr_len >= len(patch_bytes):
        raise ValueError("Corrupt .id52patch header length")
    header = json.loads(patch_bytes[12:12 + hdr_len].decode("utf-8"))
    if header.get("schema") != PATCH_SCHEMA or header.get("format") != "id52mod-byof-patch-v1":
        raise ValueError(f"Unsupported .id52patch schema: {header.get('schema')!r}")
    payload_gz = patch_bytes[12 + hdr_len:]
    if digest(payload_gz) != header.get("payload_sha256"):
        raise ValueError(".id52patch compressed payload SHA-256 mismatch")

    raw_stream = gzip.decompress(payload_gz)
    if len(raw_stream) < 4:
        raise ValueError("Truncated .id52patch edit stream")
    (count,) = struct.unpack_from(">I", raw_stream, 0)
    if count != header.get("edit_count"):
        raise ValueError(f".id52patch edit count mismatch: {count} != {header.get('edit_count')}")

    pos = 4
    records: list[tuple[int, int, bytes]] = []
    for _ in range(count):
        if pos + 9 > len(raw_stream):
            raise ValueError("Truncated .id52patch edit header")
        comp_idx, off, length = struct.unpack_from(">BII", raw_stream, pos)
        pos += 9
        if comp_idx not in ALLOWED_COMPONENT_INDICES:
            raise ValueError(f".id52patch forbids edits to component {comp_idx + 1}")
        if length == 0 or pos + length > len(raw_stream):
            raise ValueError("Truncated .id52patch edit payload")
        if comp_idx == 0 and off + length > COMP1_BOOT_BLOCK_OFFSET:
            raise ValueError(".id52patch edit overlaps resident boot block")
        records.append((comp_idx, off, raw_stream[pos:pos + length]))
        pos += length
    if pos != len(raw_stream):
        raise ValueError("Trailing bytes in .id52patch edit stream")
    return header, records


def apply_byof_patch(
    stock_dat: bytes,
    patch_bytes: bytes,
    *,
    preload_packs_mr: bool = False,
) -> tuple[bytes, dict]:
    """Apply a verified .id52patch to an official stock .dat and verify bit-exact target SHA-256."""
    header, records = parse_byof_patch(patch_bytes)
    actual_src_sha = digest(stock_dat)
    if actual_src_sha != header["source_dat_sha256"]:
        raise ValueError(
            f"Source DAT SHA-256 mismatch: expected {header['source_dat_sha256']}, got {actual_src_sha}"
        )

    stock_imgs, _ = unpack(stock_dat)
    stock_blocks = [block for block, _ in extract_stored_blocks(stock_dat)]
    comps = [bytearray(data) for _, data in stock_imgs]

    for comp_idx, off, new_bytes in records:
        if off + len(new_bytes) > len(comps[comp_idx]):
            raise ValueError(f"Edit offset 0x{off:x}+{len(new_bytes)} out of range for component {comp_idx + 1}")
        comps[comp_idx][off:off + len(new_bytes)] = new_bytes

    for i in range(4):
        expected_c_sha = header["target_components_sha256"][f"component{i + 1}"]
        actual_c_sha = digest(bytes(comps[i]))
        if actual_c_sha != expected_c_sha:
            raise ValueError(f"Component {i + 1} SHA-256 mismatch after patch apply")

    expected_dat_sha = header["target_dat_sha256"]
    if preload_packs_mr:
        feat = (header.get("optional_features") or {}).get("preload_packs_mr")
        if not feat:
            raise ValueError("This .id52patch does not support optional preload_packs_mr")
        off_i = int(feat["offset"])
        if feat.get("component") != 0 or not (0 <= off_i < COMP1_BOOT_BLOCK_OFFSET):
            raise ValueError("Invalid preload_packs_mr feature offset in .id52patch")
        comps[0][off_i] = int(feat["enabled_byte"]) & 0xFF
        if digest(bytes(comps[0])) != feat["enabled_component1_sha256"]:
            raise ValueError("Component 1 SHA-256 mismatch after enabling preload_packs_mr")
        expected_dat_sha = feat["enabled_dat_sha256"]

    trailer = bytes.fromhex(header.get("trailer_hex", DAT_TRAILER.hex()))
    out_dat = pack(
        [
            ("component1.bin", bytes(comps[0])),
            ("component2.bin", bytes(comps[1])),
            ("component3.bin", bytes(comps[2])),
            ("component4.bin", bytes(comps[3])),
        ],
        header["header_versions"],
        trailer=trailer,
        preserved_blocks=(None, stock_blocks[1], stock_blocks[2], None),
        verify=True,
    )
    out_sha = digest(out_dat)
    if out_sha != expected_dat_sha:
        raise ValueError(
            f"Repacked DAT SHA-256 mismatch: expected {expected_dat_sha}, got {out_sha}"
        )
    return out_dat, {
        "mod_version": header["mod_version"],
        "release": header["release"],
        "source_dat_sha256": actual_src_sha,
        "output_dat_sha256": out_sha,
        "patch_sha256": digest(patch_bytes),
        "edit_count": header["edit_count"],
        "preload_packs_mr": bool(preload_packs_mr),
        "bit_exact_match": True,
    }
