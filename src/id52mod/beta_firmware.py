"""Experimental UI-only beta DAT builder and radio-exact updater/rollback simulator.

Every address, constant, validation check, and streaming chunk size in this module is
derived from the verified headless Ghidra disassembly of original ID-52A/E releases
1.26 and 1.27 (see docs/reverse-engineering/firmware-update.md).
"""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import struct

from .builder import verify_source
from .codecs import MAX_DECODED_SIZE
from .container import (
    DAT_MAGIC,
    DAT_TRAILER,
    HEADER_SIZE,
    digest,
    encode_header_fields,
    extract_stored_blocks,
    header_feedbacks,
    pack,
    unpack,
)
from .ui_patch import checked_patch
from .ui_regression import audit_patch

# Verified Main CPU (component1.bin, base 0xffe00000) offsets in 1.26 and 1.27.
COMP1_SIZE = 0x200000
COMP2_SIZE = 0x008000
COMP3_SIZE = 0x040000
COMP4_SIZE = 0x1000000

COMP1_PUBLIC_VER_OFFSET = 0x000000      # 8 B, e.g. b"1.27-000"
COMP1_MIN_FLOOR_OFFSET = 0x000009       # 8 B, b"3.31    " (checked by 0xffeacf8b)
COMP1_EDITION_TAG_OFFSET = 0x000012     # 10 B, b"CTCSS AGC\0" (checked by 0xffeac805)
COMP1_MAIN_DX_OFFSET = 0x00001C         # 16 B, b"DX3867 V4.01    "
COMP1_MAIN_VER_OFFSET = 0x000024        # 8 B, b"4.01    " (compared against 0xffe00009)
COMP1_PROTECTED_HEADER_END = 0x000030

# Unrelated "DX3867 V3.31    " strings (EEPROM settings & .icf #MapRev table) that MUST NOT change.
COMP1_EEPROM_TABLE_OFFSET = 0x0033F4
COMP1_EEPROM_CHECK_OFFSET = 0x053291
COMP1_ICF_MAPREV_OFFSET = 0x053D3E

# post_boot_version_audit (0xffead7c2) expected 16-byte Bank markers in component1.bin.
COMP1_AUDIT_BANK2_MARKER_OFFSET = 0x05443E  # b"DX3867 V1.00    "
COMP1_AUDIT_BANK1_MARKER_OFFSET = 0x05444F  # b"DX3867 V3.31    "
COMP1_AUDIT_BANK0_MARKER_OFFSET = 0x054460  # b"DX3867 V1.80    "
# Display renderer (0xfff2b921) compares 0x0501fff0 against 0xffe5b5e8 (blanks LCD on mismatch!).
COMP1_DISPLAY_BANK0_MARKER_OFFSET = 0x05B5E8  # b"DX3867 V1.80    "

# Resident 8 KiB boot block (0xffffe000..0xffffffff): MUST NEVER be modified.
COMP1_BOOT_BLOCK_OFFSET = 0x1FE000
COMP1_BOOT_BLOCK_SIZE = 0x002000

# External NOR flash (component4.bin, base 0x05000000): 128 sectors x 128 KiB.
EXTROM_SECTOR_SIZE = 0x20000
EXTROM_BANKS = (
    # (bank_index, header_field_index, dirty_bit, start_sector, end_sector, marker_offset)
    (0, 3, 0x08, 0x00, 0x00, 0x01FFF0),
    (1, 4, 0x04, 0x01, 0x77, 0xEFFFF0),
    (2, 5, 0x02, 0x78, 0x7C, 0xF9FFF0),
    (3, 6, 0x01, 0x7D, 0x7D, 0xFBFFF0),
)
COMP4_BANK0_START = 0x000000
COMP4_BANK0_MARKER_OFFSET = 0x01FFF0
COMP4_BANK1_START = 0x020000
COMP4_BANK1_END = 0xF00000
COMP4_BANK1_MARKER_OFFSET = 0xEFFFF0

STOCK_BANK0_VERSION = "1.80"
STOCK_BANK0_MARKER = b"DX3867 V1.80    "
STOCK_BANK1_VERSION = "3.31"
STOCK_BANK1_MARKER = b"DX3867 V3.31    "
STOCK_MIN_FLOOR = b"3.31    "
WILDCARD_EDITION_TAG = b"P-SCAN ON\0"
MAIN_FLASH_BLOCK_32K = 0x8000
MAIN_FLASH_BLOCK_8K = 0x2000


class RadioAutokey:
    """Exact software model of Main CPU Autokey_Init/Autokey_Decrypt (0xffe9f339/0xffe9f379)."""

    def __init__(self, feedback: int, counter: int = 0x43):
        self.feedback = feedback & 0xFF
        self.counter = counter & 0xFF

    def decrypt_into(self, data: bytes | bytearray) -> bytes:
        out = bytearray(len(data))
        fb = self.feedback
        cnt = self.counter
        for idx, cipher in enumerate(data):
            plain = ((fb + cnt) & 0xFF) ^ cipher
            out[idx] = plain
            fb = plain
            cnt = (cnt + 1) & 0xFF
        self.feedback = fb
        self.counter = cnt
        return bytes(out)


