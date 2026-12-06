"""Read and pack the four-component ID-52 DAT format and the original ZIP wrapper."""

import hashlib
import struct
import zipfile

from .codecs import MAX_DECODED_SIZE, autokey_encode, compress, deobfuscate, decompress

DAT_MAGIC = bytes.fromhex('33886677')
DAT_TRAILER = bytes.fromhex('3867')
HEADER_FIELD_COUNT = 7
HEADER_FIELD_SIZE = 8
HEADER_SIZE = 0x5c


def digest(data, name='sha256'):
    return hashlib.new(name, data).hexdigest()


def encode_header_fields(versions):
    """Format the 7 eight-byte ASCII version fields (right-padded with spaces)."""
    if len(versions) != HEADER_FIELD_COUNT:
        raise ValueError(f'Expected {HEADER_FIELD_COUNT} header version fields')
    encoded = []
    for index, value in enumerate(versions):
        if not isinstance(value, str):
            raise ValueError(f'Header field {index + 1} must be an ASCII string')
        raw = value.encode('ascii')
        if len(raw) > HEADER_FIELD_SIZE or any(b < 0x20 or b > 0x7e for b in raw):
            raise ValueError(f'Header field {index + 1} must be <= 8 printable ASCII bytes: {value!r}')
        encoded.append(raw.ljust(HEADER_FIELD_SIZE, b' '))
    return tuple(encoded)


def header_feedbacks(versions):
    """Return the four deterministic Autokey initial feedback bytes derived by the radio.

    Matches verified Main CPU disassembly (docs/reverse-engineering/firmware-update.md):
      - Component 1 (0xffeacb74 / 0xffead970): sum(field1) & 0xff
      - Component 2 (0xffe65404 / 0xffe6593c): sum(field2) & 0xff
      - Component 3 (0xffe8f654):              sum(field3) & 0xff
      - Component 4 (0xffe80cc3..0xffe80cff):  sum(field4..field7) & 0xff
    """
    fields = encode_header_fields(versions)
    return (
        sum(fields[0]) & 0xff,
        sum(fields[1]) & 0xff,
        sum(fields[2]) & 0xff,
        sum(b''.join(fields[3:7])) & 0xff,
    )


def extract_stored_blocks(raw):
    """Extract raw stored (Autokey-obfuscated) component blocks from a verified DAT."""
    if len(raw) < HEADER_SIZE or raw[:4] != DAT_MAGIC:
        raise ValueError('Unexpected DAT signature')
    pos = HEADER_SIZE
    blocks = []
    for index in range(4):
        n, size = struct.unpack_from('>II', raw, 0x3c + index * 8)
        if not n or pos + n + 16 > len(raw):
            raise ValueError('Invalid component length')
        block = raw[pos:pos + n]
        md5 = raw[pos + n:pos + n + 16].hex()
        if not 0 < size <= MAX_DECODED_SIZE:
            raise ValueError(f'Component {index + 1}: unexpected output size')
        if digest(block, 'md5') != md5:
            raise ValueError(f'Component {index + 1}: MD5 mismatch')
        blocks.append((block, size))
        pos += n + 16
    return blocks


def pack(images, header_versions, *, trailer=DAT_TRAILER, preserved_blocks=None, verify=True):
    """Pack four decoded component images into an ID-52 DAT container.

    ``images`` may be a sequence of 4 ``bytes`` objects or ``(name, data)`` pairs.
    ``preserved_blocks`` is an optional 4-element sequence where any non-None entry
    reuses an already-encoded stored block (for unchanged components) after verifying
    its Autokey feedback and exact LZSS decompression match the supplied image.
    """
    if len(images) != 4:
        raise ValueError('Expected exactly 4 component images')
    if len(trailer) != 2:
        raise ValueError('Expected a 2-byte DAT trailer')
    fields = encode_header_fields(header_versions)
    feedbacks = header_feedbacks(header_versions)
    if preserved_blocks is not None and len(preserved_blocks) != 4:
        raise ValueError('preserved_blocks must have 4 entries when provided')

    raw_images = []
    for index, item in enumerate(images):
        data = item[1] if isinstance(item, tuple) else item
        data = bytes(data)
        if not 0 < len(data) <= MAX_DECODED_SIZE:
            raise ValueError(f'Component {index + 1}: unexpected decoded size')
        raw_images.append(data)

    stored_blocks = []
    size_entries = bytearray()
    for index, image in enumerate(raw_images):
        expected_iv = feedbacks[index]
        reused = preserved_blocks[index] if preserved_blocks is not None else None
        if reused is not None:
            block = bytes(reused)
            compressed, iv = deobfuscate(block)
            if iv != expected_iv:
                raise ValueError(
                    f'Component {index + 1}: preserved block IV {iv} != expected {expected_iv}'
                )
            if bytes(decompress(compressed, len(image))) != image:
                raise ValueError(f'Component {index + 1}: preserved block does not decode to image')
        else:
            compressed = compress(image)
            if not compressed or compressed[0] != 0xff:
                raise ValueError(f'Component {index + 1}: compressed stream must start with 0xff flag')
            block = bytes(autokey_encode(compressed, expected_iv))
        stored_blocks.append(block)
        size_entries.extend(struct.pack('>II', len(block), len(image)))

    out = bytearray()
    out.extend(DAT_MAGIC)
    for field in fields:
        out.extend(field)
    out.extend(size_entries)
    for block in stored_blocks:
        out.extend(block)
        out.extend(hashlib.md5(block).digest())
    out.extend(trailer)
    result = bytes(out)

    if verify:
        roundtrip_images, manifest = unpack(result)
        if manifest['trailer_hex'] != trailer.hex():
            raise ValueError('Packed DAT trailer verification failed')
        if manifest['header_versions'] != [f.decode('ascii').strip() for f in fields]:
            raise ValueError('Packed DAT header version verification failed')
        for index, (image, (_, decoded), comp) in enumerate(
            zip(raw_images, roundtrip_images, manifest['components'])
        ):
            if comp['initial_feedback'] != feedbacks[index]:
                raise ValueError(f'Component {index + 1}: round-trip feedback mismatch')
            if bytes(decoded) != image:
                raise ValueError(f'Component {index + 1}: round-trip decoded bytes mismatch')
    return result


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
