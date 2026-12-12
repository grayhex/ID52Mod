#!/usr/bin/env python3
"""Build standalone RX packs and optional ID-52 memory CSV files from reviewed JSON."""

import argparse
from decimal import InvalidOperation
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from id52mod import frequency_packs as fp


def build(doc, args):
    rows = fp.select(doc, args.region, args.group)
    blob = fp.encode(doc, rows)
    decoded = fp.decode(blob, doc)
    for row, check in zip(rows, decoded, strict=True):
        if check["groups"] != [row["group"], *(a["group"] for a in row.get("aliases", []))]:
            raise ValueError("Binary group round trip failed")
        if any(row[key] != check[key] for key in ("hz", "name", "group", "region", "mode")):
            raise ValueError("Binary round trip failed")
    files = {"channels.i52f": blob}
    if args.icom_csv:
        files["Memory.csv"] = fp.memory_csv(doc, rows, args.first_group)
        print("Memory.csv is ordinary memory. It cannot enforce RX-only or reserve free slots.",
              file=sys.stderr)
    elif args.first_group:
        raise ValueError("--first-group requires --icom-csv")
    sources = {c["source"] for row in rows for c in [row, *row.get("aliases", [])]}
    manifest = {
        "schema": 1, "rx_only": True, "count": len(rows),
        "sha256": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
        "groups": doc["groups"], "regions": doc["regions"],
        "sources": {key: doc["sources"][key] for key in sorted(sources)},
        "channels": rows,
    }
    files["manifest.json"] = (json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True)
                              + "\n").encode("utf-8")
    # Never leave an old ordinary-memory export beside a new RX-only pack.
    args.out.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        (args.out / name).write_bytes(data)
    print(f"{len(rows)} channels, {len(blob)} bytes, SHA-256 {manifest['sha256']['channels.i52f']}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "frequency-packs/ru.json")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("validate")
    pack = commands.add_parser("build")
    pack.add_argument("--out", type=Path, required=True, help="New directory for output files")
    pack.add_argument("--region", action="append", default=[], help="Add a region to RU (repeatable)")
    pack.add_argument("--group", action="append", default=[], help="Include only this group (repeatable)")
    pack.add_argument("--icom-csv", action="store_true", help="Also write ordinary memory CSV without TX inhibit")
    pack.add_argument("--first-group", type=int, default=0, help="Base slot for Icom group codes")
    audit = commands.add_parser("audit")
    audit.add_argument("--airports", type=Path, help="OurAirports airport-frequencies.csv")
    audit.add_argument("--dstar", type=Path, help="D-STAR.SU ircddb-net-v2 XML")
    update = commands.add_parser("update")
    update.add_argument("changes", type=Path, help="Reviewed add/remove delta JSON")
    update.add_argument("--out", type=Path, required=True, help="New candidate master JSON")
    verify = commands.add_parser("verify")
    verify.add_argument("pack", type=Path)
    args = parser.parse_args(argv)
    try:
        doc = fp.load_catalog(args.catalog)
        if args.command == "validate":
            duplicates = fp.validate(doc)
            print(f"{len(doc['channels']) - duplicates} unique listings, {duplicates} exact duplicates")
        elif args.command == "build":
            build(doc, args)
        elif args.command == "update":
            changes = json.loads(args.changes.read_text(encoding="utf-8"),
                                 object_pairs_hook=fp.object_without_duplicates)
            candidate = fp.catalog_text(fp.apply_changes(doc, changes))
            with args.out.open("x", encoding="utf-8", newline="") as stream:
                stream.write(candidate)
        elif args.command == "verify":
            rows = fp.decode(args.pack.read_bytes(), doc)
            print(f"Valid I52F v1, {len(rows)} RX-only records")
        else:
            issues = fp.audit_sources(doc, airports=args.airports, dstar=args.dstar)
            for issue in issues:
                print(issue, file=sys.stderr)
            print(f"{len(issues)} source differences")
            return int(bool(issues))
    except (ValueError, KeyError, OSError, ET.ParseError, InvalidOperation) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
