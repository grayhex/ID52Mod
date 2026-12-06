#!/usr/bin/env python3
"""Strictly read-only regional-configuration & Sub CPU architectural audit (Issue #42).

Reproduces every count and structural observation in
`docs/reverse-engineering/regional-config-feasibility.md` from decoded official
ID-52A/E `component1.bin` (RX600 Big-Endian Main CPU) and `component2.bin`
(ARM Cortex-M0+ STM32L0xx Sub CPU).

Does NOT modify firmware, does NOT emit TX-limit bypass offsets or patches, and
explicitly separates raw 32-bit frequency-literal matches from proven TX-table
membership.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import sys

FREQUENCY_LITERALS_HZ: tuple[tuple[str, int], ...] = (
    ("144_mhz_vhf_low", 144_000_000),
    ("146_mhz_eur_vhf_high", 146_000_000),
    ("148_mhz_usa_vhf_high", 148_000_000),
    ("430_mhz_uhf_low", 430_000_000),
    ("440_mhz_eur_uhf_high", 440_000_000),
    ("450_mhz_usa_uhf_high", 450_000_000),
    ("108_mhz_airband_rx_low", 108_000_000),
    ("137_mhz_band_b_rx_low", 137_000_000),
    ("174_mhz_vhf_rx_high", 174_000_000),
    ("225_mhz_milair_rx_low", 225_000_000),
    ("375_mhz_band_b_uhf_low", 375_000_000),
    ("479_mhz_uhf_rx_high", 479_000_000),
)

STM32L0_PERIPHERALS: dict[int, str] = {
    0x40001000: "TIM6",
    0x40007000: "PWR",
    0x40010000: "SYSCFG_COMP",
    0x40010400: "EXTI",
    0x40010800: "TIM21",
    0x40011400: "TIM22",
    0x40012400: "ADC1",
    0x40013000: "SPI1",
    0x40020000: "DMA1",
    0x40021000: "RCC",
    0x40022000: "FLASH",
    0x50000000: "GPIOA",
    0x50000400: "GPIOB",
    0x50000800: "GPIOC",
    0x50000C00: "GPIOD",
    0x50001C00: "GPIOH",
}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _count_u32_be(data: bytes, value: int) -> dict[str, int]:
    """Count both unaligned byte-substring and 4-byte-aligned big-endian u32 matches."""
    needle = struct.pack(">I", value)
    unaligned = data.count(needle)
    aligned = sum(
        1
        for off in range(0, len(data) - 3, 4)
        if data[off : off + 4] == needle
    )
    return {"unaligned_matches": unaligned, "aligned_u32_matches": aligned}


def inspect_components(component1: bytes, component2: bytes) -> dict:
    """Inspect decoded Main CPU and Sub CPU binaries strictly read-only."""
    c1_header = {
        "sha256": _sha256(component1),
        "size": len(component1),
        "public_version_0x0000": component1[0:8].split(b"\0", 1)[0].decode("ascii", errors="replace").strip(),
        "resource_floor_0x0009": component1[9:17].split(b"\0", 1)[0].decode("ascii", errors="replace").strip(),
        "edition_tag_0x0012": component1[0x12:0x1C].split(b"\0", 1)[0].decode("ascii", errors="replace").strip(),
        "build_tag_0x001c": component1[0x1C:0x2C].split(b"\0", 1)[0].decode("ascii", errors="replace").strip(),
    }

    os_off = component1.find(b"Smalight OS")
    grp_fs_off = component1.find(b"GRP_FS:")
    adj_off = component1.find(b"Adj:\0")
    mat_off = component1.find(b"Mat:\0")

    freq_counts = {
        name: {"hz": hz, **_count_u32_be(component1, hz)}
        for name, hz in FREQUENCY_LITERALS_HZ
    }

    # Sub CPU ARM Cortex-M0+ little-endian vector table (32 external IRQs at 0x40..0xbf)
    # and STM32L0 peripheral literals.
    initial_sp, reset_vec, nmi_vec, hardfault_vec = struct.unpack_from("<4I", component2, 0)
    irq_populated = sum(1 for v in struct.unpack_from("<32I", component2, 0x40) if v != 0) if len(component2) >= 0xC0 else 0
    stm_counts: Counter[str] = Counter()
    for off in range(0, len(component2) - 3, 4):
        word, = struct.unpack_from("<I", component2, off)
        page = word & 0xFFFFFC00
        if page in STM32L0_PERIPHERALS:
            stm_counts[f"{STM32L0_PERIPHERALS[page]}@0x{page:08x}"] += 1

    c2_freq_hits = sum(
        component2.count(struct.pack("<I", hz)) + component2.count(struct.pack(">I", hz))
        for _, hz in FREQUENCY_LITERALS_HZ
    )

    return {
        "mode": "READ_ONLY_OFFLINE_FEASIBILITY",
        "component1": {
            **c1_header,
            "rtos_banner_offset": f"0x{os_off:06x}" if os_off != -1 else None,
            "rtos_banner": (
                component1[os_off : os_off + 48].decode("ascii", errors="replace").strip()
                if os_off != -1
                else None
            ),
            "grp_fs_offset": f"0x{grp_fs_off:06x}" if grp_fs_off != -1 else None,
            "adj_label_offset": f"0x{adj_off:06x}" if adj_off != -1 else None,
            "mat_label_offset": f"0x{mat_off:06x}" if mat_off != -1 else None,
            "frequency_literal_counts_be_u32": freq_counts,
            "frequency_literal_caveat": (
                "Raw 32-bit big-endian Hz literal matches include VFO presets, scan edges, "
                "band-switching defaults, display formatting constants, and RX/TX bounds; "
                "literal counts alone do NOT prove TX-limit table membership without full call-site tracing."
            ),
        },
        "component2": {
            "sha256": _sha256(component2),
            "size": len(component2),
            "initial_sp": f"0x{initial_sp:08x}",
            "reset_vector": f"0x{reset_vec:08x}",
            "nmi_vector": f"0x{nmi_vec:08x}",
            "hardfault_vector": f"0x{hardfault_vec:08x}",
            "populated_irq_vectors": irq_populated,
            "stm32l0_peripheral_literal_refs": dict(sorted(stm_counts.items())),
            "frequency_literal_hits_any_endian": c2_freq_hits,
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("component1", type=Path, help="Decoded component1.bin (Main CPU)")
    parser.add_argument("component2", type=Path, help="Decoded component2.bin (Sub CPU)")
    parser.add_argument("--out", type=Path, help="Optional JSON output path")
    args = parser.parse_args(argv)

    report = inspect_components(args.component1.read_bytes(), args.component2.read_bytes())
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