class RadioLzss:
    """Exact software model of Main CPU LZSS_Init/LZSS_Decompress (0xffeb6bf7/0xffeb6c13).

    Supports incremental chunked calls matching validate_dat_header_trailer (50 B),
    stage_main_cpu_comp1 (32 KiB), and update_extrom_comp4 (512 B).
    """

    def __init__(self):
        self.ring = bytearray(4096)
        self.cursor = 0xFEE
        self.flags = 0
        self.have_flag_bit = 0

    def decompress_chunk(self, src: bytes | bytearray, max_out: int) -> tuple[bytes, int]:
        """Decompress up to >= max_out bytes (single match may overshoot by up to 17 bytes).

        Returns (decoded_bytes, consumed_input_bytes), mirroring 0xffeb6c13 exactly.
        """
        out = bytearray()
        pos = 0
        rem = len(src)
        while rem > 0:
            if self.have_flag_bit == 0:
                self.flags >>= 1
                if (self.flags & 0x100) == 0:
                    self.flags = src[pos] | 0xFF00
                    pos += 1
                    rem -= 1
                self.have_flag_bit = 1
            if self.flags & 1:
                if rem == 0:
                    break
                val = src[pos]
                pos += 1
                rem -= 1
                out.append(val)
                self.ring[self.cursor] = val
                self.cursor = (self.cursor + 1) & 0xFFF
            else:
                if rem < 2:
                    break
                lo = src[pos]
                hi = src[pos + 1]
                pos += 2
                rem -= 2
                start = lo | ((hi & 0xF0) << 4)
                count = (hi & 0x0F) + 3
                for j in range(count):
                    val = self.ring[(start + j) & 0xFFF]
                    out.append(val)
                    self.ring[self.cursor] = val
                    self.cursor = (self.cursor + 1) & 0xFFF
            self.have_flag_bit = 0
            if len(out) >= max_out:
                break
        return bytes(out), pos


@dataclass
class RadioFlashState:
    """Simulated on-radio non-volatile state relevant to firmware updates."""

    component1: bytes
    component4: bytes
    sub_version: bytes = b"3.02-E00"
    dsp_version: bytes = b"3.61-000"

    @classmethod
    def from_dat(cls, dat_raw: bytes) -> "RadioFlashState":
        images, manifest = unpack(dat_raw)
        by_name = dict(images)
        fields = encode_header_fields(manifest["header_versions"])
        return cls(
            component1=bytes(by_name["component1.bin"]),
            component4=bytes(by_name["component4.bin"]),
            sub_version=fields[1],
            dsp_version=fields[2],
        )


def _check_edition_tag(incoming_tag: bytes, installed_tag: bytes) -> int:
    """Exact model of check_edition_tag (0xffeac805)."""
    mask = 0
    if incoming_tag == installed_tag:
        mask |= 0x1
    if installed_tag == WILDCARD_EDITION_TAG:
        mask |= 0x2
    if incoming_tag == WILDCARD_EDITION_TAG:
        mask |= 0x4
    return mask


def _check_min_version(incoming_ver: bytes, installed_floor: bytes) -> bool:
    """Exact model of check_min_version (0xffeacf8b / 0xffeacf5f)."""
    return incoming_ver >= installed_floor


def post_boot_version_audit(state: RadioFlashState) -> dict:
    """Exact model of post_boot_version_audit (0xffead7c2) and display Bank-0 check (0xfff2b921)."""
    c1 = state.component1
    c4 = state.component4
    expected_sub = c1[0x05442C:0x054434]
    expected_dsp = c1[0x054435:0x05443D]
    expected_b2 = c1[COMP1_AUDIT_BANK2_MARKER_OFFSET:COMP1_AUDIT_BANK2_MARKER_OFFSET + 16]
    expected_b1 = c1[COMP1_AUDIT_BANK1_MARKER_OFFSET:COMP1_AUDIT_BANK1_MARKER_OFFSET + 16]
    expected_b0 = c1[COMP1_AUDIT_BANK0_MARKER_OFFSET:COMP1_AUDIT_BANK0_MARKER_OFFSET + 16]
    expected_display_b0 = c1[COMP1_DISPLAY_BANK0_MARKER_OFFSET:COMP1_DISPLAY_BANK0_MARKER_OFFSET + 16]

    actual_b2 = c4[0xF9FFF0:0xFA0000]
    actual_b1 = c4[0xEFFFF0:0xF00000]
    actual_b0 = c4[0x01FFF0:0x020000]

    flags = {
        "sub_mismatch": state.sub_version != expected_sub,
        "dsp_mismatch": state.dsp_version != expected_dsp,
        "bank2_mismatch": actual_b2 != expected_b2,
        "bank1_mismatch": actual_b1 != expected_b1,
        "bank0_mismatch": actual_b0 != expected_b0,
        "display_bank0_mismatch": actual_b0 != expected_display_b0,
    }
    return {
        "passed": not any(flags.values()),
        "flags": flags,
        "bank0_expected": expected_b0.decode("ascii", errors="replace"),
        "bank0_display_expected": expected_display_b0.decode("ascii", errors="replace"),
        "bank0_actual": actual_b0.decode("ascii", errors="replace"),
        "bank1_expected": expected_b1.decode("ascii", errors="replace"),
        "bank1_actual": actual_b1.decode("ascii", errors="replace"),
    }


