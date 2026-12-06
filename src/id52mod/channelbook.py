"""ST-03 & ST-04: Offline ChannelBook, named RX profiles, and location-aware channel planning.

Designed strictly for the original Icom ID-52A / ID-52E stock memory limits:
- 500 regular memory channels across 26 groups (00..25), max 100 channels per group.
- Documented stock receive ranges: WFM 76.0–108.0 MHz, VHF 108.0–174.0 MHz, UHF 225.0–479.0 MHz.
- Allowed receive modes: FM, FM-N, AM, AM-N, DV, WFM.
- Allowed tuning steps (kHz): 5, 6.25, 8.33, 10, 12.5, 15, 20, 25, 30, 50, 100, 125, 200.

Safety boundary:
- Offline host-side catalog and CS-52-compatible CSV subset export only.
- Never alters transmit parameters, duplex offsets, power, calibration, or live radio settings.
- Location planning never auto-retunes or writes to the radio.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field, replace
import io
import json
import math
import re
from typing import Sequence

from id52mod.companion_io import GpsFix, parse_memory_csv

MAX_REGULAR_CHANNELS = 500
MAX_GROUPS = 26
MAX_CHANNELS_PER_GROUP = 100
MAX_NAME_LEN = 16

STOCK_RX_BANDS_MHZ: tuple[tuple[str, float, float], ...] = (
    ("WFM", 76.0, 108.0),
    ("VHF", 108.0, 174.0),
    ("UHF", 225.0, 479.0),
)
ALLOWED_RX_MODES: tuple[str, ...] = ("FM", "FM-N", "AM", "AM-N", "DV", "WFM")
ALLOWED_TUNING_STEPS_KHZ: tuple[float, ...] = (
    5.0, 6.25, 8.33, 10.0, 12.5, 15.0, 20.0, 25.0, 30.0, 50.0, 100.0, 125.0, 200.0,
)
AVOID_STATES: tuple[str, ...] = ("none", "temporary", "permanent")

EARTH_RADIUS_KM = 6371.0088

COMPATIBLE_CSV_HEADERS = [
    "Group No",
    "Group Name",
    "CH No",
    "Name",
    "Frequency",
    "DUP",
    "Offset",
    "TS",
    "Mode",
    "SKIP",
    "TONE",
    "Repeater Tone",
    "TSQL Frequency",
    "Latitude",
    "Longitude",
]


def validate_coordinates(latitude: float, longitude: float) -> None:
    """Raise ValueError if coordinates are non-finite or out of WGS-84 bounds."""
    if not (math.isfinite(latitude) and math.isfinite(longitude)):
        raise ValueError(f"Coordinates must be finite numbers, got ({latitude!r}, {longitude!r})")
    if not (-90.0 <= latitude <= 90.0):
        raise ValueError(f"Latitude must be in [-90, 90], got {latitude}")
    if not (-180.0 <= longitude <= 180.0):
        raise ValueError(f"Longitude must be in [-180, 180], got {longitude}")


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance in kilometers between two WGS-84 coordinates."""
    validate_coordinates(lat1, lon1)
    validate_coordinates(lat2, lon2)
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def stock_rx_band_for_frequency(frequency_mhz: float) -> str | None:
    """Return the documented stock ID-52A/E receive band name, or None if out of range."""
    for band_name, lo, hi in STOCK_RX_BANDS_MHZ:
        if lo <= frequency_mhz <= hi:
            return band_name
    return None


