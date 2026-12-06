"""ST-01: Stock capability inventory and read-only parsers for original ID-52A/E exports.

Covers owner-exported local microSD files without requiring live firmware edits:
- QSO / RX Log CSV (ID-52/QsoLog, ID-52/RxLog) with lossless unknown-column preservation.
- Memory / Repeater CSV (ID-52/Csv, CS-52 compatible) with lossless round-trip support.
- NMEA-0183 GPS logs (ID-52/Gps) with strict *XX XOR checksum validation ($GPGGA/$GNGGA/$GPRMC/$GNRMC).
- Stock VoiceRec WAV recordings (ID-52/VoiceRec) via stdlib RIFF/WAVE header inspection,
  explicitly surfacing missing frequency metadata instead of fabricating it.

All operations are strictly offline and read-only on original owner exports.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
import io
from pathlib import Path
import re
from typing import Sequence
import wave

STOCK_SD_PATHS = {
    "rx_log": "ID-52/RxLog",
    "qso_log": "ID-52/QsoLog",
    "voice_rec": "ID-52/VoiceRec",
    "voice_tx": "ID-52/Voice",
    "gps_log": "ID-52/Gps",
    "memory_csv": "ID-52/Csv",
    "settings_icf": "ID-52/Setting",
}

STOCK_CAPABILITY_INVENTORY = {
    "model_baseline": "Original Icom ID-52A / ID-52E (1.26 / 1.27; NOT ID-52 PLUS)",
    "sd_exports": {
        "qso_log_csv": {
            "sd_path": STOCK_SD_PATHS["qso_log"],
            "confirmed_by": "ID-52A/E Advanced Manual & component1.bin 0x647b3",
            "expected_fields": ["Date/Time", "Freq", "Mode", "Callsign", "Rx/Tx", "Signal/Note"],
            "unknown_field_policy": "preserved verbatim in extra_fields and raw_fields",
        },
        "rx_log_csv": {
            "sd_path": STOCK_SD_PATHS["rx_log"],
            "confirmed_by": "ID-52A/E Advanced Manual & component1.bin 0x647a4",
            "expected_fields": ["Date/Time", "Freq", "Mode", "Callsign/RPT", "Message"],
            "unknown_field_policy": "preserved verbatim in extra_fields and raw_fields",
        },
        "voice_rec_wav": {
            "sd_path": STOCK_SD_PATHS["voice_rec"],
            "confirmed_by": "ID-52A/E Advanced Manual & component1.bin 0x647f8 / 0x647e4",
            "metadata_limitation": (
                "Stock VoiceRec PCM WAV headers + YYYYMMDD_HHMMSS.wav filenames do NOT embed "
                "tuned frequency or mode metadata; frequency must remain unknown unless "
                "corroborated by a timestamp-matched log entry."
            ),
        },
        "gps_nmea_log": {
            "sd_path": STOCK_SD_PATHS["gps_log"],
            "confirmed_by": "ID-52A/E Advanced Manual GPS Logger (NMEA-0183)",
            "supported_sentences": ["GPGGA", "GNGGA", "GPRMC", "GNRMC"],
            "unparsed_sentence_policy": "preserved in unparsed_lines; bad checksums rejected",
        },
        "memory_repeater_csv": {
            "sd_path": STOCK_SD_PATHS["memory_csv"],
            "confirmed_by": "ID-52A/E CS-52 / microSD CSV export & component1.bin 0x647c3",
            "tx_safety_policy": "TX/offset/calibration fields preserved untouched or left empty; never altered",
        },
    },
}

_WAV_TS_RE = re.compile(r"(\d{4})(\d{2})(\d{2})[_-](\d{2})(\d{2})(\d{2})")
_FREQ_NUM_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(?:MHz)?\s*$", re.IGNORECASE)
_TONE_NUM_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*(?:Hz)?\s*$", re.IGNORECASE)

_KNOWN_LOG_HEADER_ALIASES = {
    "timestamp": {"datetime", "date/time", "timestamp", "time_utc", "utc", "date_time"},
    "date": {"date"},
    "time": {"time"},
    "frequency_mhz": {"freq", "frequency", "frequency(mhz)", "freq(mhz)", "rx freq", "frequency_mhz"},
    "mode": {"mode", "rx mode"},
    "receiver": {"band", "vfo", "receiver", "rx band"},
    "duration_s": {"duration", "duration(s)", "duration_s", "dur", "sec"},
    "tone_hz": {"tone", "ctcss", "rtone", "tone(hz)", "tone_hz", "rx tone"},
    "signal_report": {"s-meter", "smeter", "signal", "rst", "rssi", "level"},
    "channel_name": {"name", "ch name", "channel", "channel_name", "memory name"},
    "caller": {"caller", "from", "my call", "rx call", "callsign", "caller callsign"},
    "called": {"called", "to", "your call", "ur call", "rpt1", "called callsign"},
    "latitude": {"lat", "latitude"},
    "longitude": {"lon", "lng", "longitude"},
    "status": {"status", "session_status"},
}

_KNOWN_MEMORY_HEADER_ALIASES = {
    "group_no": {"group no", "group_no", "grp no", "bank"},
    "group_name": {"group name", "group_name", "bank name"},
    "ch_no": {"ch no", "ch_no", "channel", "channel no", "slot"},
    "name": {"name", "ch name", "channel name"},
    "frequency_mhz": {"frequency", "freq", "frequency(mhz)", "rx freq", "frequency_mhz"},
    "dup": {"dup", "duplex"},
    "offset_mhz": {"offset", "offset(mhz)", "offset_mhz"},
    "ts": {"ts", "step", "tuning step", "ts(khz)"},
    "mode": {"mode"},
    "skip": {"skip", "scan skip"},
    "tone_type": {"tone", "tone type", "tone_type"},
    "rtone_hz": {"repeater tone", "rtone", "rtone(hz)", "tx tone"},
    "ctcss_hz": {"tsql frequency", "ctcss", "tsql", "ctcss(hz)", "rx tone"},
    "dtcs_code": {"dtcs code", "dtcs"},
    "dtcs_polarity": {"dtcs polarity", "dtcs pol"},
    "dv_sql": {"dv sql"},
    "dv_csql_code": {"dv csql code"},
    "your_call": {"your call sign", "your call", "ur call"},
    "rpt1_call": {"rpt1 call sign", "rpt1"},
    "rpt2_call": {"rpt2 call sign", "rpt2"},
    "latitude": {"latitude", "lat"},
    "longitude": {"longitude", "lon", "lng"},
}


def _norm_header(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


def read_csv_text_strict(path: Path | str, encoding: str = "auto") -> tuple[str, str]:
    """Read a CSV file without silent ``errors='replace'`` corruption.

    When ``encoding == 'auto'``, tries ``utf-8-sig`` first and then ``cp932``
    (Windows Shift-JIS, the native encoding of Icom CS-52 Japanese/international
    CSV exports). Raises ``ValueError`` if decoding fails cleanly so non-UTF-8
    channel names are never silently turned into ``\\ufffd`` replacement glyphs.
    """
    raw = Path(path).read_bytes()
    if encoding == "auto":
        candidates = ("utf-8-sig", "cp932")
    else:
        candidates = (encoding,)
    last_error: Exception | None = None
    for codec in candidates:
        try:
            text = raw.decode(codec, errors="strict")
            if "\ufffd" in text:
                raise ValueError(f"{path}: decoded text contains U+FFFD replacement character under {codec}")
            return text, codec
        except (UnicodeDecodeError, LookupError) as exc:
            last_error = exc
    raise ValueError(
        f"Cannot decode CSV {path} cleanly using {encoding!r} "
        f"(tried {', '.join(candidates)}): {last_error}. Pass --encoding explicitly."
    )


def _parse_float_opt(raw: str | None, pattern: re.Pattern[str] | None = None) -> float | None:
    if raw is None:
        return None
    val = raw.strip()
    if not val or val in ("-", "--", "OFF", "NONE", "N/A"):
        return None
    if pattern is not None:
        m = pattern.match(val)
        if not m:
            return None
        val = m.group(1)
    try:
        return float(val)
    except ValueError:
        return None


def _normalize_timestamp(date_part: str | None, time_part: str | None, combined: str | None) -> str | None:
    raw = (combined or "").strip()
    if not raw and date_part and time_part:
        raw = f"{date_part.strip()} {time_part.strip()}"
    elif not raw and date_part:
        raw = date_part.strip()
    if not raw:
        return None
    # Normalize common Icom YYYY/MM/DD HH:MM:SS or YYYY-MM-DD HH:MM:SS to ISO-8601
    m = re.match(
        r"^(\d{4})[-/](\d{2})[-/](\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?(Z)?$",
        raw,
    )
    if m:
        sec = m.group(6) or "00"
        z = m.group(7) or ""
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}T{m.group(4)}:{m.group(5)}:{sec}{z}"
    return raw


@dataclass(frozen=True)
class LogEntry:
    """Normalized read-only QSO or RX log row preserving all original and unknown fields."""

    source_kind: str
    timestamp_iso: str | None
    frequency_mhz: float | None
    mode: str | None
    receiver: str | None = None
    duration_s: float | None = None
    tone_hz: float | None = None
    signal_report: str | None = None
    channel_name: str | None = None
    caller: str | None = None
    called: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    incomplete: bool = False
    incomplete_reason: str | None = None
    raw_fields: dict[str, str] = field(default_factory=dict)
    extra_fields: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class MemoryRecord:
    """Stock ID-52A/E memory/repeater CSV row with lossless preservation of unknown fields."""

    group_no: str
    group_name: str
    ch_no: str
    name: str
    frequency_mhz: float | None
    dup: str = "OFF"
    offset_mhz: float | None = None
    ts: str = ""
    mode: str = ""
    skip: str = "OFF"
    tone_type: str = "OFF"
    rtone_hz: float | None = None
    ctcss_hz: float | None = None
    dtcs_code: str = ""
    dtcs_polarity: str = ""
    dv_sql: str = ""
    dv_csql_code: str = ""
    your_call: str = ""
    rpt1_call: str = ""
    rpt2_call: str = ""
    latitude: float | None = None
    longitude: float | None = None
    raw_fields: dict[str, str] = field(default_factory=dict)
    extra_fields: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class GpsFix:
    """Validated NMEA-0183 GPS fix."""

    timestamp_iso: str | None
    latitude: float
    longitude: float
    altitude_m: float | None
    fix_quality: int | None
    satellites: int | None
    sentence_type: str
    checksum_valid: bool
    raw_sentence: str


@dataclass(frozen=True)
class NmeaParseResult:
    fixes: tuple[GpsFix, ...]
    unparsed_lines: tuple[str, ...]
    invalid_checksum_lines: tuple[str, ...]


@dataclass(frozen=True)
class WavRecordingInfo:
    """Read-only RIFF/WAVE metadata for a stock ID-52 VoiceRec clip."""

    path: str
    filename: str
    folder: str
    timestamp_iso: str | None
    sample_rate_hz: int
    channels: int
    sample_width_bytes: int
    frame_count: int
    duration_s: float
    size_bytes: int
    frequency_mhz: float | None = None
    has_frequency_metadata: bool = False
    metadata_note: str = (
        "Stock ID-52 VoiceRec WAV carries audio and filename timestamp only; "
        "frequency metadata is absent unless corroborated by a linked log."
    )


def parse_qso_log_csv(text: str, *, source_kind: str = "qso_log") -> tuple[list[str], list[LogEntry]]:
    """Parse an ID-52 QSO/RX log CSV while preserving all unknown columns verbatim."""
    if source_kind not in ("qso_log", "rx_log"):
        raise ValueError(f"Unsupported source_kind {source_kind!r}; expected 'qso_log' or 'rx_log'")
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    headers = list(reader.fieldnames or [])
    if not headers:
        return [], []

    header_to_canonical: dict[str, str] = {}
    for hdr in headers:
        norm = _norm_header(hdr)
        for canonical, aliases in _KNOWN_LOG_HEADER_ALIASES.items():
            if norm in aliases:
                header_to_canonical[hdr] = canonical
                break

    entries: list[LogEntry] = []
    for row in reader:
        if row is None or not any((v or "").strip() for v in row.values()):
            continue
        raw_fields = {h: (row.get(h) or "") for h in headers}
        canonical_vals: dict[str, str] = {}
        extra_fields: dict[str, str] = {}
        for h, v in raw_fields.items():
            target = header_to_canonical.get(h)
            if target is not None and target not in canonical_vals:
                canonical_vals[target] = v.strip()
            else:
                extra_fields[h] = v

        ts = _normalize_timestamp(
            canonical_vals.get("date"),
            canonical_vals.get("time"),
            canonical_vals.get("timestamp"),
        )
        freq = _parse_float_opt(canonical_vals.get("frequency_mhz"), _FREQ_NUM_RE)
        mode = canonical_vals.get("mode") or None
        receiver = canonical_vals.get("receiver") or None
        duration_s = _parse_float_opt(canonical_vals.get("duration_s"))
        tone_hz = _parse_float_opt(canonical_vals.get("tone_hz"), _TONE_NUM_RE)
        signal_report = canonical_vals.get("signal_report") or None
        channel_name = canonical_vals.get("channel_name") or None
        caller = canonical_vals.get("caller") or None
        called = canonical_vals.get("called") or None
        lat = _parse_float_opt(canonical_vals.get("latitude"))
        lon = _parse_float_opt(canonical_vals.get("longitude"))
        status = (canonical_vals.get("status") or "").lower()

        reasons: list[str] = []
        if ts is None:
            reasons.append("missing timestamp")
        if freq is None:
            reasons.append("missing frequency")
        if status in ("incomplete", "truncated", "aborted", "partial"):
            reasons.append(f"status={status}")
        incomplete = bool(reasons)
        entries.append(
            LogEntry(
                source_kind=source_kind,
                timestamp_iso=ts,
                frequency_mhz=freq,
                mode=mode,
                receiver=receiver,
                duration_s=duration_s,
                tone_hz=tone_hz,
                signal_report=signal_report,
                channel_name=channel_name,
                caller=caller,
                called=called,
                latitude=lat,
                longitude=lon,
                incomplete=incomplete,
                incomplete_reason="; ".join(reasons) if reasons else None,
                raw_fields=raw_fields,
                extra_fields=extra_fields,
            )
        )
    return headers, entries


def write_qso_log_csv(headers: Sequence[str], entries: Sequence[LogEntry]) -> str:
    """Write QSO/RX log entries losslessly preserving header order and unknown columns."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(headers), lineterminator="\n")
    writer.writeheader()
    for entry in entries:
        row = {h: entry.raw_fields.get(h, "") for h in headers}
        writer.writerow(row)
    return buf.getvalue()


