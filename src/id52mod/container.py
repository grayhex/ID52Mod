"""Read the four-component ID-52 DAT format and the original ZIP wrapper."""

import hashlib
import struct
import zipfile

from .codecs import MAX_DECODED_SIZE, deobfuscate, decompress


def digest(data, name='sha256'):
    return hashlib.new(name, data).hexdigest()


def unpack(raw):
    if len(raw) < 0x5c or raw[:4] != bytes.fromhex('33886677'):
        raise ValueError('Unexpected DAT signature')
    try:
        versions = [raw[p:p+8].decode('ascii').strip() for p in range(4, 0x3c, 8)]
    except UnicodeDecodeError as error:
        raise ValueError('Invalid ASCII version field') from error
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
        if not 0 < size <= MAX_DECODED_SIZE:
            raise ValueError(f'Component {index+1}: unexpected output size')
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


# Allow four maximum-size literal streams and room for metadata.
MAX_DAT_SIZE = 4 * (MAX_DECODED_SIZE + (MAX_DECODED_SIZE + 7) // 8) + 4096


def read_source(source):
    if zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as archive:
            entries = [
                entry for entry in archive.infolist()
                if not entry.is_dir() and entry.filename.lower().endswith('.dat')
            ]
            if len(entries) != 1:
                raise ValueError('Expected exactly one DAT file')
            entry = entries[0]
            if entry.file_size > MAX_DAT_SIZE:
                raise ValueError('DAT exceeds the input size limit')
            return archive.read(entry)
    with source.open('rb') as stream:
        raw = stream.read(MAX_DAT_SIZE + 1)
    if len(raw) > MAX_DAT_SIZE:
        raise ValueError('DAT exceeds the input size limit')
    return raw
