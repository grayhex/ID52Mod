"""Repeatable byte-level observations about decoded components."""

from itertools import starmap
import operator
import re
import struct

from .container import digest


def compare(left, right):
    left_images, left_manifest = left
    right_images, right_manifest = right
    components = []
    for (name, old), (_, new), old_meta, new_meta in zip(
        left_images, right_images, left_manifest["components"], right_manifest["components"]
    ):
        changed = sum(starmap(operator.ne, zip(old, new))) + abs(len(old) - len(new))
        components.append({
            "file": name,
            "left": old_meta,
            "right": new_meta,
            "stored_md5_equal": old_meta["stored_md5"] == new_meta["stored_md5"],
            "decoded_equal": old == new,
            "positional_byte_differences_including_extra_bytes": changed,
        })
    return {
        "left": {key: value for key, value in left_manifest.items() if key != "components"},
        "right": {key: value for key, value in right_manifest.items() if key != "components"},
        "components": components,
    }


def string_references(data, labels, base, byteorder="big"):
    """Search literal printable ASCII and aligned words for a proposed base."""
    if not 0 <= base <= (1 << 32) - len(data):
        raise ValueError("Base and data length must fit in a 32-bit address space")
    for label in labels:
        needle = label.encode("ascii")
        if not needle or not needle.isascii() or not all(32 <= byte < 127 for byte in needle):
            raise ValueError("Search terms must be nonempty printable ASCII")
        for match in re.finditer(rb"(?=" + re.escape(needle) + rb")", data):
            offset = match.start()
            word = (base + offset).to_bytes(4, byteorder)
            references = [
                candidate.start()
                for candidate in re.finditer(rb"(?=" + re.escape(word) + rb")", data)
                if candidate.start() % 4 == 0
            ]
            yield {"text": label, "offset": offset, "candidate_address": base + offset,
                   "aligned_word_offsets": references}


def inspect_component(data, labels, base, byteorder="big"):
    fills = [{"offset": match.start(), "size": len(match[0])}
             for match in re.finditer(rb"\xff{8192,}", data)]
    end = "<" if byteorder == "little" else ">"
    tail_offset = max(0, len(data) - 128)
    tail = data[tail_offset:]
    return {
        "size": len(data),
        "sha256": digest(data),
        "candidate_base": base,
        "byteorder": byteorder,
        "references": list(string_references(data, labels, base, byteorder)),
        "ff_runs_at_least_8192_bytes": fills,
        "last_128_bytes_non_ffffffff_words": {
            hex(tail_offset + count * 4): hex(word)
            for count, (word,) in enumerate(struct.iter_unpack(end + "I", tail[:len(tail) // 4 * 4]))
            if word != 0xFFFFFFFF
        },
    }
