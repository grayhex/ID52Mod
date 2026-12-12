#!/usr/bin/env python3
"""Unified ID52Mod release engineering CLI (Issue #54): build, apply BYOF patches, verify registry."""

import argparse
import json
from pathlib import Path

import _id52_bootstrap  # noqa: F401
from id52mod.byof_patch import apply_byof_patch
from id52mod.release_pipeline import build_release_bundle, verify_registry_cli


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_reg = sub.add_parser("verify-registry", help="validate releases/registry.json schema and invariants")
    p_reg.add_argument("--registry", type=Path, default=None)

    p_build = sub.add_parser("build", help="run unified Builder + Packer + .id52patch + release-manifest pipeline")
    p_build.add_argument("source", type=Path, help="official stock 52E126.dat / 52E127.dat (or ZIP)")
    p_build.add_argument("--font", type=Path, required=True, help="pinned Inter-SemiBold.otf path")
    p_build.add_argument("--out", type=Path, required=True, help="output directory (under work/ or temp dir)")
    p_build.add_argument("--release-id", default=None, help="release id from releases/registry.json (default: current)")
    p_build.add_argument("--registry", type=Path, default=None)
    p_build.add_argument("--prev-beta-dat", type=Path, default=None, help="optional prior beta DAT for upgrade simulation")
    p_build.add_argument("--preload-packs-mr", action="store_true", help="enable automatic first-boot Frequency Packs preload into empty MR groups 00..10")
    p_build.add_argument("--accept-hardware-risk", action="store_true", help="explicitly acknowledge experimental flash risk")

    p_apply = sub.add_parser("apply", help="apply a zero-proprietary .id52patch to an official stock DAT")
    p_apply.add_argument("source", type=Path, help="official stock .dat")
    p_apply.add_argument("patch", type=Path, help=".id52patch file")
    p_apply.add_argument("--out", type=Path, required=True, help="output .dat path")
    p_apply.add_argument("--preload-packs-mr", action="store_true", help="enable optional first-boot Frequency Packs MR preload (00..10)")

    args = parser.parse_args()
    try:
        if args.command == "verify-registry":
            result = verify_registry_cli(args.registry)
        elif args.command == "build":
            result = build_release_bundle(
                args.source,
                args.font,
                args.out,
                release_id=args.release_id,
                registry_path=args.registry,
                accept_hardware_risk=args.accept_hardware_risk,
                prev_beta_dat_path=args.prev_beta_dat,
                preload_packs_mr=args.preload_packs_mr,
            )
        else:
            out_dat, result = apply_byof_patch(
                args.source.read_bytes(),
                args.patch.read_bytes(),
                preload_packs_mr=args.preload_packs_mr,
            )
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_bytes(out_dat)
            result["output_path"] = str(args.out)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (ValueError, OSError, RuntimeError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
