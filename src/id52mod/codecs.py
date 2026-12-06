"""ID-52 component codecs for offline research.

Autokey and LZSS are based on the public SQ6EMM Icom firmware research.
See THIRD_PARTY_NOTICES.md for attribution.
"""


MAX_DECODED_SIZE = 32 * 1024 * 1024


def autokey_encode(data, initial):
    previous = initial
    out = bytearray(len(data))
    for pos, plain in enumerate(data):
        out[pos] = plain ^ ((previous + pos - 0xBD) & 255)
        previous = plain
    return out


def deobfuscate(data):
    if not data:
        raise ValueError('Empty Autokey input')
    # Each domain uses its own relative position; first LZSS flag is FF.
    previous = ((data[0] ^ 0xff) + 0xbd) & 255
    initial = previous
    out = bytearray(len(data))
    for pos, byte in enumerate(data):
        previous = byte ^ ((previous + pos - 0xbd) & 255)
        out[pos] = previous
    # Verify the reversible transform, without writing any update file.
    if autokey_encode(out, initial) != data:
        raise ValueError('Autokey round-trip mismatch')
    return out, initial


def decompress(data, length):
    if not 0 < length <= MAX_DECODED_SIZE:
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


def compress(data):
    """Encode an LZSS stream using the latest match for each three-byte prefix.

    The first group is literal-only so that the known 0xff Autokey anchor
    applies. Matches use the same overlapping-copy semantics as the decoder.
    """
    if not 0 < len(data) <= MAX_DECODED_SIZE:
        raise ValueError('Unexpected input size')
    data = bytes(data)
    latest = {}
    out = bytearray()
    position = 0
    while position < len(data):
        flag_offset = len(out)
        out.append(0xFF)
        for bit in range(8):
            if position == len(data):
                break
            key = data[position:position + 3]
            previous = latest.get(key)
            count = 1
            if (
                position >= 8
                and len(key) == 3
                and previous is not None
                and 1 <= position - previous <= 4078
            ):
                count = 3
                limit = min(18, len(data) - position)
                while count < limit and data[previous + count] == data[position + count]:
                    count += 1
                start = (0xFEE + previous) & 4095
                out.extend((start & 255, ((start >> 4) & 0xF0) | (count - 3)))
                out[flag_offset] &= ~(1 << bit)
            else:
                out.append(data[position])
            for index in range(position, position + count):
                expired = index - 4096
                if expired >= 0:
                    old_key = data[expired:expired + 3]
                    if latest.get(old_key) == expired:
                        del latest[old_key]
                latest[data[index:index + 3]] = index
            position += count
    return out
