"""Centralized ID52Mod release registry loader and schema validator (Issue #54)."""

from __future__ import annotations

import json
from pathlib import Path
import re

REGISTRY_SCHEMA = 1
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
VERSION_RE = re.compile(r"^[0-9]+\.[0-9]{2}$")
VALID_HARDWARE_STATUSES = frozenset({
    "untested",
    "simulated_only",
    "pending_hardware_test",
    "hardware_verified",
})


def default_registry_path() -> Path:
    return Path(__file__).resolve().parents[2] / "releases" / "registry.json"


def load_registry(path: Path | None = None) -> dict:
    """Load and strictly validate releases/registry.json."""
    reg_path = Path(path) if path is not None else default_registry_path()
    data = json.loads(reg_path.read_text(encoding="utf-8"))
    validate_registry(data)
    return data


def validate_registry(data: dict) -> None:
    if not isinstance(data, dict):
        raise ValueError("Release registry must be a JSON object")
    if data.get("schema") != REGISTRY_SCHEMA:
        raise ValueError(f"Unsupported registry schema: {data.get('schema')!r}")
    if data.get("project") != "ID52Mod":
        raise ValueError("Registry project must be 'ID52Mod'")

    sources = data.get("official_sources")
    if not isinstance(sources, dict) or not {"1.26", "1.27"} <= set(sources):
        raise ValueError("Registry must define official_sources for 1.26 and 1.27")
    for rel, src in sources.items():
        if not isinstance(src, dict):
            raise ValueError(f"official_sources[{rel!r}] must be an object")
        for field in ("dat_sha256", "component1_sha256", "component4_sha256"):
            val = src.get(field)
            if not isinstance(val, str) or not HEX64_RE.match(val):
                raise ValueError(f"official_sources[{rel!r}].{field} must be a 64-hex SHA-256")
        if rel != "1.27" and src.get("native_rx_supported"):
            raise ValueError(f"Native RX overlay is strictly limited to 1.27 (got {rel!r})")

    releases = data.get("releases")
    if not isinstance(releases, list) or not releases:
        raise ValueError("Registry must list at least one release")
    seen_ids: set[str] = set()
    seen_markers: set[tuple[str, str, str]] = set()
    for entry in releases:
        if not isinstance(entry, dict):
            raise ValueError("Release entry must be an object")
        rid = entry.get("id")
        if not isinstance(rid, str) or not rid or rid in seen_ids:
            raise ValueError(f"Duplicate or invalid release id: {rid!r}")
        seen_ids.add(rid)
        base_rel = entry.get("base_release")
        if base_rel not in sources:
            raise ValueError(f"Release {rid!r} references unknown base_release {base_rel!r}")
        if entry.get("native_beta4") and not sources[base_rel].get("native_rx_supported"):
            raise ValueError(f"Release {rid!r} enables native_beta4 on unsupported release {base_rel!r}")
        b0, b1 = entry.get("bank0_version"), entry.get("bank1_version")
        if not (isinstance(b0, str) and VERSION_RE.match(b0) and isinstance(b1, str) and VERSION_RE.match(b1)):
            raise ValueError(f"Release {rid!r} has invalid bank0/bank1 version markers: {b0!r}/{b1!r}")
        marker_key = (base_rel, b0, b1)
        if marker_key in seen_markers:
            raise ValueError(f"Duplicate Bank-0/Bank-1 marker pair {marker_key} in registry")
        seen_markers.add(marker_key)
        status = entry.get("hardware_status")
        if status not in VALID_HARDWARE_STATUSES:
            raise ValueError(f"Release {rid!r} has invalid hardware_status: {status!r}")
        mods = entry.get("modifications")
        if not isinstance(mods, list) or not mods or not all(isinstance(m, str) and m for m in mods):
            raise ValueError(f"Release {rid!r} must list non-empty modification descriptions")

    current = data.get("current_release")
    if current not in seen_ids:
        raise ValueError(f"current_release {current!r} not found in releases")


def get_release_entry(release_id: str | None = None, *, path: Path | None = None) -> tuple[dict, dict]:
    """Return (registry, release_entry) for release_id (or current_release if omitted)."""
    reg = load_registry(path)
    target_id = release_id or reg["current_release"]
    for entry in reg["releases"]:
        if entry["id"] == target_id or entry["label"] == target_id:
            return reg, entry
    raise ValueError(f"Unknown release {target_id!r} in registry")
