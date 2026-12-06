#!/usr/bin/env python3
"""Unified offline CLI for P3 Native Scanner Pro prototypes (SC-01, SC-02, SC-03).

Strictly offline read-only inspection and fixture-driven prototyping. Never modifies firmware,
never flashes cross-model images, and never copies proprietary donor code.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.channelbook import ChannelBook
from id52mod.companion_io import build_synthetic_memory_csv
from id52mod.rf_event_log import RfEventLogger, RxObservation
from id52mod.scanner_primitives import (
    SC01_CAPABILITY_MATRIX,
    TRACED_ID52_SCAN_PRIMITIVES,
    inspect_icom_dat_header,
)
from id52mod.smart_scan import SmartScanController, render_smart_scan_preview
from id52mod.smeter_pro import encode_smeter_byte


def _cmd_compare_dat(args: argparse.Namespace) -> int:
    summaries = []
    for raw_path in args.files:
        p = Path(raw_path)
        summaries.append({"file": p.name, **asdict(inspect_icom_dat_header(p.read_bytes()))})
    payload = {
        "containers": summaries,
        "capability_matrix": list(SC01_CAPABILITY_MATRIX),
        "traced_id52_primitives_count": len(TRACED_ID52_SCAN_PRIMITIVES),
    }
    print(json.dumps(payload, indent=2))
    return 0


def _cmd_rf_log(args: argparse.Namespace) -> int:
    logger = RfEventLogger(capacity=args.capacity, min_active_ms=150, merge_gap_ms=3000)
    idle = encode_smeter_byte(0, squelch_seg0_blank=True, active_visible=True)
    # Deterministic synthetic dual-receiver scan fixture
    samples = [
        RxObservation(1000, "A", 145_500_000, "FM", encode_smeter_byte(7)),
        RxObservation(1060, "A", 145_500_000, "FM", idle),  # 60ms glitch -> dropped
        RxObservation(2000, "A", 145_500_000, "FM", encode_smeter_byte(10), ctcss_hz=88.5),
        RxObservation(4200, "A", 145_500_000, "FM", idle),
        RxObservation(5500, "A", 145_500_000, "FM", encode_smeter_byte(12)),
        RxObservation(7300, "A", 145_500_000, "FM", idle),  # merged reopen
        RxObservation(9000, "B", 438_200_000, "FM", encode_smeter_byte(9)),
        RxObservation(13500, "B", 438_200_000, "FM", idle),  # unknown discovery
    ]
    for obs in samples:
        logger.ingest(obs)
    catalog = ChannelBook.from_memory_csv(build_synthetic_memory_csv())
    summary = logger.summarize_discovery(catalog)
    flush = logger.flush_to_sd(sd_present=not args.no_sd, sd_full=args.sd_full)
    print(json.dumps({"summary": asdict(summary), "flush": asdict(flush)}, indent=2))
    return 0


def _cmd_smart_scan(args: argparse.Namespace) -> int:
    book = ChannelBook.from_memory_csv(build_synthetic_memory_csv())
    for idx in (0, 2):
        book.set_favorite(book.entries[idx].channel_id, True)
    ctrl = SmartScanController()
    ctrl.select_preset(args.preset)
    plan = ctrl.resolve_active_set(book)
    outputs = {}
    if args.out:
        outdir = Path(args.out)
        outdir.mkdir(parents=True, exist_ok=True)
        font = Path(args.font) if args.font else None
        for bank in (0, 1):
            png = outdir / f"smart-scan-{args.preset}-bank-{bank}.png"
            render_smart_scan_preview(plan, bank=bank, font_path=font).save(png)
            outputs[f"bank_{bank}"] = str(png)
    payload = {
        "preset_id": plan.preset_id,
        "preset_name": plan.preset_name,
        "active_groups": list(plan.active_groups),
        "favorites_only": plan.favorites_only,
        "hold_resume": asdict(plan.hold_resume),
        "active_channels": [
            {"name": c.name, "frequency_mhz": c.frequency_mhz, "mode": c.mode, "group_no": c.group_no}
            for c in plan.active_channels
        ],
        "skipped_channels": [asdict(s) for s in plan.skipped_channels],
        "priority_watch_preserved": plan.priority_watch_preserved,
        "sd_backed_active_sets_enabled": plan.sd_backed_active_sets_enabled,
        "outputs": outputs,
    }
    print(json.dumps(payload, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="ID52Mod offline P3 Scanner Pro prototypes (SC-01..SC-03).")
    sub = p.add_subparsers(dest="command", required=True)

    p_cmp = sub.add_parser("compare-dat", help="SC-01: Read-only header comparison of ID-52 and IC-R15 DAT files.")
    p_cmp.add_argument("files", nargs="+", help="Local official DAT file paths.")
    p_cmp.set_defaults(func=_cmd_compare_dat)

    p_rf = sub.add_parser("rf-log", help="SC-02: Run synthetic RF Event Log / Discovery prototype.")
    p_rf.add_argument("--capacity", type=int, default=128)
    p_rf.add_argument("--no-sd", action="store_true")
    p_rf.add_argument("--sd-full", action="store_true")
    p_rf.set_defaults(func=_cmd_rf_log)

    p_ss = sub.add_parser("smart-scan", help="SC-03: Run Smart Scan / Quick Groups prototype & 1x previews.")
    p_ss.add_argument("--preset", default="link-1-local")
    p_ss.add_argument("--out", help="Optional directory for 1x 320x280 bank-0/bank-1 previews.")
    p_ss.add_argument("--font", help="Optional path to Inter-SemiBold.otf.")
    p_ss.set_defaults(func=_cmd_smart_scan)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
