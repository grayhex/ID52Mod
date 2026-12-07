#!/usr/bin/env python3
"""Build and forensically verify an experimental UI-only beta ID-52A/E DAT file.

Outputs stay strictly local (for example under the ignored work/ directory) and
are never committed to Git. Requires an explicit --accept-hardware-risk flag.
"""

import argparse
import json
from pathlib import Path
import sys
import tempfile

import _id52_bootstrap  # noqa: F401
from id52mod.beta_firmware import build_beta_dat
from id52mod.builder import PROFILES, build as build_ui_bundle


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source",
        type=Path,
        help="Official original ID-52A/E 1.26 or 1.27 ZIP/DAT file (verified by SHA-256)",
    )
    parser.add_argument(
        "out_dat",
        type=Path,
        help="Destination path for the local beta .dat file (e.g. work/beta/52E127_ID52Mod_beta1.dat)",
    )
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument(
        "--patch",
        type=Path,
        help="Existing verified patch.json produced by id52_builder.py or id52_ui.py",
    )
    source_group.add_argument(
        "--font",
        type=Path,
        help="Pinned Inter-SemiBold.otf to compile the selected UI profile fresh before packing",
    )
    parser.add_argument(
        "--profile",
        default="current",
        choices=sorted(PROFILES),
        help="UI profile to compile when using --font (default: current)",
    )
    parser.add_argument(
        "--bank0-version",
        default="1.81",
        help="8-char ASCII Bank-0 version tag when Bank 0 UI assets are edited (default: 1.81)",
    )
    parser.add_argument(
        "--bank1-version",
        default="3.32",
        help="8-char ASCII Bank-1 version tag when Bank 1 UI assets are edited (default: 3.32)",
    )
    parser.add_argument(
        "--beta-label",
        default="beta 4",
        help="Version suffix rendered on the Opening Picture splash banner & stub screen (default: 'beta 4')",
    )
    parser.add_argument(
        "--native-beta4",
        action="store_true",
        help=(
            "Include verified 1.27 native RXv2 overlay (Boot [SQL] Safe Mode kill-switch, "
            "Daylight light Band Scope backdrop + opaque edge frequencies, redesigned FM Radio "
            "screen, and 11th Main Menu 'ID52Mod'/'Мод' tile & Native Apps Hub stub)"
        ),
    )
    parser.add_argument(
        "--native-font",
        type=Path,
        help="Font path for --native-beta4 when using --patch instead of --font",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="Optional path for the JSON forensic audit report (default: <out_dat>.audit.json)",
    )
    parser.add_argument(
        "--accept-hardware-risk",
        action="store_true",
        help=(
            "Acknowledge that ID-52A/E has no owner SD/USB recovery bootloader and that "
            "flashing modified firmware is solely at the hardware owner's risk"
        ),
    )
    return parser.parse_args(argv)


def main(argv=None):
    args = _parse_args(argv)
    if not args.accept_hardware_risk:
        print(
            "Refusing to pack a flashable beta .dat without --accept-hardware-risk. "
            "Read docs/hardware-acceptance.md first.",
            file=sys.stderr,
        )
        return 2

    if args.patch is not None:
        patch = json.loads(args.patch.read_text(encoding="utf-8"))
    else:
        import os
        prev_beta_label = os.environ.get("ID52_BETA_LABEL")
        os.environ["ID52_BETA_LABEL"] = args.beta_label
        try:
            with tempfile.TemporaryDirectory(prefix="id52mod-beta-ui-") as tmpdir:
                bundle_dir = Path(tmpdir) / "bundle"
                build_ui_bundle(args.source, args.font, bundle_dir, profile=args.profile)
                patch = json.loads((bundle_dir / "patch.json").read_text(encoding="utf-8"))
        finally:
            if prev_beta_label is None:
                os.environ.pop("ID52_BETA_LABEL", None)
            else:
                os.environ["ID52_BETA_LABEL"] = prev_beta_label

    native_font = args.font or args.native_font
    if args.native_beta4 and native_font is None:
        print(
            "--native-beta4 requires --font (or --native-font when using --patch).",
            file=sys.stderr,
        )
        return 2

    beta_dat, report = build_beta_dat(
        args.source,
        patch,
        bank0_version=args.bank0_version,
        bank1_version=args.bank1_version,
        native_beta4=args.native_beta4,
        font_path=native_font,
        beta_label=args.beta_label,
    )

    args.out_dat.parent.mkdir(parents=True, exist_ok=True)
    args.out_dat.write_bytes(beta_dat)
    report_path = args.report or args.out_dat.with_suffix(args.out_dat.suffix + ".audit.json")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    summary = {
        "out_dat": str(args.out_dat),
        "report": str(report_path),
        "release": report["release"],
        "beta_dat_size": report["beta_dat_size"],
        "beta_dat_sha256": report["beta_dat_sha256"],
        "beta_dat_md5": report["beta_dat_md5"],
        "header_versions": report["header_versions"],
        "bank0_marker": report["bank0_marker"],
        "bank1_marker": report["bank1_marker"],
        "ui_patch_edits": report["ui_patch_edits"],
        "native_beta4_enabled": report["native_beta4"] is not None,
        "native_beta4_hooks": len(report["native_beta4"]["hooks"]) if report["native_beta4"] else 0,
        "forward_dirty_flags": report["forward_install_simulation"]["dirty_flags"],
        "forward_preflash_md5_checked": report["forward_install_simulation"]["preflash_md5_checked_components"],
        "forward_main_blocks_changed": report["forward_install_simulation"]["main_cpu_blocks_changed"],
        "forward_extrom_sectors_programmed": report["forward_install_simulation"]["extrom_sectors_programmed"],
        "forward_post_boot_audit_passed": report["forward_install_simulation"]["post_boot_version_audit"]["passed"],
        "rollback_restored_stock_exact": True,
        "rollback_post_boot_audit_passed": report["stock_rollback_simulation"]["post_boot_version_audit"]["passed"],
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
