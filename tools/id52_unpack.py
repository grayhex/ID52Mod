#!/usr/bin/env python3
"""Read-only Icom ID-52 1.27 DAT unpacker. Python 3, no dependencies.
Container findings from 52E127.dat; autokey/LZSS based on the public
SQ6EMM Icom firmware research (MIT):
https://github.com/sq6emm/ic705-ic9700-ic905-bring-your-own-firmware
Does not build or write firmware updates. Other releases are untested.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import zipfile


def digest(data, name='sha256'):
    return hashlib.new(name, data).hexdigest()


def deobfuscate(data):
    # Each domain uses its own relative position; first LZSS flag is FF.
    previous = ((data[0] ^ 0xff) + 0xbd) & 255
    initial = previous
    out = bytearray(len(data))
    for pos, byte in enumerate(data):
        previous = byte ^ ((previous + pos - 0xbd) & 255)
        out[pos] = previous
    # Verify the reversible transform, without writing any update file.
    previous = initial
    for pos, plain in enumerate(out):
        if data[pos] != (plain ^ ((previous + pos - 0xbd) & 255)):
            raise ValueError('Autokey round-trip mismatch')
        previous = plain
    return out, initial


def decompress(data, length):
    if not 0 < length <= 32 * 1024 * 1024:
        raise ValueError('Unexpected output size')
    ring = bytearray(4096)
    cursor = 0xfee
    pos = 0
    out = bytearray()
    while len(out) < length:
        if pos >= len(data):
            raise ValueError('Truncated LZSS flag')
        flags = data[pos]
        pos += 1
        for bit in range(8):
            if len(out) == length:
                break
            if flags & (1 << bit):
                if pos >= len(data):
                    raise ValueError('Truncated literal')
                v = data[pos]
                pos += 1
                out.append(v)
                ring[cursor] = v
                cursor = (cursor + 1) & 4095
            else:
                if pos + 2 > len(data):
                    raise ValueError('Truncated match')
                lo, hi = data[pos:pos+2]
                pos += 2
                start = lo | ((hi & 0xf0) << 4)
                count = (hi & 15) + 3
                if len(out) + count > length:
                    raise ValueError('Match exceeds declared length')
                for j in range(count):
                    v = ring[(start + j) & 4095]
                    out.append(v)
                    ring[cursor] = v
                    cursor = (cursor + 1) & 4095
    if pos != len(data):
        raise ValueError(f'Unconsumed compressed bytes: {len(data)-pos}')
    return out


def unpack(raw):
    if len(raw) < 0x5c or raw[:4] != bytes.fromhex('33886677'):
        raise ValueError('Unexpected DAT signature')
    versions = [raw[p:p+8].decode('ascii').strip() for p in range(4, 0x3c, 8)]
    pos = 0x5c
    images = []
    manifest = {'input_size': len(raw), 'input_sha256': digest(raw),
                'input_md5': digest(raw,'md5'), 'header_versions': versions,
                'components': []}
    for index in range(4):
        n, size = struct.unpack_from('>II', raw, 0x3c+index*8)
        if not n or pos+n+16 > len(raw):
            raise ValueError('Invalid component length')
        block = raw[pos:pos+n]
        md5 = raw[pos+n:pos+n+16].hex()
        if digest(block,'md5') != md5:
            raise ValueError(f'Component {index+1}: MD5 mismatch')
        compressed, iv = deobfuscate(block)
        image = decompress(compressed,size)
        name = f'component{index+1}.bin'
        images.append((name,image))
        manifest['components'].append({'file': name, 'offset': pos,
            'stored_size': n, 'decoded_size': size, 'stored_md5': md5,
            'decoded_sha256': digest(image), 'initial_feedback': iv,
            'autokey_roundtrip': True, 'lzss_consumed_all_bytes': True})
        pos += n+16
    manifest['trailer_hex'] = raw[pos:].hex()
    return images, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path,help='Original DAT or ZIP containing exactly one DAT')
    parser.add_argument('outdir',type=Path)
    args = parser.parse_args()
    if zipfile.is_zipfile(args.source):
        with zipfile.ZipFile(args.source) as z:
            names = [n for n in z.namelist() if n.lower().endswith('.dat')]
            if len(names) != 1:
                raise ValueError('Expected exactly one DAT file')
            raw = z.read(names[0])
    else:
        raw = args.source.read_bytes()
    images, report = unpack(raw)
    args.outdir.mkdir(parents=True,exist_ok=True)
    for name,data in images:
        (args.outdir/name).write_bytes(data)
    (args.outdir/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()
