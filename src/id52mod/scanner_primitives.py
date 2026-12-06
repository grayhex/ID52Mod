"""SC-01: Scanner primitives registry and structural donor comparison (ID-52A/E vs IC-R15).

Establishes similarity and boundaries strictly from verified binary headers, hashes,
processor/endianness evidence, resource structures, and traced ID-52 1.26/1.27 call sites.
Never copies proprietary donor code and never permits cross-model flashing.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import struct

ID52_MAGIC = bytes.fromhex("33886677")
R15_MAGIC = bytes.fromhex("44332222")

# Traced on official original ID-52A/E 1.26 & 1.27 component1.bin via InspectId52ScannerPrimitives.py
ID52_SETTINGS_RAM_BASE = 0x0003BBD4
ID52_ACTIVE_BAND_HELPER = 0xFFEAF503
ID52_SCAN_MODE_HELPER = 0xFFE98693
ID52_RECORDER_STOP_HELPER = 0xFFEE3E52
ID52_SD_LOG_WRITER_127 = 0xFFF6C189
ID52_SD_LOG_WRITER_126 = 0xFFF6C191  # +8 shift in 1.26

STOCK_PAUSE_TIMER_OPTIONS: tuple[str, ...] = (
    "2sec", "4sec", "6sec", "8sec", "10sec", "12sec", "14sec", "16sec", "18sec", "20sec", "HOLD",
)
STOCK_RESUME_TIMER_OPTIONS: tuple[str, ...] = (
    "0sec", "1sec", "2sec", "3sec", "4sec", "5sec", "HOLD",
)
STOCK_TEMP_SKIP_TIMER_OPTIONS: tuple[str, ...] = (
    "5min", "10min", "15min", "While Scanning", "While Powered ON",
)
STOCK_SKIP_OPTIONS: tuple[str, ...] = ("OFF", "SKIP", "PSKIP")
STOCK_RX_REC_CONDITION_OPTIONS: tuple[str, ...] = ("Always", "Squelch Auto")
STOCK_REC_OPERATION_OPTIONS: tuple[str, ...] = ("A/B Separate", "A/B Link")

TRACED_ID52_SCAN_PRIMITIVES: dict[str, dict] = {
    "settings_ram_base": {
        "ram_addr": "0x0003bbd4",
        "verified_releases": ("1.26", "1.27"),
        "role": "Global settings/scanner RAM base indexed by +0x1a6a..+0x1b80 offsets.",
    },
    "pause_timer": {
        "record_va": "0xffe2b1d4",
        "opt_va": "0xffe29dd0",
        "ram_addr": "0x0003d66b",
        "base_offset": "+0x1a97",
        "options": STOCK_PAUSE_TIMER_OPTIONS,
    },
    "resume_timer": {
        "record_va": "0xffe2b218",
        "opt_va": "0xffe29e28",
        "ram_addr": "0x0003d6b8",
        "base_offset": "+0x1ae4",
        "options": STOCK_RESUME_TIMER_OPTIONS,
    },
    "temporary_skip_timer": {
        "record_va": "0xffe2b25c",
        "opt_va": "0xffe29ea0",
        "ram_addr": "0x0003d670",
        "base_offset": "+0x1a9c",
        "options": STOCK_TEMP_SKIP_TIMER_OPTIONS,
    },
    "program_skip": {
        "record_va": "0xffe2b2a0",
        "opt_va": "0xffe29d50",
        "ram_addr": "0x0003d672",
        "base_offset": "+0x1a9e",
        "options": ("OFF", "ON"),
    },
    "channel_skip": {
        "record_va": "0xffe2f6a0",
        "opt_va": "0xffe2acb8",
        "ram_addr": "0x00044e8c",
        "options": STOCK_SKIP_OPTIONS,
    },
    "rx_rec_condition": {
        "record_va": "0xffe2c1c4",
        "opt_va": "0xffe2a118",
        "ram_addr": "0x0003d6a1",
        "options": STOCK_RX_REC_CONDITION_OPTIONS,
    },
    "rec_operation": {
        "record_va": "0xffe2c24c",
        "opt_va": "0xffe2a128",
        "ram_addr": "0x0003d6b4",
        "options": STOCK_REC_OPERATION_OPTIONS,
    },
    "qso_log": {
        "record_va": "0xffe2defc",
        "ram_addr": "0x0003d6c5",
        "sd_writer_127": "0xfff6c199",
    },
    "rx_history_log": {
        "record_va": "0xffe2df40",
        "ram_addr": "0x0003d678",
        "sd_writer_127": "0xfff6c190",
    },
    "quick_menu_handlers": {
        "skip_toggle": {"qm_offset": "0x1c2e8", "handler": "0xffe93524", "shift_126": 0},
        "temp_skip_set": {"qm_offset": "0x1c414", "handler": "0xffe94e6b", "shift_126": 0},
        "temp_skip_cancel": {
            "qm_offset": "0x1c450",
            "handler": "0xffe94ed0",
            "ram_flag_per_band": "0x0003bbd4 + band + 0x1a9f (0x0003d673/74)",
            "shift_126": 0,
        },
        "add_to_skip_mr_group": {
            "qm_offset": "0x1c4c8",
            "handler": "0xffe94fc5",
            "ram_flag_per_band": "0x0003bbd4 + band + 0x1a6a (0x0003d63e/3f)",
            "shift_126": 0,
        },
        "prio_watch": {
            "qm_offset": "0x1c504",
            "handler": "0xffe95226",
            "ram_flag_per_band": "0x0003bbd4 + band + 0x1a9a (0x0003d66e/6f)",
            "shift_126": 0,
        },
        "edge_select": {
            "qm_offset": "0x1c0cc",
            "handler": "0xffe95a1d",
            "ram_addr": "0x0003bbd4 + 0x1aa1 (0x0003d675)",
            "shift_126": 0,
        },
        "rec_stop": {
            "qm_offset": "0x1c810",
            "handler": "0xffe9654d",
            "calls_recorder_stop": "0xffee3e52",
            "shift_126": 0,
        },
    },
}

SC01_CAPABILITY_MATRIX: tuple[dict, ...] = (
    {
        "dimension": "DAT Container Signature & Trailer",
        "id52_126_127": "Magic 33886677, 7 version fields, 4 components, 16-byte unkeyed MD5 per component, trailer 3867.",
        "ic_r15_102e": "Magic 44332222, 3 version fields, 2 components, 256-byte integrity/signature blocks after comp1, comp2, and trailer 4322.",
        "binary_compatible": False,
        "reuse_verdict": "Container formats incompatible; never flash cross-model DATs.",
    },
    {
        "dimension": "Autokey & LZSS Codec",
        "id52_126_127": "Autokey constant 0xBD + Okumura 4 KiB LZSS (0xFEE ring).",
        "ic_r15_102e": "Autokey constant 0xEA (iv 0x44 / 0x88) + same Okumura 4 KiB LZSS (0xFEE ring).",
        "binary_compatible": False,
        "reuse_verdict": "Same LZSS algorithm family, distinct per-model Autokey key constant.",
    },
    {
        "dimension": "Main CPU & Startup",
        "id52_126_127": "Renesas RX Big-Endian (DX3867 V3.91/V4.01), 2 MiB (0x200000 incl. 8 KiB resident boot), 232/256 RTE vectors at 0x30.",
        "ic_r15_102e": "Renesas RX Big-Endian (RX4322 V3.12), 2016 KiB (0x1f8000, upper 32 KiB boot excluded), identical 15-byte startup prefix at 0x430, 232/256 RTE vectors at 0x30.",
        "binary_compatible": False,
        "reuse_verdict": "Same Icom RX Big-Endian BSP/RTOS lineage, different hardware mapping and peripheral set.",
    },
    {
        "dimension": "Co-Processors (Sub CPU / DSP)",
        "id52_126_127": "Component 2 ARM Cortex-M Sub CPU (32 KiB) + Component 3 TI TMS320C55x D-STAR DSP (256 KiB).",
        "ic_r15_102e": "Absent (receiver-only architecture; no D-STAR DSP or separate Sub CPU component in DAT).",
        "binary_compatible": False,
        "reuse_verdict": "Distinct multi-chip hardware; RX-only architecture in IC-R15.",
    },
    {
        "dimension": "External NOR Resource Flash",
        "id52_126_127": "16 MiB component4.bin (DX3867 V1.80/V3.31/V1.00, 14,000 KiB used, RGB565BE + 0xa534 strip matte).",
        "ic_r15_102e": "16 MiB component2.bin (RX4322 V1.50/V3.03, 8,520 KiB used, RGB565BE + 0xa534 strip matte; only 1/2130 identical 4 KiB page).",
        "binary_compatible": False,
        "reuse_verdict": "Same RGB565BE engine conventions; assets and bank layouts are model-specific.",
    },
    {
        "dimension": "VoiceRec WAV RIFF LIST/INFO",
        "id52_126_127": "RIFF/WAVE + LIST/INFO/ICMT/ICRD/ISFT template at 0x008a45 & 0x063cad (---.----- placeholder when unset).",
        "ic_r15_102e": "Same RIFF/WAVE + LIST/INFO/ICMT/ICRD/ISFT template at 0x0076a0 & 0x060577 (RX-only, omits TX label).",
        "binary_compatible": False,
        "reuse_verdict": "Confirms shared VoiceRec engine; companion/SC-02 log correlation remains essential.",
    },
    {
        "dimension": "Scanner Workflows (Auto MW / Group Link / Favorites)",
        "id52_126_127": "Stock Pause/Resume/Temp Skip timers, Program Skip, Adds to SKIP MR Group, PRIO Watch, QSO/RX Log CSV.",
        "ic_r15_102e": "Adds Auto MW SCAN (auto-write discovery), Group Link 1/2/3, Favorite Mode / Favorite Select Mode, SKIP Select Mode.",
        "binary_compatible": False,
        "reuse_verdict": "Clean-room design reference for SC-02 (bounded RF Event Log / Discovery) and SC-03 (Quick Groups / Smart Scan).",
    },
)


@dataclass(frozen=True)
class DonorContainerSummary:
    """Structural summary parsed read-only from an official Icom DAT header."""

    family: str  # "id52" or "ic-r15"
    input_size: int
    input_sha256: str
    magic_hex: str
    header_versions: tuple[str, ...]
    component_count: int
    component_sizes: tuple[tuple[int, int], ...]  # (stored_size, decoded_size)
    autokey_constant_hex: str
    per_component_check_bytes: int
    trailer_hex: str
    trailing_signature_bytes: int
    cross_model_flashable: bool = False


def inspect_icom_dat_header(raw: bytes) -> DonorContainerSummary:
    """Inspect either an ID-52A/E (33886677) or IC-R15 (44332222) DAT header read-only."""
    if len(raw) < 0x40:
        raise ValueError("Input too small to be an Icom firmware DAT container")
    magic = raw[:4]
    sha = hashlib.sha256(raw).hexdigest()

    if magic == ID52_MAGIC:
        if len(raw) < 0x5C:
            raise ValueError("Truncated ID-52 DAT header")
        versions = tuple(raw[p:p + 8].decode("ascii", "replace").strip() for p in range(4, 0x3C, 8))
        pairs = tuple(struct.unpack_from(">II", raw, 0x3C + i * 8) for i in range(4))
        pos = 0x5C + sum(n + 16 for n, _ in pairs)
        if pos > len(raw):
            raise ValueError("Truncated ID-52 DAT payload")
        trailer = raw[pos:].hex()
        return DonorContainerSummary(
            family="id52",
            input_size=len(raw),
            input_sha256=sha,
            magic_hex=magic.hex(),
            header_versions=versions,
            component_count=4,
            component_sizes=pairs,
            autokey_constant_hex="0xbd",
            per_component_check_bytes=16,
            trailer_hex=trailer,
            trailing_signature_bytes=0,
            cross_model_flashable=False,
        )

    if magic == R15_MAGIC:
        versions = tuple(raw[p:p + 8].decode("ascii", "replace").strip() for p in range(4, 28, 8))
        pairs = tuple(struct.unpack_from(">II", raw, 28 + i * 8) for i in range(2))
        trailer_off = 0x2C + sum(n + 256 for n, _ in pairs)
        if trailer_off + 2 > len(raw):
            raise ValueError("Truncated IC-R15 DAT payload")
        trailer = raw[trailer_off:trailer_off + 2].hex()
        trailing_sig = len(raw) - (trailer_off + 2)
        return DonorContainerSummary(
            family="ic-r15",
            input_size=len(raw),
            input_sha256=sha,
            magic_hex=magic.hex(),
            header_versions=versions,
            component_count=2,
            component_sizes=pairs,
            autokey_constant_hex="0xea",
            per_component_check_bytes=256,
            trailer_hex=trailer,
            trailing_signature_bytes=trailing_sig,
            cross_model_flashable=False,
        )

    raise ValueError(f"Unrecognized Icom DAT signature: {magic.hex()}")
