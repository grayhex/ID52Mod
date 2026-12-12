"""Beta 8 (#68 / #64): Order-preserving ID-52 Repeater List CSV import & merge.

Designed strictly for the original Icom ID-52A / ID-52E stock Repeater List limits:
- Up to 2,500 repeater entries across up to 50 groups (1..50).
- Preserves user row ordering, SKIP flags, RPT1/RPT2/gateway callsigns, and carried columns.
- Appends new upstream entries deterministically without modifying original input files.
- Refuses silent truncation on capacity overflow and surfaces conflicts/ambiguities explicitly.
"""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import io
from pathlib import Path
from typing import Sequence

from id52mod.companion_io import read_csv_text_strict

MAX_REPEATER_ENTRIES = 2500
MAX_REPEATER_GROUPS = 50

STANDARD_REPEATER_HEADERS: tuple[str, ...] = (
    "Group No",
    "Group Name",
    "Name",
    "Sub Name",
    "Repeater Call Sign",
    "Gateway Call Sign",
    "Frequency",
    "Dup",
    "Offset",
    "Mode",
    "TONE",
    "Repeater Tone",
    "RPT1USE",
    "Position",
    "Latitude",
    "Longitude",
    "UTC Offset",
    "SKIP",
)

# Normalized header aliases accepted across Icom CS-52 / D-STAR / RepeaterBook CSV exports.
_CALLSIGN_COLS = ("Repeater Call Sign", "Call Sign", "RPT1", "Callsign")
_GATEWAY_COLS = ("Gateway Call Sign", "Gateway", "RPT2")
_FREQ_COLS = ("Frequency", "RX Frequency", "Freq")
_MODE_COLS = ("Mode",)
_GROUP_NO_COLS = ("Group No", "Group")
_GROUP_NAME_COLS = ("Group Name",)
_NAME_COLS = ("Name", "Repeater Name")
_SKIP_COLS = ("SKIP", "Skip")

# Columns whose user-edited values MUST be preserved on matched rows.
_USER_PRESERVED_COLS = frozenset({
    "Group No",
    "Group Name",
    "SKIP",
    "Skip",
    "Gateway Call Sign",
    "Gateway",
    "RPT2",
    "RPT1USE",
    "RPT1 Use",
})


def _first_present(headers: Sequence[str], candidates: Sequence[str]) -> str | None:
    lower_map = {h.strip().lower(): h for h in headers}
    for cand in candidates:
        hit = lower_map.get(cand.lower())
        if hit is not None:
            return hit
    return None


def _norm_callsign(raw: str) -> str:
    return " ".join((raw or "").strip().upper().split())


def _norm_mode(raw: str) -> str:
    val = (raw or "").strip().upper()
    if val in ("FMN", "FM-N", "NFM"):
        return "FM-N"
    if val in ("AMN", "AM-N"):
        return "AM-N"
    return val or "DV"


def _norm_freq_mhz(raw: str) -> str:
    text = (raw or "").strip().replace(",", ".")
    if not text:
        return ""
    try:
        val = float(text)
    except ValueError:
        return text.upper()
    return f"{val:.6f}"


def _norm_group_no(raw: str) -> str:
    text = (raw or "").strip()
    if not text:
        return ""
    try:
        return str(int(text))
    except ValueError:
        return text


@dataclass(frozen=True)
class RepeaterRowKey:
    callsign: str
    freq_mhz: str
    mode: str

    def as_str(self) -> str:
        return f"{self.callsign}|{self.freq_mhz}|{self.mode}"


@dataclass(frozen=True)
class MergeConflict:
    key: str
    field: str
    user_value: str
    upstream_value: str
    resolution: str


@dataclass(frozen=True)
class AmbiguousMatch:
    key: str
    user_indices: tuple[int, ...]
    upstream_index: int
    reason: str


