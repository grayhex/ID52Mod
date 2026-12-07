"""Compile the complete Russian UI string pool into verified component 1 0xFF flash slack."""

import json
from pathlib import Path
import struct

from id52mod.localization import measure
from id52mod.ui_labels import (
    BASE,
    PROTECTED_STRING_POINTERS,
    STRING_POOL_MAX_SIZE,
    STRING_POOL_VA,
    encode_prefixed_ui_string,
)


STRINGS_FILE = Path(__file__).with_name("ru_strings.json")
EXCLUDED_STOCK_TARGETS = frozenset({
    0x55B18,  # SPEECH Language shared '英語'
    0x55B1D,  # SPEECH Language shared '日本語'
})
# Japanese IME kana voicing/small-kana cycling table (0x585e0..0x587ff): never redirect!
EXCLUDED_STOCK_RANGES = (
    range(0x53F40, 0x54020),  # Hiragana/Katakana input keyboard strings
    range(0x585E0, 0x58800),  # Kana dakuten/handakuten cycling table
)


def load_translations():
    data = json.loads(STRINGS_FILE.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not data:
        raise ValueError("ru_strings.json must be a non-empty {japanese: russian} mapping")
    return data


def _read_stock_jp_string(c1, target_off):
    if target_off <= 0 or c1[target_off - 1] != 0:
        return None
    end = c1.find(b"\0", target_off, min(len(c1), target_off + 200))
    if end == -1 or end == target_off:
        return None
    raw = c1[target_off:end]
    prefix = raw[0] if len(raw) > 1 and 1 <= raw[0] <= 0x1F else 0
    body = raw[1:] if prefix else raw
    try:
        text = body.decode("shift_jis")
    except UnicodeDecodeError:
        return None
    return prefix, text, len(raw)


def ru_string_pool_edits(outdir, layout, font_path=None):
    """Build one verified string-pool binary edit and all redirected data-space string pointers."""
    translations = load_translations()
    c1 = layout.originals["component1"]
    c4 = layout.originals["component4"]

    # Collect every aligned 32-bit BE data-space pointer into 0x4f000..0x65000 whose target
    # is a real NUL-delimited Japanese UI string present in ru_strings.json.
    pointer_records = []
    for ptr_off in range(0, 0x80000, 4):
        if ptr_off in PROTECTED_STRING_POINTERS:
            continue
        va, = struct.unpack_from(">I", c1, ptr_off)
        if not (BASE + 0x4F000 <= va < BASE + 0x65000):
            continue
        target_off = va - BASE
        if target_off in EXCLUDED_STOCK_TARGETS or any(target_off in rng for rng in EXCLUDED_STOCK_RANGES):
            continue
        parsed = _read_stock_jp_string(c1, target_off)
        if parsed is None:
            continue
        prefix, jp_text, stock_len = parsed
        ru_text = translations.get(jp_text)
        if ru_text is None:
            continue
        # Detect verified {ptr, u8_len, 0, 0, 0} descriptors (e.g. 0xffe3xxxx status/dialog/FM tables)
        # so the explicit byte_len passed to 0xfff121d7 is updated alongside the relocated pointer.
        has_len_field = (
            ptr_off + 8 <= len(c1)
            and c1[ptr_off + 4] == stock_len
            and c1[ptr_off + 5:ptr_off + 8] == b"\x00\x00\x00"
        )
        pointer_records.append((ptr_off, target_off, prefix, jp_text, ru_text, stock_len if has_len_field else None))

    if not pointer_records:
        raise ValueError("No Japanese UI string pointers matched ru_strings.json")

    # Pack deduplicated (prefix, ru_text) entries deterministically into the 0x190000 pool.
    pool = bytearray()
    intern = {}
    pointer_edits = []
    validated_texts = set()
    for ptr_off, target_off, prefix, _, ru_text, stock_len in pointer_records:
        if ru_text not in validated_texts:
            for line in ru_text.split("\n"):
                if not line:
                    continue
                for font_id in (0, 3, 4):
                    glyphs, _ = measure(layout.fonts[font_id], c4, line)
                    if None in glyphs:
                        raise ValueError(f"Font {font_id} missing glyph in Russian string {ru_text!r}")
            validated_texts.add(ru_text)
        raw = encode_prefixed_ui_string(ru_text, f"0x{ptr_off:05x}", prefix=prefix, allow_newline=True)
        if raw not in intern:
            intern[raw] = STRING_POOL_VA + len(pool)
            pool.extend(raw)
        selector = {"kind": "string-pointer", "offset": ptr_off, "expected_target": target_off}
        edit = {"selector": selector, "va": intern[raw]}
        if stock_len is not None:
            new_len = len(raw) - 1  # raw ends with NUL terminator
            if new_len != stock_len:
                selector["expected_length"] = stock_len
                edit["length"] = new_len
        pointer_edits.append(edit)

    # Pad pool length to a clean 16-byte boundary with 0xFF.
    padded_size = (len(pool) + 15) & ~15
    if padded_size > STRING_POOL_MAX_SIZE:
        raise ValueError(f"Relocated Russian string pool ({padded_size} B) exceeds {STRING_POOL_MAX_SIZE} B")
    pool_bytes = bytes(pool).ljust(padded_size, b"\xff")
    bin_name = "ru-ui-strings.bin"
    (outdir / bin_name).write_bytes(pool_bytes)

    edits = [{
        "selector": {"kind": "string-pool", "id": "ru-ui-strings", "size": padded_size},
        "bin": bin_name,
    }]
    edits.extend(pointer_edits)
    return edits
