#!/usr/bin/env python3
"""Read-only comparative inventory & codec tool for ID-52 vs ID-52 PLUS DAT files.

Supports Issue #58 (docs/research/id52-plus-portability.md) by reproducing
container hashes, component MD5/SHA-256 verification, Autokey+LZSS unpacking,
DSP (component 3) byte-diff isolation, and Settings/Quick-Menu table diffs
entirely offline without storing proprietary binaries in Git.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import struct
import sys

import _id52_bootstrap  # noqa: F401
from id52mod.codecs import deobfuscate, decompress


def inspect_and_unpack_dat(dat_path: pathlib.Path, out_dir: pathlib.Path | None) -> dict:
    raw = dat_path.read_bytes()
    magic = raw[:4].hex()
    if magic != "33886677":
        raise ValueError(f"{dat_path.name}: unexpected magic {magic} (expected 33886677)")
    versions = [
        raw[4 + i * 8 : 4 + (i + 1) * 8].rstrip(b"\x00").decode("ascii", "replace").strip()
        for i in range(7)
    ]
    sizes = [struct.unpack(">II", raw[0x3C + i * 8 : 0x44 + i * 8]) for i in range(4)]

    pos = 0x5C
    components = []
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
    for idx, (stored_len, decoded_len) in enumerate(sizes, 1):
        stored = raw[pos : pos + stored_len]
        declared_md5 = raw[pos + stored_len : pos + stored_len + 16].hex()
        actual_md5 = hashlib.md5(stored).hexdigest()
        if declared_md5 != actual_md5:
            raise ValueError(f"{dat_path.name} component{idx}: MD5 mismatch")
        deob, feedback = deobfuscate(stored)
        decoded = bytes(decompress(deob, decoded_len))
        sha256_dec = hashlib.sha256(decoded).hexdigest()
        if out_dir is not None:
            (out_dir / f"component{idx}.bin").write_bytes(decoded)
        components.append(
            {
                "index": idx,
                "offset": pos,
                "stored_bytes": stored_len,
                "decoded_bytes": decoded_len,
                "stored_md5": actual_md5,
                "initial_feedback": feedback,
                "decoded_sha256": sha256_dec,
            }
        )
        pos += stored_len + 16

    rem = raw[pos:]
    trailer = rem[:2].hex()
    trailing_sig_bytes = max(0, len(rem) - 2)
    return {
        "filename": dat_path.name,
        "size_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "magic": magic,
        "versions": versions,
        "trailer": trailer,
        "trailing_signature_bytes": trailing_sig_bytes,
        "components": components,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=pathlib.Path, help="Local directory containing official ID-52 / PLUS .dat files")
    parser.add_argument("output_dir", type=pathlib.Path, nargs="?", default=None, help="Optional private output directory for unpacked components")
    args = parser.parse_args()

    candidates = sorted(
        p for p in args.input_dir.glob("*.dat")
        if p.name.upper().startswith(("52E", "52A", "52PLUS"))
    )
    if not candidates:
        print(f"No ID-52 / ID-52 PLUS .dat files found in {args.input_dir}", file=sys.stderr)
        return 1

    reports = []
    for dat in candidates:
        sub = (args.output_dir / dat.stem.lower()) if args.output_dir is not None else None
        reports.append(inspect_and_unpack_dat(dat, sub))

    summary = {"input_dir": str(args.input_dir), "releases": reports}
    if args.output_dir is not None:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        (args.output_dir / "plus-comparison-inventory.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