@dataclass(frozen=True)
class RepeaterMergeReport:
    user_count: int
    upstream_count: int
    matched_count: int
    added_count: int
    skipped_duplicate_upstream: int
    conflicts: tuple[MergeConflict, ...]
    ambiguous: tuple[AmbiguousMatch, ...]
    capacity_errors: tuple[str, ...]
    final_count: int
    final_group_count: int
    headers: tuple[str, ...]
    user_encoding: str = "text"
    upstream_encoding: str = "text"

    @property
    def ok(self) -> bool:
        return not self.capacity_errors

    def to_dict(self) -> dict:
        data = asdict(self)
        data["ok"] = self.ok
        return data


def _parse_repeater_csv(text: str, *, label: str) -> tuple[list[str], list[dict[str, str]]]:
    cleaned = text.lstrip("\ufeff")
    if not cleaned.strip():
        raise ValueError(f"{label} CSV is empty")
    reader = csv.DictReader(io.StringIO(cleaned))
    if not reader.fieldnames:
        raise ValueError(f"{label} CSV is missing header row")
    headers = [h.strip() for h in reader.fieldnames if h is not None]
    if _first_present(headers, _CALLSIGN_COLS) is None:
        raise ValueError(f"{label} CSV is missing a callsign column ({', '.join(_CALLSIGN_COLS)})")
    if _first_present(headers, _FREQ_COLS) is None:
        raise ValueError(f"{label} CSV is missing a frequency column ({', '.join(_FREQ_COLS)})")
    rows: list[dict[str, str]] = []
    for raw_row in reader:
        if raw_row is None:
            continue
        row = {
            (k.strip() if k is not None else ""): (v.strip() if isinstance(v, str) else "")
            for k, v in raw_row.items()
            if k is not None
        }
        if not any(row.values()):
            continue
        rows.append(row)
    return headers, rows


def _row_key(row: dict[str, str], headers: Sequence[str]) -> RepeaterRowKey:
    c_col = _first_present(headers, _CALLSIGN_COLS)
    f_col = _first_present(headers, _FREQ_COLS)
    m_col = _first_present(headers, _MODE_COLS)
    return RepeaterRowKey(
        callsign=_norm_callsign(row.get(c_col, "") if c_col else ""),
        freq_mhz=_norm_freq_mhz(row.get(f_col, "") if f_col else ""),
        mode=_norm_mode(row.get(m_col, "") if m_col else ""),
    )


def _row_group(row: dict[str, str], headers: Sequence[str]) -> tuple[str, str]:
    gno_col = _first_present(headers, _GROUP_NO_COLS)
    gname_col = _first_present(headers, _GROUP_NAME_COLS)
    return (
        _norm_group_no(row.get(gno_col, "") if gno_col else ""),
        (row.get(gname_col, "") if gname_col else "").strip().lower(),
    )