def _parse_step_khz(ts_str: str) -> float:
    m = re.match(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(?:kHz)?\s*$", ts_str or "", re.IGNORECASE)
    if not m:
        return 12.5
    return float(m.group(1))


def _format_step_khz(step_khz: float) -> str:
    if step_khz == int(step_khz):
        return f"{int(step_khz)}kHz"
    return f"{step_khz:g}kHz"


@dataclass(frozen=True)
class ChannelEntry:
    """Offline ChannelBook receive entry preserving stock TX fields read-only."""

    channel_id: str
    name: str
    frequency_mhz: float
    mode: str
    step_khz: float = 12.5
    group_no: int = 0
    group_name: str = "General"
    category: str = "general"
    tags: tuple[str, ...] = ()
    favorite: bool = False
    avoid: str = "none"
    ctcss_hz: float | None = None
    latitude: float | None = None
    longitude: float | None = None
    notes: str = ""
    stock_tx_fields: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ChannelProfile:
    """Named offline receive-only selection profile."""

    name: str
    description: str = ""
    include_categories: tuple[str, ...] = ()
    include_tags: tuple[str, ...] = ()
    include_groups: tuple[int, ...] = ()
    favorites_only: bool = False
    exclude_avoid: tuple[str, ...] = ("temporary", "permanent")


@dataclass(frozen=True)
class ValidationIssue:
    severity: str  # "error" or "warning"
    channel_id: str
    message: str


@dataclass(frozen=True)
class CatalogDiff:
    added: tuple[str, ...]
    removed: tuple[str, ...]
    modified: tuple[dict, ...]

    @property
    def is_empty(self) -> bool:
        return not (self.added or self.removed or self.modified)


@dataclass(frozen=True)
class LocationPlanResult:
    origin_lat: float
    origin_lon: float
    radius_km: float
    origin_source: str
    matched_channels: tuple[tuple[ChannelEntry, float], ...]
    skipped_without_coords: int
    deduplicated_count: int
    suggested_profile_name: str
    memory_usage: dict
    writes_to_radio: bool = False


def validate_channel(entry: ChannelEntry) -> list[ValidationIssue]:
    """Validate a ChannelEntry against original ID-52A/E stock RX limits."""
    issues: list[ValidationIssue] = []
    cid = entry.channel_id
    band = stock_rx_band_for_frequency(entry.frequency_mhz)
    if band is None:
        issues.append(
            ValidationIssue(
                "error",
                cid,
                f"Frequency {entry.frequency_mhz:.4f} MHz is outside stock ID-52A/E receive ranges (76-174 / 225-479 MHz)",
            )
        )
    if entry.mode not in ALLOWED_RX_MODES:
        issues.append(
            ValidationIssue("error", cid, f"Unsupported mode {entry.mode!r}; allowed: {', '.join(ALLOWED_RX_MODES)}")
        )
    elif band == "WFM" and entry.mode != "WFM":
        issues.append(
            ValidationIssue("warning", cid, f"Broadcast FM band ({entry.frequency_mhz:.3f} MHz) normally uses WFM, not {entry.mode}")
        )
    if entry.step_khz not in ALLOWED_TUNING_STEPS_KHZ:
        issues.append(
            ValidationIssue("error", cid, f"Unsupported tuning step {entry.step_khz} kHz")
        )
    if not (0 <= entry.group_no < MAX_GROUPS):
        issues.append(
            ValidationIssue("error", cid, f"Group {entry.group_no} out of stock range 0..{MAX_GROUPS - 1}")
        )
    if entry.avoid not in AVOID_STATES:
        issues.append(
            ValidationIssue("error", cid, f"Invalid avoid state {entry.avoid!r}; expected one of {AVOID_STATES}")
        )
    if len(entry.name) > MAX_NAME_LEN:
        issues.append(
            ValidationIssue("warning", cid, f"Name {entry.name!r} exceeds stock {MAX_NAME_LEN}-char display limit")
        )
    if (entry.latitude is None) != (entry.longitude is None):
        issues.append(ValidationIssue("error", cid, "Both latitude and longitude must be provided together"))
    elif entry.latitude is not None and entry.longitude is not None:
        try:
            validate_coordinates(entry.latitude, entry.longitude)
        except ValueError as exc:
            issues.append(ValidationIssue("error", cid, str(exc)))
    return issues


class ChannelBook:
    """Offline channel catalog with search, favorites, tags, avoid states, profiles, and CS-52 subset export."""

    def __init__(
        self,
        entries: Sequence[ChannelEntry] = (),
        profiles: Sequence[ChannelProfile] = (),
    ):
        self._entries: dict[str, ChannelEntry] = {}
        self._profiles: dict[str, ChannelProfile] = {}
        for entry in entries:
            self.add(entry)
        for profile in profiles:
            self.define_profile(profile)

    def __len__(self) -> int:
        return len(self._entries)

    @property
    def entries(self) -> tuple[ChannelEntry, ...]:
        return tuple(self._entries.values())

    @property
    def profiles(self) -> dict[str, ChannelProfile]:
        return dict(self._profiles)

    def add(self, entry: ChannelEntry) -> None:
        self._entries[entry.channel_id] = entry

    def remove(self, channel_id: str) -> ChannelEntry | None:
        return self._entries.pop(channel_id, None)

    def get(self, channel_id: str) -> ChannelEntry | None:
        return self._entries.get(channel_id)

    def find_by_frequency(self, frequency_mhz: float, *, tolerance_mhz: float = 0.0005) -> list[ChannelEntry]:
        return [
            e for e in self._entries.values()
            if abs(e.frequency_mhz - frequency_mhz) <= tolerance_mhz
        ]

    def set_favorite(self, channel_id: str, favorite: bool = True) -> ChannelEntry:
        if channel_id not in self._entries:
            raise KeyError(f"Unknown channel_id {channel_id!r}")
        updated = replace(self._entries[channel_id], favorite=bool(favorite))
        self._entries[channel_id] = updated
        return updated

    def set_avoid(self, channel_id: str, state: str) -> ChannelEntry:
        if state not in AVOID_STATES:
            raise ValueError(f"Invalid avoid state {state!r}; expected one of {AVOID_STATES}")
        if channel_id not in self._entries:
            raise KeyError(f"Unknown channel_id {channel_id!r}")
        updated = replace(self._entries[channel_id], avoid=state)
        self._entries[channel_id] = updated
        return updated

    def clear_temporary_avoids(self) -> int:
        count = 0
        for cid, entry in list(self._entries.items()):
            if entry.avoid == "temporary":
                self._entries[cid] = replace(entry, avoid="none")
                count += 1
        return count

    def search(
        self,
        query: str = "",
        *,
        category: str | None = None,
        tag: str | None = None,
        group_no: int | None = None,
        mode: str | None = None,
        favorites_only: bool = False,
        include_avoid: bool = True,
    ) -> list[ChannelEntry]:
        q = query.strip().lower()
        out: list[ChannelEntry] = []
        for entry in self._entries.values():
            if favorites_only and not entry.favorite:
                continue
            if not include_avoid and entry.avoid != "none":
                continue
            if category is not None and entry.category.lower() != category.lower():
                continue
            if tag is not None and tag.lower() not in {t.lower() for t in entry.tags}:
                continue
            if group_no is not None and entry.group_no != group_no:
                continue
            if mode is not None and entry.mode.upper() != mode.upper():
                continue
            if q:
                haystack = " ".join(
                    [
                        entry.channel_id,
                        entry.name,
                        f"{entry.frequency_mhz:.4f}",
                        entry.group_name,
                        entry.category,
                        " ".join(entry.tags),
                        entry.notes,
                    ]
                ).lower()
                if q not in haystack:
                    continue
            out.append(entry)
        return sorted(out, key=lambda e: (e.group_no, e.frequency_mhz, e.name))

    def define_profile(self, profile: ChannelProfile) -> None:
        self._profiles[profile.name] = profile

    def select_profile(self, profile_name: str) -> list[ChannelEntry]:
        if profile_name not in self._profiles:
            raise KeyError(f"Unknown ChannelBook profile {profile_name!r}")
        prof = self._profiles[profile_name]
        cats = {c.lower() for c in prof.include_categories}
        tags = {t.lower() for t in prof.include_tags}
        groups = set(prof.include_groups)
        out: list[ChannelEntry] = []
        for entry in self._entries.values():
            if entry.avoid in prof.exclude_avoid:
                continue
            if prof.favorites_only and not entry.favorite:
                continue
            if cats and entry.category.lower() not in cats:
                continue
            if tags and not (tags & {t.lower() for t in entry.tags}):
                continue
            if groups and entry.group_no not in groups:
                continue
            out.append(entry)
        return sorted(out, key=lambda e: (e.group_no, e.frequency_mhz, e.name))

    def validate(self, entries: Sequence[ChannelEntry] | None = None) -> list[ValidationIssue]:
        target = list(self._entries.values()) if entries is None else list(entries)
        issues: list[ValidationIssue] = []
        group_counts: dict[int, int] = {}
        for entry in target:
            issues.extend(validate_channel(entry))
            group_counts[entry.group_no] = group_counts.get(entry.group_no, 0) + 1
        if len(target) > MAX_REGULAR_CHANNELS:
            issues.append(
                ValidationIssue(
                    "error",
                    "<catalog>",
                    f"Catalog has {len(target)} channels, exceeding stock ID-52A/E limit of {MAX_REGULAR_CHANNELS}",
                )
            )
        for grp, cnt in sorted(group_counts.items()):
            if cnt > MAX_CHANNELS_PER_GROUP:
                issues.append(
                    ValidationIssue(
                        "error",
                        f"<group:{grp:02d}>",
                        f"Group {grp:02d} has {cnt} channels, exceeding stock limit of {MAX_CHANNELS_PER_GROUP} per group",
                    )
                )
        return issues

    def diff_against(self, other: "ChannelBook") -> CatalogDiff:
        """Preview changes required to turn `self` (baseline) into `other` (proposed)."""
        base_ids = set(self._entries)
        new_ids = set(other._entries)
        added = tuple(sorted(new_ids - base_ids))
        removed = tuple(sorted(base_ids - new_ids))
        modified: list[dict] = []
        for cid in sorted(base_ids & new_ids):
            a = self._entries[cid]
            b = other._entries[cid]
            if a != b:
                changed_fields: dict[str, tuple] = {}
                for fname in (
                    "name", "frequency_mhz", "mode", "step_khz", "group_no",
                    "group_name", "category", "tags", "favorite", "avoid",
                    "ctcss_hz", "latitude", "longitude", "notes",
                ):
                    va, vb = getattr(a, fname), getattr(b, fname)
                    if va != vb:
                        changed_fields[fname] = (va, vb)
                modified.append({"channel_id": cid, "changes": changed_fields})
        return CatalogDiff(added=added, removed=removed, modified=tuple(modified))

    def export_compatible_csv(
        self,
        entries: Sequence[ChannelEntry] | None = None,
        *,
        strict: bool = True,
    ) -> str:
        """Export a CS-52-compatible CSV subset without altering stock TX/calibration parameters."""
        target = list(self.entries) if entries is None else list(entries)
        issues = self.validate(target)
        errors = [i for i in issues if i.severity == "error"]
        if errors:
            if strict:
                msgs = "; ".join(f"{e.channel_id}: {e.message}" for e in errors[:5])
                raise ValueError(f"Cannot export incompatible channels: {msgs}")
            bad_ids = {e.channel_id for e in errors if not e.channel_id.startswith("<")}
            target = [e for e in target if e.channel_id not in bad_ids]

        # Enforce stock per-group (100) and total (500) capacity limits even in non-strict mode.
        sorted_target = sorted(target, key=lambda e: (e.group_no, e.frequency_mhz, e.name))
        bounded_target: list[ChannelEntry] = []
        per_group_kept: dict[int, int] = {}
        for entry in sorted_target:
            if len(bounded_target) >= MAX_REGULAR_CHANNELS:
                break
            g_cnt = per_group_kept.get(entry.group_no, 0)
            if g_cnt >= MAX_CHANNELS_PER_GROUP:
                continue
            per_group_kept[entry.group_no] = g_cnt + 1
            bounded_target.append(entry)

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=COMPATIBLE_CSV_HEADERS, lineterminator="\n")
        writer.writeheader()
        group_slots: dict[int, int] = {}
        for entry in bounded_target:
            slot = group_slots.get(entry.group_no, 0)
            group_slots[entry.group_no] = slot + 1
            skip_val = "PSKIP" if entry.avoid == "permanent" else ("SKIP" if entry.avoid == "temporary" else "OFF")
            # Preserve stock TX fields strictly untouched (or safe RX-only defaults).
            tx = entry.stock_tx_fields
            writer.writerow(
                {
                    "Group No": f"{entry.group_no:02d}",
                    "Group Name": entry.group_name[:MAX_NAME_LEN],
                    "CH No": f"{slot:02d}",
                    "Name": entry.name[:MAX_NAME_LEN],
                    "Frequency": f"{entry.frequency_mhz:.6f}",
                    "DUP": tx.get("DUP", "OFF"),
                    "Offset": tx.get("Offset", "0.000000"),
                    "TS": _format_step_khz(entry.step_khz),
                    "Mode": entry.mode,
                    "SKIP": skip_val,
                    "TONE": tx.get("TONE", "OFF"),
                    "Repeater Tone": tx.get("Repeater Tone", "88.5Hz"),
                    "TSQL Frequency": f"{entry.ctcss_hz:.1f}Hz" if entry.ctcss_hz is not None else tx.get("TSQL Frequency", "88.5Hz"),
                    "Latitude": f"{entry.latitude:.6f}" if entry.latitude is not None else "",
                    "Longitude": f"{entry.longitude:.6f}" if entry.longitude is not None else "",
                }
            )
        return buf.getvalue()

    @classmethod
    def from_memory_csv(cls, csv_text: str) -> "ChannelBook":
        """Build a ChannelBook from a stock ID-52/CS-52 memory CSV preserving TX fields read-only."""
        _, records = parse_memory_csv(csv_text)
        entries: list[ChannelEntry] = []
        for idx, rec in enumerate(records):
            if rec.frequency_mhz is None:
                continue
            grp = int(rec.group_no) if rec.group_no.isdigit() else 0
            skip_upper = rec.skip.upper()
            avoid = "permanent" if skip_upper == "PSKIP" else ("temporary" if skip_upper == "SKIP" else "none")
            mode = rec.mode.upper() if rec.mode else "FM"
            cid = f"g{grp:02d}-{rec.ch_no or f'{idx:02d}'}-{rec.frequency_mhz:.4f}"
            tx_alias_map = {
                "DUP": {"dup", "duplex"},
                "Offset": {"offset", "offset(mhz)", "offset_mhz"},
                "TONE": {"tone", "tone type", "tone_type"},
                "Repeater Tone": {"repeater tone", "rtone", "rtone(hz)", "tx tone"},
                "TSQL Frequency": {"tsql frequency", "ctcss", "tsql", "ctcss(hz)", "rx tone"},
            }
            stock_tx: dict[str, str] = {}
            for raw_key, raw_val in rec.raw_fields.items():
                norm_key = re.sub(r"\s+", " ", raw_key.strip().lower())
                for canonical_key, aliases in tx_alias_map.items():
                    if norm_key in aliases and canonical_key not in stock_tx:
                        stock_tx[canonical_key] = raw_val.strip()
                        break
            category = "airband" if 108.0 <= rec.frequency_mhz < 137.0 else (
                "repeater" if rec.dup.upper() in ("DUP+", "DUP-") else "general"
            )
            entries.append(
                ChannelEntry(
                    channel_id=cid,
                    name=rec.name or f"{rec.frequency_mhz:.3f}",
                    frequency_mhz=rec.frequency_mhz,
                    mode=mode,
                    step_khz=_parse_step_khz(rec.ts),
                    group_no=grp,
                    group_name=rec.group_name or f"Group {grp:02d}",
                    category=category,
                    avoid=avoid,
                    ctcss_hz=rec.ctcss_hz,
                    latitude=rec.latitude,
                    longitude=rec.longitude,
                    stock_tx_fields=stock_tx,
                )
            )
        return cls(entries=entries)

    def to_json(self) -> str:
        payload = {
            "entries": [
                {
                    "channel_id": e.channel_id,
                    "name": e.name,
                    "frequency_mhz": e.frequency_mhz,
                    "mode": e.mode,
                    "step_khz": e.step_khz,
                    "group_no": e.group_no,
                    "group_name": e.group_name,
                    "category": e.category,
                    "tags": list(e.tags),
                    "favorite": e.favorite,
                    "avoid": e.avoid,
                    "ctcss_hz": e.ctcss_hz,
                    "latitude": e.latitude,
                    "longitude": e.longitude,
                    "notes": e.notes,
                    "stock_tx_fields": e.stock_tx_fields,
                }
                for e in self._entries.values()
            ],
            "profiles": [
                {
                    "name": p.name,
                    "description": p.description,
                    "include_categories": list(p.include_categories),
                    "include_tags": list(p.include_tags),
                    "include_groups": list(p.include_groups),
                    "favorites_only": p.favorites_only,
                    "exclude_avoid": list(p.exclude_avoid),
                }
                for p in self._profiles.values()
            ],
        }
        return json.dumps(payload, indent=2, sort_keys=True) + "\n"

    @classmethod
    def from_json(cls, text: str) -> "ChannelBook":
        data = json.loads(text)
        entries = [
            ChannelEntry(
                channel_id=item["channel_id"],
                name=item["name"],
                frequency_mhz=float(item["frequency_mhz"]),
                mode=item["mode"],
                step_khz=float(item.get("step_khz", 12.5)),
                group_no=int(item.get("group_no", 0)),
                group_name=item.get("group_name", "General"),
                category=item.get("category", "general"),
                tags=tuple(item.get("tags", ())),
                favorite=bool(item.get("favorite", False)),
                avoid=item.get("avoid", "none"),
                ctcss_hz=item.get("ctcss_hz"),
                latitude=item.get("latitude"),
                longitude=item.get("longitude"),
                notes=item.get("notes", ""),
                stock_tx_fields=dict(item.get("stock_tx_fields", {})),
            )
            for item in data.get("entries", [])
        ]
        profiles = [
            ChannelProfile(
                name=p["name"],
                description=p.get("description", ""),
                include_categories=tuple(p.get("include_categories", ())),
                include_tags=tuple(p.get("include_tags", ())),
                include_groups=tuple(int(g) for g in p.get("include_groups", ())),
                favorites_only=bool(p.get("favorites_only", False)),
                exclude_avoid=tuple(p.get("exclude_avoid", ("temporary", "permanent"))),
            )
            for p in data.get("profiles", [])
        ]
        return cls(entries=entries, profiles=profiles)


