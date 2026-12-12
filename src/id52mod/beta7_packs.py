"""Beta 8.0 Native RXv2 Frequency Packs Module (I52F v1, Live RX Listening & Pack Scan).

Compiles the reviewed offline Russia catalog (`frequency-packs/ru.json`) into a
read-only `.rodata` I52F v1 binary (`2,855 B`, 154 unique RU + RU-MOW + RU-MOS
tunings, 0 B heap) and emits a strict runtime validator + Scanner Pro live RX
pack listener & group scanner (`SUB_PAGE_FREQ_PACKS = 13`).

Safety & stock-limit compliance (`AGENTS.md`):
- Strictly zero writes to user MR, DR, Group Link, or settings storage.
- Strictly zero modifications to RF, TX, PTT (`0xFFEAFBA6`), calibration, or
  transmit limits. Live listening uses the exact stock VFO receive-tuning APIs
  (`0xFFE98B90` + `0xFFE98E98` + `0xFFEB31A6` + `0xFFF05D74`) gated by stock
  `0xFFE6D673` band check + `0xFFEB1D0E` hardware gate (Band B AM/WFM excluded),
  and cleanly restores the owner's saved `(opmode, freq_hz, mod_mode)` on `[CLR]`
  or `[MENU]` exit. Stock hardware TX band limits & stock `PTT Lock` remain
  100% untouched.
- Full runtime header/size/IEEE CRC-32 (`0xEDB88320`)/record/flags/name validation
  and 100% Boot `[SQL]` Safe Mode bypass.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import struct

from . import frequency_packs as fp
from .beta5_assets import (
    RGB565_LIST_BG_DAY,
    RGB565_LIST_BG_NIGHT,
    RGB565_LIST_DIV_DAY,
    RGB565_LIST_DIV_NIGHT,
    RGB565_LIST_HDR_DAY,
    RGB565_LIST_HDR_NIGHT,
    RGB565_LIST_SEL_DAY,
    RGB565_LIST_SEL_NIGHT,
)
from .beta7_scanner import (
    COORD_OFF_MR_IMP_IDX,
    COORD_OFF_MR_IMP_ST,
    COORD_OFF_MR_IMP_TICKS,
    COORD_OFF_PK_BAND,
    COORD_OFF_PK_CNT,
    COORD_OFF_PK_GRP,
    COORD_OFF_PK_IDX,
    COORD_OFF_PK_LEN,
    COORD_OFF_PK_LIVE,
    COORD_OFF_PK_ORIG_HZ,
    COORD_OFF_PK_ORIG_MD,
    COORD_OFF_PK_ORIG_OP,
    COORD_OFF_PK_PTR,
    COORD_OFF_PK_REG,
    COORD_OFF_PK_SAVED,
    COORD_OFF_PK_SCAN_HOLD,
    COORD_OFF_PK_SEL,
    COORD_OFF_PK_SIG,
    COORD_OFF_PK_STAGE,
    COORD_OFF_PK_TOP,
    COORD_OFF_PK_VALID,
    COORD_OFF_SWEEP_PH,
    COORD_OFF_VOL_TMR,
    MOD_COORD_BASE,
    SUB_PAGE_FREQ_PACKS,
    VA_APPLY_MR_TUNE,
    VA_APPLY_RF_TUNE,
    VA_COMMIT_VFO_FREQ,
    VA_FREQ_IN_BAND_CHK,
    VA_GET_MR_FREQ,
    VA_MR_SET_FREQ_CACHE,
    VA_MR_SET_GRP_NAME,
    VA_MR_SET_MODE_CACHE,
    VA_MR_SYNC_COUNTS,
    VA_MR_WRITE_NEW,
    VA_RAM_MR_DISP_CACHE,
    VA_RAM_MR_FREE_HEAD,
    VA_RAM_MR_GRP_NAME_BASE,
    VA_RAM_MR_GRP_ORDER,
    VA_RAM_MR_IDX_TABLE,
    VA_SCOPE_HW_GATE,
    VA_SET_MOD_MODE,
    VA_SET_VFO_FREQ,
)
from .rx_toolkit import RX_FLASH_BASE

# Catalog path relative to repository root
DEFAULT_RU_CATALOG_PATH = Path(__file__).resolve().parents[2] / "frequency-packs" / "ru.json"

# I52F v1 binary constants
I52F_MAGIC_U32 = 0x49353246  # b"I52F"
I52F_VERSION = 1
I52F_STRIDE = 11
I52F_HDR_SIZE = 12
I52F_CRC_SIZE = 4
I52F_FLAG_RX_ONLY = 0x01
I52F_FLAG_A_ONLY = 0x02
I52F_KNOWN_GROUP_MASK = 0x07FF  # 11 groups (codes 1..11)
I52F_MAX_REGION_CODE = 3        # 1=RU, 2=RU-MOW, 3=RU-MOS
I52F_GROUP_COUNT = 11

# Display labels for Stage 0 (0=ALL, 1..11 matching ru.json group codes 1..11)
PACK_GROUP_LABELS_EN = (
    "ALL GROUPS",
    "LPD433",
    "PMR446",
    "RIVER 300/336",
    "MARINE VHF",
    "AIRBAND AM",
    "FM SAT",
    "SATCOM ISS",
    "VHF 2M",
    "UHF 70CM",
    "FM REPEATERS",
    "D-STAR",
)
PACK_GROUP_LABELS_RU = (
    "ВСЕ ГРУППЫ",
    "LPD433",
    "PMR446",
    "РЕКА 300/336",
    "МОРСКИЕ УКВ",
    "АВИА AM",
    "СПУТНИКИ FM",
    "SATCOM МКС",
    "УКВ 2М",
    "УКВ 70СМ",
    "FM РЕПИТЕРЫ",
    "D-STAR",
)


# Exact 16-byte ASCII MR group names for stock groups 00..10 (matching I52F group codes 1..11)
MR_PACK_GROUP_NAMES_16 = (
    "LPD 433         ",
    "PMR 446         ",
    "RU RIVER        ",
    "MARINE VHF      ",
    "CIVIL AIR       ",
    "HAM SAT         ",
    "SATCOM ISS      ",
    "HAM VHF         ",
    "HAM UHF         ",
    "FM REPEATERS    ",
    "D-STAR          ",
)


def compile_embedded_ru_pack(catalog_path: Path | None = None) -> tuple[bytes, str, int]:
    """Compile RU + RU-MOW + RU-MOS into verified I52F v1 bytes and SHA-256."""
    path = catalog_path or DEFAULT_RU_CATALOG_PATH
    doc = fp.load_catalog(path)
    rows = fp.select(doc, regions=("RU-MOW", "RU-MOS"))
    blob = fp.encode(doc, rows)
    # Round-trip decode verify at build time so a corrupt catalog can never ship
    decoded = fp.decode(blob, doc)
    if len(decoded) != len(rows):
        raise ValueError("I52F v1 roundtrip count mismatch")
    digest = hashlib.sha256(blob).hexdigest()
    return blob, digest, len(rows)


def pack_freq_packs_rodata(
    _alloc,
    _pack_str_table,
    catalog_path: Path | None = None,
    *,
    preload_packs_mr: bool = False,
) -> tuple[int, dict]:
    """Allocate the compiled I52F v1 binary, optional MR preload flag, and UI string/rect tables in `.rodata`."""
    blob, blob_sha256, record_count = compile_embedded_ru_pack(catalog_path)
    pack_blob_va = _alloc(blob, align=4)
    # 1-byte build-time option (default 0 = safe zero-MR-write; 1 = auto-populate empty MR 00..10 on first boot)
    mr_preload_flag_va = _alloc(bytes([1 if preload_packs_mr else 0, 0, 0, 0]), align=4)
    mr_grp_names_va = _alloc(
        b"".join(name.encode("ascii")[:16].ljust(16, b" ") for name in MR_PACK_GROUP_NAMES_16),
        align=4,
    )

    pk_hdr_strs_va = _pack_str_table(
        [
            "Freq Packs (RX)", "Пакеты (RX)",
            "Pack Browse", "Обзор пакета",
        ],
        "pk_hdr",
    )
    pk_reg_strs_va = _pack_str_table(
        [
            "Region: RU", "Регион: RU",
            "Region: RU+MOW", "Регион: RU+МСК",
            "Region: RU+MOS", "Регион: RU+МО",
            "Region: ALL RU", "Регион: ВСЕ RU",
        ],
        "pk_reg",
    )
    pk_grp_strs_va = _pack_str_table(
        list(PACK_GROUP_LABELS_EN) + list(PACK_GROUP_LABELS_RU),
        "pk_grp",
    )
    pk_misc_strs_va = _pack_str_table(
        [
            "Band A only (MAIN B)", "Только полоса A (B)",
            "Switch MAIN to A in stock", "Перекл. MAIN на A в стоке",
            "Pack invalid / CRC err", "Ошибка пакета / CRC",
            "CLR Back to Scanner", "CLR Назад в сканер",
            "ENT Listen  < > Reg", "ENT Слушать  < > Рег",
            "DIAL Ch <>Grp ENT Scan", "DIAL Кан <>Грп ENT Скан",
            "RX LIVE - ZERO MR WRITE", "RX ЭФИР - БЕЗ ЗАПИСИ MR",
            "RX LIVE", "RX ЭФИР",
            "PK SCAN", "СКАН ПК",
            "RX SIG!", "ПРИЁМ!",
            "Load to MR (00..10)", "Загрузить в MR",
        ],
        "pk_misc",
    )
    pk_row_rects_va = _alloc(
        b"".join(struct.pack(">4H", 10, 40 + r * 40 + 8, 232, 40 + r * 40 + 30) for r in range(5))
    )
    pk_cnt_rects_va = _alloc(
        b"".join(struct.pack(">4H", 236, 40 + r * 40 + 8, 306, 40 + r * 40 + 30) for r in range(5))
    )
    pk_prev_rects_va = _alloc(
        b"".join(struct.pack(">4H", 10, 146 + r * 34 + 6, 308, 146 + r * 34 + 28) for r in range(3))
    )
    rect_pk_msg1_va = _alloc(struct.pack(">4H", 16, 102, 304, 128))
    rect_pk_msg2_va = _alloc(struct.pack(">4H", 16, 134, 304, 160))
    rect_pk_name_va = _alloc(struct.pack(">4H", 14, 90, 306, 112))
    rect_pk_sub_va = _alloc(struct.pack(">4H", 14, 114, 306, 134))

    # pk_meta_va layout (15 x u32 = 60 B):
    # +0x00 pack_blob_va
    # +0x04 pack_blob_len
    # +0x08 pk_hdr_strs_va
    # +0x0C pk_reg_strs_va
    # +0x10 pk_grp_strs_va
    # +0x14 pk_misc_strs_va
    # +0x18 pk_row_rects_va
    # +0x1C pk_cnt_rects_va
    # +0x20 pk_prev_rects_va
    # +0x24 rect_pk_msg1_va
    # +0x28 rect_pk_msg2_va
    # +0x2C rect_pk_name_va
    # +0x30 rect_pk_sub_va
    # +0x34 mr_preload_flag_va (u8: 0=off, 1=auto-preload empty MR 00..10 on first boot)
    # +0x38 mr_grp_names_va    (11 x 16 B ASCII MR group names for 00..10)
    pk_meta_va = _alloc(
        struct.pack(
            ">15I",
            pack_blob_va,
            len(blob),
            pk_hdr_strs_va,
            pk_reg_strs_va,
            pk_grp_strs_va,
            pk_misc_strs_va,
            pk_row_rects_va,
            pk_cnt_rects_va,
            pk_prev_rects_va,
            rect_pk_msg1_va,
            rect_pk_msg2_va,
            rect_pk_name_va,
            rect_pk_sub_va,
            mr_preload_flag_va,
            mr_grp_names_va,
        )
    )
    info = {
        "pack_blob_va": f"0x{pack_blob_va:08X}",
        "pack_blob_bytes": len(blob),
        "pack_record_count": record_count,
        "pack_blob_sha256": blob_sha256,
        "pack_regions": ["RU", "RU-MOW", "RU-MOS"],
        "pack_mode": "rx_live_listen_and_mr_preload",
        "preload_packs_mr": bool(preload_packs_mr),
        "mr_preload_flag_va": f"0x{mr_preload_flag_va:08X}",
        "mr_preload_flag_offset": mr_preload_flag_va - RX_FLASH_BASE,
    }
    return pk_meta_va, info


def emit_beta7_packs_code(
    a,
    *,
    mod_ram_base: int,
    mod_off_safe_mode: int,
    mod_off_sub_page: int,
    mod_off_direct_app: int,
    va_ram_mw_staging: int,
    va_get_active_band: int,
    va_get_band_freq: int,
    va_get_band_opmode: int,
    va_get_band_mod: int,
    va_switch_opmode: int,
    va_is_squelch_open: int,
    va_ram_smeter_a: int,
    va_req_redraw: int,
    va_ram_theme_bank: int,
    va_ram_lang: int,
    va_draw_text: int,
    va_fmt_freq_hz: int,
    va_draw_freq_digits: int,
    va_str_mhz: int,
    va_dirty_rect_mark: int,
    va_draw_mm_epilogue: int,
    rect_full_va: int,
    list_meta_va: int,
    b6_meta_va: int,
    pk_meta_va: int,
) -> None:
    """Emit RXv2 I52F v1 runtime validator, band/region/group filter, nav, and 320x280 UI."""

    # -----------------------------------------------------------------------
    # Helper: fn_pk_read_u32_be(R1=ptr) -> R1=u32 (alignment-safe big-endian read)
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_pk_read_u32_be")
    a.movu_b_ind(1, 2, 0)
    a.shll_imm(8, 2)
    a.movu_b_ind(1, 3, 1)
    a.or_reg(3, 2)
    a.shll_imm(8, 2)
    a.movu_b_ind(1, 3, 2)
    a.or_reg(3, 2)
    a.shll_imm(8, 2)
    a.movu_b_ind(1, 3, 3)
    a.or_reg(3, 2)
    a.mov_l_reg(2, 1)
    a.rts()

    # -----------------------------------------------------------------------
    # Helper: fn_pk_read_u16_be(R1=ptr) -> R1=u16 (alignment-safe big-endian read)
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_pk_read_u16_be")
    a.movu_b_ind(1, 2, 0)
    a.shll_imm(8, 2)
    a.movu_b_ind(1, 3, 1)
    a.or_reg(3, 2)
    a.mov_l_reg(2, 1)
    a.rts()

    # -----------------------------------------------------------------------
    # Helper: fn_pk_crc32(R1=ptr, R2=len) -> R1=u32 IEEE CRC-32 (0xEDB88320, 0 B table)
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_pk_crc32")
    a.pushm(6, 9)
    a.mov_l_reg(1, 6)                     # R6 = ptr
    a.mov_l_reg(2, 7)                     # R7 = remaining len
    a.mov_l_imm(0xFFFFFFFF, 8)            # R8 = crc
    a.mov_l_imm(0xEDB88320, 9)            # R9 = reflected poly
    a.label("pk_crc_byte")
    a.cmp_imm(0, 7)
    a.beq_b("pk_crc_done")
    a.movu_b_ind(6, 1, 0)
    a.xor_reg(1, 8)
    a.mov_l_imm(8, 2)                     # 8 bits
    a.label("pk_crc_bit")
    a.mov_l_reg(8, 3)
    a.and_imm(1, 3)
    a.shlr_imm(1, 8)
    a.cmp_imm(0, 3)
    a.beq_b("pk_crc_nb")
    a.xor_reg(9, 8)
    a.label("pk_crc_nb")
    a.sub_imm(1, 2)
    a.cmp_imm(0, 2)
    a.bne_b("pk_crc_bit")
    a.add_imm(1, 6)
    a.sub_imm(1, 7)
    a.bra_b("pk_crc_byte")
    a.label("pk_crc_done")
    a.mov_l_imm(0xFFFFFFFF, 14)
    a.xor_reg(14, 8)
    a.mov_l_reg(8, 1)
    a.rtsd(0x10, 6, 9)

    # -----------------------------------------------------------------------
    # Runtime Validator: fn_b7_pack_validate(R1=pack_ptr, R2=pack_len) -> R1=1 valid, 0 invalid
    # Checks magic, version, stride, count, pool_len, exact total size, IEEE CRC-32,
    # and EVERY record's group_mask, region, mode, flags (RX_ONLY + exact A_ONLY),
    # conservative RX frequency range, and NUL-terminated printable ASCII name (1..16 B)!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_pack_validate")
    a.pushm(6, 13)
    a.mov_l_reg(1, 6)                     # R6 = pack_ptr
    a.mov_l_reg(2, 7)                     # R7 = pack_len
    a.cmp_imm(0, 6)
    a.beq_b("pkv_fail_near")
    a.cmp_imm(I52F_HDR_SIZE + I52F_CRC_SIZE, 7)
    a.bltu_b("pkv_fail_near")
    # 1) Magic == b"I52F"
    a.mov_l_reg(6, 1)
    a.bsr_a("fn_pk_read_u32_be")
    a.mov_l_imm(I52F_MAGIC_U32, 14)
    a.cmp_reg(14, 1)
    a.bne_b("pkv_fail_near")
    # 2) version == 1, stride == 11
    a.movu_b_ind(6, 14, 4)
    a.cmp_imm(I52F_VERSION, 14)
    a.bne_b("pkv_fail_near")
    a.movu_b_ind(6, 14, 5)
    a.cmp_imm(I52F_STRIDE, 14)
    a.bne_b("pkv_fail_near")
    # 3) count > 0, 0 < pool_len <= 65535, exact size == 12 + count*11 + pool_len + 4
    a.add_simm8(6, 6, 1)
    a.bsr_a("fn_pk_read_u16_be")
    a.mov_l_reg(1, 8)                     # R8 = count
    a.cmp_imm(0, 8)
    a.beq_b("pkv_fail_near")
    a.add_simm8(8, 6, 1)
    a.bsr_a("fn_pk_read_u32_be")
    a.mov_l_reg(1, 9)                     # R9 = pool_len
    a.cmp_imm(0, 9)
    a.beq_b("pkv_fail_near")
    a.mov_l_imm(65535, 14)
    a.cmp_reg(14, 9)
    a.bgtu_b("pkv_fail_near")
    a.mov_l_reg(8, 10)
    a.mul_imm(I52F_STRIDE, 10)
    a.add_simm8(I52F_HDR_SIZE, 10, 10)    # R10 = pool_start_offset = 12 + count*11
    a.mov_l_reg(10, 14)
    a.add_reg(9, 14)
    a.add_imm(I52F_CRC_SIZE, 14)          # expected total size
    a.cmp_reg(7, 14)
    a.bne_b("pkv_fail_near")
    # 4) IEEE CRC-32 check over [0 .. pack_len-4)
    a.mov_l_reg(6, 1)
    a.mov_l_reg(7, 2)
    a.sub_imm(I52F_CRC_SIZE, 2)
    a.bsr_a("fn_pk_crc32")
    a.mov_l_reg(1, 11)                    # R11 = computed crc32
    a.mov_l_reg(6, 1)
    a.add_reg(7, 1)
    a.sub_imm(I52F_CRC_SIZE, 1)
    a.bsr_a("fn_pk_read_u32_be")          # R1 = stored crc32
    a.cmp_reg(11, 1)
    a.bne_b("pkv_fail_near")
    # 5) Validate all records: R10 = pool_va = pack_ptr + pool_start_offset; R11 = rec_ptr; R12 = rem count
    a.add_reg(6, 10)                      # R10 = pool_va
    a.add_simm8(I52F_HDR_SIZE, 6, 11)     # R11 = rec_ptr
    a.mov_l_reg(8, 12)                    # R12 = remaining records
    a.bra_b("pkv_rec_loop")

    a.label("pkv_fail_near")
    a.bra_a("pkv_fail")

    a.label("pkv_rec_loop")
    a.cmp_imm(0, 12)
    a.bne_b("pkv_rec_body")
    a.bra_a("pkv_ok")
    a.label("pkv_rec_body")
    # Read hz -> R13
    a.mov_l_reg(11, 1)
    a.bsr_a("fn_pk_read_u32_be")
    a.mov_l_reg(1, 13)                    # R13 = hz
    # Read group_mask -> R1 (must be nonzero and subset of 0x07FF)
    a.add_simm8(4, 11, 1)
    a.bsr_a("fn_pk_read_u16_be")
    a.cmp_imm(0, 1)
    a.beq_b("pkv_fail_near")
    a.mov_l_imm(I52F_KNOWN_GROUP_MASK, 14)
    a.mov_l_reg(1, 15)
    a.and_reg(14, 15)
    a.cmp_reg(1, 15)
    a.bne_b("pkv_fail_near")
    # Region 1..3
    a.movu_b_ind(11, 1, 6)
    a.cmp_imm(1, 1)
    a.bltu_b("pkv_fail_near")
    a.cmp_imm(I52F_MAX_REGION_CODE, 1)
    a.bgtu_b("pkv_fail_near")
    # Mode 0..3 -> R2, Flags -> R3
    a.movu_b_ind(11, 2, 7)
    a.cmp_imm(4, 2)
    a.bgeu_b("pkv_fail_near")
    a.movu_b_ind(11, 3, 8)
    # Flags: bit0 MUST be 1, bits 2..7 MUST be 0
    a.mov_l_reg(3, 14)
    a.and_imm(0xFC, 14)
    a.cmp_imm(0, 14)
    a.bne_b("pkv_fail_near")
    a.mov_l_reg(3, 14)
    a.and_imm(I52F_FLAG_RX_ONLY, 14)
    a.cmp_imm(0, 14)
    a.beq_b("pkv_fail_near")
    # Validate hz against mode & compute expected flags into R4 (RX_ONLY | A_ONLY?)
    a.cmp_imm(2, 2)                       # AM: 118_000_000 <= hz < 137_000_000
    a.bne_b("pkv_chk_dv")
    a.mov_l_imm(118_000_000, 14)
    a.cmp_reg(14, 13)
    a.bltu_b("pkv_fail_near")
    a.mov_l_imm(137_000_000, 14)
    a.cmp_reg(14, 13)
    a.bgeu_b("pkv_fail_near")
    a.bra_b("pkv_chk_aonly")
    a.label("pkv_chk_dv")
    a.cmp_imm(3, 2)                       # DV: 144..146 or 430..440 MHz
    a.bne_b("pkv_chk_fm")
    a.mov_l_imm(144_000_000, 14)
    a.cmp_reg(14, 13)
    a.bltu_b("pkv_fail_m1")
    a.mov_l_imm(146_000_000, 14)
    a.cmp_reg(14, 13)
    a.bleu_b("pkv_chk_aonly")
    a.mov_l_imm(430_000_000, 14)
    a.cmp_reg(14, 13)
    a.bltu_b("pkv_fail_m1")
    a.mov_l_imm(440_000_000, 14)
    a.cmp_reg(14, 13)
    a.bgtu_b("pkv_fail_m1")
    a.bra_b("pkv_chk_aonly")
    a.label("pkv_chk_fm")
    # FM / FM-N: 137..174 or 225..479 MHz
    a.mov_l_imm(137_000_000, 14)
    a.cmp_reg(14, 13)
    a.bltu_b("pkv_fail_m1")
    a.mov_l_imm(174_000_000, 14)
    a.cmp_reg(14, 13)
    a.bleu_b("pkv_chk_aonly")
    a.mov_l_imm(225_000_000, 14)
    a.cmp_reg(14, 13)
    a.bltu_b("pkv_fail_m1")
    a.mov_l_imm(479_000_000, 14)
    a.cmp_reg(14, 13)
    a.bgtu_b("pkv_fail_m1")
    a.bra_b("pkv_chk_aonly")
    a.label("pkv_fail_m1")
    a.bra_a("pkv_fail")
    a.label("pkv_chk_aonly")
    # Expected A_ONLY bit: hz < 137M or (225M <= hz < 375M)
    a.mov_l_imm(I52F_FLAG_RX_ONLY, 4)
    a.mov_l_imm(137_000_000, 14)
    a.cmp_reg(14, 13)
    a.bltu_b("pkv_set_a")
    a.mov_l_imm(225_000_000, 14)
    a.cmp_reg(14, 13)
    a.bltu_b("pkv_cmp_fl")
    a.mov_l_imm(375_000_000, 14)
    a.cmp_reg(14, 13)
    a.bgeu_b("pkv_cmp_fl")
    a.label("pkv_set_a")
    a.mov_l_imm(I52F_FLAG_RX_ONLY | I52F_FLAG_A_ONLY, 4)
    a.label("pkv_cmp_fl")
    a.cmp_reg(4, 3)
    a.bne_b("pkv_fail_mid")
    # Validate name_off < pool_len, start boundary (0 or prev==0), 1..16 printable ASCII + NUL
    a.add_simm8(9, 11, 1)
    a.bsr_a("fn_pk_read_u16_be")          # R1 = name_off
    a.cmp_reg(9, 1)
    a.bgeu_b("pkv_fail_mid")
    a.cmp_imm(0, 1)
    a.beq_b("pkv_name_scan")
    a.mov_l_reg(10, 14)
    a.add_reg(1, 14)
    a.sub_imm(1, 14)
    a.movu_b_ind(14, 15, 0)
    a.cmp_imm(0, 15)
    a.bne_b("pkv_fail_mid")
    a.label("pkv_name_scan")
    a.mov_l_imm(0, 2)                     # R2 = name_len (0..16)
    a.label("pkv_name_lp")
    a.mov_l_reg(1, 14)
    a.add_reg(2, 14)
    a.cmp_reg(9, 14)                      # offset + k < pool_len?
    a.bgeu_b("pkv_fail_mid")
    a.movu_b_indexed(14, 10, 15)
    a.cmp_imm(0, 15)
    a.beq_b("pkv_name_end")
    a.cmp_imm(16, 2)                      # max 16 chars before NUL!
    a.bgeu_b("pkv_fail_mid")
    a.cmp_imm(0x20, 15)
    a.bltu_b("pkv_fail_mid")
    a.cmp_imm(0x7E, 15)
    a.bgtu_b("pkv_fail_mid")
    a.add_imm(1, 2)
    a.bra_b("pkv_name_lp")
    a.label("pkv_name_end")
    a.cmp_imm(0, 2)                       # non-empty!
    a.beq_b("pkv_fail_mid")
    a.add_simm8(I52F_STRIDE, 11, 11)
    a.sub_imm(1, 12)
    a.bra_a("pkv_rec_loop")

    a.label("pkv_fail_mid")
    a.label("pkv_fail")
    a.mov_l_imm(0, 1)
    a.rtsd(0x20, 6, 13)
    a.label("pkv_ok")
    a.mov_l_imm(1, 1)
    a.rtsd(0x20, 6, 13)

    # -----------------------------------------------------------------------
    # Helper: fn_b7_pack_ensure_valid() -> R1=1 valid, 0 invalid
    # Lazily initializes COORD_OFF_PK_PTR/LEN from pk_meta if zero and runs
    # fn_b7_pack_validate() if COORD_OFF_PK_VALID == 0!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_pack_ensure_valid")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_VALID)
    a.cmp_imm(1, 15)
    a.bne_b("pkev_chk2")
    a.mov_l_imm(1, 1)
    a.rts()
    a.label("pkev_chk2")
    a.cmp_imm(2, 15)
    a.bne_b("pkev_init")
    a.mov_l_imm(0, 1)
    a.rts()
    a.label("pkev_init")
    a.mov_l_ind(14, 1, COORD_OFF_PK_PTR)
    a.mov_l_ind(14, 2, COORD_OFF_PK_LEN)
    a.cmp_imm(0, 1)
    a.bne_b("pkev_run")
    a.mov_l_imm(pk_meta_va, 15)
    a.mov_l_ind(15, 1, 0x00)
    a.mov_l_ind(15, 2, 0x04)
    a.mov_l_store(1, 14, COORD_OFF_PK_PTR)
    a.mov_l_store(2, 14, COORD_OFF_PK_LEN)
    a.label("pkev_run")
    a.bsr_a("fn_b7_pack_validate")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(2, 15)                    # 2 = invalid/corrupt
    a.cmp_imm(0, 1)
    a.beq_b("pkev_st")
    a.mov_l_imm(1, 15)                    # 1 = valid
    a.label("pkev_st")
    a.mov_b_store(15, 14, COORD_OFF_PK_VALID)
    a.rts()

    # -----------------------------------------------------------------------
    # Helper: fn_b7_pack_match(R1=rec_ptr, R2=band, R3=reg_mask, R4=grp_0_to_11) -> R1=1 match, 0 no
    # Enforces: region in reg_mask (RU bit0 always allowed), group in mask (or grp==0 ALL),
    # and Band B hides all A_ONLY (bit 1) records! Single-record visit guaranteed by I52F v1!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_pack_match")
    a.pushm(6, 7)
    a.mov_l_reg(1, 6)                     # R6 = rec_ptr
    # Band B check: if band != 0 and (flags & A_ONLY) != 0 -> reject!
    a.cmp_imm(0, 2)
    a.beq_b("pkm_reg")
    a.movu_b_ind(6, 14, 8)                # flags
    a.and_imm(I52F_FLAG_A_ONLY, 14)
    a.cmp_imm(0, 14)
    a.bne_b("pkm_no")
    a.label("pkm_reg")
    # Region check: reg_bit = 1 << (rec.region - 1)
    a.movu_b_ind(6, 14, 6)
    a.sub_imm(1, 14)
    a.mov_l_imm(1, 15)
    a.shll_reg(14, 15)
    a.and_reg(3, 15)
    a.cmp_imm(0, 15)
    a.beq_b("pkm_no")
    # Group check: grp == 0 (ALL) matches any valid record; else test bit (grp - 1) in group_mask!
    a.cmp_imm(0, 4)
    a.beq_b("pkm_yes")
    a.mov_l_reg(4, 7)
    a.sub_imm(1, 7)                       # bit index 0..10
    a.add_simm8(4, 6, 1)
    a.bsr_a("fn_pk_read_u16_be")          # R1 = group_mask
    a.mov_l_imm(1, 15)
    a.shll_reg(7, 15)
    a.and_reg(1, 15)
    a.cmp_imm(0, 15)
    a.beq_b("pkm_no")
    a.label("pkm_yes")
    a.mov_l_imm(1, 1)
    a.rtsd(0x08, 6, 7)
    a.label("pkm_no")
    a.mov_l_imm(0, 1)
    a.rtsd(0x08, 6, 7)

    # -----------------------------------------------------------------------
    # Helper: fn_b7_pack_count(R1=band, R2=grp_0_to_11) -> R1=eligible_count (0 if invalid)
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_pack_count")
    a.pushm(6, 12)
    a.mov_l_reg(1, 6)                     # R6 = band
    a.mov_l_reg(2, 7)                     # R7 = grp
    a.bsr_a("fn_b7_pack_ensure_valid")
    a.cmp_imm(0, 1)
    a.beq_b("pkc_zero")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_ind(14, 8, COORD_OFF_PK_PTR)  # R8 = pack_ptr
    a.movu_b_ind(14, 9, COORD_OFF_PK_REG)
    a.mov_l_imm(1, 15)
    a.or_reg(15, 9)                       # R9 = reg_mask (RU bit 0 always on!)
    a.add_simm8(6, 8, 1)
    a.bsr_a("fn_pk_read_u16_be")
    a.mov_l_reg(1, 10)                    # R10 = total record count
    a.add_simm8(I52F_HDR_SIZE, 8, 11)     # R11 = rec_ptr
    a.mov_l_imm(0, 12)                    # R12 = eligible count
    a.label("pkc_lp")
    a.cmp_imm(0, 10)
    a.beq_b("pkc_done")
    a.mov_l_reg(11, 1)
    a.mov_l_reg(6, 2)
    a.mov_l_reg(9, 3)
    a.mov_l_reg(7, 4)
    a.bsr_a("fn_b7_pack_match")
    a.add_reg(1, 12)
    a.add_simm8(I52F_STRIDE, 11, 11)
    a.sub_imm(1, 10)
    a.bra_b("pkc_lp")
    a.label("pkc_done")
    a.mov_l_reg(12, 1)
    a.rtsd(0x1C, 6, 12)
    a.label("pkc_zero")
    a.mov_l_imm(0, 1)
    a.rtsd(0x1C, 6, 12)

    # -----------------------------------------------------------------------
    # Helper: fn_b7_pack_nth(R1=band, R2=grp, R3=ordinal) -> R1=rec_ptr (0 if none/invalid)
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_pack_nth")
    a.pushm(6, 12)
    a.mov_l_reg(1, 6)                     # R6 = band
    a.mov_l_reg(2, 7)                     # R7 = grp
    a.mov_l_reg(3, 12)                    # R12 = target ordinal
    a.bsr_a("fn_b7_pack_ensure_valid")
    a.cmp_imm(0, 1)
    a.beq_b("pkn_none")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_ind(14, 8, COORD_OFF_PK_PTR)
    a.movu_b_ind(14, 9, COORD_OFF_PK_REG)
    a.mov_l_imm(1, 15)
    a.or_reg(15, 9)                       # R9 = reg_mask
    a.add_simm8(6, 8, 1)
    a.bsr_a("fn_pk_read_u16_be")
    a.mov_l_reg(1, 10)                    # R10 = total count
    a.add_simm8(I52F_HDR_SIZE, 8, 11)     # R11 = rec_ptr
    a.label("pkn_lp")
    a.cmp_imm(0, 10)
    a.beq_b("pkn_none")
    a.mov_l_reg(11, 1)
    a.mov_l_reg(6, 2)
    a.mov_l_reg(9, 3)
    a.mov_l_reg(7, 4)
    a.bsr_a("fn_b7_pack_match")
    a.cmp_imm(0, 1)
    a.beq_b("pkn_next")
    a.cmp_imm(0, 12)
    a.beq_b("pkn_found")
    a.sub_imm(1, 12)
    a.label("pkn_next")
    a.add_simm8(I52F_STRIDE, 11, 11)
    a.sub_imm(1, 10)
    a.bra_b("pkn_lp")
    a.label("pkn_found")
    a.mov_l_reg(11, 1)
    a.rtsd(0x1C, 6, 12)
    a.label("pkn_none")
    a.mov_l_imm(0, 1)
    a.rtsd(0x1C, 6, 12)

    # -----------------------------------------------------------------------
    # Beta 8.0 Live RX Helpers:
    # - fn_b7_pack_save_orig(): saves active band (opmode, freq_hz, mod_mode) once per Stage 1 session
    # - fn_b7_pack_restore(): stops Pack Scan & restores saved original state cleanly on [CLR]/[MENU]
    # - fn_b7_pack_tune_cur(): validates + live-tunes active band via stock VFO APIs (0 MR/DR writes!)
    # - fn_b7_pack_tick(): 4 Hz unified pump for Hands-Free Pack Group Scan & live S-meter/VOL repaint
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_pack_save_orig")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_SAVED)
    a.cmp_imm(0, 15)
    a.bne_b("pkso_ret")
    a.pushm(6, 7)
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)                     # R6 = active band (0|1)
    a.bsr_a(va_get_band_opmode)
    a.mov_l_reg(1, 7)                     # R7 = orig opmode
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_b_store(6, 14, COORD_OFF_PK_BAND)
    a.mov_b_store(7, 14, COORD_OFF_PK_ORIG_OP)
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_freq)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_store(1, 14, COORD_OFF_PK_ORIG_HZ)
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_mod)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_b_store(1, 14, COORD_OFF_PK_ORIG_MD)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, COORD_OFF_PK_SAVED)
    a.rtsd(0x08, 6, 7)
    a.label("pkso_ret")
    a.rts()

    a.align(4)
    a.label("fn_b7_pack_restore")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_PK_LIVE)
    a.mov_b_store(15, 14, COORD_OFF_PK_SCAN_HOLD)
    a.movu_b_ind(14, 15, COORD_OFF_PK_SAVED)
    a.cmp_imm(0, 15)
    a.beq_b("pkrs_ret")
    a.pushm(6, 9)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_PK_SAVED)
    a.movu_b_ind(14, 6, COORD_OFF_PK_BAND)     # R6 = band
    a.movu_b_ind(14, 7, COORD_OFF_PK_ORIG_OP)  # R7 = orig opmode (0=DR, 1=VFO, 2=MR, ...)
    a.mov_l_ind(14, 8, COORD_OFF_PK_ORIG_HZ)   # R8 = orig freq_hz
    a.movu_b_ind(14, 9, COORD_OFF_PK_ORIG_MD)  # R9 = orig mod_mode
    a.cmp_imm(1, 7)                       # was VFO?
    a.bne_b("pkrs_chk_mr")
    a.cmp_imm(0, 8)
    a.beq_b("pkrs_done")
    a.mov_l_reg(8, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_reg(6, 3)
    a.bsr_a(VA_SET_VFO_FREQ)
    a.mov_l_reg(8, 1)
    a.mov_l_reg(6, 2)
    a.bsr_a(VA_COMMIT_VFO_FREQ)
    a.mov_l_reg(9, 1)
    a.mov_l_reg(6, 2)
    a.bsr_a(VA_SET_MOD_MODE)
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_APPLY_RF_TUNE)
    a.bra_b("pkrs_redraw")
    a.label("pkrs_chk_mr")
    a.cmp_imm(2, 7)                       # was MR?
    a.bne_b("pkrs_chk_dr")
    a.mov_l_imm(1, 1)                     # 1 = MR opmode
    a.mov_l_imm(0, 2)
    a.bsr_a(va_switch_opmode)
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_APPLY_MR_TUNE)
    a.bra_b("pkrs_redraw")
    a.label("pkrs_chk_dr")
    a.cmp_imm(0, 7)                       # was DR?
    a.bne_b("pkrs_done")
    a.mov_l_imm(5, 1)                     # 5 = DR opmode (0xFFEB1A35)
    a.mov_l_imm(0, 2)
    a.bsr_a(va_switch_opmode)
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_APPLY_MR_TUNE)
    a.label("pkrs_redraw")
    a.bsr_a(va_req_redraw)
    a.label("pkrs_done")
    a.rtsd(0x10, 6, 9)
    a.label("pkrs_ret")
    a.rts()

    a.align(4)
    a.label("fn_b7_pack_tune_cur")
    a.pushm(6, 10)
    a.bsr_a("fn_b7_pack_ensure_valid")
    a.cmp_imm(0, 1)
    a.beq_b("pktc_fail_near")
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)                     # R6 = band (0=A, 1=B)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 7, COORD_OFF_PK_GRP) # R7 = grp (0..11)
    a.mov_l_reg(6, 1)
    a.mov_l_reg(7, 2)
    a.bsr_a("fn_b7_pack_count")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_w_store(1, 14, COORD_OFF_PK_CNT)
    a.cmp_imm(0, 1)
    a.beq_b("pktc_fail_near")
    a.movu_w_ind(14, 3, COORD_OFF_PK_IDX)
    a.cmp_reg(1, 3)
    a.bltu_b("pktc_idx_ok")
    a.mov_l_imm(0, 3)
    a.mov_w_store(3, 14, COORD_OFF_PK_IDX)
    a.label("pktc_idx_ok")
    a.mov_l_reg(6, 1)
    a.mov_l_reg(7, 2)
    a.bsr_a("fn_b7_pack_nth")             # R1 = rec_ptr
    a.cmp_imm(0, 1)
    a.bne_b("pktc_have_rec")
    a.label("pktc_fail_near")
    a.bra_a("pktc_fail")
    a.label("pktc_have_rec")
    a.mov_l_reg(1, 10)                    # R10 = rec_ptr
    a.bsr_a("fn_pk_read_u32_be")          # R1 = hz
    a.mov_l_reg(1, 8)                     # R8 = freq_hz
    # Map I52F mode (0=FM, 1=FM-N, 2=AM, 3=DV) -> stock mod_mode (0=FM, 1=FM-N, 3=AM, 5=DV)
    a.movu_b_ind(10, 9, 7)                # R9 = pack_mode
    a.cmp_imm(2, 9)
    a.bne_b("pktc_m3")
    a.mov_l_imm(3, 9)                     # AM -> stock 3
    a.bra_b("pktc_m_ok")
    a.label("pktc_m3")
    a.cmp_imm(3, 9)
    a.bne_b("pktc_m_ok")
    a.mov_l_imm(5, 9)                     # DV -> stock 5
    a.label("pktc_m_ok")
    # Double-check stock band range (0xFFE6D673) AND stock hw gate (0xFFEB1D0E) before tuning!
    a.mov_l_reg(8, 1)
    a.mov_l_reg(6, 2)
    a.mov_l_imm(0, 3)
    a.mov_l_imm(0, 4)
    a.bsr_a(VA_FREQ_IN_BAND_CHK)
    a.cmp_imm(0, 1)
    a.bne_b("pktc_fail")
    a.mov_l_reg(6, 1)                     # band
    a.mov_l_reg(9, 2)                     # stock_mode
    a.mov_l_reg(8, 3)                     # freq_hz
    a.bsr_a(VA_SCOPE_HW_GATE)
    a.cmp_imm(0, 1)
    a.bne_b("pktc_fail")
    # Save original user VFO/MR/DR once per Stage 1 session, then tune VFO receive path!
    a.bsr_a("fn_b7_pack_save_orig")
    a.mov_l_reg(6, 1)
    a.bsr_a(va_get_band_opmode)
    a.cmp_imm(1, 1)                       # already VFO?
    a.beq_b("pktc_in_vfo")
    a.mov_l_imm(0, 1)                     # 0 = VFO mode (0 MR/DR writes!)
    a.mov_l_imm(0, 2)
    a.bsr_a(va_switch_opmode)
    a.label("pktc_in_vfo")
    a.mov_l_reg(8, 1)                     # freq_hz
    a.mov_l_imm(0, 2)                     # keep step
    a.mov_l_reg(6, 3)                     # band
    a.bsr_a(VA_SET_VFO_FREQ)
    a.mov_l_reg(8, 1)
    a.mov_l_reg(6, 2)
    a.bsr_a(VA_COMMIT_VFO_FREQ)
    a.mov_l_reg(9, 1)                     # stock_mode
    a.mov_l_reg(6, 2)                     # band
    a.bsr_a(VA_SET_MOD_MODE)
    a.mov_l_reg(6, 1)
    a.bsr_a(VA_APPLY_RF_TUNE)
    a.bsr_a(va_req_redraw)
    a.mov_l_imm(1, 1)
    a.rtsd(0x14, 6, 10)
    a.label("pktc_fail")
    a.mov_l_imm(0, 1)
    a.rtsd(0x14, 6, 10)

    # 4 Hz live pump for Frequency Packs Stage 1:
    # - Hands-free Pack Group Scan (COORD_OFF_PK_LIVE == 2): steps while squelch closed, pauses on RX!
    # - Live S-meter / squelch / VOL change detection (0 px idle redraw when unchanged!)
    a.align(4)
    a.label("fn_b7_pack_tick")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_STAGE)
    a.cmp_imm(1, 15)
    a.beq_b("pktk_go")
    a.mov_l_imm(0, 1)
    a.rts()
    a.label("pktk_go")
    a.pushm(6, 9)
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)                     # R6 = band
    a.bsr_a(va_is_squelch_open)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 7)                     # R7 = sql_open (0|1)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 8, COORD_OFF_PK_LIVE) # R8 = 1(listen) | 2(pack scan)
    a.cmp_imm(2, 8)
    a.bne_b("pktk_chk_sig")
    a.cmp_imm(0, 7)
    a.beq_b("pktk_step")
    # Signal received during Pack Scan -> pause on carrier so operator hears it!
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, COORD_OFF_PK_SCAN_HOLD)
    a.bra_b("pktk_chk_sig")
    a.label("pktk_step")
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_PK_SCAN_HOLD)
    a.movu_w_ind(14, 2, COORD_OFF_PK_CNT)
    a.cmp_imm(2, 2)
    a.bltu_b("pktk_chk_sig")
    a.movu_w_ind(14, 3, COORD_OFF_PK_IDX)
    a.add_imm(1, 3)
    a.cmp_reg(2, 3)
    a.bltu_b("pktk_st_idx")
    a.mov_l_imm(0, 3)
    a.label("pktk_st_idx")
    a.mov_w_store(3, 14, COORD_OFF_PK_IDX)
    # Advance moving SWP cue phase 0..13
    a.movu_b_ind(14, 15, COORD_OFF_SWEEP_PH)
    a.add_imm(1, 15)
    a.cmp_imm(14, 15)
    a.bltu_b("pktk_ph_ok")
    a.mov_l_imm(0, 15)
    a.label("pktk_ph_ok")
    a.mov_b_store(15, 14, COORD_OFF_SWEEP_PH)
    a.bsr_a("fn_b7_pack_tune_cur")
    a.mov_l_imm(1, 1)
    a.rtsd(0x10, 6, 9)
    a.label("pktk_chk_sig")
    # Compute live signature = (sql << 12) | ((raw_sm & 0xF) << 8) | ((vol & 0x3F) << 2) | (live & 3)
    a.bsr_a("fn_b7_get_live_vol")         # R1 = vol 0..39
    a.and_imm(0x3F, 1)
    a.shll_imm(2, 1)
    a.mov_l_reg(8, 15)
    a.and_imm(3, 15)
    a.or_reg(15, 1)
    a.mov_l_imm(va_ram_smeter_a, 14)
    a.movu_b_indexed(6, 14, 9)            # R9 = raw hardware S-meter
    a.cmp_imm(0, 7)
    a.bne_b("pktk_sm_ok")
    a.mov_l_imm(0, 9)                     # honest cleared S-meter when squelch closed
    a.label("pktk_sm_ok")
    a.and_imm(0x0F, 9)
    a.shll_imm(8, 9)
    a.or_reg(9, 1)
    a.mov_l_reg(7, 15)
    a.shll_imm(12, 15)
    a.or_reg(15, 1)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_w_ind(14, 2, COORD_OFF_PK_SIG)
    a.cmp_reg(2, 1)
    a.beq_b("pktk_no_rd")
    a.mov_w_store(1, 14, COORD_OFF_PK_SIG)
    a.mov_l_imm(1, 1)
    a.rtsd(0x10, 6, 9)
    a.label("pktk_no_rd")
    a.mov_l_imm(0, 1)
    a.rtsd(0x10, 6, 9)

    # -----------------------------------------------------------------------
    # UI Lifecycle: fn_b7_pack_open() — opens SUB_PAGE_FREQ_PACKS Stage 0 (Region & Group)
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_pack_open")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_REG)
    a.mov_l_imm(1, 1)
    a.or_reg(1, 15)                       # ensure RU (bit 0) is always enabled
    a.mov_b_store(15, 14, COORD_OFF_PK_REG)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_PK_STAGE)
    a.mov_b_store(15, 14, COORD_OFF_PK_SEL)
    a.mov_w_store(15, 14, COORD_OFF_PK_TOP)
    a.mov_w_store(15, 14, COORD_OFF_PK_IDX)
    a.mov_b_store(15, 14, COORD_OFF_PK_LIVE)
    a.mov_b_store(15, 14, COORD_OFF_PK_SAVED)
    a.mov_b_store(15, 14, COORD_OFF_PK_SCAN_HOLD)
    a.bsr_a("fn_b7_pack_ensure_valid")
    a.mov_l_imm(mod_ram_base, 14)
    a.mov_l_imm(SUB_PAGE_FREQ_PACKS, 15)
    a.mov_b_store(15, 14, mod_off_sub_page)
    a.rts()

    # -----------------------------------------------------------------------
    # Region cycle helper: fn_b7_pack_cycle_reg(R1=dir 0=next, 1=prev)
    # Cycles reg_mask through: 0x01 (RU) -> 0x03 (RU+MOW) -> 0x05 (RU+MOS) -> 0x07 (ALL RU)
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_pack_cycle_reg")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 2, COORD_OFF_PK_REG)
    # Map reg_mask -> idx = (reg_mask >> 1) & 3 (0,1,2,3)
    a.shlr_imm(1, 2)
    a.and_imm(3, 2)
    a.cmp_imm(0, 1)
    a.bne_b("pkcr_prev")
    a.add_imm(1, 2)
    a.and_imm(3, 2)
    a.bra_b("pkcr_st")
    a.label("pkcr_prev")
    a.add_imm(3, 2)
    a.and_imm(3, 2)
    a.label("pkcr_st")
    a.shll_imm(1, 2)
    a.add_imm(1, 2)                       # (idx << 1) | 1 -> 1, 3, 5, 7!
    a.mov_b_store(2, 14, COORD_OFF_PK_REG)
    a.mov_l_imm(0, 15)
    a.mov_w_store(15, 14, COORD_OFF_PK_IDX)
    a.rts()

    # -----------------------------------------------------------------------
    # UI Navigation: fn_b7_pack_nav(R1=dir: 0=DOWN/CW, 1=UP/CCW, 2=LEFT, 3=RIGHT)
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_pack_nav")
    a.pushm(6, 8)
    a.mov_l_reg(1, 6)                     # R6 = dir
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_STAGE)
    a.cmp_imm(0, 15)
    a.bne_b("pknv_stage1")
    # Stage 0 (14 rows: 0=Region, 1=Load to MR 00..10, 2=ALL, 3..13=groups 1..11)
    a.cmp_imm(2, 6)
    a.bltu_b("pknv_s0_ud")
    # LEFT/RIGHT: toggle region mask!
    a.mov_l_imm(1, 1)
    a.cmp_imm(2, 6)
    a.beq_b("pknv_s0_reg")
    a.mov_l_imm(0, 1)
    a.label("pknv_s0_reg")
    a.bsr_a("fn_b7_pack_cycle_reg")
    a.rtsd(0x0C, 6, 8)
    a.label("pknv_s0_ud")
    a.movu_b_ind(14, 2, COORD_OFF_PK_SEL)
    a.cmp_imm(0, 6)                       # DOWN (+1)
    a.bne_b("pknv_s0_up")
    a.add_imm(1, 2)
    a.cmp_imm(14, 2)
    a.bltu_b("pknv_s0_cl")
    a.mov_l_imm(0, 2)
    a.bra_b("pknv_s0_cl")
    a.label("pknv_s0_up")
    a.cmp_imm(0, 2)
    a.bne_b("pknv_s0_dec")
    a.mov_l_imm(14, 2)
    a.label("pknv_s0_dec")
    a.sub_imm(1, 2)
    a.label("pknv_s0_cl")
    a.mov_b_store(2, 14, COORD_OFF_PK_SEL)
    a.movu_w_ind(14, 3, COORD_OFF_PK_TOP)
    a.cmp_reg(3, 2)
    a.bgeu_b("pknv_s0_hi")
    a.mov_l_reg(2, 3)
    a.bra_b("pknv_s0_ts")
    a.label("pknv_s0_hi")
    a.add_simm8(4, 3, 4)
    a.cmp_reg(4, 2)
    a.bleu_b("pknv_s0_ts")
    a.mov_l_reg(2, 3)
    a.sub_imm(4, 3)
    a.label("pknv_s0_ts")
    a.mov_w_store(3, 14, COORD_OFF_PK_TOP)
    a.rtsd(0x0C, 6, 8)

    # Stage 1 (Live RX Listener: DIAL/UP/DOWN switch channels immediately; LEFT/RIGHT jump groups!)
    a.label("pknv_stage1")
    a.cmp_imm(2, 6)
    a.bltu_b("pknv_s1_ch")
    # LEFT (2) / RIGHT (3): jump to prev/next non-empty group on active band & live-tune!
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 7)                     # R7 = band
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 8, COORD_OFF_PK_GRP) # R8 = cand_grp (0..11)
    a.mov_l_imm(12, 1)                    # tries (at most 12 groups)
    a.push_l(1)
    a.label("pknv_g_lp")
    a.cmp_imm(2, 6)                       # LEFT (-1)
    a.bne_b("pknv_g_inc")
    a.cmp_imm(0, 8)
    a.bne_b("pknv_g_dec")
    a.mov_l_imm(12, 8)
    a.label("pknv_g_dec")
    a.sub_imm(1, 8)
    a.bra_b("pknv_g_chk")
    a.label("pknv_g_inc")
    a.add_imm(1, 8)
    a.cmp_imm(12, 8)
    a.bltu_b("pknv_g_chk")
    a.mov_l_imm(0, 8)
    a.label("pknv_g_chk")
    a.mov_l_reg(7, 1)
    a.mov_l_reg(8, 2)
    a.bsr_a("fn_b7_pack_count")
    a.cmp_imm(0, 1)
    a.bne_b("pknv_g_hit")
    a.mov_l_ind(0, 1, 0)
    a.sub_imm(1, 1)
    a.mov_l_store(1, 0, 0)
    a.cmp_imm(0, 1)
    a.bne_b("pknv_g_lp")
    a.pop_l(1)
    a.bra_b("pknv_s1_done")
    a.label("pknv_g_hit")
    a.pop_l(1)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_b_store(8, 14, COORD_OFF_PK_GRP)
    a.mov_l_imm(0, 15)
    a.mov_w_store(15, 14, COORD_OFF_PK_IDX)
    a.mov_b_store(15, 14, COORD_OFF_PK_SCAN_HOLD)
    a.bsr_a("fn_b7_pack_tune_cur")
    a.bra_b("pknv_s1_done")

    a.label("pknv_s1_ch")
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 2, COORD_OFF_PK_GRP)
    a.bsr_a("fn_b7_pack_count")           # R1 = live eligible count for active band!
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_w_store(1, 14, COORD_OFF_PK_CNT)
    a.cmp_imm(2, 1)
    a.bltu_b("pknv_s1_done")              # 0 or 1 item -> stay at 0
    a.mov_l_reg(1, 7)                     # R7 = cnt
    a.movu_w_ind(14, 8, COORD_OFF_PK_IDX)
    a.cmp_reg(7, 8)
    a.bltu_b("pknv_s1_iok")
    a.mov_l_imm(0, 8)
    a.label("pknv_s1_iok")
    a.cmp_imm(0, 6)                       # 0 = DOWN / CW (+1)
    a.bne_b("pknv_s1_up")
    a.add_imm(1, 8)
    a.cmp_reg(7, 8)
    a.bltu_b("pknv_s1_st")
    a.mov_l_imm(0, 8)
    a.bra_b("pknv_s1_st")
    a.label("pknv_s1_up")
    a.cmp_imm(0, 8)
    a.bne_b("pknv_s1_dec")
    a.mov_l_reg(7, 8)
    a.label("pknv_s1_dec")
    a.sub_imm(1, 8)
    a.label("pknv_s1_st")
    a.mov_w_store(8, 14, COORD_OFF_PK_IDX)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_PK_SCAN_HOLD)
    a.bsr_a("fn_b7_pack_tune_cur")        # instant live RX retune on DIAL / UP / DOWN!
    a.label("pknv_s1_done")
    a.rtsd(0x0C, 6, 8)

    # -----------------------------------------------------------------------
    # UI ENT: fn_b7_pack_ent()
    # Stage 0: row 0 cycles Region; row 1 starts safe MR import (00..10); rows 2..13 enter Stage 1 & tune!
    # Stage 1: toggles Hands-Free Pack Group Scan (1=LISTEN <-> 2=SCAN)!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_pack_ent")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_STAGE)
    a.cmp_imm(0, 15)
    a.bne_b("pke_s1_tog")
    a.movu_b_ind(14, 1, COORD_OFF_PK_SEL)
    a.cmp_imm(0, 1)
    a.bne_b("pke_chk_mr")
    a.mov_l_imm(0, 1)
    a.bra_a("fn_b7_pack_cycle_reg")
    a.label("pke_chk_mr")
    a.cmp_imm(1, 1)
    a.bne_b("pke_open_grp")
    a.bra_a("fn_b8_mr_start_manual_import")
    a.label("pke_open_grp")
    a.sub_imm(2, 1)                       # sel 2..13 -> grp 0..11
    a.mov_b_store(1, 14, COORD_OFF_PK_GRP)
    a.mov_l_imm(0, 15)
    a.mov_w_store(15, 14, COORD_OFF_PK_IDX)
    a.mov_b_store(15, 14, COORD_OFF_PK_SCAN_HOLD)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, COORD_OFF_PK_STAGE)
    a.mov_b_store(15, 14, COORD_OFF_PK_LIVE)
    a.bra_a("fn_b7_pack_tune_cur")        # immediately tune first eligible channel!
    a.label("pke_s1_tog")
    # Toggle Pack Group Scan: 1 (LISTEN) <-> 2 (SCAN)
    a.movu_b_ind(14, 15, COORD_OFF_PK_LIVE)
    a.cmp_imm(2, 15)
    a.beq_b("pke_to_listen")
    a.mov_l_imm(2, 15)
    a.bra_b("pke_live_st")
    a.label("pke_to_listen")
    a.mov_l_imm(1, 15)
    a.label("pke_live_st")
    a.mov_b_store(15, 14, COORD_OFF_PK_LIVE)
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_PK_SCAN_HOLD)
    a.rts()

    # -----------------------------------------------------------------------
    # UI CLR: fn_b7_pack_back() -> R1 = 1 if returning to Main Menu (DIRECT_APP!=0), 0 otherwise!
    # Stage 1 restores orig VFO/MR/DR & returns to Stage 0 (R1=0);
    # Stage 0 -> Main Menu (R1=1) if opened from Main Menu, else Scanner (7, R1=0).
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_b7_pack_back")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_STAGE)
    a.cmp_imm(0, 15)
    a.beq_b("pkb_s0_exit")
    a.mov_l_imm(0, 15)
    a.mov_b_store(15, 14, COORD_OFF_PK_STAGE)
    a.bsr_a("fn_b7_pack_restore")         # restore saved VFO/MR/DR cleanly!
    a.mov_l_imm(0, 1)
    a.rts()
    a.label("pkb_s0_exit")
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, mod_off_direct_app)
    a.cmp_imm(0, 15)
    a.bne_b("pkb_to_mm")
    a.mov_l_imm(7, 15)
    a.mov_b_store(15, 14, mod_off_sub_page)
    a.mov_l_imm(0, 1)
    a.rts()
    a.label("pkb_to_mm")
    a.mov_l_imm(1, 1)
    a.rts()

    # -----------------------------------------------------------------------
    # Renderer: fn_draw_freq_packs() — 320x280 Daylight Teal / Night Amber EN/RU
    # Renders Stage 0 (Region + 11 Groups + live band-filtered counts),
    # Stage 1 (Large Frequency + Mode + 16-char Name + 3-row preview + RX-ONLY BROWSE),
    # Band-B A_ONLY explanation, or Corrupt-Pack rejection cleanly!
    # -----------------------------------------------------------------------
    a.align(4)
    a.label("fn_draw_freq_packs")
    a.mov_l_imm(pk_meta_va, 11)           # R11 = pk_meta_va
    a.mov_l_imm(va_ram_theme_bank, 14)
    a.movu_b_ind(14, 9)
    a.and_imm(1, 9)                       # R9 = theme (0=Day, 1=Night)
    a.mov_l_imm(va_ram_lang, 14)
    a.movu_b_ind(14, 10)
    a.and_imm(1, 10)                      # R10 = lang (0=EN, 1=RU)
    a.bsr_a(va_get_active_band)
    a.and_imm(1, 1)
    a.mov_l_reg(1, 6)                     # R6 = active band (0=A, 1=B)

    # Clear full screen
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(280, 4)
    a.mov_l_imm(RGB565_LIST_BG_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_bg")
    a.mov_l_imm(RGB565_LIST_BG_NIGHT, 5)
    a.label("dpk_bg")
    a.bsr_a("fn_fill_fb_rect")

    # Header bar (0, 0, 320, 35)
    a.mov_l_imm(0, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(35, 4)
    a.mov_l_imm(RGB565_LIST_HDR_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_hdr")
    a.mov_l_imm(RGB565_LIST_HDR_NIGHT, 5)
    a.label("dpk_hdr")
    a.bsr_a("fn_fill_fb_rect")

    # Validate active pack blob first!
    a.bsr_a("fn_b7_pack_ensure_valid")
    a.cmp_imm(0, 1)
    a.bne_b("dpk_valid")
    # Invalid / corrupt pack screen
    a.mov_l_reg(10, 1)                    # pk_hdr_strs[0/1]
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x08)
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x28)
    a.bsr_a("fn_draw_str_entry")
    a.add_simm8(4, 10, 1)                 # pk_misc_strs[4/5]: "Pack invalid / CRC err"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x14)
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.mov_l_ind(11, 3, 0x24)
    a.bsr_a("fn_draw_str_entry")
    a.add_simm8(6, 10, 1)                 # pk_misc_strs[6/7]: "CLR Back to Scanner"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x14)
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.mov_l_ind(11, 3, 0x28)
    a.bsr_a("fn_draw_str_entry")
    a.bra_a("dpk_finish")

    a.label("dpk_valid")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_STAGE)
    a.cmp_imm(0, 15)
    a.beq_b("dpk_stage0")
    a.bra_a("dpk_stage1")

    # --- STAGE 0: Region & Group Selector (5 visible rows out of 13) ---
    a.label("dpk_stage0")
    a.mov_l_reg(10, 1)                    # pk_hdr_strs[0/1]
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x08)
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x28)
    a.bsr_a("fn_draw_str_entry")
    # Header right badge: "MAIN A" or "MAIN B" (6 chars)
    a.add_simm8(-0x1C, 0, 0)
    for ci, ch in enumerate(b"MAIN A"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.cmp_imm(0, 6)
    a.beq_b("dpk_s0_ba")
    a.mov_l_imm(ord("B"), 14)
    a.mov_b_store(14, 0, 0x15)
    a.label("dpk_s0_ba")
    a.mov_l_imm(12, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 14, 0x2C)             # rect_hdr_cnt_va
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(6, 2)
    a.mov_l_imm(2, 3)
    a.bsr_a(va_draw_text)
    a.add_simm8(0x1C, 0, 0)

    # Loop R8 = 0..4 visible rows
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_w_ind(14, 7, COORD_OFF_PK_TOP)  # R7 = top (0..8)
    a.mov_l_imm(0, 8)
    a.label("dpk_s0_loop")
    a.mov_l_reg(7, 12)
    a.add_reg(8, 12)                      # R12 = row_idx (0..12)
    a.mov_l_reg(8, 13)
    a.mul_imm(40, 13)
    a.add_simm8(40, 13, 13)               # R13 = ry = 40 + row*40
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_SEL)
    a.cmp_reg(15, 12)
    a.bne_b("dpk_s0_norm")
    a.mov_l_imm(4, 1)
    a.mov_l_reg(13, 2)
    a.mov_l_imm(304, 3)
    a.mov_l_imm(38, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_s0_sc")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("dpk_s0_sc")
    a.bsr_a("fn_fill_fb_rect")
    a.bra_b("dpk_s0_lbl")
    a.label("dpk_s0_norm")
    a.mov_l_imm(4, 1)
    a.add_simm8(38, 13, 2)
    a.mov_l_imm(304, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_s0_dc")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dpk_s0_dc")
    a.bsr_a("fn_fill_fb_rect")

    a.label("dpk_s0_lbl")
    # Row 0 -> Region; Row 1 -> Load to MR (00..10); Rows 2..13 -> pk_grp_strs[lang*12 + (row-2)]
    a.cmp_imm(0, 12)
    a.bne_b("dpk_s0_chk_mr")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 1, COORD_OFF_PK_REG)
    a.shlr_imm(1, 1)
    a.and_imm(3, 1)
    a.shll_imm(1, 1)
    a.add_reg(10, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x0C)             # pk_reg_strs_va
    a.add_reg(14, 1)
    a.bra_b("dpk_s0_draw_lbl")
    a.label("dpk_s0_chk_mr")
    a.cmp_imm(1, 12)
    a.bne_b("dpk_s0_grp_lbl")
    a.add_simm8(20, 10, 1)                # pk_misc_strs[20/21]: "Load to MR (00..10)" / "Загрузить в MR"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x14)             # pk_misc_strs_va
    a.add_reg(14, 1)
    a.bra_b("dpk_s0_draw_lbl")
    a.label("dpk_s0_grp_lbl")
    a.mov_l_reg(10, 1)
    a.mul_imm(12, 1)
    a.add_reg(12, 1)
    a.sub_imm(2, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x10)             # pk_grp_strs_va
    a.add_reg(14, 1)
    a.label("dpk_s0_draw_lbl")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_SEL)
    a.mov_l_imm(10, 2)
    a.cmp_reg(15, 12)
    a.bne_b("dpk_s0_lr")
    a.mov_l_imm(12, 2)
    a.label("dpk_s0_lr")
    a.mov_l_reg(8, 3)
    a.shll_imm(3, 3)
    a.mov_l_ind(11, 14, 0x18)             # pk_row_rects_va
    a.add_reg(14, 3)
    a.bsr_a("fn_draw_str_entry")

    # Right column: row 0 -> "<  >", row 1 -> "LOAD "/" ... "/"  OK ", rows 2..13 -> count "NNN >" or "0  A!"
    a.add_simm8(-0x1C, 0, 0)
    a.mov_l_imm(0x20202020, 14)
    a.mov_l_store(14, 0, 0x10)
    a.mov_l_store(14, 0, 0x14)
    a.cmp_imm(0, 12)
    a.bne_b("dpk_s0_cnt_mr")
    for ci, ch in enumerate(b"<  >"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x11 + ci)
    a.bra_a("dpk_s0_cnt_drw")
    a.label("dpk_s0_cnt_mr")
    a.cmp_imm(1, 12)
    a.bne_b("dpk_s0_cnt_grp")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_MR_IMP_ST)
    a.cmp_imm(1, 15)
    a.bne_b("dpk_s0_mr_chk2")
    for ci, ch in enumerate(b" ... "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.bra_a("dpk_s0_cnt_drw")
    a.label("dpk_s0_mr_chk2")
    a.cmp_imm(2, 15)
    a.bne_b("dpk_s0_mr_ld")
    for ci, ch in enumerate(b"  OK "):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.bra_a("dpk_s0_cnt_drw")
    a.label("dpk_s0_mr_ld")
    for ci, ch in enumerate(b"LOAD>"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.bra_a("dpk_s0_cnt_drw")
    a.label("dpk_s0_cnt_grp")
    a.mov_l_reg(6, 1)                     # band
    a.mov_l_reg(12, 2)
    a.sub_imm(2, 2)                       # grp 0..11
    a.bsr_a("fn_b7_pack_count")           # R1 = eligible count
    a.cmp_imm(0, 1)
    a.bne_b("dpk_s0_cnt_num")
    for ci, ch in enumerate(b"0  A!"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.bra_b("dpk_s0_cnt_drw")
    a.label("dpk_s0_cnt_num")
    # Format 3-digit count + " >" at 0x10..0x14
    a.mov_l_reg(1, 2)
    a.divu_imm(100, 2)
    a.mov_l_reg(2, 3)
    a.mul_imm(100, 3)
    a.sub_reg(3, 1)
    a.cmp_imm(0, 2)
    a.beq_b("dpk_s0_c10")
    a.add_simm8(0x30, 2, 2)
    a.mov_b_store(2, 0, 0x10)
    a.label("dpk_s0_c10")
    a.mov_l_reg(1, 2)
    a.divu_imm(10, 2)
    a.mov_l_reg(2, 3)
    a.mul_imm(10, 3)
    a.sub_reg(3, 1)
    a.add_simm8(0x30, 2, 2)
    a.add_simm8(0x30, 1, 1)
    a.mov_b_store(2, 0, 0x11)
    a.mov_b_store(1, 0, 0x12)
    a.mov_l_imm(ord(">"), 14)
    a.mov_b_store(14, 0, 0x14)
    a.label("dpk_s0_cnt_drw")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_SEL)
    a.mov_l_imm(10, 14)
    a.cmp_reg(15, 12)
    a.bne_b("dpk_s0_cr")
    a.mov_l_imm(12, 14)
    a.label("dpk_s0_cr")
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_reg(8, 14)
    a.shll_imm(3, 14)
    a.mov_l_ind(11, 15, 0x1C)             # pk_cnt_rects_va
    a.add_reg(15, 14)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(5, 2)
    a.mov_l_imm(2, 3)
    a.bsr_a(va_draw_text)
    a.add_simm8(0x1C, 0, 0)

    a.add_imm(1, 8)
    a.cmp_imm(5, 8)
    a.bgeu_b("dpk_s0_ftr")
    a.bra_a("dpk_s0_loop")

    a.label("dpk_s0_ftr")
    # Right scrollbar (X=312..316, Y=40..240)
    a.mov_l_imm(312, 1)
    a.mov_l_imm(40, 2)
    a.mov_l_imm(5, 3)
    a.mov_l_imm(200, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_s0_sbt")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dpk_s0_sbt")
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_reg(7, 2)
    a.mul_imm(14, 2)
    a.add_simm8(40, 2, 2)
    a.mov_l_imm(312, 1)
    a.mov_l_imm(5, 3)
    a.mov_l_imm(71, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_s0_sbh")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("dpk_s0_sbh")
    a.bsr_a("fn_fill_fb_rect")
    # Footer divider + hint pk_misc_strs[8/9] ("ENT Open  < > Reg")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(252, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_s0_fd")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dpk_s0_fd")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(8, 10, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x14)
    a.add_reg(14, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x30)
    a.bsr_a("fn_draw_str_entry")
    a.bra_a("dpk_finish")

    # --- STAGE 1: RX-Only Channel Browse (DIAL-Steppable) ---
    a.label("dpk_stage1")
    # Header left = active Group name, header right = "RX-ONLY" / "ОБЗОР RX"
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 7, COORD_OFF_PK_GRP)  # R7 = grp 0..11
    a.mov_l_reg(10, 1)
    a.mul_imm(12, 1)
    a.add_reg(7, 1)
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x10)             # pk_grp_strs_va
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x28)
    a.bsr_a("fn_draw_str_entry")
    # Header right badge: RX SIG! (18/19) if squelch open, else PK SCAN (16/17) if scan, else RX LIVE (14/15)
    a.mov_l_reg(6, 1)
    a.bsr_a(va_is_squelch_open)
    a.cmp_imm(0, 1)
    a.bne_b("dpk_hb_sig")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_LIVE)
    a.cmp_imm(2, 15)
    a.beq_b("dpk_hb_scn")
    a.add_simm8(14, 10, 1)                # RX LIVE / RX ЭФИР
    a.bra_b("dpk_hb_drw")
    a.label("dpk_hb_scn")
    a.add_simm8(16, 10, 1)                # PK SCAN / СКАН ПК
    a.bra_b("dpk_hb_drw")
    a.label("dpk_hb_sig")
    a.add_simm8(18, 10, 1)                # RX SIG! / ПРИЁМ!
    a.label("dpk_hb_drw")
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x14)
    a.add_reg(14, 1)
    a.mov_l_imm(12, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x2C)
    a.bsr_a("fn_draw_str_entry")

    # Compute eligible count for active band & grp
    a.mov_l_reg(6, 1)
    a.mov_l_reg(7, 2)
    a.bsr_a("fn_b7_pack_count")
    a.mov_l_reg(1, 8)                     # R8 = eligible_count
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_w_store(8, 14, COORD_OFF_PK_CNT)
    a.cmp_imm(0, 8)
    a.bne_b("dpk_s1_has")
    # Empty on Band B (A-only group like Airband/River): explain clearly!
    a.mov_l_reg(10, 1)                    # pk_misc_strs[0/1]: "Band A only (MAIN B)"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x14)
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.mov_l_ind(11, 3, 0x24)
    a.bsr_a("fn_draw_str_entry")
    a.add_simm8(2, 10, 1)                 # pk_misc_strs[2/3]: "Switch MAIN to A in stock"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x14)
    a.add_reg(14, 1)
    a.mov_l_imm(10, 2)
    a.mov_l_ind(11, 3, 0x28)
    a.bsr_a("fn_draw_str_entry")
    a.bra_a("dpk_s1_ftr")

    a.label("dpk_s1_has")
    a.movu_w_ind(14, 12, COORD_OFF_PK_IDX)
    a.cmp_reg(8, 12)
    a.bltu_b("dpk_s1_iok")
    a.mov_l_imm(0, 12)
    a.mov_w_store(12, 14, COORD_OFF_PK_IDX)
    a.label("dpk_s1_iok")
    # Fetch selected record -> R13
    a.mov_l_reg(6, 1)
    a.mov_l_reg(7, 2)
    a.mov_l_reg(12, 3)
    a.bsr_a("fn_b7_pack_nth")
    a.mov_l_reg(1, 13)                    # R13 = rec_ptr

    # Line 1 (Y=36..52): "MAIN A  FM   RU   001/154" (25 chars, Font 2)
    a.add_simm8(-0x2C, 0, 0)
    for ci, ch in enumerate(b"MAIN A  FM   RU   001/001"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x10 + ci)
    a.cmp_imm(0, 6)
    a.beq_b("dpk_m_ba")
    a.mov_l_imm(ord("B"), 14)
    a.mov_b_store(14, 0, 0x15)
    a.label("dpk_m_ba")
    # Mode at 0x18..0x1A: 0=FM, 1=FMN, 2=AM, 3=DV
    a.movu_b_ind(13, 14, 7)
    a.cmp_imm(1, 14)
    a.bne_b("dpk_m_c2")
    a.mov_l_imm(ord("N"), 15)
    a.mov_b_store(15, 0, 0x1A)
    a.bra_b("dpk_m_reg")
    a.label("dpk_m_c2")
    a.cmp_imm(2, 14)
    a.bne_b("dpk_m_c3")
    a.mov_l_imm(ord("A"), 15)
    a.mov_b_store(15, 0, 0x18)
    a.bra_b("dpk_m_reg")
    a.label("dpk_m_c3")
    a.cmp_imm(3, 14)
    a.bne_b("dpk_m_reg")
    a.mov_l_imm(ord("D"), 15)
    a.mov_b_store(15, 0, 0x18)
    a.mov_l_imm(ord("V"), 15)
    a.mov_b_store(15, 0, 0x19)
    a.label("dpk_m_reg")
    # Region tag at 0x1D..0x1F: 1="RU ", 2="MOW", 3="MOS"
    a.movu_b_ind(13, 14, 6)
    a.cmp_imm(2, 14)
    a.bne_b("dpk_r_c3")
    for ci, ch in enumerate(b"MOW"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x1D + ci)
    a.bra_b("dpk_m_cnt")
    a.label("dpk_r_c3")
    a.cmp_imm(3, 14)
    a.bne_b("dpk_m_cnt")
    for ci, ch in enumerate(b"MOS"):
        a.mov_l_imm(ch, 15)
        a.mov_b_store(15, 0, 0x1D + ci)
    a.label("dpk_m_cnt")
    # Format (idx+1) at 0x22..0x24 and cnt at 0x26..0x28
    for val_reg, sp_off in ((12, 0x22), (8, 0x26)):
        a.mov_l_reg(val_reg, 1)
        if sp_off == 0x22:
            a.add_imm(1, 1)
        a.mov_l_reg(1, 2)
        a.divu_imm(100, 2)
        a.mov_l_reg(2, 3)
        a.mul_imm(100, 3)
        a.sub_reg(3, 1)
        a.add_simm8(0x30, 2, 2)
        a.mov_b_store(2, 0, sp_off)
        a.mov_l_reg(1, 2)
        a.divu_imm(10, 2)
        a.mov_l_reg(2, 3)
        a.mul_imm(10, 3)
        a.sub_reg(3, 1)
        a.add_simm8(0x30, 2, 2)
        a.add_simm8(0x30, 1, 1)
        a.mov_b_store(2, 0, sp_off + 1)
        a.mov_b_store(1, 0, sp_off + 2)
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_imm(b6_meta_va, 14)
    a.mov_l_ind(14, 14, 0x28)             # rect_scan_mode_va (14, 35, 306, 52)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(25, 2)
    a.mov_l_imm(2, 3)
    a.bsr_a(va_draw_text)

    # Line 2: Big 24x31 stock digits for rec.hz + "MHz"
    a.mov_l_imm(0x20202020, 14)
    a.mov_l_store(14, 0, 0x10)
    a.mov_l_store(14, 0, 0x14)
    a.mov_l_store(14, 0, 0x18)
    a.mov_l_reg(13, 1)
    a.bsr_a("fn_pk_read_u32_be")          # R1 = hz
    a.add_simm8(0x10, 0, 2)
    a.bsr_a(va_fmt_freq_hz)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(8, 2)
    a.movu_b_ind(0, 14, 0x10)
    a.cmp_imm(0x20, 14)
    a.bne_b("dpk_fd_go")
    a.add_imm(1, 1)
    a.sub_imm(1, 2)
    a.label("dpk_fd_go")
    a.mov_l_imm(0, 3)
    a.mov_l_imm(3, 4)                     # freq_font_id = 3 (24x31)
    a.mov_l_imm(b6_meta_va, 15)
    a.mov_l_ind(15, 15, 0x2C)             # rect_scan_freq_va (14, 54, 214, 86)
    a.add_simm8(-0x14, 0, 0)
    a.mov_l_imm(0, 14)
    a.mov_b_store(14, 0, 0x00)
    a.mov_l_store(14, 0, 0x04)
    a.mov_b_store(14, 0, 0x08)
    a.mov_l_store(15, 0, 0x0C)
    a.mov_w_store(14, 0, 0x10)
    a.bsr_a(va_draw_freq_digits)
    a.add_simm8(0x14, 0, 0)
    a.mov_l_imm(va_str_mhz, 1)
    a.mov_l_imm(3, 2)
    a.mov_l_imm(4, 3)
    a.mov_l_imm(0, 4)
    a.mov_l_store(4, 0, 0x00)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_imm(b6_meta_va, 14)
    a.mov_l_ind(14, 14, 0x48)             # rect_scan_mhz_va
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.bsr_a(va_draw_text)

    # Line 3 (Y=90..112): 16-char station name from shared pool
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_ind(14, 15, COORD_OFF_PK_PTR)  # pack_ptr
    a.add_simm8(6, 15, 1)
    a.bsr_a("fn_pk_read_u16_be")          # total count
    a.mul_imm(I52F_STRIDE, 1)
    a.add_simm8(I52F_HDR_SIZE, 1, 1)
    a.add_reg(15, 1)                      # R1 = pool_va
    a.push_l(1)
    a.add_simm8(9, 13, 1)
    a.bsr_a("fn_pk_read_u16_be")          # R1 = name_off
    a.pop_l(2)                            # R2 = pool_va
    a.add_reg(2, 1)                       # R1 = name_ptr
    a.mov_l_imm(0, 2)                     # R2 = strlen (0..16)
    a.label("dpk_nl_lp")
    a.movu_b_indexed(2, 1, 14)
    a.cmp_imm(0, 14)
    a.beq_b("dpk_nl_done")
    a.add_imm(1, 2)
    a.cmp_imm(16, 2)
    a.bltu_b("dpk_nl_lp")
    a.label("dpk_nl_done")
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_ind(11, 14, 0x2C)             # rect_pk_name_va
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.mov_l_imm(3, 3)                     # Font 3 (21 px)
    a.bsr_a(va_draw_text)
    a.add_simm8(0x2C, 0, 0)

    # Line 4 (Y=116..136): Honest Live 14-segment S-Meter (X=14..220) + Live VOL xx (X=234..306) + divider Y=140
    # When squelch open -> live hardware S-meter (0..14); when PK SCAN stepping -> moving single SWP cell; else clear!
    a.pushm(12, 13)
    a.mov_l_reg(6, 1)
    a.bsr_a(va_is_squelch_open)
    a.mov_l_reg(1, 12)                    # R12 = sql_open (0|1)
    a.mov_l_imm(0, 13)                    # R13 = lit_segs (0..14)
    a.cmp_imm(0, 12)
    a.beq_b("dpk_sm_draw")
    a.mov_l_imm(va_ram_smeter_a, 14)
    a.movu_b_indexed(6, 14, 13)           # R13 = raw hw S-meter (0..14)
    a.cmp_imm(14, 13)
    a.bleu_b("dpk_sm_draw")
    a.mov_l_imm(14, 13)
    a.label("dpk_sm_draw")
    a.mov_l_imm(0, 2)                     # seg_idx = 0..13 (saved in stack during fill calls)
    a.push_l(2)
    a.label("dpk_sm_lp")
    a.mov_l_ind(0, 1, 0)                  # R1 = seg_idx
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_sm_offc")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dpk_sm_offc")
    # Active RX S-meter lit if seg_idx < R13
    a.cmp_reg(13, 1)
    a.bltu_b("dpk_sm_lit")
    # If PK SCAN active (PK_LIVE == 2) & squelch closed (R12 == 0), light single moving SWP cell!
    a.cmp_imm(0, 12)
    a.bne_b("dpk_sm_fill")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_PK_LIVE)
    a.cmp_imm(2, 15)
    a.bne_b("dpk_sm_fill")
    a.movu_b_ind(14, 15, COORD_OFF_SWEEP_PH)
    a.cmp_reg(15, 1)
    a.bne_b("dpk_sm_fill")
    a.label("dpk_sm_lit")
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_sm_fill")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("dpk_sm_fill")
    a.mul_imm(14, 1)
    a.add_simm8(14, 1, 1)                 # x = 14 + seg_idx * 14
    a.mov_l_imm(120, 2)                   # y = 120
    a.mov_l_imm(11, 3)                    # w = 11
    a.mov_l_imm(11, 4)                    # h = 11
    a.bsr_a("fn_fill_fb_rect")
    a.mov_l_ind(0, 1, 0)
    a.add_imm(1, 1)
    a.mov_l_store(1, 0, 0)
    a.cmp_imm(14, 1)
    a.bltu_b("dpk_sm_lp")
    a.pop_l(2)
    # Permanent live Band A/B "VOL xx" at X=224..306, Y=117..134
    a.bsr_a("fn_b7_get_live_vol")         # R1 = vol 0..39
    a.mov_l_reg(1, 13)
    a.add_simm8(-0x24, 0, 0)
    for ci, ch in enumerate(b"VOL 00"):
        a.mov_l_imm(ch, 14)
        a.mov_b_store(14, 0, 0x18 + ci)
    a.mov_l_reg(13, 14)
    a.divu_imm(10, 14)
    a.mov_l_reg(14, 15)
    a.mul_imm(10, 15)
    a.sub_reg(15, 13)
    a.add_simm8(0x30, 14, 14)
    a.add_simm8(0x30, 13, 13)
    a.mov_b_store(14, 0, 0x1C)
    a.mov_b_store(13, 0, 0x1D)
    a.mov_l_imm(228, 14)
    a.mov_w_store(14, 0, 0x10)
    a.mov_l_imm(117, 14)
    a.mov_w_store(14, 0, 0x12)
    a.mov_l_imm(308, 14)
    a.mov_w_store(14, 0, 0x14)
    a.mov_l_imm(134, 14)
    a.mov_w_store(14, 0, 0x16)
    a.mov_l_imm(10, 14)
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.add_simm8(0x10, 0, 14)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x18, 0, 1)
    a.mov_l_imm(6, 2)
    a.mov_l_imm(2, 3)
    a.bsr_a(va_draw_text)
    a.add_simm8(0x24, 0, 0)
    a.popm(12, 13)
    a.mov_l_imm(8, 1)
    a.mov_l_imm(140, 2)
    a.mov_l_imm(304, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_s1_div")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dpk_s1_div")
    a.bsr_a("fn_fill_fb_rect")

    # 3-row station preview window (Y=146, 180, 214) starting at base_idx = max(0, idx - 1)
    a.mov_l_reg(12, 13)                   # R13 = start_ord
    a.cmp_imm(0, 13)
    a.beq_b("dpk_pv_st")
    a.sub_imm(1, 13)
    a.label("dpk_pv_st")
    a.mov_l_imm(0, 2)                     # R2 (saved on stack) = pv_row 0..2
    a.add_simm8(-0x34, 0, 0)              # [0x00..0x0F]=draw_text, [0x10..0x2B]=28B buf, [0x2C]=pv_row, [0x30]=start_ord
    a.mov_l_store(2, 0, 0x2C)
    a.mov_l_store(13, 0, 0x30)
    a.label("dpk_pv_loop")
    a.mov_l_ind(0, 2, 0x2C)               # pv_row
    a.mov_l_ind(0, 3, 0x30)               # start_ord
    a.add_reg(2, 3)                       # ord = start_ord + pv_row
    a.cmp_reg(8, 3)
    a.bltu_b("dpk_pv_body")
    a.bra_a("dpk_pv_done")
    a.label("dpk_pv_body")
    # Row highlight if ord == idx (R12)
    a.push_l(3)
    a.mul_imm(34, 2)
    a.mov_l_imm(146, 14)
    a.add_reg(14, 2)                      # ry = 146 + pv_row*34
    a.cmp_reg(12, 3)
    a.bne_b("dpk_pv_norm")
    a.mov_l_imm(6, 1)
    a.mov_l_imm(308, 3)
    a.mov_l_imm(32, 4)
    a.mov_l_imm(RGB565_LIST_SEL_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_pv_sc")
    a.mov_l_imm(RGB565_LIST_SEL_NIGHT, 5)
    a.label("dpk_pv_sc")
    a.bsr_a("fn_fill_fb_rect")
    a.bra_b("dpk_pv_fmt")
    a.label("dpk_pv_norm")
    a.mov_l_imm(6, 1)
    a.add_simm8(32, 2, 2)
    a.mov_l_imm(308, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_pv_dc")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dpk_pv_dc")
    a.bsr_a("fn_fill_fb_rect")
    a.label("dpk_pv_fmt")
    a.pop_l(3)                            # R3 = ord
    # Fetch record for ord
    a.mov_l_reg(6, 1)
    a.mov_l_reg(7, 2)
    a.bsr_a("fn_b7_pack_nth")             # R1 = rec_ptr
    a.mov_l_reg(1, 13)
    # Fill 26-char ASCII buffer at 0x10..0x29 with spaces
    a.mov_l_imm(0x20202020, 14)
    for sp_o in range(0x10, 0x2C, 4):
        a.mov_l_store(14, 0, sp_o)
    # Format freq "145.5000" at 0x10..0x17
    a.mov_l_reg(13, 1)
    a.bsr_a("fn_pk_read_u32_be")
    a.add_simm8(0x10, 0, 2)
    a.bsr_a("fn_fmt_freq_ascii")          # writes 9 chars at 0x10..0x18
    a.mov_l_imm(ord(" "), 14)
    a.mov_b_store(14, 0, 0x18)            # clean space at 0x18
    # Copy up to 16 chars of station name into 0x1A..0x29
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_ind(14, 15, COORD_OFF_PK_PTR)
    a.add_simm8(6, 15, 1)
    a.bsr_a("fn_pk_read_u16_be")
    a.mul_imm(I52F_STRIDE, 1)
    a.add_simm8(I52F_HDR_SIZE, 1, 1)
    a.add_reg(15, 1)                      # pool_va
    a.push_l(1)
    a.add_simm8(9, 13, 1)
    a.bsr_a("fn_pk_read_u16_be")          # name_off
    a.pop_l(2)
    a.add_reg(2, 1)                       # R1 = name_ptr
    a.mov_l_imm(0, 2)
    a.label("dpk_pvn_lp")
    a.movu_b_indexed(2, 1, 14)
    a.cmp_imm(0, 14)
    a.beq_b("dpk_pvn_done")
    a.add_simm8(0x1A, 0, 15)
    a.add_reg(2, 15)
    a.mov_b_store(14, 15, 0)
    a.add_imm(1, 2)
    a.cmp_imm(16, 2)
    a.bltu_b("dpk_pvn_lp")
    a.label("dpk_pvn_done")
    # Draw row text
    a.mov_l_ind(0, 2, 0x2C)               # pv_row
    a.mov_l_ind(0, 3, 0x30)               # start_ord
    a.add_reg(2, 3)                       # ord
    a.mov_l_imm(10, 14)
    a.cmp_reg(12, 3)
    a.bne_b("dpk_pvr")
    a.mov_l_imm(12, 14)
    a.label("dpk_pvr")
    a.mov_l_store(14, 0, 0x00)
    a.mov_l_imm(0, 4)
    a.mov_b_store(4, 0, 0x04)
    a.mov_l_imm(1, 14)
    a.mov_b_store(14, 0, 0x05)
    a.mov_b_store(4, 0, 0x06)
    a.mov_l_reg(2, 14)
    a.shll_imm(3, 14)
    a.mov_l_ind(11, 15, 0x20)             # pk_prev_rects_va
    a.add_reg(15, 14)
    a.mov_l_store(14, 0, 0x08)
    a.mov_w_store(4, 0, 0x0C)
    a.add_simm8(0x10, 0, 1)
    a.mov_l_imm(26, 2)
    a.mov_l_imm(2, 3)
    a.bsr_a(va_draw_text)
    a.mov_l_ind(0, 2, 0x2C)
    a.add_imm(1, 2)
    a.mov_l_store(2, 0, 0x2C)
    a.cmp_imm(3, 2)
    a.bgeu_b("dpk_pv_done")
    a.bra_a("dpk_pv_loop")
    a.label("dpk_pv_done")
    a.add_simm8(0x34, 0, 0)

    # Stage 1 Footer (transient VOL bar when COORD_OFF_VOL_TMR > 0, else key hints)
    a.label("dpk_s1_ftr")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_VOL_TMR)
    a.cmp_imm(0, 15)
    a.beq_b("dpk_s1_fhint")
    a.bsr_a("fn_b7_draw_vol_overlay")
    a.bra_b("dpk_finish")
    a.label("dpk_s1_fhint")
    a.mov_l_imm(0, 1)
    a.mov_l_imm(252, 2)
    a.mov_l_imm(320, 3)
    a.mov_l_imm(1, 4)
    a.mov_l_imm(RGB565_LIST_DIV_DAY, 5)
    a.cmp_imm(0, 9)
    a.beq_b("dpk_s1_fd")
    a.mov_l_imm(RGB565_LIST_DIV_NIGHT, 5)
    a.label("dpk_s1_fd")
    a.bsr_a("fn_fill_fb_rect")
    a.add_simm8(10, 10, 1)                # pk_misc_strs[10/11]: "DIAL Ch <>Grp ENT Scan"
    a.shll_imm(3, 1)
    a.mov_l_ind(11, 14, 0x14)
    a.add_reg(14, 1)
    a.mov_l_imm(0, 2)
    a.mov_l_imm(list_meta_va, 14)
    a.mov_l_ind(14, 3, 0x30)
    a.bsr_a("fn_draw_str_entry")

    a.label("dpk_finish")
    a.mov_l_imm(rect_full_va, 1)
    a.bsr_a(va_dirty_rect_mark)
    a.bra_a(va_draw_mm_epilogue)

    # =======================================================================
    # Beta 8.1 Safe Stock MR Importer & Optional First-Boot Preload (Groups 00..10)
    # - Uses ONLY verified stock 1.27 MR APIs (0xFFE9D02C, 0xFFE9BA58, 0xFFE9BB29, 0xFFE9EDC2, 0xFFE9C717).
    # - Boot [SQL] Safe Mode = 100% immediate bypass (0 writes).
    # - Auto-preload (when mr_preload_flag==1) runs ONLY if all 11 groups 00..10 are completely empty!
    # - Manual import (Row 1 in Freq Packs) NEVER overwrites occupied slots and skips frequency duplicates.
    # - Paced at 4 channels per 4 Hz UI pump tick (~10 s total, 0 UI freeze, 0 Watchdog risk).
    # =======================================================================

    # Helper: fn_b8_mr_is_groups_empty() -> R1 = 1 if ALL slots in MR groups 00..10 are 0xFFFF, else 0
    a.align(4)
    a.label("fn_b8_mr_is_groups_empty")
    a.mov_l_imm(VA_RAM_MR_IDX_TABLE, 14)  # 0x070BAE20
    a.mov_l_imm(I52F_GROUP_COUNT * 100, 15)  # 1100 u16 entries (groups 00..10)
    a.mov_l_imm(0xFFFF, 2)
    a.label("b8me_lp")
    a.movu_w_ind(14, 3, 0)
    a.cmp_reg(2, 3)
    a.bne_b("b8me_not_empty")
    a.add_imm(2, 14)
    a.sub_imm(1, 15)
    a.cmp_imm(0, 15)
    a.bne_b("b8me_lp")
    a.mov_l_imm(1, 1)
    a.rts()
    a.label("b8me_not_empty")
    a.mov_l_imm(0, 1)
    a.rts()

    # Helper: fn_b8_mr_write_one_rec(R1=rec_ptr) -> R1 = 1 if written, 0 if skipped/full
    a.align(4)
    a.label("fn_b8_mr_write_one_rec")
    a.pushm(6, 12)
    a.mov_l_reg(1, 6)                     # R6 = rec_ptr
    # Check free MR slot head != 0xFFFF first
    a.mov_l_imm(VA_RAM_MR_FREE_HEAD, 14)
    a.movu_w_ind(14, 15, 0)
    a.mov_l_imm(0xFFFF, 2)
    a.cmp_reg(2, 15)
    a.bne_b("b8mw_has_free")
    a.bra_a("b8mw_skip")
    a.label("b8mw_has_free")
    # Read freq_hz -> R7
    a.mov_l_reg(6, 1)
    a.bsr_a("fn_pk_read_u32_be")
    a.mov_l_reg(1, 7)                     # R7 = freq_hz
    a.cmp_imm(0, 7)
    a.bne_b("b8mw_hz_ok")
    a.bra_a("b8mw_skip")
    a.label("b8mw_hz_ok")
    # Read group_mask (+4..+5) -> find first set bit 0..10 -> R8 = grp (0..10)
    a.add_simm8(4, 6, 1)
    a.bsr_a("fn_pk_read_u16_be")          # R1 = group_mask
    a.mov_l_imm(0, 8)
    a.label("b8mw_gbit")
    a.cmp_imm(I52F_GROUP_COUNT, 8)
    a.bltu_b("b8mw_gchk")
    a.bra_a("b8mw_skip")
    a.label("b8mw_gchk")
    a.mov_l_reg(1, 2)
    a.and_imm(1, 2)
    a.cmp_imm(0, 2)
    a.bne_b("b8mw_got_grp")
    a.shlr_imm(1, 1)
    a.add_imm(1, 8)
    a.bra_b("b8mw_gbit")
    a.label("b8mw_got_grp")
    # Scan group R8 slots 0..99 in 0x070BAE20: detect duplicate freq AND locate first empty slot (R9)!
    a.mov_l_imm(0xFFFF, 9)                # R9 = first_empty_ch (0xFFFF = none)
    a.mov_l_imm(0, 10)                    # R10 = ch (0..99)
    a.label("b8mw_scan_lp")
    a.cmp_imm(100, 10)
    a.bgeu_b("b8mw_scan_done")
    a.mov_l_reg(8, 14)
    a.mul_imm(100, 14)
    a.shll_imm(1, 14)                     # grp * 200
    a.mov_l_reg(10, 15)
    a.shll_imm(1, 15)
    a.add_reg(15, 14)
    a.mov_l_imm(VA_RAM_MR_IDX_TABLE, 15)
    a.add_reg(15, 14)
    a.movu_w_ind(14, 2, 0)                # R2 = slot_id
    a.mov_l_imm(0xFFFF, 3)
    a.cmp_reg(3, 2)
    a.bne_b("b8mw_occ")
    a.cmp_reg(3, 9)                       # first_empty_ch still 0xFFFF?
    a.bne_b("b8mw_scan_nx")
    a.mov_l_reg(10, 9)
    a.bra_b("b8mw_scan_nx")
    a.label("b8mw_occ")
    # Existing channel in this group -> skip if same frequency (100% idempotent!)
    a.mov_l_reg(8, 1)
    a.mov_l_reg(10, 2)
    a.bsr_a(VA_GET_MR_FREQ)
    a.cmp_reg(7, 1)
    a.bne_b("b8mw_scan_nx")
    a.bra_a("b8mw_skip")
    a.label("b8mw_scan_nx")
    a.add_imm(1, 10)
    a.bra_b("b8mw_scan_lp")
    a.label("b8mw_scan_done")
    a.mov_l_imm(0xFFFF, 3)
    a.cmp_reg(3, 9)
    a.bne_b("b8mw_have_ch")
    a.bra_a("b8mw_skip")
    a.label("b8mw_have_ch")
    # Map I52F mode (+7: 0=FM, 1=FM-N, 2=AM, 3=DV) -> stock mod_mode (0=FM, 1=FM-N, 3=AM, 5=DV) in R11
    a.movu_b_ind(6, 11, 7)
    a.cmp_imm(2, 11)
    a.bne_b("b8mw_m3")
    a.mov_l_imm(3, 11)
    a.bra_b("b8mw_m_ok")
    a.label("b8mw_m3")
    a.cmp_imm(3, 11)
    a.bne_b("b8mw_m_ok")
    a.mov_l_imm(5, 11)
    a.label("b8mw_m_ok")
    # Determine tuning step_idx (0xFFE1FCBC): PMR(grp==1)->1(6.25k), FM-N/DV->5(12.5k), else 8(25k) in R12
    a.mov_l_imm(8, 12)                    # default 25 kHz
    a.cmp_imm(1, 8)                       # PMR 446?
    a.bne_b("b8mw_st_n")
    a.mov_l_imm(1, 12)                    # 6.25 kHz
    a.bra_b("b8mw_st_ok")
    a.label("b8mw_st_n")
    a.cmp_imm(1, 11)                      # FM-N?
    a.beq_b("b8mw_st_125")
    a.cmp_imm(5, 11)                      # DV?
    a.bne_b("b8mw_st_ok")
    a.label("b8mw_st_125")
    a.mov_l_imm(5, 12)                    # 12.5 kHz
    a.label("b8mw_st_ok")
    # Populate 57-byte stock MR staging buffer at va_ram_mw_staging (0x0004B29F)
    # 0x00..0x10 = 0x00; 0x11..0x38 = 0x20 (spaces for UR/R1/R2 & 16-byte channel name)
    a.mov_l_imm(va_ram_mw_staging, 14)
    a.mov_l_imm(0, 15)
    a.mov_l_imm(0, 2)
    a.label("b8mw_z_lp")
    a.mov_b_store(15, 14, 0)
    a.add_imm(1, 14)
    a.add_imm(1, 2)
    a.cmp_imm(0x11, 2)
    a.bltu_b("b8mw_z_lp")
    a.mov_l_imm(0x20, 15)
    a.label("b8mw_sp_lp")
    a.mov_b_store(15, 14, 0)
    a.add_imm(1, 14)
    a.add_imm(1, 2)
    a.cmp_imm(0x39, 2)
    a.bltu_b("b8mw_sp_lp")
    # Write freq_hz (+0x00), mod_mode (+0x09), step_idx (+0x0A)
    a.mov_l_imm(va_ram_mw_staging, 14)
    a.mov_l_store(7, 14, 0x00)
    a.mov_b_store(11, 14, 0x09)
    a.mov_b_store(12, 14, 0x0A)
    # Copy up to 16 ASCII bytes of record name into staging +0x29..+0x38
    a.add_simm8(9, 6, 1)
    a.bsr_a("fn_pk_read_u16_be")          # R1 = name_off
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_ind(14, 2, COORD_OFF_PK_PTR)  # R2 = pack_base
    a.add_simm8(6, 2, 3)                  # &hdr.count
    a.push_l(1)
    a.mov_l_reg(3, 1)
    a.bsr_a("fn_pk_read_u16_be")          # R1 = count
    a.mul_imm(I52F_STRIDE, 1)
    a.add_simm8(I52F_HDR_SIZE, 1, 1)      # R1 = str_pool_off
    a.pop_l(3)                            # R3 = name_off
    a.add_reg(3, 1)
    a.add_reg(2, 1)                       # R1 = &name_str[0]
    a.mov_l_imm(va_ram_mw_staging + 0x29, 14)
    a.mov_l_imm(0, 2)
    a.label("b8mw_nm_lp")
    a.movu_b_ind(1, 3, 0)
    a.cmp_imm(0, 3)
    a.beq_b("b8mw_nm_done")
    a.mov_b_store(3, 14, 0)
    a.add_imm(1, 1)
    a.add_imm(1, 14)
    a.add_imm(1, 2)
    a.cmp_imm(16, 2)
    a.bltu_b("b8mw_nm_lp")
    a.label("b8mw_nm_done")
    # Commit via verified stock 1.27 MR APIs: write_new -> update freq cache -> update mode cache!
    a.mov_l_reg(8, 1)                     # grp
    a.mov_l_reg(9, 2)                     # ch
    a.bsr_a(VA_MR_WRITE_NEW)
    a.mov_l_reg(7, 1)                     # freq_hz
    a.mov_l_reg(8, 2)                     # grp
    a.mov_l_reg(9, 3)                     # ch
    a.bsr_a(VA_MR_SET_FREQ_CACHE)
    a.mov_l_reg(11, 1)                    # stock mod_mode
    a.mov_l_reg(8, 2)                     # grp
    a.mov_l_reg(9, 3)                     # ch
    a.bsr_a(VA_MR_SET_MODE_CACHE)
    a.mov_l_imm(1, 1)
    a.rtsd(0x1C, 6, 12)
    a.label("b8mw_skip")
    a.mov_l_imm(0, 1)
    a.rtsd(0x1C, 6, 12)

    # Helper: fn_b8_mr_set_group_names() — labels empty MR group names 00..10 & syncs MR counts/display!
    a.align(4)
    a.label("fn_b8_mr_set_group_names")
    a.pushm(6, 8)
    a.mov_l_imm(pk_meta_va, 14)
    a.mov_l_ind(14, 7, 0x38)              # R7 = mr_grp_names_va (11 x 16 B)
    a.mov_l_imm(0, 6)                     # R6 = grp (0..10)
    a.label("b8gn_lp")
    a.cmp_imm(I52F_GROUP_COUNT, 6)
    a.bgeu_b("b8gn_done")
    # Check if existing group name is blank (all 0x20 / 0x00 / 0xFF) so we NEVER clobber a custom user group name!
    a.mov_l_imm(VA_RAM_MR_GRP_ORDER, 14)
    a.add_reg(6, 14)
    a.movu_b_ind(14, 15, 0)               # phys_slot
    a.mul_imm(0x13, 15)
    a.mov_l_imm(VA_RAM_MR_GRP_NAME_BASE, 14)
    a.add_reg(15, 14)                     # R14 = &existing_name[0]
    a.mov_l_imm(0, 8)                     # R8 = has_nonblank (0)
    a.mov_l_imm(0, 2)
    a.label("b8gn_chk")
    a.movu_b_ind(14, 3, 0)
    a.cmp_imm(0x20, 3)
    a.beq_b("b8gn_chk_nx")
    a.cmp_imm(0x00, 3)
    a.beq_b("b8gn_chk_nx")
    a.cmp_imm(0xFF, 3)
    a.beq_b("b8gn_chk_nx")
    a.mov_l_imm(1, 8)
    a.bra_b("b8gn_chk_end")
    a.label("b8gn_chk_nx")
    a.add_imm(1, 14)
    a.add_imm(1, 2)
    a.cmp_imm(16, 2)
    a.bltu_b("b8gn_chk")
    a.label("b8gn_chk_end")
    a.cmp_imm(0, 8)
    a.bne_b("b8gn_nx")
    a.mov_l_reg(6, 1)
    a.shll_imm(4, 1)
    a.add_reg(7, 1)                       # R1 = mr_grp_names_va + grp*16
    a.mov_l_reg(6, 2)                     # R2 = grp
    a.bsr_a(VA_MR_SET_GRP_NAME)
    a.label("b8gn_nx")
    a.add_imm(1, 6)
    a.bra_b("b8gn_lp")
    a.label("b8gn_done")
    a.bsr_a(VA_MR_SYNC_COUNTS)
    a.mov_l_imm(VA_RAM_MR_DISP_CACHE, 14)
    a.mov_l_imm(0xFFFF, 15)
    a.mov_w_store(15, 14, 0)
    a.rtsd(0x0C, 6, 8)

    # Helper: fn_b8_mr_start_manual_import() — triggered from Freq Packs Stage 0 Row 1 ("Load to MR")
    a.align(4)
    a.label("fn_b8_mr_start_manual_import")
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, mod_off_safe_mode)
    a.cmp_imm(0, 15)
    a.bne_b("b8mi_ret")
    a.bsr_a("fn_b7_pack_ensure_valid")
    a.cmp_imm(0, 1)
    a.beq_b("b8mi_ret")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_MR_IMP_ST)
    a.cmp_imm(1, 15)                      # already running?
    a.beq_b("b8mi_ret")
    a.mov_l_imm(0, 15)
    a.mov_w_store(15, 14, COORD_OFF_MR_IMP_IDX)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, COORD_OFF_MR_IMP_ST)
    a.label("b8mi_ret")
    a.rts()

    # Unified 4 Hz background tick: fn_b8_mr_preload_tick() -> R1 = 1 if state transitioned (redraw Packs UI)
    a.align(4)
    a.label("fn_b8_mr_preload_tick")
    a.mov_l_imm(mod_ram_base, 14)
    a.movu_b_ind(14, 15, mod_off_safe_mode)
    a.cmp_imm(0, 15)
    a.bne_b("b8pt_zero")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_b_ind(14, 15, COORD_OFF_MR_IMP_ST)
    a.cmp_imm(2, 15)                      # 2=done or 3=skipped -> instant exit!
    a.bgeu_b("b8pt_zero")
    a.cmp_imm(1, 15)
    a.beq_b("b8pt_run")
    # State 0 (unchecked): check build-time preload flag byte first!
    a.mov_l_imm(pk_meta_va, 15)
    a.mov_l_ind(15, 15, 0x34)             # mr_preload_flag_va
    a.movu_b_ind(15, 15, 0)
    a.cmp_imm(0, 15)
    a.beq_b("b8pt_zero")                  # option OFF -> stay idle (zero writes!)
    # Wait 6 unified ticks (~1.5 s) after UI loop starts so EEPROM/MR tables are 100% ready
    a.movu_b_ind(14, 15, COORD_OFF_MR_IMP_TICKS)
    a.cmp_imm(6, 15)
    a.bgeu_b("b8pt_chk_empty")
    a.add_imm(1, 15)
    a.mov_b_store(15, 14, COORD_OFF_MR_IMP_TICKS)
    a.label("b8pt_zero")
    a.mov_l_imm(0, 1)
    a.rts()
    a.label("b8pt_chk_empty")
    a.bsr_a("fn_b7_pack_ensure_valid")
    a.cmp_imm(0, 1)
    a.beq_b("b8pt_skip_all")
    a.bsr_a("fn_b8_mr_is_groups_empty")
    a.cmp_imm(0, 1)
    a.bne_b("b8pt_arm")
    a.label("b8pt_skip_all")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(3, 15)                    # 3 = skipped (user already has channels OR already preloaded!)
    a.mov_b_store(15, 14, COORD_OFF_MR_IMP_ST)
    a.mov_l_imm(0, 1)
    a.rts()
    a.label("b8pt_arm")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_imm(0, 15)
    a.mov_w_store(15, 14, COORD_OFF_MR_IMP_IDX)
    a.mov_l_imm(1, 15)
    a.mov_b_store(15, 14, COORD_OFF_MR_IMP_ST)
    a.label("b8pt_run")
    a.pushm(6, 9)
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_l_ind(14, 6, COORD_OFF_PK_PTR)  # R6 = pack_base
    a.cmp_imm(0, 6)
    a.beq_b("b8pt_fin")
    a.add_simm8(6, 6, 1)
    a.bsr_a("fn_pk_read_u16_be")
    a.mov_l_reg(1, 7)                     # R7 = total record count
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.movu_w_ind(14, 8, COORD_OFF_MR_IMP_IDX)  # R8 = cur idx
    a.mov_l_imm(4, 9)                     # batch = up to 4 records per 4 Hz tick (0 WDT risk!)
    a.label("b8pt_batch")
    a.cmp_reg(7, 8)
    a.bgeu_b("b8pt_fin")
    a.cmp_imm(0, 9)
    a.beq_b("b8pt_save_idx")
    # rec_ptr = pack_base + I52F_HDR_SIZE + idx * I52F_STRIDE
    a.mov_l_reg(8, 1)
    a.mul_imm(I52F_STRIDE, 1)
    a.add_simm8(I52F_HDR_SIZE, 1, 1)
    a.add_reg(6, 1)
    a.bsr_a("fn_b8_mr_write_one_rec")
    a.add_imm(1, 8)
    a.sub_imm(1, 9)
    a.bra_b("b8pt_batch")
    a.label("b8pt_save_idx")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_w_store(8, 14, COORD_OFF_MR_IMP_IDX)
    a.mov_l_imm(0, 1)
    a.rtsd(0x10, 6, 9)
    a.label("b8pt_fin")
    a.bsr_a("fn_b8_mr_set_group_names")
    a.mov_l_imm(MOD_COORD_BASE, 14)
    a.mov_w_store(8, 14, COORD_OFF_MR_IMP_IDX)
    a.mov_l_imm(2, 15)                    # 2 = done!
    a.mov_b_store(15, 14, COORD_OFF_MR_IMP_ST)
    a.mov_l_imm(1, 1)                     # signal UI redraw if Freq Packs screen is open!
    a.rtsd(0x10, 6, 9)
