#!/usr/bin/env python3
"""Build and review local ID-52 UI artifacts or run the loopback browser UI."""

import argparse
import json
from pathlib import Path
import sys
import zipfile

import _id52_bootstrap
from id52mod.builder import BuildCancelled, PROFILES, STATUS, build, doctor, verify_source


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("inspect", help="verify and identify an official source")
    command.add_argument("source", type=Path)
    command = commands.add_parser("doctor", help="check pinned dependencies, Cairo, assets and font")
    command.add_argument("--font", type=Path, required=True)
    command = commands.add_parser("build", help=STATUS)
    command.add_argument("source", type=Path)
    command.add_argument("--font", type=Path, required=True)
    command.add_argument("--out", type=Path, required=True)
    command.add_argument("--profile", choices=PROFILES, default="current")
    command = commands.add_parser("serve", help="run the local browser UI on 127.0.0.1")
    command.add_argument("--output-root", type=Path, default=Path("work/builder"))
    command.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        if args.command == "inspect":
            release, _, manifest = verify_source(args.source)
            result = {"release": release, "input_sha256": manifest["input_sha256"], "status": STATUS}
        elif args.command == "doctor":
            result = doctor(args.font)
        elif args.command == "serve":
            from id52mod.builder_web import serve
            serve(args.output_root, args.port)
            return
        else:
            result = build(args.source, args.font, args.out, profile=args.profile,
                           progress=lambda stage, **detail: print(stage, file=sys.stderr, flush=True))
        if args.command == "build":
            result = {key: result[key] for key in ("status", "release", "profile", "verification")} | {
                "output": str(args.out), "report": str(args.out / "build-report.json")}
        print(json.dumps(result, indent=2))
    except (BuildCancelled, KeyboardInterrupt):
        parser.exit(130, "Build cancelled. Partial build outputs were removed.\n")
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
