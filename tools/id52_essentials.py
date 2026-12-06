#!/usr/bin/env python3
"""Offline Essentials Block 1 (Issues #29, #30, #31) prototype CLI & 1x preview exporter."""

import argparse
import json
from pathlib import Path

import _id52_bootstrap
from id52mod.battery_pro import (
    BatteryMonitor,
    BatteryReading,
    compact_battery_readout,
    render_battery_pro_preview,
)
from id52mod.quick_menu_pro import (
    DEFAULT_PRO_ORDER,
    RadioContext,
    extract_quick_menu_records,
    render_quick_menu_preview,
    resolve_quick_menu,
)
from id52mod.smeter_pro import (
    SMeterProTracker,
    encode_smeter_byte,
    render_smeter_pro_preview,
)


def cmd_quick_menu(args):
    order = tuple(args.order.split(",")) if args.order else DEFAULT_PRO_ORDER
    ctx = RadioContext(
        mode=args.mode,
        sd_present=not args.no_sd,
        gps_enabled=not args.no_gps,
        scanning=args.scanning,
        recording=args.recording,
        language=args.language,
    )
    resolved = resolve_quick_menu(order, ctx)
    summary = {
        "mode": ctx.mode,
        "language": ctx.language,
        "used_fallback": resolved.used_fallback,
        "fallback_reason": resolved.fallback_reason,
        "visible": [{"id": a.action_id, "en": a.title_en, "ru": a.title_ru, "offset": a.stock_offset}
                    for a in resolved.visible],
        "skipped": [{"id": s.action_id, "reason": s.reason} for s in resolved.skipped],
    }
    if args.component1:
        records = extract_quick_menu_records(args.component1.read_bytes())
        summary["stock_records_parsed"] = len(records)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        for bank in (0, 1):
            img = render_quick_menu_preview(resolved, bank=bank, selected_index=1, font_path=args.font)
            img.save(args.out / f"quick-menu-pro-bank-{bank}-{ctx.language}.png")
    return summary


def cmd_battery(args):
    reading = BatteryReading(
        decivolts=args.decivolts,
        source=args.source,
        charging=args.charging,
        pack=args.pack,
        status_nibble=args.nibble,
        usb_com_active=args.usb_com,
    )
    out = compact_battery_readout(reading)
    monitor = BatteryMonitor()
    _, _ = monitor.poll(reading)
    summary = {
        "pack": reading.pack,
        "stock_text": out.stock_text,
        "compact_text": out.compact_text,
        "state": out.state,
        "slot": out.slot_name,
        "bounds": out.bounds,
        "fits_bounds": out.fits_bounds,
        "percentage_supported": out.percentage_supported,
        "percentage_note": out.percentage_note,
    }
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        for bank in (0, 1):
            img = render_battery_pro_preview(reading, bank=bank, font_path=args.font)
            img.save(args.out / f"battery-pro-bank-{bank}-{out.state}.png")
    return summary


def cmd_smeter(args):
    tracker = SMeterProTracker(history_len=args.history)
    samples_a = (0, 2, 5, 8, 12, 13, 11, 9, 10, 8, 7, 9, 11, 10, 8, 9)
    samples_b = (0, 0, 0, 4, 7, 8, 6, 4, 0, 0, 0, 0, 0, 0, 0, 0)
    for i, (la, lb) in enumerate(zip(samples_a, samples_b)):
        ts = i * 500
        tracker.update("A", encode_smeter_byte(la, active_visible=la > 0), ts)
        tracker.update("B", encode_smeter_byte(lb, active_visible=lb > 0), ts)
    snap_a, snap_b = tracker.snapshot("A"), tracker.snapshot("B")
    summary = {
        "budget": tracker.memory_budget(),
        "vfo_a": {"level": snap_a.level, "peak": snap_a.peak_level, "rx_active": snap_a.rx_active,
                  "current_rx_ms": snap_a.current_rx_ms, "events": snap_a.rx_event_count},
        "vfo_b": {"level": snap_b.level, "peak": snap_b.peak_level, "rx_active": snap_b.rx_active,
                  "last_rx_ms": snap_b.last_rx_ms, "events": snap_b.rx_event_count},
    }
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        for bank in (0, 1):
            img = render_smeter_pro_preview(tracker, bank=bank, font_path=args.font)
            img.save(args.out / f"smeter-pro-bank-{bank}.png")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_qm = sub.add_parser("quick-menu", help="Essentials 01: Quick Menu Pro prototype & preview")
    p_qm.add_argument("--mode", default="memory", choices=("vfo", "memory", "dr", "scope", "fm-radio"))
    p_qm.add_argument("--order", help="comma-separated non-TX action IDs")
    p_qm.add_argument("--language", default="ru", choices=("en", "ru"))
    p_qm.add_argument("--no-sd", action="store_true")
    p_qm.add_argument("--no-gps", action="store_true")
    p_qm.add_argument("--scanning", action="store_true")
    p_qm.add_argument("--recording", action="store_true")
    p_qm.add_argument("--component1", type=Path)
    p_qm.add_argument("--font", type=Path)
    p_qm.add_argument("--out", type=Path)
    p_qm.set_defaults(run=cmd_quick_menu)

    p_bat = sub.add_parser("battery", help="Essentials 02: Battery Pro prototype & preview")
    p_bat.add_argument("--decivolts", type=int, default=78)
    p_bat.add_argument("--source", default="li-ion", choices=("li-ion", "dry", "external", "none"))
    p_bat.add_argument("--pack", default="BP-272")
    p_bat.add_argument("--nibble", type=int, default=4)
    p_bat.add_argument("--charging", action="store_true")
    p_bat.add_argument("--usb-com", action="store_true")
    p_bat.add_argument("--font", type=Path)
    p_bat.add_argument("--out", type=Path)
    p_bat.set_defaults(run=cmd_battery)

    p_sm = sub.add_parser("smeter", help="Essentials 03: S-Meter Pro prototype & preview")
    p_sm.add_argument("--history", type=int, default=32)
    p_sm.add_argument("--font", type=Path)
    p_sm.add_argument("--out", type=Path)
    p_sm.set_defaults(run=cmd_smeter)

    args = parser.parse_args()
    print(json.dumps(args.run(args), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