def merge_repeater_csv_texts(
    user_csv_text: str,
    upstream_csv_text: str,
    *,
    max_entries: int = MAX_REPEATER_ENTRIES,
    max_groups: int = MAX_REPEATER_GROUPS,
    update_metadata_from_upstream: bool = True,
    user_encoding: str = "text",
    upstream_encoding: str = "text",
) -> tuple[str, RepeaterMergeReport]:
    """Merge upstream Repeater List CSV into a user Repeater List CSV preserving user order & fields.

    Returns ``(merged_csv_text, RepeaterMergeReport)``.
    Raises ``ValueError`` if input CSVs are malformed. Capacity breaches are reported in
    ``report.capacity_errors`` and raise ``ValueError`` only when caller uses strict mode;
    here we return the preview report AND raise only on write if capacity errors exist.
    """
    u_headers, u_rows = _parse_repeater_csv(user_csv_text, label="User repeater")
    up_headers, up_rows = _parse_repeater_csv(upstream_csv_text, label="Upstream repeater")

    # Preserve user column order first, then carry any additional upstream columns deterministically.
    merged_headers: list[str] = list(u_headers)
    seen_hdr_lower = {h.lower() for h in merged_headers}
    up_to_merged: dict[str, str] = {}
    for uh in up_headers:
        ul = uh.lower()
        match = next((h for h in merged_headers if h.lower() == ul), None)
        if match is not None:
            up_to_merged[uh] = match
        else:
            merged_headers.append(uh)
            seen_hdr_lower.add(ul)
            up_to_merged[uh] = uh

    # Copy user rows verbatim in original order (never mutate user input).
    merged_rows: list[dict[str, str]] = [
        {h: row.get(h, "") for h in merged_headers} for row in u_rows
    ]

    # Index user rows by primary key (callsign, freq, mode).
    user_index: dict[RepeaterRowKey, list[int]] = {}
    for idx, row in enumerate(merged_rows):
        key = _row_key(row, merged_headers)
        user_index.setdefault(key, []).append(idx)

    # Track seen upstream keys to prevent duplicate upstream additions.
    seen_upstream_keys: set[tuple[RepeaterRowKey, str, str]] = set()
    matched_count = 0
    added_count = 0
    skipped_dup_upstream = 0
    conflicts: list[MergeConflict] = []
    ambiguous: list[AmbiguousMatch] = []

    gw_col = _first_present(merged_headers, _GATEWAY_COLS)
    skip_col = _first_present(merged_headers, _SKIP_COLS)
    name_col = _first_present(merged_headers, _NAME_COLS)

    for up_idx, raw_up in enumerate(up_rows):
        up_row = {up_to_merged[k]: v for k, v in raw_up.items() if k in up_to_merged}
        key = _row_key(up_row, merged_headers)
        up_gno, up_gname = _row_group(up_row, merged_headers)
        dedup_sig = (key, up_gno, up_gname)
        if dedup_sig in seen_upstream_keys:
            skipped_dup_upstream += 1
            continue
        seen_upstream_keys.add(dedup_sig)

        candidates = user_index.get(key, [])
        target_idx: int | None = None
        if len(candidates) == 1:
            target_idx = candidates[0]
        elif len(candidates) > 1:
            # Disambiguate using group number or group name context.
            exact_grp = [
                i for i in candidates
                if _row_group(merged_rows[i], merged_headers) == (up_gno, up_gname)
            ]
            if len(exact_grp) == 1:
                target_idx = exact_grp[0]
            else:
                gno_only = [
                    i for i in candidates
                    if up_gno and _row_group(merged_rows[i], merged_headers)[0] == up_gno
                ]
                if len(gno_only) == 1:
                    target_idx = gno_only[0]
                else:
                    ambiguous.append(
                        AmbiguousMatch(
                            key=key.as_str(),
                            user_indices=tuple(candidates),
                            upstream_index=up_idx,
                            reason="multiple user rows share callsign/frequency/mode without unique group match",
                        )
                    )
                    continue

        if target_idx is not None:
            matched_count += 1
            dest = merged_rows[target_idx]
            for col in merged_headers:
                up_val = up_row.get(col, "")
                cur_val = dest.get(col, "")
                if not up_val or up_val == cur_val:
                    continue
                if col in _USER_PRESERVED_COLS or col == gw_col or col == skip_col:
                    if cur_val:
                        conflicts.append(
                            MergeConflict(
                                key=key.as_str(),
                                field=col,
                                user_value=cur_val,
                                upstream_value=up_val,
                                resolution="kept_user",
                            )
                        )
                    else:
                        # Fill empty user field only if gateway wasn't set
                        dest[col] = up_val
                else:
                    if cur_val:
                        if update_metadata_from_upstream and col != name_col:
                            conflicts.append(
                                MergeConflict(
                                    key=key.as_str(),
                                    field=col,
                                    user_value=cur_val,
                                    upstream_value=up_val,
                                    resolution="updated_from_upstream",
                                )
                            )
                            dest[col] = up_val
                        else:
                            conflicts.append(
                                MergeConflict(
                                    key=key.as_str(),
                                    field=col,
                                    user_value=cur_val,
                                    upstream_value=up_val,
                                    resolution="kept_user",
                                )
                            )
                    else:
                        dest[col] = up_val
        else:
            new_row = {h: up_row.get(h, "") for h in merged_headers}
            merged_rows.append(new_row)
            user_index.setdefault(key, []).append(len(merged_rows) - 1)
            added_count += 1

    # Enforce stock original ID-52A/E Repeater List capacity bounds (2,500 rows / 50 groups).
    capacity_errors: list[str] = []
    if len(merged_rows) > max_entries:
        capacity_errors.append(
            f"Merged repeater count {len(merged_rows)} exceeds ID-52 stock limit of {max_entries} entries (refusing silent truncation)"
        )

    distinct_groups: set[str] = set()
    invalid_group_nos: list[str] = []
    for row in merged_rows:
        gno, gname = _row_group(row, merged_headers)
        if gno:
            distinct_groups.add(gno)
            try:
                gint = int(gno)
                if not (1 <= gint <= max_groups):
                    invalid_group_nos.append(gno)
            except ValueError:
                invalid_group_nos.append(gno)
        elif gname:
            distinct_groups.add(f"name:{gname}")

    if len(distinct_groups) > max_groups:
        capacity_errors.append(
            f"Merged repeater group count {len(distinct_groups)} exceeds ID-52 stock limit of {max_groups} groups (refusing silent truncation)"
        )
    if invalid_group_nos:
        sample = ", ".join(sorted(set(invalid_group_nos))[:5])
        capacity_errors.append(
            f"Repeater Group No out of ID-52 stock range 1..{max_groups}: {sample}"
        )

    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=merged_headers,
        lineterminator="\r\n",
        extrasaction="ignore",
    )
    writer.writeheader()
    for row in merged_rows:
        writer.writerow(row)

    report = RepeaterMergeReport(
        user_count=len(u_rows),
        upstream_count=len(up_rows),
        matched_count=matched_count,
        added_count=added_count,
        skipped_duplicate_upstream=skipped_dup_upstream,
        conflicts=tuple(conflicts),
        ambiguous=tuple(ambiguous),
        capacity_errors=tuple(capacity_errors),
        final_count=len(merged_rows),
        final_group_count=len(distinct_groups),
        headers=tuple(merged_headers),
        user_encoding=user_encoding,
        upstream_encoding=upstream_encoding,
    )
    return buf.getvalue(), report