def parse_memory_csv(text: str) -> tuple[list[str], list[MemoryRecord]]:
    """Parse stock ID-52A/E / CS-52 memory or repeater CSV preserving unknown columns."""
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    headers = list(reader.fieldnames or [])
    if not headers:
        return [], []

    header_to_canonical: dict[str, str] = {}
    for hdr in headers:
        norm = _norm_header(hdr)
        for canonical, aliases in _KNOWN_MEMORY_HEADER_ALIASES.items():
            if norm in aliases:
                header_to_canonical[hdr] = canonical
                break

    records: list[MemoryRecord] = []
    for row in reader:
        if row is None or not any((v or "").strip() for v in row.values()):
            continue
        raw_fields = {h: (row.get(h) or "") for h in headers}
        vals: dict[str, str] = {}
        extra: dict[str, str] = {}
        for h, v in raw_fields.items():
            target = header_to_canonical.get(h)
            if target is not None and target not in vals:
                vals[target] = v.strip()
            else:
                extra[h] = v

        records.append(
            MemoryRecord(
                group_no=vals.get("group_no", ""),
                group_name=vals.get("group_name", ""),
                ch_no=vals.get("ch_no", ""),
                name=vals.get("name", ""),
                frequency_mhz=_parse_float_opt(vals.get("frequency_mhz"), _FREQ_NUM_RE),
                dup=vals.get("dup", "OFF") or "OFF",
                offset_mhz=_parse_float_opt(vals.get("offset_mhz"), _FREQ_NUM_RE),
                ts=vals.get("ts", ""),
                mode=vals.get("mode", ""),
                skip=vals.get("skip", "OFF") or "OFF",
                tone_type=vals.get("tone_type", "OFF") or "OFF",
                rtone_hz=_parse_float_opt(vals.get("rtone_hz"), _TONE_NUM_RE),
                ctcss_hz=_parse_float_opt(vals.get("ctcss_hz"), _TONE_NUM_RE),
                dtcs_code=vals.get("dtcs_code", ""),
                dtcs_polarity=vals.get("dtcs_polarity", ""),
                dv_sql=vals.get("dv_sql", ""),
                dv_csql_code=vals.get("dv_csql_code", ""),
                your_call=vals.get("your_call", ""),
                rpt1_call=vals.get("rpt1_call", ""),
                rpt2_call=vals.get("rpt2_call", ""),
                latitude=_parse_float_opt(vals.get("latitude")),
                longitude=_parse_float_opt(vals.get("longitude")),
                raw_fields=raw_fields,
                extra_fields=extra,
            )
        )
    return headers, records