def _changed_main_blocks(old_c1: bytes, new_c1: bytes) -> list[dict]:
    """Enumerate 32 KiB / 8 KiB blocks that RAM flasher 0x0007d3b3 will erase & write."""
    blocks = []
    offset = 0
    while offset < COMP1_SIZE:
        size = MAIN_FLASH_BLOCK_32K if offset < 0x1F0000 else MAIN_FLASH_BLOCK_8K
        if old_c1[offset:offset + size] != new_c1[offset:offset + size]:
            blocks.append({
                "offset": f"0x{offset:06x}",
                "address": f"0x{0xFFE00000 + offset:08x}",
                "size": size,
                "is_boot_block": offset >= COMP1_BOOT_BLOCK_OFFSET,
            })
        offset += size
    return blocks


def simulate_radio_update(dat_raw: bytes, installed: RadioFlashState) -> tuple[RadioFlashState, dict]:
    """Simulate the exact ID-52A/E firmware update flow end to end.

    Models:
      1. validate_dat_header_trailer (0xffeac862)
      2. verify_dat_md5s (0xffeacc3f)
      3. run_firmware_update (0xffead14f) & recheck_component_versions (0xffead713)
      4. stage_main_cpu_comp1 (0xffead94e)
      5. update_extrom_comp4 (0xffe80ca3) & stream_comp_md5_autokey (0xffeadd1b)
      6. RAM flasher bank copy (0x0007d3b3)
      7. post_boot_version_audit (0xffead7c2)
    """
    if len(dat_raw) < 0x200:
        raise ValueError("DAT is smaller than the 512-byte header table read (0xffead59c)")
    if dat_raw[:4] != DAT_MAGIC:
        raise ValueError("Stage 1 (0xffeac780): DAT magic mismatch (0xf2)")

    fields = [dat_raw[4 + i * 8:12 + i * 8] for i in range(7)]
    dirty = [1] * 7
    if fields[1] == installed.sub_version:
        dirty[1] = 0
    if fields[2] == installed.dsp_version:
        dirty[2] = 0
    for _, field_idx, _, _, _, marker_off in EXTROM_BANKS:
        if fields[field_idx] == installed.component4[marker_off + 8:marker_off + 16]:
            dirty[field_idx] = 0

    # Stage 3: 50-byte Component 1 prefix decode in validate_dat_header_trailer (0xffeacb30..0xffeacbb7).
    prefix_cipher = dat_raw[HEADER_SIZE:HEADER_SIZE + 0x32]
    if len(prefix_cipher) != 0x32:
        raise ValueError("Stage 3 (0xffeacb6e): short read on Component 1 50-byte prefix (0xed)")
    prefix_plain = RadioAutokey(sum(fields[0]) & 0xFF, 0x43).decrypt_into(prefix_cipher)
    prefix_decoded, _ = RadioLzss().decompress_chunk(prefix_plain, 0x32)
    if len(prefix_decoded) < 0x2C:
        raise ValueError(
            f"Stage 3 (0xffeacbb3): 50-byte prefix decoded only {len(prefix_decoded)} bytes (< 44)"
        )

    # Stage 4: Edition tag check (0xffeac805).
    incoming_tag = prefix_decoded[COMP1_EDITION_TAG_OFFSET:COMP1_EDITION_TAG_OFFSET + 10]
    installed_tag = installed.component1[COMP1_EDITION_TAG_OFFSET:COMP1_EDITION_TAG_OFFSET + 10]
    tag_mask = _check_edition_tag(incoming_tag, installed_tag)
    if tag_mask == 0:
        raise ValueError(
            f"Stage 4 (0xffeac805): edition tag mismatch {incoming_tag!r} vs {installed_tag!r} (0xf2)"
        )

    # Stage 5: Minimum version floor check (0xffeacbd3 -> 0xffeacf8b).
    incoming_main_ver = prefix_decoded[COMP1_MAIN_VER_OFFSET:COMP1_MAIN_VER_OFFSET + 8]
    installed_floor = installed.component1[COMP1_MIN_FLOOR_OFFSET:COMP1_MIN_FLOOR_OFFSET + 8]
    if (tag_mask & 0x6) == 0 and not _check_min_version(incoming_main_ver, installed_floor):
        raise ValueError(
            f"Stage 5 (0xffeacf8b): incoming {incoming_main_ver!r} < installed floor {installed_floor!r} (0xf2)"
        )

    # Stage 6: Trailer check at EOF - 2 (0xffeacbe0..0xffeacc28).
    if dat_raw[-2:] != DAT_TRAILER:
        raise ValueError(f"Stage 6 (0xffeac780): trailer mismatch {dat_raw[-2:].hex()} != 3867 (0xf2)")

    # Parse 4 component (stored_size, decoded_size) entries.
    comp_entries = [struct.unpack_from(">II", dat_raw, 0x3C + i * 8) for i in range(4)]
    offsets = []
    pos = HEADER_SIZE
    for i, (stored_size, decoded_size) in enumerate(comp_entries):
        if stored_size == 0 or not 0 < decoded_size <= MAX_DECODED_SIZE or pos + stored_size + 16 > len(dat_raw):
            raise ValueError(f"Component {i + 1}: invalid size entry in DAT header")
        offsets.append(pos)
        pos += stored_size + 16
    if pos + 2 != len(dat_raw):
        raise ValueError(f"DAT trailing offset {pos} + 2 != file length {len(dat_raw)}")

    # Stage 7: Pre-flash per-component MD5 verification (0xffeacc3f, 32 KiB chunks).
    preflash_md5_checked = []
    for i in range(4):
        stored_size, _ = comp_entries[i]
        if dirty[i]:
            start = offsets[i]
            h = hashlib.md5()
            for chunk_off in range(0, stored_size, 0x8000):
                h.update(dat_raw[start + chunk_off:start + min(stored_size, chunk_off + 0x8000)])
            expected_md5 = dat_raw[start + stored_size:start + stored_size + 16]
            if h.digest() != expected_md5:
                raise ValueError(f"Stage 7 (0xffeacc3f): Component {i + 1} pre-flash MD5 mismatch (0xed)")
            preflash_md5_checked.append(i + 1)

    # Stage 8: stage_main_cpu_comp1 (0xffead94e) — 512-byte prefetch + 32 KiB chunks + MD5.
    c1_stored, c1_decoded_len = comp_entries[0]
    if c1_decoded_len != COMP1_SIZE:
        raise ValueError(f"Stage 8: Component 1 decoded size 0x{c1_decoded_len:x} != 0x{COMP1_SIZE:x}")
    c1_autokey = RadioAutokey(sum(fields[0]) & 0xFF, 0x43)
    c1_lzss = RadioLzss()
    c1_md5 = hashlib.md5()
    c1_pos = offsets[0]
    c1_rem = c1_stored
    c1_in_buf = bytearray()
    c1_out_buf = bytearray()
    staged_c1 = bytearray()

    # Exact initial prefetch from the 512-byte header buffer (0x200 - 0x5c = 0x1a4 bytes).
    prefetch = min(0x200 - HEADER_SIZE, c1_rem)
    chunk = dat_raw[c1_pos:c1_pos + prefetch]
    c1_pos += prefetch
    c1_rem -= prefetch
    c1_md5.update(chunk)
    c1_in_buf.extend(c1_autokey.decrypt_into(chunk))

    while len(staged_c1) < c1_decoded_len:
        while len(c1_out_buf) < 0x8000:
            if len(c1_in_buf) < 0x200 and c1_rem > 0:
                take = min(0x200, c1_rem)
                chunk = dat_raw[c1_pos:c1_pos + take]
                c1_pos += take
                c1_rem -= take
                c1_md5.update(chunk)
                c1_in_buf.extend(c1_autokey.decrypt_into(chunk))
            need = 0x8000 - len(c1_out_buf)
            dec, used = c1_lzss.decompress_chunk(c1_in_buf, need)
            del c1_in_buf[:used]
            c1_out_buf.extend(dec)
            if used == 0 and c1_rem == 0:
                break
        if len(c1_out_buf) < 0x8000:
            raise ValueError("Stage 8 (0xffead94e): Component 1 stream truncated before 2 MiB")
        staged_c1.extend(c1_out_buf[:0x8000])
        del c1_out_buf[:0x8000]

    if c1_rem != 0 or len(c1_in_buf) != 0 or len(c1_out_buf) != 0:
        raise ValueError(
            f"Stage 8 (0xffead94e): Component 1 unconsumed data at EOF "
            f"(rem={c1_rem}, in_buf={len(c1_in_buf)}, out_buf={len(c1_out_buf)})"
        )
    if c1_md5.digest() != dat_raw[offsets[0] + c1_stored:offsets[0] + c1_stored + 16]:
        raise ValueError("Stage 8 (0xffead94e): Component 1 stream-time MD5 mismatch (0xfd)")

    # Stage 9: Component 4 ExtROM streaming (0xffe80ca3 + 0xffeadd1b + 0xffeadcd9).
    update_comp4 = any(dirty[3:7])
    bank_dirty_mask = 0
    for _, field_idx, bit, _, _, _ in EXTROM_BANKS:
        if dirty[field_idx]:
            bank_dirty_mask |= bit

    new_c4 = bytearray(installed.component4)
    erased_extrom_sectors = []
    comp4_md5_verified = False

    if update_comp4:
        c4_stored, c4_decoded_len = comp_entries[3]
        if c4_decoded_len != COMP4_SIZE:
            raise ValueError(f"Stage 9: Component 4 decoded size 0x{c4_decoded_len:x} != 0x{COMP4_SIZE:x}")
        c4_autokey = RadioAutokey(sum(b"".join(fields[3:7])) & 0xFF, 0x43)
        c4_lzss = RadioLzss()
        c4_md5 = hashlib.md5()
        c4_pos = offsets[3]
        c4_rem = c4_stored
        c4_in_buf = bytearray()
        c4_out_buf = bytearray()
        c4_expected_md5 = dat_raw[offsets[3] + c4_stored:offsets[3] + c4_stored + 16]

        # Pre-erase marker sector of each dirty bank (0xffe80d20..0xffe80d61).
        for _, field_idx, _, _, end_sec, _ in EXTROM_BANKS:
            if dirty[field_idx]:
                s0 = end_sec * EXTROM_SECTOR_SIZE
                new_c4[s0:s0 + EXTROM_SECTOR_SIZE] = b"\xff" * EXTROM_SECTOR_SIZE

        def sector_is_dirty(sec: int) -> bool:
            for _, _, bit, s_start, s_end, _ in EXTROM_BANKS:
                if s_start <= sec <= s_end:
                    return bool(bank_dirty_mask & bit)
            return False

        written_offset = 0
        sector_buf = bytearray(EXTROM_SECTOR_SIZE)
        sector_differs = False

        while written_offset < c4_decoded_len:
            # Model stream_comp_md5_autokey (0xffeadd1b): refill while remaining > 0 and buffered <= 0x400.
            if c4_rem > 0:
                while c4_rem > 0 and len(c4_in_buf) <= 0x400:
                    take = min(0x200, c4_rem)
                    chunk = dat_raw[c4_pos:c4_pos + take]
                    c4_pos += take
                    c4_rem -= take
                    c4_md5.update(chunk)
                    c4_in_buf.extend(c4_autokey.decrypt_into(chunk))
                if c4_rem == 0:
                    if c4_md5.digest() != c4_expected_md5:
                        raise ValueError("Stage 9 (0xffeadd1b): Component 4 stream-time MD5 mismatch (0xe0)")
                    comp4_md5_verified = True

            # Model lzss_chunk_wrapper (0xffeadcd9): produce 0x200 decoded bytes.
            block_len = min(0x200, c4_decoded_len - written_offset)
            if len(c4_out_buf) < block_len:
                need = block_len - len(c4_out_buf)
                dec, used = c4_lzss.decompress_chunk(c4_in_buf, need)
                del c4_in_buf[:used]
                c4_out_buf.extend(dec)
            if len(c4_out_buf) < block_len:
                raise ValueError(f"Stage 9 (0xffe80ca3): Component 4 stream truncated at 0x{written_offset:x}")
            blk = bytes(c4_out_buf[:block_len])
            del c4_out_buf[:block_len]

            in_sec = written_offset & (EXTROM_SECTOR_SIZE - 1)
            sector_buf[in_sec:in_sec + block_len] = blk
            if not sector_differs and new_c4[written_offset:written_offset + block_len] != blk:
                sector_differs = True
            written_offset += block_len

            if (written_offset & (EXTROM_SECTOR_SIZE - 1)) == 0:
                sec_idx = (written_offset // EXTROM_SECTOR_SIZE) - 1
                if sector_differs and sector_is_dirty(sec_idx):
                    s0 = sec_idx * EXTROM_SECTOR_SIZE
                    new_c4[s0:s0 + EXTROM_SECTOR_SIZE] = sector_buf
                    erased_extrom_sectors.append(sec_idx)
                sector_differs = False

        if not comp4_md5_verified or c4_rem != 0 or len(c4_in_buf) != 0 or len(c4_out_buf) != 0:
            raise ValueError(
                f"Stage 9 (0xffe80ca3): Component 4 incomplete MD5/EOF state "
                f"(md5={comp4_md5_verified}, rem={c4_rem}, in_buf={len(c4_in_buf)}, out_buf={len(c4_out_buf)})"
            )

    # Stage 10: RAM flasher bank-to-bank copy (0x0007d3b3) and post-boot version audit (0xffead7c2).
    new_c1 = bytes(staged_c1)
    main_blocks = _changed_main_blocks(installed.component1, new_c1)
    boot_block_untouched = not any(b["is_boot_block"] for b in main_blocks)

    new_state = RadioFlashState(
        component1=new_c1,
        component4=bytes(new_c4),
        sub_version=installed.sub_version,
        dsp_version=installed.dsp_version,
    )
    audit = post_boot_version_audit(new_state)

    summary = {
        "dirty_flags": dirty,
        "bank_dirty_mask": f"0x{bank_dirty_mask:02x}",
        "edition_tag_mask": tag_mask,
        "incoming_main_version": incoming_main_ver.decode("ascii"),
        "installed_min_floor": installed_floor.decode("ascii"),
        "preflash_md5_checked_components": preflash_md5_checked,
        "sub_cpu_updated": bool(dirty[1]),
        "dsp_updated": bool(dirty[2]),
        "extrom_updated": update_comp4,
        "comp4_stream_md5_verified": comp4_md5_verified,
        "main_cpu_blocks_changed": len(main_blocks),
        "main_cpu_changed_block_list": main_blocks,
        "boot_block_untouched": boot_block_untouched,
        "extrom_sectors_programmed": len(erased_extrom_sectors),
        "extrom_sector_indices": erased_extrom_sectors,
        "post_boot_version_audit": audit,
    }
    return new_state, summary


def _validate_bank_version(version: str, stock_version: str, label: str) -> bytes:
    if not isinstance(version, str) or not version.strip():
        raise ValueError(f"{label} must be a non-empty ASCII string")
    stripped = version.strip()
    if stripped == stock_version:
        raise ValueError(
            f"{label} must differ from stock {stock_version!r}, otherwise radio validator 0xffeac862 "
            f"skips flashing modified UI resources in that bank"
        )
    raw = stripped.encode("ascii")
    if len(raw) > 8 or any(b < 0x20 or b > 0x7E for b in raw):
        raise ValueError(f"{label} must be 1..8 printable ASCII characters: {version!r}")
    return raw.ljust(8, b" ")


def _validate_bank1_version(bank1_version: str) -> bytes:
    return _validate_bank_version(bank1_version, STOCK_BANK1_VERSION, "bank1_version")


def _allowed_diff_check(original: bytes, modified: bytes, allowed_spans: list[tuple[int, int]], name: str):
    if len(original) != len(modified):
        raise ValueError(f"{name}: length changed ({len(original)} -> {len(modified)})")
    ordered = sorted(allowed_spans)
    for (s1, e1), (s2, e2) in zip(ordered, ordered[1:]):
        if e1 > s2:
            raise ValueError(f"{name}: overlapping allowed spans (0x{s1:x}..0x{e1:x} vs 0x{s2:x}..0x{e2:x})")
    cursor = 0
    for start, end in ordered:
        if original[cursor:start] != modified[cursor:start]:
            raise ValueError(f"{name}: unexpected modified byte in unapproved range 0x{cursor:x}..0x{start:x}")
        cursor = end
    if original[cursor:] != modified[cursor:]:
        raise ValueError(f"{name}: unexpected modified byte in unapproved tail 0x{cursor:x}..0x{len(original):x}")


def _merge_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not spans:
        return []
    ordered = sorted(spans)
    merged = [ordered[0]]
    for start, end in ordered[1:]:
        prev_s, prev_e = merged[-1]
        if start <= prev_e:
            merged[-1] = (prev_s, max(prev_e, end))
        else:
            merged.append((start, end))
    return merged


def build_beta_dat(
    source_path: Path | str,
    patch: dict,
    *,
    bank0_version: str = "1.81",
    bank1_version: str = "3.32",
    native_beta4: bool = False,
    font_path: Path | str | None = None,
    beta_label: str = "beta 4",
    preload_packs_mr: bool = False,
) -> tuple[bytes, dict]:
    """Build and fully verify an experimental UI-only beta DAT from an official release + UI patch.

    Performs:
      1. Official source SHA-256 & full manifest verification (ID-52A/E 1.26 or 1.27 only).
      2. Full UI-06 regression audit (strict=True) + byte-exact reversal check.
      3. Strict spatial invariants (component4 edits strictly within Bank 0 and/or Bank 1
         payloads, never colliding with markers; zero boot-block/header/RF edits).
      4. Coordinated Bank-0 (Field 4, comp4 0x01fff0, comp1 0x054460 & 0x05b5e8) and/or
         Bank-1 (Field 5, comp4 0xeffff0, comp1 0x05444f) version bumps with preserved
         comp1[0x09..0x10] = '3.31    ' rollback floor.
      5. Verbatim preservation of stock component2 (Sub CPU) & component3 (DSP) stored blocks.
      6. Round-trip container unpack verification + radio-exact forward install simulation +
         radio-exact rollback simulation back to stock official DAT.
    """
    source_path = Path(source_path)
    release, stock_images, stock_manifest = verify_source(source_path)
    from .container import read_source
    stock_dat_raw = read_source(source_path)
    stock_blocks = [blk for blk, _ in extract_stored_blocks(stock_dat_raw)]

    stock_pair = {
        "component1": stock_images["component1.bin"],
        "component4": stock_images["component4.bin"],
    }
    verified_orig, patched_pair, _ = checked_patch(stock_pair, patch)
    restored_pair, _, _ = checked_patch(patched_pair, patch, reverse=True)
    if restored_pair != verified_orig:
        raise ValueError("UI patch failed byte-exact reversal")
    regression = audit_patch(stock_pair, patch, strict=True)

    # Verify all component4 UI edits fall strictly inside Bank 0 (0x000000..0x01fff0) or
    # Bank 1 (0x020000..0xeffff0), and all component1 UI edits avoid protected headers,
    # EEPROM/ICF markers, Bank audit/display markers, and the 8 KiB boot block.
    c1_ui_spans = []
    c4_ui_spans = []
    touches_bank0 = False
    touches_bank1 = False
    for edit in patch["edits"]:
        start = edit["offset"]
        end = start + edit["size"]
        if edit["component"] == "component4":
            if COMP4_BANK0_START <= start and end <= COMP4_BANK0_MARKER_OFFSET:
                touches_bank0 = True
            elif COMP4_BANK1_START <= start and end <= COMP4_BANK1_MARKER_OFFSET:
                touches_bank1 = True
            else:
                raise ValueError(
                    f"component4 edit 0x{start:x}..0x{end:x} lies outside Bank 0/1 UI payloads "
                    f"(0x0..0x1fff0 and 0x20000..0xeffff0)"
                )
            c4_ui_spans.append((start, end))
        elif edit["component"] == "component1":
            if start < COMP1_PROTECTED_HEADER_END or end > COMP1_BOOT_BLOCK_OFFSET:
                raise ValueError(f"component1 edit 0x{start:x}..0x{end:x} touches protected header or boot block")
            for forbidden_off in (
                COMP1_EEPROM_TABLE_OFFSET,
                COMP1_EEPROM_CHECK_OFFSET,
                COMP1_ICF_MAPREV_OFFSET,
                COMP1_AUDIT_BANK2_MARKER_OFFSET,
                COMP1_AUDIT_BANK1_MARKER_OFFSET,
                COMP1_AUDIT_BANK0_MARKER_OFFSET,
                COMP1_DISPLAY_BANK0_MARKER_OFFSET,
            ):
                if not (end <= forbidden_off or start >= forbidden_off + 16):
                    raise ValueError(
                        f"component1 edit 0x{start:x}..0x{end:x} overlaps protected marker 0x{forbidden_off:x}"
                    )
            c1_ui_spans.append((start, end))
        else:
            raise ValueError(f"Unexpected component in UI patch: {edit['component']}")

    c1_beta = bytearray(patched_pair["component1"])
    c4_beta = bytearray(patched_pair["component4"])
    beta_versions = list(stock_manifest["header_versions"])
    c1_marker_spans = []
    c4_marker_spans = []

    if c1_beta[COMP1_MIN_FLOOR_OFFSET:COMP1_MIN_FLOOR_OFFSET + 8] != STOCK_MIN_FLOOR:
        raise ValueError("Stock component1 minimum-version floor at 0x000009 is not '3.31    '")

    new_bank0_marker = STOCK_BANK0_MARKER
    if touches_bank0:
        field4_padded = _validate_bank_version(bank0_version, STOCK_BANK0_VERSION, "bank0_version")
        new_bank0_marker = b"DX3867 V" + field4_padded
        if beta_versions[3] != STOCK_BANK0_VERSION:
            raise ValueError(f"Unexpected stock DAT Field 4: {beta_versions[3]!r}")
        if c1_beta[COMP1_AUDIT_BANK0_MARKER_OFFSET:COMP1_AUDIT_BANK0_MARKER_OFFSET + 16] != STOCK_BANK0_MARKER:
            raise ValueError("Stock component1 Bank-0 audit marker at 0x054460 is not 'DX3867 V1.80    '")
        if c1_beta[COMP1_DISPLAY_BANK0_MARKER_OFFSET:COMP1_DISPLAY_BANK0_MARKER_OFFSET + 16] != STOCK_BANK0_MARKER:
            raise ValueError("Stock component1 Bank-0 display marker at 0x05b5e8 is not 'DX3867 V1.80    '")
        if c4_beta[COMP4_BANK0_MARKER_OFFSET:COMP4_BANK0_MARKER_OFFSET + 16] != STOCK_BANK0_MARKER:
            raise ValueError("Stock component4 Bank-0 marker at 0x01fff0 is not 'DX3867 V1.80    '")
        c1_beta[COMP1_AUDIT_BANK0_MARKER_OFFSET:COMP1_AUDIT_BANK0_MARKER_OFFSET + 16] = new_bank0_marker
        c1_beta[COMP1_DISPLAY_BANK0_MARKER_OFFSET:COMP1_DISPLAY_BANK0_MARKER_OFFSET + 16] = new_bank0_marker
        c4_beta[COMP4_BANK0_MARKER_OFFSET:COMP4_BANK0_MARKER_OFFSET + 16] = new_bank0_marker
        beta_versions[3] = bank0_version.strip()
        c1_marker_spans.extend([
            (COMP1_AUDIT_BANK0_MARKER_OFFSET, COMP1_AUDIT_BANK0_MARKER_OFFSET + 16),
            (COMP1_DISPLAY_BANK0_MARKER_OFFSET, COMP1_DISPLAY_BANK0_MARKER_OFFSET + 16),
        ])
        c4_marker_spans.append((COMP4_BANK0_MARKER_OFFSET, COMP4_BANK0_MARKER_OFFSET + 16))

    new_bank1_marker = STOCK_BANK1_MARKER
    if touches_bank1:
        field5_padded = _validate_bank_version(bank1_version, STOCK_BANK1_VERSION, "bank1_version")
        new_bank1_marker = b"DX3867 V" + field5_padded
        if beta_versions[4] != STOCK_BANK1_VERSION:
            raise ValueError(f"Unexpected stock DAT Field 5: {beta_versions[4]!r}")
        if c1_beta[COMP1_AUDIT_BANK1_MARKER_OFFSET:COMP1_AUDIT_BANK1_MARKER_OFFSET + 16] != STOCK_BANK1_MARKER:
            raise ValueError("Stock component1 Bank-1 audit marker at 0x05444f is not 'DX3867 V3.31    '")
        if c4_beta[COMP4_BANK1_MARKER_OFFSET:COMP4_BANK1_MARKER_OFFSET + 16] != STOCK_BANK1_MARKER:
            raise ValueError("Stock component4 Bank-1 marker at 0xeffff0 is not 'DX3867 V3.31    '")
        c1_beta[COMP1_AUDIT_BANK1_MARKER_OFFSET:COMP1_AUDIT_BANK1_MARKER_OFFSET + 16] = new_bank1_marker
        c4_beta[COMP4_BANK1_MARKER_OFFSET:COMP4_BANK1_MARKER_OFFSET + 16] = new_bank1_marker
        beta_versions[4] = bank1_version.strip()
        c1_marker_spans.append((COMP1_AUDIT_BANK1_MARKER_OFFSET, COMP1_AUDIT_BANK1_MARKER_OFFSET + 16))
        c4_marker_spans.append((COMP4_BANK1_MARKER_OFFSET, COMP4_BANK1_MARKER_OFFSET + 16))

    c1_beta_bytes = bytes(c1_beta)
    c4_beta_bytes = bytes(c4_beta)

    # Hard byte-level diff audit across every byte of component1 & component4 (UI + markers).
    _allowed_diff_check(
        stock_images["component1.bin"],
        c1_beta_bytes,
        [*c1_ui_spans, *c1_marker_spans],
        "component1.bin",
    )
    _allowed_diff_check(
        stock_images["component4.bin"],
        c4_beta_bytes,
        [*c4_ui_spans, *c4_marker_spans],
        "component4.bin",
    )

    native_audit = None
    if native_beta4:
        if release != "1.27":
            raise ValueError(
                f"--native-beta4 is strictly supported on official release 1.27 only (got {release!r})"
            )
        if font_path is None:
            raise ValueError("--native-beta4 requires font_path to render Menu-11 & Native Stub assets")
        from .native_rx import (
            BETA4_HOOK_SITES,
            MR_MW_CODE_JP_SITES,
            NATIVE_FLASH_OFFSET,
            RX_FLASH_BASE,
            build_beta4_native_overlay,
        )
        c1_beta_bytes, native_audit, _ = build_beta4_native_overlay(
            stock_images["component1.bin"],
            c1_beta_bytes,
            Path(font_path),
            release=release,
            beta_label=beta_label,
            preload_packs_mr=preload_packs_mr,
        )
        # Every modified byte in component1 must lie within UI spans, Bank markers,
        # the 4-byte-aligned RX fetch words of verified hook & MR/MW string sites,
        # the QM[1]/QM[2] Quick Menu header fields, or the 0x1A0000..flash_total_end native slab.
        native_spans = [
            (NATIVE_FLASH_OFFSET, int(native_audit["flash_total_end"], 16)),
            (0x1B931, 0x1B932),  # QM[1] cnt_m1 (0x1F -> 0x20)
            (0x1B968, 0x1B96C),  # QM[1] items_ptr (-> qm1_ext_ids_va)
            (0x1B96D, 0x1B96E),  # QM[2] cnt_m1 (0x18 -> 0x19)
            (0x1B9A4, 0x1B9A8),  # QM[2] items_ptr (-> qm2_ext_ids_va)
        ]
        for site in BETA4_HOOK_SITES:
            off = site.va - RX_FLASH_BASE
            w_start = off & ~3
            w_end = ((off + len(site.expected_logical) + 3) & ~3)
            native_spans.append((w_start, w_end))
        for instr_va, _, _, _ in MR_MW_CODE_JP_SITES:
            off = instr_va - RX_FLASH_BASE
            w_start = off & ~3
            w_end = ((off + 6 + 3) & ~3)
            native_spans.append((w_start, w_end))
        _allowed_diff_check(
            stock_images["component1.bin"],
            c1_beta_bytes,
            _merge_spans([*c1_ui_spans, *c1_marker_spans, *native_spans]),
            "component1.bin (with native_beta4)",
        )

    if c1_beta_bytes[COMP1_BOOT_BLOCK_OFFSET:] != stock_images["component1.bin"][COMP1_BOOT_BLOCK_OFFSET:]:
        raise ValueError("Resident 8 KiB boot block was unexpectedly modified")

    beta_images = [
        ("component1.bin", c1_beta_bytes),
        ("component2.bin", stock_images["component2.bin"]),
        ("component3.bin", stock_images["component3.bin"]),
        ("component4.bin", c4_beta_bytes),
    ]
    beta_dat = pack(
        beta_images,
        beta_versions,
        preserved_blocks=(None, stock_blocks[1], stock_blocks[2], None),
        verify=True,
    )
    _, beta_manifest = unpack(beta_dat)

    expected_dirty = [1, 0, 0, int(touches_bank0), int(touches_bank1), 0, 0]

    # End-to-end radio updater forward-install & stock-rollback simulation.
    stock_state = RadioFlashState.from_dat(stock_dat_raw)
    beta_state, forward_sim = simulate_radio_update(beta_dat, stock_state)
    if forward_sim["dirty_flags"] != expected_dirty:
        raise ValueError(f"Unexpected forward dirty flags: {forward_sim['dirty_flags']} != {expected_dirty}")
    if not forward_sim["boot_block_untouched"]:
        raise ValueError("Forward simulation unexpectedly touched resident boot block")
    if not forward_sim["post_boot_version_audit"]["passed"]:
        raise ValueError(f"Forward post-boot version audit failed: {forward_sim['post_boot_version_audit']}")
    if beta_state.component1 != c1_beta_bytes or beta_state.component4 != c4_beta_bytes:
        raise ValueError("Forward simulation final flash state differs from target beta images")

    rollback_state, rollback_sim = simulate_radio_update(stock_dat_raw, beta_state)
    if rollback_sim["dirty_flags"] != expected_dirty:
        raise ValueError(f"Unexpected rollback dirty flags: {rollback_sim['dirty_flags']} != {expected_dirty}")
    if not rollback_sim["boot_block_untouched"]:
        raise ValueError("Rollback simulation unexpectedly touched resident boot block")
    if not rollback_sim["post_boot_version_audit"]["passed"]:
        raise ValueError(f"Rollback post-boot version audit failed: {rollback_sim['post_boot_version_audit']}")
    if rollback_state.component1 != stock_state.component1 or rollback_state.component4 != stock_state.component4:
        raise ValueError("Rollback simulation did not restore stock flash bit-for-bit")

    report = {
        "schema": 1,
        "status": (
            "EXPERIMENTAL UI + NATIVE RX BETA 4 — OWNER HARDWARE TEST"
            if native_beta4
            else "EXPERIMENTAL UI-ONLY BETA — OWNER HARDWARE TEST"
        ),
        "release": release,
        "stock_dat_sha256": stock_manifest["input_sha256"],
        "beta_dat_sha256": beta_manifest["input_sha256"],
        "beta_dat_md5": beta_manifest["input_md5"],
        "beta_dat_size": len(beta_dat),
        "header_versions": beta_manifest["header_versions"],
        "header_feedbacks": list(header_feedbacks(beta_manifest["header_versions"])),
        "bank0_marker": new_bank0_marker.decode("ascii"),
        "bank1_marker": new_bank1_marker.decode("ascii"),
        "rollback_floor_preserved": STOCK_MIN_FLOOR.decode("ascii"),
        "ui_patch_edits": len(patch["edits"]),
        "ui_regression_passed": regression["passed"],
        "ui_regression_checks": regression["checks"],
        "components_2_3_stored_blocks_verbatim": True,
        "native_beta4": native_audit,
        "beta_manifest": beta_manifest,
        "forward_install_simulation": forward_sim,
        "stock_rollback_simulation": rollback_sim,
    }
    return beta_dat, report