def merge_repeater_csv_files(
    user_csv_path: Path | str,
    upstream_csv_path: Path | str,
    *,
    out_csv_path: Path | str | None = None,
    encoding: str = "auto",
    max_entries: int = MAX_REPEATER_ENTRIES,
    max_groups: int = MAX_REPEATER_GROUPS,
) -> RepeaterMergeReport:
    """Read user & upstream repeater CSVs with strict encoding, merge, and optionally write output."""
    u_path = Path(user_csv_path)
    up_path = Path(upstream_csv_path)
    u_text, u_enc = read_csv_text_strict(u_path, encoding=encoding)
    up_text, up_enc = read_csv_text_strict(up_path, encoding=encoding)

    merged_text, report = merge_repeater_csv_texts(
        u_text,
        up_text,
        max_entries=max_entries,
        max_groups=max_groups,
        user_encoding=u_enc,
        upstream_encoding=up_enc,
    )
    if out_csv_path is not None:
        out_p = Path(out_csv_path)
        if out_p.resolve() in (u_path.resolve(), up_path.resolve()):
            raise ValueError("Output CSV path must be separate from original input CSV files")
        if not report.ok:
            raise ValueError("; ".join(report.capacity_errors))
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(merged_text, encoding="utf-8", newline="")
    return report