def write_memory_csv(headers: Sequence[str], records: Sequence[MemoryRecord]) -> str:
    """Losslessly write parsed MemoryRecord rows back to CSV with original columns intact."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(headers), lineterminator="\n")
    writer.writeheader()
    for rec in records:
        row = {h: rec.raw_fields.get(h, "") for h in headers}
        writer.writerow(row)
    return buf.getvalue()


def nmea_checksum(body: str) -> str:
    """Compute standard NMEA-0183 two-hex-digit XOR checksum over characters between $ and *."""
    csum = 0
    for ch in body:
        csum ^= ord(ch)
    return f"{csum:02X}"


def verify_nmea_sentence(line: str) -> bool:
    """Return True if an NMEA sentence starts with $ and matches its *XX XOR checksum."""
    s = line.strip()
    if not s.startswith("$") or "*" not in s:
        return False
    body, _, expected = s[1:].partition("*")
    if len(expected) < 2:
        return False
    return nmea_checksum(body) == expected[:2].upper()


def _nmea_degmin_to_decimal(raw_coord: str, hemi: str) -> float | None:
    if not raw_coord or not hemi:
        return None
    hemi = hemi.strip().upper()
    if hemi not in ("N", "S", "E", "W"):
        return None
    deg_digits = 2 if hemi in ("N", "S") else 3
    if len(raw_coord) < deg_digits + 2:
        return None
    try:
        deg = int(raw_coord[:deg_digits])
        minutes = float(raw_coord[deg_digits:])
    except ValueError:
        return None
    if not (0.0 <= minutes < 60.0):
        return None
    val = deg + minutes / 60.0
    if hemi in ("S", "W"):
        val = -val
    if hemi in ("N", "S") and not (-90.0 <= val <= 90.0):
        return None
    if hemi in ("E", "W") and not (-180.0 <= val <= 180.0):
        return None
    return round(val, 6)


def _format_nmea_timestamp(date_ddmmyy: str | None, time_hhmmss: str | None) -> str | None:
    if not time_hhmmss or len(time_hhmmss) < 6:
        return None
    hh, mm, ss = time_hhmmss[0:2], time_hhmmss[2:4], time_hhmmss[4:6]
    if date_ddmmyy and len(date_ddmmyy) == 6 and date_ddmmyy.isdigit():
        dd, mo, yy = date_ddmmyy[0:2], date_ddmmyy[2:4], date_ddmmyy[4:6]
        return f"20{yy}-{mo}-{dd}T{hh}:{mm}:{ss}Z"
    if date_ddmmyy and re.match(r"^\d{4}-\d{2}-\d{2}$", date_ddmmyy):
        return f"{date_ddmmyy}T{hh}:{mm}:{ss}Z"
    return f"{hh}:{mm}:{ss}Z"


def parse_nmea_log(text: str, *, default_date: str | None = None) -> NmeaParseResult:
    """Parse stock ID-52 NMEA-0183 GPS log sentences with strict checksum verification."""
    fixes: list[GpsFix] = []
    unparsed: list[str] = []
    invalid_checksum: list[str] = []
    last_date: str | None = default_date

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if not line.startswith("$"):
            unparsed.append(line)
            continue
        if not verify_nmea_sentence(line):
            invalid_checksum.append(line)
            continue

        body = line[1:].split("*", 1)[0]
        parts = body.split(",")
        talker_type = parts[0].upper()

        if talker_type in ("GPRMC", "GNRMC") and len(parts) >= 10:
            status = parts[2].upper()
            date_str = parts[9]
            if len(date_str) == 6 and date_str.isdigit():
                last_date = date_str
            if status != "A":
                unparsed.append(line)
                continue
            lat = _nmea_degmin_to_decimal(parts[3], parts[4])
            lon = _nmea_degmin_to_decimal(parts[5], parts[6])
            if lat is None or lon is None:
                unparsed.append(line)
                continue
            fixes.append(
                GpsFix(
                    timestamp_iso=_format_nmea_timestamp(date_str or last_date, parts[1]),
                    latitude=lat,
                    longitude=lon,
                    altitude_m=None,
                    fix_quality=1,
                    satellites=None,
                    sentence_type="RMC",
                    checksum_valid=True,
                    raw_sentence=line,
                )
            )
        elif talker_type in ("GPGGA", "GNGGA") and len(parts) >= 10:
            quality = int(parts[6]) if parts[6].isdigit() else 0
            if quality <= 0:
                unparsed.append(line)
                continue
            lat = _nmea_degmin_to_decimal(parts[2], parts[3])
            lon = _nmea_degmin_to_decimal(parts[4], parts[5])
            if lat is None or lon is None:
                unparsed.append(line)
                continue
            sats = int(parts[7]) if parts[7].isdigit() else None
            alt = _parse_float_opt(parts[9])
            fixes.append(
                GpsFix(
                    timestamp_iso=_format_nmea_timestamp(last_date, parts[1]),
                    latitude=lat,
                    longitude=lon,
                    altitude_m=alt,
                    fix_quality=quality,
                    satellites=sats,
                    sentence_type="GGA",
                    checksum_valid=True,
                    raw_sentence=line,
                )
            )
        else:
            unparsed.append(line)

    return NmeaParseResult(
        fixes=tuple(fixes),
        unparsed_lines=tuple(unparsed),
        invalid_checksum_lines=tuple(invalid_checksum),
    )


def write_nmea_log(result: NmeaParseResult) -> str:
    """Serialize validated fixes and preserved unparsed NMEA lines back to text."""
    lines = [fix.raw_sentence for fix in result.fixes]
    lines.extend(result.unparsed_lines)
    return "\n".join(lines) + ("\n" if lines else "")


def inspect_wav_file(path: Path) -> WavRecordingInfo:
    """Inspect a stock VoiceRec WAV file without modifying it."""
    path = Path(path)
    size_bytes = path.stat().st_size
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        nframes = wf.getnframes()
    duration_s = round(nframes / sr, 3) if sr > 0 else 0.0
    m = _WAV_TS_RE.search(path.name)
    ts_iso = (
        f"{m.group(1)}-{m.group(2)}-{m.group(3)}T{m.group(4)}:{m.group(5)}:{m.group(6)}"
        if m
        else None
    )
    return WavRecordingInfo(
        path=str(path),
        filename=path.name,
        folder=path.parent.name,
        timestamp_iso=ts_iso,
        sample_rate_hz=sr,
        channels=ch,
        sample_width_bytes=sw,
        frame_count=nframes,
        duration_s=duration_s,
        size_bytes=size_bytes,
        frequency_mhz=None,
        has_frequency_metadata=False,
    )


def scan_wav_recordings(root: Path) -> list[WavRecordingInfo]:
    """Recursively scan a local VoiceRec folder for valid PCM WAV recordings."""
    root = Path(root)
    if not root.exists():
        return []
    found: list[WavRecordingInfo] = []
    for wav_path in sorted(root.rglob("*.wav")):
        if not wav_path.is_file():
            continue
        try:
            found.append(inspect_wav_file(wav_path))
        except (wave.Error, OSError):
            continue
    return found


def inspect_sd_directory(root: Path) -> dict:
    """Produce a read-only inventory report of an owner-copied local ID-52 microSD directory."""
    root = Path(root)
    qso_entries = 0
    rx_entries = 0
    memory_rows = 0
    gps_fixes = 0
    gps_invalid_checksum = 0
    wav_files: list[WavRecordingInfo] = []

    for csv_path in sorted(root.rglob("*.csv")):
        rel_lower = csv_path.relative_to(root).as_posix().lower()
        text, _ = read_csv_text_strict(csv_path, encoding="auto")
        if "qsolog" in rel_lower:
            _, rows = parse_qso_log_csv(text, source_kind="qso_log")
            qso_entries += len(rows)
        elif "rxlog" in rel_lower:
            _, rows = parse_qso_log_csv(text, source_kind="rx_log")
            rx_entries += len(rows)
        else:
            _, rows = parse_memory_csv(text)
            memory_rows += len(rows)

    for log_path in sorted(list(root.rglob("*.log")) + list(root.rglob("*.nmea"))):
        res = parse_nmea_log(log_path.read_text(encoding="utf-8", errors="replace"))
        gps_fixes += len(res.fixes)
        gps_invalid_checksum += len(res.invalid_checksum_lines)

    wav_files = scan_wav_recordings(root)
    return {
        "root": str(root),
        "qso_log_entries": qso_entries,
        "rx_log_entries": rx_entries,
        "memory_csv_rows": memory_rows,
        "gps_valid_fixes": gps_fixes,
        "gps_invalid_checksum_lines": gps_invalid_checksum,
        "wav_recordings": len(wav_files),
        "wav_with_frequency_metadata": sum(1 for w in wav_files if w.has_frequency_metadata),
        "capability_inventory": STOCK_CAPABILITY_INVENTORY,
    }


def build_synthetic_qso_log_csv() -> str:
    """Return a deterministic synthetic ID-52 QSO/RX log CSV fixture with an unknown extra column."""
    return (
        "Date/Time,Band,Freq(MHz),Mode,Duration(s),Tone(Hz),S-Meter,Channel,Caller,Called,CustomVendorTag\n"
        "2026/12/06 10:15:00,A,145.500,FM,18,88.5,S9,VHF CALL,R2ABC,CQ,tag-alpha\n"
        "2026/12/06 10:17:30,A,118.100,AM,11,,S7,TOWER,,,tag-air\n"
        "2026/12/06 10:20:05,B,433.500,FM,34,123.0,S8,UHF CALL,R2XYZ,CQ,tag-uhf\n"
        "2026/12/06 10:24:00,A,145.725,DV,42,,S9,LOCAL RPT,R2ABC,CQCQCQ,tag-dv\n"
        "2026/12/06 10:28:10,A,438.200,FM,9,,,UNKNOWN,,,tag-disc\n"
        ",A,145.500,FM,5,,,,R2INC,,tag-missing-ts\n"
    )


def build_synthetic_memory_csv() -> str:
    """Return a deterministic synthetic CS-52-compatible memory CSV fixture."""
    return (
        "Group No,Group Name,CH No,Name,Frequency,DUP,Offset,TS,Mode,SKIP,TONE,Repeater Tone,TSQL Frequency,Latitude,Longitude,VendorExtra\n"
        "00,Local VHF,00,VHF CALL,145.500000,OFF,0.000000,12.5kHz,FM,OFF,OFF,88.5Hz,88.5Hz,55.755800,37.617300,keep-1\n"
        "00,Local VHF,01,LOCAL RPT,145.725000,DUP-,0.600000,12.5kHz,DV,OFF,OFF,88.5Hz,88.5Hz,55.751000,37.620000,keep-2\n"
        "01,Airband,00,TOWER,118.100000,OFF,0.000000,8.33kHz,AM,OFF,OFF,88.5Hz,88.5Hz,55.972600,37.414600,keep-3\n"
        "02,Local UHF,00,UHF CALL,433.500000,OFF,0.000000,12.5kHz,FM,OFF,TONE,123.0Hz,123.0Hz,55.760000,37.610000,keep-4\n"
    )


def build_synthetic_nmea_log() -> str:
    """Return a deterministic synthetic ID-52 NMEA-0183 GPS log fixture."""
    bodies = [
        "GPRMC,101500.00,A,5545.3480,N,03737.0380,E,0.0,0.0,061226,,,A",
        "GPGGA,101500.00,5545.3480,N,03737.0380,E,1,08,0.9,156.2,M,14.5,M,,",
        "GPRMC,102005.00,A,5545.6000,N,03736.6000,E,1.2,45.0,061226,,,A",
        "GPGSA,A,3,02,05,12,15,20,24,25,29,,,,,1.8,0.9,1.5",
    ]
    lines = [f"${b}*{nmea_checksum(b)}" for b in bodies]
    lines.append("$GPRMC,102500.00,A,5545.6000,N,03736.6000,E,0.0,0.0,061226,,,A*00")
    return "\n".join(lines) + "\n"
