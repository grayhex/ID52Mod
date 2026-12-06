"""Collect byte observations for ID-52 header versions and trailer hypotheses."""

import binascii
from collections import defaultdict

from .container import digest, unpack

# Expected payload families for the seven observed ID-52 header fields.
VERSION_SOURCES = ((0, "ascii", "DX3867 V"), (1, "ascii", ""),
                   (2, "utf-16-be", ""), (3, "ascii", "DX3867 V"),
                   (3, "ascii", "DX3867 V"), (3, "ascii", "DX3867 V"),
                   (3, "ascii", "DX3867 V"))


def occurrences(data, needle):
    start = 0
    while True:
        offset = data.find(needle, start)
        if offset < 0:
            return
        yield offset
        start = offset + 1


def audit(raw):
    images, manifest = unpack(raw)
    versions = []
    for index, (component, encoding, prefix) in enumerate(VERSION_SOURCES):
        value = manifest["header_versions"][index]
        if not value:
            raise ValueError("Version audit requires nonempty header fields")
        needle = (prefix + value).encode(encoding)
        matches = list(occurrences(images[component][1], needle))
        versions.append({"field": index + 1, "value": value, "component": component + 1,
                         "encoding": encoding, "marker_prefix": prefix,
                         "matches": matches, "match_count": len(matches)})

    trailer = bytes.fromhex(manifest["trailer_hex"])
    body = raw[:len(raw) - len(trailer)]
    checksums = {"sum16": sum(body) & 0xFFFF,
                 "crc16_xmodem": binascii.crc_hqx(body, 0),
                 "crc16_ccitt_false": binascii.crc_hqx(body, 0xFFFF)}
    controls = [{"algorithm": name, "value": f"{value:04x}",
                 "matches_big_endian": value.to_bytes(2, "big") == trailer,
                 "matches_little_endian": value.to_bytes(2, "little") == trailer}
                for name, value in checksums.items()]
    decimal = None
    if len(trailer) == 2 and all(nibble in "0123456789" for nibble in trailer.hex()):
        decimal = trailer.hex()
    return {
        "input_sha256": manifest["input_sha256"],
        "application_version": images[0][1][:8].split(b"\0", 1)[0].decode("ascii", errors="replace"),
        "components": [{"component": i + 1, "size": len(data), "sha256": digest(data)}
                       for i, (_, data) in enumerate(images)],
        "version_links": versions,
        "trailer": {"hex": trailer.hex(), "packed_decimal_candidate": decimal,
                    "checksum_controls": controls},
    }


def audit_many(raw_inputs):
    samples = [audit(raw) for raw in raw_inputs]
    if not samples:
        raise ValueError("Supply at least one original firmware input")
    groups = defaultdict(list)
    for sample in samples:
        for component in sample["components"]:
            groups[(component["component"], component["sha256"])].append(sample["input_sha256"])
    return {"schema": 1, "profile": "ID-52 header marker observations", "samples": samples,
            "component_groups": [{"component": number, "sha256": sha, "inputs": inputs}
                                 for (number, sha), inputs in sorted(groups.items())]}
