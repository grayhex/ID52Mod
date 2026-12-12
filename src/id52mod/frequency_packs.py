"""Offline, receive-only frequency catalogs for the original ID-52A/E."""

from __future__ import annotations

import csv
from copy import deepcopy
from datetime import date
from decimal import Decimal
import io
import json
from pathlib import Path
import re
import struct
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET
import zlib

# Firmware component 1, 1.27, big-endian CSV field descriptors at +0x516b8.
MEMORY_HEADER = (
    "Group No", "Group Name", "CH No", "Name", "Frequency", "Dup", "Offset", "TS",
    "Mode", "SKIP", "TONE", "Repeater Tone", "TSQL Frequency", "DTCS Code",
    "DTCS Polarity", "Canceller Frequency", "DV SQL", "DV CSQL Code", "Your Call Sign",
    "RPT1 Call Sign", "RPT2 Call Sign",
)
MODES = ("FM", "FM-N", "AM", "DV")
RX_ONLY, A_ONLY = 1, 2
HEADER = struct.Struct(">4sBBHI")
RECORD = struct.Struct(">IHBBBH")
CRC = struct.Struct(">I")
NAME = re.compile(r"[A-Z0-9][A-Z0-9 ./+()-]{0,15}")
FIELDS = {"name", "hz", "group", "mode", "region", "purpose", "source", "ref"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def object_without_duplicates(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON property")
    return obj


def load_catalog(path: Path) -> dict:
    doc = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=object_without_duplicates)
    validate(doc)
    return doc


def flags_for(hz: int, mode: str) -> int:
    """Conservative subset of the ID-52A's receive capabilities used by these packs."""
    require(type(hz) is int and mode in MODES, f"Invalid Hz or mode: {hz!r}, {mode!r}")
    if mode == "AM":
        valid = 118_000_000 <= hz < 137_000_000 and hz % 25_000 == 0
    elif mode == "DV":
        valid = 144_000_000 <= hz <= 146_000_000 or 430_000_000 <= hz <= 440_000_000
    else:
        valid = 137_000_000 <= hz <= 174_000_000 or 225_000_000 <= hz <= 479_000_000
    require(valid and (hz % 5000 == 0 or hz % 6250 == 0), f"Unsupported RX channel: {hz} {mode}")
    band_a = hz < 137_000_000 or 225_000_000 <= hz < 375_000_000
    return RX_ONLY | (A_ONLY if band_a else 0)


def valid_name(value) -> bool:
    return isinstance(value, str) and bool(NAME.fullmatch(value)) and value == value.strip()


def validate(doc: dict) -> int:
    """Return the number of redundant, identical rows. Reject conflicting identities."""
    require(isinstance(doc, dict) and set(doc) == {"schema", "regions", "groups", "sources", "channels"}
            and type(doc["schema"]) is int and doc["schema"] == 1, "Expected catalog schema 1")
    for section in ("regions", "groups", "sources"):
        entries = doc[section]
        require(isinstance(entries, dict) and entries, f"Empty or invalid {section}")
        codes = set()
        for key, meta in entries.items():
            require(isinstance(key, str) and key and isinstance(meta, dict), f"Bad {section} entry")
            if section == "sources":
                for field in ("title", "url", "checked", "kind"):
                    require(isinstance(meta.get(field), str) and meta[field].strip(), f"{key}: bad {field}")
                url = urlsplit(meta["url"])
                require(url.scheme == "https" and url.hostname, f"{key}: invalid source URL")
                date.fromisoformat(meta["checked"])
                if "updated" in meta:
                    require(isinstance(meta["updated"], str) and
                            date.fromisoformat(meta["updated"]) <= date.fromisoformat(meta["checked"]),
                            f"{key}: invalid source date")
                continue
            code, label = meta.get("code"), meta.get("label")
            require(type(code) is int and 1 <= code <= 255 and code not in codes, f"{key}: bad code")
            require(isinstance(label, str) and label.strip(), f"{key}: missing label")
            if section == "groups":
                require(code <= 16 and valid_name(label), f"{key}: bad Icom group label")
            codes.add(code)
    require("RU" in doc["regions"], "Missing national region")
    require(isinstance(doc["channels"], list) and doc["channels"], "No channels")
    seen, names = {}, {}
    for i, row in enumerate(doc["channels"], 1):
        require(isinstance(row, dict) and set(row) == FIELDS, f"Row {i}: invalid fields")
        for field in FIELDS - {"hz"}:
            require(isinstance(row[field], str) and row[field].strip(), f"Row {i}: invalid {field}")
        for field in ("region", "group", "source"):
            require(row[field] in doc[field + "s"], f"Row {i}: unknown {field}")
        require(valid_name(row["name"]), f"Row {i}: invalid display name")
        flags_for(row["hz"], row["mode"])
        identity = row["region"], row["hz"], row["mode"], row["group"]
        label = row["region"], row["group"], row["name"]
        require(seen.setdefault(identity, row) == row, f"Row {i}: conflicting channel {identity}")
        require(names.setdefault(label, row) == row, f"Row {i}: ambiguous label {label}")
    return len(doc["channels"]) - len(seen)


def select(doc: dict, regions=(), groups=()) -> list[dict]:
    validate(doc)
    wanted = {"RU", *regions}
    allowed = set(groups) if groups else set(doc["groups"])
    require(wanted <= doc["regions"].keys(), "Unknown region")
    require(allowed <= doc["groups"].keys(), "Unknown group")
    unique = {}
    for row in doc["channels"]:
        if row["region"] in wanted and row["group"] in allowed:
            unique[row["region"], row["hz"], row["mode"], row["group"]] = row
    require(unique, "No channels in selection")
    # A tuning may serve two plans (LPD 18 and U280). Preserve both sources.
    merged = {}
    for row in sorted(unique.values(), key=lambda r: (doc["groups"][r["group"]]["code"],
                                                      doc["regions"][r["region"]]["code"], r["hz"], r["mode"])):
        key = row["region"], row["hz"], row["mode"]
        if key in merged:
            merged[key].setdefault("aliases", []).append(row)
        else:
            merged[key] = dict(row)
    return list(merged.values())


def encode(doc: dict, rows: list[dict]) -> bytes:
    """Eleven bytes per station plus a shared, NUL-terminated ASCII string pool."""
    require(0 < len(rows) <= 65535, "Invalid record count")
    records, pool, offsets = bytearray(), bytearray(), {}
    for row in rows:
        name = row["name"]
        require(valid_name(name), "Invalid display name")
        if name not in offsets:
            offsets[name] = len(pool)
            pool.extend(name.encode("ascii") + b"\0")
        require(len(pool) <= 65535, "Name pool too large")
        flags = flags_for(row["hz"], row["mode"])
        mask = 0
        for member in [row, *row.get("aliases", [])]:
            mask |= 1 << (doc["groups"][member["group"]]["code"] - 1)
        records.extend(RECORD.pack(row["hz"], mask,
                                   doc["regions"][row["region"]]["code"], MODES.index(row["mode"]),
                                   flags, offsets[name]))
    body = HEADER.pack(b"I52F", 1, RECORD.size, len(rows), len(pool)) + records + pool
    return body + CRC.pack(zlib.crc32(body))


def decode(data: bytes, doc: dict) -> list[dict]:
    """Reference reader. Reject unsafe flags, invalid offsets and unknown codebooks."""
    require(len(data) >= HEADER.size + CRC.size, "Truncated pack")
    magic, version, stride, count, size = HEADER.unpack_from(data)
    require((magic, version, stride) == (b"I52F", 1, RECORD.size), "Unsupported pack header")
    start = HEADER.size + stride * count
    require(count and 0 < size <= 65535 and start + size + CRC.size == len(data), "Invalid pack size")
    require(zlib.crc32(data[:-4]) == CRC.unpack_from(data, len(data) - 4)[0], "CRC mismatch")
    pool = data[start:-4]
    groups = {v["code"]: k for k, v in doc["groups"].items()}
    regions = {v["code"]: k for k, v in doc["regions"].items()}
    rows, seen = [], set()
    for hz, mask, region, mode, flags, offset in RECORD.iter_unpack(data[HEADER.size:start]):
        members = [i + 1 for i in range(16) if mask & (1 << i)]
        require(members and all(i in groups for i in members) and region in regions
                and mode < len(MODES), "Unknown record code")
        require(flags == flags_for(hz, MODES[mode]), "Invalid RX flags")
        require(offset < size and (offset == 0 or pool[offset-1] == 0), "Invalid name offset")
        end = pool.find(b"\0", offset, offset + 17)
        require(end > offset, "Invalid name length")
        name = pool[offset:end].decode("ascii")
        require(valid_name(name), "Invalid name")
        key = region, hz, mode
        require(key not in seen, "Duplicate record")
        seen.add(key)
        rows.append(dict(hz=hz, group=groups[members[0]], region=regions[region],
                         groups=[groups[i] for i in members],
                         name=name, mode=MODES[mode], flags=flags))
    return rows


def memory_csv(doc: dict, rows: list[dict], first_group: int = 0) -> bytes:
    """Generate an optional ordinary-memory interchange file. It cannot inhibit PTT."""
    require(0 <= first_group <= 99 and 0 < len(rows) <= 1000, "Icom memory capacity exceeded")
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(MEMORY_HEADER)
    counts = {}
    for row in rows:
        group = doc["groups"][row["group"]]
        slot = first_group + group["code"] - 1
        ch = counts.get(slot, 0)
        require(slot <= 99 and ch < 100, f"Icom group capacity exceeded at {slot}")
        counts[slot] = ch + 1
        hz, mode = row["hz"], row["mode"]
        flags_for(hz, mode)
        if mode == "AM" or row["group"] in {"lpd", "marine", "river", "uhf"}:
            step = "25kHz"
        elif hz % 12_500 == 0:
            step = "12.5kHz"
        else:
            step = "6.25kHz" if hz % 6250 == 0 else "5kHz"
        writer.writerow((f"{slot:02}", group["label"], f"{ch:02}", row["name"],
                         f"{hz // 1000000}.{hz % 1000000:06}", "OFF", "0.000000", step, mode,
                         "OFF", "OFF", "88.5Hz", "88.5Hz", "023", "BOTH N", "", "OFF", "00",
                         "CQCQCQ", "", ""))
    return buf.getvalue().encode("ascii")


def audit_sources(doc: dict, *, airports: Path | None = None, dstar: Path | None = None) -> list[str]:
    """Compare local public snapshots with curated entries. Never auto-apply a retune."""
    require(airports or dstar, "Provide at least one source snapshot")
    validate(doc)
    differences = []
    if airports:
        with airports.open(encoding="utf-8-sig", newline="") as stream:
            observed = {r["id"]: r for r in csv.DictReader(stream)}
        labels = {"CLD": "DEL", "DELIVERY": "DEL", "RMP": "APRON", "PMSV": "VOLMET"}
        for row in doc["channels"]:
            if row["source"] == "airports":
                r = observed.get(row["ref"])
                expected = row["name"].partition(" ")[2].split(" ")[0]
                if (not r or r["airport_ident"] != row["name"].split()[0]
                        or labels.get(r["type"], r["type"]) != expected
                        or Decimal(r["frequency_mhz"]) * 1000000 != row["hz"]):
                    differences.append(f"{row['name']} ({row['ref']}): missing or changed airport record")
    if dstar:
        live = set()
        for node in ET.parse(dstar).iter("repeater"):
            if node.get("active") == "yes" and Decimal(node.findtext("shift") or "0"):
                require(node.findtext("qrg"), "Active repeater without frequency")
                live.add((" ".join(node.get("call", "").split()), Decimal(node.findtext("qrg")) * 1000000))
        for row in doc["channels"]:
            if row["source"] == "dstar" and (row["ref"], row["hz"]) not in live:
                differences.append(f"{row['name']}: no active duplex match")
    return differences


def apply_changes(doc: dict, changes: dict) -> dict:
    """Apply a reviewed delta to a copy. Removal requires the exact previous row."""
    validate(doc)
    require(isinstance(changes, dict) and changes and
            set(changes) <= {"remove", "add", "sources", "regions", "groups"}, "Invalid update")
    result = deepcopy(doc)
    for section in ("regions", "groups", "sources"):
        additions = changes.get(section, {})
        require(isinstance(additions, dict), f"Invalid {section} update")
        for key, entry in additions.items():
            if section != "sources":
                require(key not in doc[section], f"Cannot reassign existing {section} codes")
            result[section][key] = entry
    remove, add = changes.get("remove", []), changes.get("add", [])
    require(isinstance(remove, list) and isinstance(add, list), "Expected row arrays")
    for row in remove:
        require(row in result["channels"], "Stale removal: previous row does not match")
        result["channels"].remove(row)
    result["channels"].extend(add)
    require(validate(result) == 0, "Update contains exact duplicates")
    return result


def catalog_text(doc: dict) -> str:
    """Keep edits reviewable with one complete channel per line."""
    validate(doc)
    metadata = {k: v for k, v in doc.items() if k != "channels"}
    prefix = json.dumps(metadata, ensure_ascii=False, indent=2)[:-2]
    rows = (json.dumps(r, ensure_ascii=False) for r in doc["channels"])
    return prefix + ',\n  "channels": [\n    ' + ',\n    '.join(rows) + '\n  ]\n}\n'