def plan_channels_by_location(
    book: ChannelBook,
    *,
    origin_lat: float | None = None,
    origin_lon: float | None = None,
    gps_fixes: Sequence[GpsFix] = (),
    radius_km: float = 50.0,
    include_avoid: bool = False,
) -> LocationPlanResult:
    """ST-04: Filter and deduplicate a local ChannelBook by radius from manual or GPS coordinates.

    Strictly offline: previews memory usage and suggests a profile without retuning or writing to radio.
    """
    if not math.isfinite(radius_km) or radius_km <= 0.0:
        raise ValueError(f"radius_km must be > 0, got {radius_km!r}")
    if (origin_lat is None) != (origin_lon is None):
        raise ValueError("Both origin_lat and origin_lon must be provided together")

    if origin_lat is not None and origin_lon is not None:
        validate_coordinates(origin_lat, origin_lon)
        lat0, lon0 = float(origin_lat), float(origin_lon)
        source = "manual"
    elif gps_fixes:
        valid = [f for f in gps_fixes if f.checksum_valid]
        if not valid:
            raise ValueError("No valid GPS fixes available for location planning")
        latest = valid[-1]
        validate_coordinates(latest.latitude, latest.longitude)
        lat0, lon0 = latest.latitude, latest.longitude
        source = "gps_log"
    else:
        raise ValueError("Provide either manual (origin_lat, origin_lon) or imported gps_fixes")

    candidates: list[tuple[ChannelEntry, float]] = []
    skipped_without_coords = 0
    for entry in book.entries:
        if not include_avoid and entry.avoid != "none":
            continue
        if entry.latitude is None or entry.longitude is None:
            skipped_without_coords += 1
            continue
        validate_coordinates(entry.latitude, entry.longitude)
        dist = round(haversine_km(lat0, lon0, entry.latitude, entry.longitude), 3)
        if dist <= radius_km:
            candidates.append((entry, dist))

    # Sort nearest-first, then deduplicate by (rounded frequency, mode) keeping nearest entry.
    candidates.sort(key=lambda pair: (pair[1], pair[0].frequency_mhz, pair[0].channel_id))
    seen_keys: set[tuple[int, str]] = set()
    matched: list[tuple[ChannelEntry, float]] = []
    dedup_count = 0
    for entry, dist in candidates:
        key = (round(entry.frequency_mhz * 10000), entry.mode.upper())
        if key in seen_keys:
            dedup_count += 1
            continue
        seen_keys.add(key)
        matched.append((entry, dist))

    per_group: dict[str, int] = {}
    cat_counts: dict[str, int] = {}
    for entry, _ in matched:
        gk = f"{entry.group_no:02d}"
        per_group[gk] = per_group.get(gk, 0) + 1
        cat_counts[entry.category] = cat_counts.get(entry.category, 0) + 1

    dominant_cat = max(cat_counts.items(), key=lambda kv: kv[1])[0] if cat_counts else "empty"
    suggested_profile = f"nearby-{dominant_cat}-{int(round(radius_km))}km"
    fits = len(matched) <= MAX_REGULAR_CHANNELS and all(c <= MAX_CHANNELS_PER_GROUP for c in per_group.values())
    usage = {
        "used_slots": len(matched),
        "max_slots": MAX_REGULAR_CHANNELS,
        "remaining_slots": max(0, MAX_REGULAR_CHANNELS - len(matched)),
        "per_group_counts": per_group,
        "fits_stock_memory": fits,
    }
    return LocationPlanResult(
        origin_lat=lat0,
        origin_lon=lon0,
        radius_km=float(radius_km),
        origin_source=source,
        matched_channels=tuple(matched),
        skipped_without_coords=skipped_without_coords,
        deduplicated_count=dedup_count,
        suggested_profile_name=suggested_profile,
        memory_usage=usage,
        writes_to_radio=False,
    )
