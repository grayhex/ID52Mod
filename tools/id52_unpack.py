#!/usr/bin/env python3
"""Read-only Icom ID-52 1.27 DAT unpacker. Python 3, no dependencies.
Container findings from 52E127.dat; autokey/LZSS based on the public
SQ6EMM Icom firmware research (MIT):
https://github.com/sq6emm/ic705-ic9700-ic905-bring-your-own-firmware
Does not build or write firmware updates. Other releases are untested.
"""
import argparse
import json
from pathlib import Path

import _id52_bootstrap
from id52mod.codecs import deobfuscate, decompress
from id52mod.container import digest, read_source, unpack


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path,help='Original DAT or ZIP containing exactly one DAT')
    parser.add_argument('outdir',type=Path)
    args = parser.parse_args()
    images, report = unpack(read_source(args.source))
    args.outdir.mkdir(parents=True,exist_ok=True)
    for name,data in images:
        (args.outdir/name).write_bytes(data)
    (args.outdir/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
