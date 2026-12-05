#!/usr/bin/env python3
"""Verify, compare, and inspect original ID-52 firmware offline."""

import argparse
import difflib
import json
from pathlib import Path
import sys
import zipfile

import _id52_bootstrap
from id52mod.analysis import compare, inspect_component
from id52mod.codecs import autokey_encode, compress, deobfuscate, decompress
from id52mod.container import digest, read_source, unpack
from id52mod.explorer import export_sheet
from id52mod.resources import PIXEL_FORMATS, Raster, catalog_rasters, rank_row_widths, signature_hits


def integer(value):
    return int(value, 0)


def read_firmware(path):
    return unpack(read_source(path))


def verify(args):
    expected = json.loads(args.reference.read_text())
    _, actual = read_firmware(args.source)
    if actual != expected:
        # Sort keys for a meaningful diff regardless of input JSON formatting.
        sys.stderr.writelines(difflib.unified_diff(
            (json.dumps(expected, indent=2, sort_keys=True) + "\n").splitlines(keepends=True),
            (json.dumps(actual, indent=2, sort_keys=True) + "\n").splitlines(keepends=True),
            fromfile=str(args.reference), tofile="actual manifest",
        ))
        raise ValueError("Reference manifest mismatch")
    return {"verified": str(args.reference), "input_sha256": actual["input_sha256"],
            "components": len(actual["components"])}


def compare_inputs(args):
    return compare(read_firmware(args.left), read_firmware(args.right))


def roundtrip(args):
    images, report = read_firmware(args.source)
    verified = []
    for (name, image), meta in zip(images, report["components"]):
        compressed = compress(image)
        stored = autokey_encode(compressed, meta["initial_feedback"])
        recovered, _ = deobfuscate(stored)
        decoded = decompress(recovered, len(image))
        if recovered != compressed or decoded != image:
            raise ValueError(f"{name}: codec round-trip mismatch")
        verified.append({"file": name, "decoded_sha256": digest(decoded),
                         "original_stored_size": meta["stored_size"],
                         "experimental_stream_size": len(stored)})
    return {"input_sha256": report["input_sha256"], "verified_components": verified}


def inspect(args):
    return inspect_component(args.component.read_bytes(), args.terms, args.base, args.byteorder)


def export_catalog(args):
    data = args.component.read_bytes()
    catalog = json.loads(args.catalog.read_text())
    rasters = list(catalog_rasters(data, catalog))
    export_sheet(args.outdir, data, rasters)
    return {"preview_count": len(rasters), "contact_sheet": str(args.outdir / "index.html")}


def scan(args):
    data = args.component.read_bytes()
    ranked = rank_row_widths(data, args.offset, args.min_width, args.max_width, args.sample_words)
    candidates = ranked[:args.limit]
    report = {"component_sha256": digest(data), "signature_hits_unvalidated": signature_hits(data),
              "offset": args.offset, "row_width_candidates": candidates}
    if args.outdir is not None:
        rasters = []
        for candidate in candidates:
            width = candidate["width"]
            height = min(args.height, (len(data) - args.offset) // (width * 2))
            raster = Raster(args.offset, width, height, args.format)
            evidence = {
                "label": f"Width {width} candidate", "confidence": "heuristic",
                "evidence": f"Exact 16-bit pixel agreement {candidate['score']:.1%} "
                            "among nonblank pairs. Geometry and pixel format are hypotheses.",
            }
            rasters.append((raster, evidence))
        export_sheet(args.outdir, data, rasters)
        report["contact_sheet"] = str(args.outdir / "index.html")
    return report


def preview(args):
    data = args.component.read_bytes()
    raster = Raster(args.offset, args.width, args.height, args.format, args.stride)
    evidence = {"label": "Manual raster", "confidence": "unverified",
                "evidence": "Offset, geometry, stride, and pixel format supplied by the operator."}
    export_sheet(args.outdir, data, [(raster, evidence)])
    return {"contact_sheet": str(args.outdir / "index.html")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    command = commands.add_parser("verify", help="compare decoded metadata with a reference JSON manifest")
    command.add_argument("source", type=Path)
    command.add_argument("reference", type=Path)
    command.set_defaults(run=verify)

    command = commands.add_parser("compare", help="compare two original DAT or ZIP releases")
    command.add_argument("left", type=Path)
    command.add_argument("right", type=Path)
    command.set_defaults(run=compare_inputs)

    command = commands.add_parser("roundtrip", help="re-encode streams in memory and verify the decoded bytes")
    command.add_argument("source", type=Path)
    command.set_defaults(run=roundtrip)

    command = commands.add_parser("inspect", help="find strings and candidate pointer words")
    command.add_argument("component", type=Path)
    command.add_argument("terms", nargs="*")
    command.add_argument("--base", type=integer, default=0)
    command.add_argument("--byteorder", choices=("big", "little"), default="big")
    command.set_defaults(run=inspect)

    command = commands.add_parser("catalog", help="export a SHA-256-verified catalog as a local contact sheet")
    command.add_argument("component", type=Path)
    command.add_argument("catalog", type=Path)
    command.add_argument("outdir", type=Path)
    command.set_defaults(run=export_catalog)

    command = commands.add_parser("scan", help="report signatures and rank candidate 16-bit row widths")
    command.add_argument("component", type=Path)
    command.add_argument("--offset", type=integer, required=True)
    command.add_argument("--min-width", type=int, default=24)
    command.add_argument("--max-width", type=int, default=160)
    command.add_argument("--sample-words", type=int, default=4096)
    command.add_argument("--limit", type=int, choices=range(1, 21), default=8, metavar="1..20")
    command.add_argument("--outdir", type=Path)
    command.add_argument("--height", type=int, choices=range(1, 257), default=96, metavar="1..256")
    command.add_argument("--format", choices=[name for name in PIXEL_FORMATS if name != "gray8"], default="rgb565be")
    command.set_defaults(run=scan)

    command = commands.add_parser("preview", help="render a raster at an explicit component file offset")
    command.add_argument("component", type=Path)
    command.add_argument("outdir", type=Path)
    command.add_argument("--offset", type=integer, required=True)
    command.add_argument("--width", type=int, required=True)
    command.add_argument("--height", type=int, required=True)
    command.add_argument("--stride", type=integer, help="byte distance between rows")
    command.add_argument("--format", choices=PIXEL_FORMATS, default="rgb565be")
    command.set_defaults(run=preview)

    args = parser.parse_args()
    try:
        print(json.dumps(args.run(args), indent=2))
    except (ValueError, OSError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
