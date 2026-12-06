"""SC-02: Bounded RF Event Log & Conventional Discovery offline prototype.

Designed around traced original ID-52A/E 1.26/1.27 primitives and clean-room scanner concepts
inspired by IC-R15 Auto MW Scan without copying proprietary code:
- Fixed 32-byte binary record layout (`RF_EVENT_RECORD_BYTES = 32`) in a static ring buffer
  (zero dynamic heap allocation; predictable RAM footprint).
- Reuses traced stock S-meter relative byte decoding (0..14 uncalibrated units, squelch flag)
  and stock SD logger boundaries (`C:\\ID-52\\RxLog` / `C:\\ID-52\\QsoLog`).
- Hysteresis, minimum-duration glitch filtering, and reopen-gap deduplication prevent log spam.
- Safe SD failure handling (absent/full/write-error) never blocks live receive or audio.
- Offline known-vs-unknown Discovery summary against `ChannelBook` + export to `LogEntry`.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
import struct
from typing import Sequence

from id52mod.channelbook import ChannelBook
from id52mod.companion_io import LogEntry
from id52mod.smeter_pro import decode_smeter_byte

RF_EVENT_RECORD_BYTES = 32
DEFAULT_RING_CAPACITY = 128
MIN_RING_CAPACITY = 16
MAX_RING_CAPACITY = 512

MODE_TO_CODE = {"FM": 0, "FM-N": 1, "AM": 2, "AM-N": 3, "DV": 4, "WFM": 5}
CODE_TO_MODE = {v: k for k, v in MODE_TO_CODE.items()}


@dataclass(frozen=True)
class RxObservation:
    """Single polled/observed RX sample for SC-02 event aggregation."""

    timestamp_ms: int
    receiver: str              # "A" or "B"
    frequency_hz: int
    mode: str
    raw_smeter_byte: int       # Traced stock S-meter byte (decode_smeter_byte)
    ctcss_hz: float | None = None
    recording_ref: str | None = None


@dataclass(frozen=True)
class RfEventRecord:
    """Bounded 32-byte-packable RF activity event record."""

    event_id: int
    first_seen_ms: int
    last_seen_ms: int
    duration_ms: int
    frequency_hz: int
    receiver: str              # "A" or "B"
    mode: str
    peak_smeter_0_14: int      # Relative S-meter segments only (NOT dBm)
    reopen_count: int = 1
    ctcss_hz: float | None = None
    recording_ref: str | None = None

    @property
    def frequency_mhz(self) -> float:
        return round(self.frequency_hz / 1_000_000.0, 6)

    def pack_fixed32(self) -> bytes:
        """Pack into an exact 32-byte big-endian C-compatible record (zero dynamic strings)."""
        mode_code = MODE_TO_CODE.get(self.mode.upper(), 0) & 0x0F
        rx_bit = 0x10 if self.receiver.upper() == "B" else 0x00
        has_rec = 0x20 if self.recording_ref else 0x00
        flags = mode_code | rx_bit | has_rec
        ctcss_deci = min(0xFFFF, max(0, int(round((self.ctcss_hz or 0.0) * 10))))
        rec_tag = (self.recording_ref or "").encode("ascii", "ignore")[:10].ljust(10, b"\x00")
        packed = struct.pack(
            ">QIIHBBH10s",
            max(0, self.first_seen_ms),
            max(0, self.frequency_hz),
            max(0, self.duration_ms),
            ctcss_deci,
            flags,
            min(14, max(0, self.peak_smeter_0_14)),
            min(0xFFFF, max(1, self.reopen_count)),
            rec_tag,
        )
        assert len(packed) == RF_EVENT_RECORD_BYTES
        return packed


@dataclass(frozen=True)
class FlushResult:
    status: str  # "ok", "no-sd", "sd-full", "write-error", "nothing-to-flush"
    flushed_count: int
    retained_in_ram: int
    rx_audio_blocked: bool = False


@dataclass(frozen=True)
class DiscoverySummaryItem:
    frequency_mhz: float
    modes: tuple[str, ...]
    receivers: tuple[str, ...]
    event_count: int
    reopen_total: int
    total_duration_ms: int
    peak_smeter_0_14: int
    known_in_catalog: bool
    matched_channel_names: tuple[str, ...]


@dataclass(frozen=True)
class SessionSummary:
    total_events: int
    dropped_short_glitches: int
    merged_reopens: int
    overwritten_ring_events: int
    known_frequencies: tuple[DiscoverySummaryItem, ...]
    unknown_discoveries: tuple[DiscoverySummaryItem, ...]
    memory_budget: dict


class _ActiveRxTracker:
    def __init__(self, obs: RxObservation, peak: int):
        self.start_ms = obs.timestamp_ms
        self.last_ms = obs.timestamp_ms
        self.receiver = obs.receiver
        self.frequency_hz = obs.frequency_hz
        self.mode = obs.mode.upper()
        self.peak_smeter = peak
        self.ctcss_hz = obs.ctcss_hz
        self.recording_ref = obs.recording_ref


class RfEventLogger:
    """Bounded dual-receiver RF Event Logger with deduplication, Discovery, and SD-safe flush."""

    def __init__(
        self,
        *,
        capacity: int = DEFAULT_RING_CAPACITY,
        min_active_ms: int = 150,
        merge_gap_ms: int = 3000,
    ):
        if not (MIN_RING_CAPACITY <= capacity <= MAX_RING_CAPACITY):
            raise ValueError(f"capacity must be in {MIN_RING_CAPACITY}..{MAX_RING_CAPACITY}")
        if min_active_ms < 0 or merge_gap_ms < 0:
            raise ValueError("min_active_ms and merge_gap_ms must be >= 0")
        self.capacity = capacity
        self.min_active_ms = min_active_ms
        self.merge_gap_ms = merge_gap_ms
        self._ring: deque[RfEventRecord] = deque(maxlen=capacity)
        self._active: dict[str, _ActiveRxTracker] = {}
        self._next_id = 1
        self._flushed_ids: set[int] = set()
        self.dropped_short_glitches = 0
        self.merged_reopens = 0
        self.overwritten_ring_events = 0

    def ingest(self, obs: RxObservation) -> RfEventRecord | None:
        """Process one polled RX observation; return a finalized/merged event when squelch closes."""
        rx = obs.receiver.upper()
        if rx not in ("A", "B"):
            raise ValueError(f"Unknown receiver {obs.receiver!r}; expected 'A' or 'B'")
        decoded = decode_smeter_byte(obs.raw_smeter_byte)
        cur = self._active.get(rx)

        if decoded.is_rx_active:
            if cur is None:
                self._active[rx] = _ActiveRxTracker(obs, decoded.level)
                return None
            # Frequency or mode changed mid-transmission -> finalize previous, start new.
            if cur.frequency_hz != obs.frequency_hz or cur.mode != obs.mode.upper():
                closed = self._finalize_active(rx, obs.timestamp_ms)
                self._active[rx] = _ActiveRxTracker(obs, decoded.level)
                return closed
            cur.last_ms = max(cur.last_ms, obs.timestamp_ms)
            cur.peak_smeter = max(cur.peak_smeter, decoded.level)
            if obs.ctcss_hz is not None:
                cur.ctcss_hz = obs.ctcss_hz
            if obs.recording_ref is not None:
                cur.recording_ref = obs.recording_ref
            return None

        if cur is not None:
            return self._finalize_active(rx, obs.timestamp_ms)
        return None

    def flush_active(self, timestamp_ms: int) -> list[RfEventRecord]:
        """Close any currently open RX sessions (e.g. at end of scan session)."""
        closed: list[RfEventRecord] = []
        for rx in list(self._active):
            rec = self._finalize_active(rx, timestamp_ms)
            if rec is not None:
                closed.append(rec)
        return closed

    def _finalize_active(self, rx: str, end_ms: int) -> RfEventRecord | None:
        cur = self._active.pop(rx, None)
        if cur is None:
            return None
        dur = max(0, max(end_ms, cur.last_ms) - cur.start_ms)
        if dur < self.min_active_ms:
            self.dropped_short_glitches += 1
            return None

        # Duplicate suppression: merge into the latest matching event within merge_gap_ms.
        for idx in range(len(self._ring) - 1, -1, -1):
            prev = self._ring[idx]
            if (
                prev.receiver == cur.receiver
                and prev.frequency_hz == cur.frequency_hz
                and prev.mode == cur.mode
                and 0 <= (cur.start_ms - prev.last_seen_ms) <= self.merge_gap_ms
            ):
                merged = replace(
                    prev,
                    last_seen_ms=max(prev.last_seen_ms, end_ms),
                    duration_ms=prev.duration_ms + dur,
                    peak_smeter_0_14=max(prev.peak_smeter_0_14, cur.peak_smeter),
                    reopen_count=prev.reopen_count + 1,
                    ctcss_hz=cur.ctcss_hz if cur.ctcss_hz is not None else prev.ctcss_hz,
                    recording_ref=cur.recording_ref or prev.recording_ref,
                )
                self._ring[idx] = merged
                self._flushed_ids.discard(merged.event_id)
                self.merged_reopens += 1
                return merged

        if len(self._ring) == self.capacity:
            evicted = self._ring[0]
            self._flushed_ids.discard(evicted.event_id)
            self.overwritten_ring_events += 1

        rec = RfEventRecord(
            event_id=self._next_id,
            first_seen_ms=cur.start_ms,
            last_seen_ms=max(end_ms, cur.last_ms),
            duration_ms=dur,
            frequency_hz=cur.frequency_hz,
            receiver=cur.receiver,
            mode=cur.mode,
            peak_smeter_0_14=cur.peak_smeter,
            reopen_count=1,
            ctcss_hz=cur.ctcss_hz,
            recording_ref=cur.recording_ref,
        )
        self._next_id += 1
        self._ring.append(rec)
        return rec

    @property
    def events(self) -> tuple[RfEventRecord, ...]:
        return tuple(self._ring)

    def flush_to_sd(
        self,
        *,
        sd_present: bool = True,
        sd_full: bool = False,
        simulate_write_error: bool = False,
    ) -> FlushResult:
        """Simulate non-blocking flush of unflushed RAM events to microSD without stalling RX/audio."""
        pending = [e for e in self._ring if e.event_id not in self._flushed_ids]
        if not pending:
            return FlushResult("nothing-to-flush", 0, len(self._ring), rx_audio_blocked=False)
        if not sd_present:
            return FlushResult("no-sd", 0, len(self._ring), rx_audio_blocked=False)
        if sd_full:
            return FlushResult("sd-full", 0, len(self._ring), rx_audio_blocked=False)
        if simulate_write_error:
            return FlushResult("write-error", 0, len(self._ring), rx_audio_blocked=False)
        for ev in pending:
            self._flushed_ids.add(ev.event_id)
        return FlushResult("ok", len(pending), len(self._ring), rx_audio_blocked=False)

    def memory_budget(self) -> dict:
        """Exact static C-struct RAM footprint (zero heap allocation)."""
        ring_bytes = self.capacity * RF_EVENT_RECORD_BYTES
        # Ring control header (24 B) + 2 active receiver trackers (2 * 32 B = 64 B)
        control_bytes = 24 + 64
        return {
            "capacity_records": self.capacity,
            "bytes_per_record": RF_EVENT_RECORD_BYTES,
            "ring_bytes": ring_bytes,
            "control_and_active_bytes": control_bytes,
            "total_static_ram_bytes": ring_bytes + control_bytes,
            "dynamic_heap_bytes": 0,
            "max_rx_callback_impact": "O(1) per sample; SD flush deferred outside RX/audio ISR",
        }

    def summarize_discovery(self, catalog: ChannelBook) -> SessionSummary:
        """Compare logged RF events against a ChannelBook into known vs unknown Discovery lists."""
        buckets: dict[int, list[RfEventRecord]] = {}
        for ev in self._ring:
            buckets.setdefault(ev.frequency_hz, []).append(ev)

        known: list[DiscoverySummaryItem] = []
        unknown: list[DiscoverySummaryItem] = []
        for freq_hz, items in buckets.items():
            freq_mhz = round(freq_hz / 1_000_000.0, 6)
            matches = catalog.find_by_frequency(freq_mhz)
            summary = DiscoverySummaryItem(
                frequency_mhz=freq_mhz,
                modes=tuple(sorted({i.mode for i in items})),
                receivers=tuple(sorted({i.receiver for i in items})),
                event_count=len(items),
                reopen_total=sum(i.reopen_count for i in items),
                total_duration_ms=sum(i.duration_ms for i in items),
                peak_smeter_0_14=max(i.peak_smeter_0_14 for i in items),
                known_in_catalog=bool(matches),
                matched_channel_names=tuple(m.name for m in matches),
            )
            if matches:
                known.append(summary)
            else:
                unknown.append(summary)

        key_fn = lambda s: (-s.reopen_total, -s.total_duration_ms, s.frequency_mhz)
        known.sort(key=key_fn)
        unknown.sort(key=key_fn)
        return SessionSummary(
            total_events=len(self._ring),
            dropped_short_glitches=self.dropped_short_glitches,
            merged_reopens=self.merged_reopens,
            overwritten_ring_events=self.overwritten_ring_events,
            known_frequencies=tuple(known),
            unknown_discoveries=tuple(unknown),
            memory_budget=self.memory_budget(),
        )

    def to_studio_log_entries(self, *, base_date_iso: str = "2026-12-06") -> list[LogEntry]:
        """Export ring events as ST-01 LogEntry objects for host-side ID52 Studio fallback."""
        base_dt = datetime.fromisoformat(f"{base_date_iso}T00:00:00") if "T" not in base_date_iso else datetime.fromisoformat(base_date_iso)
        out: list[LogEntry] = []
        for ev in self._ring:
            ev_dt = base_dt + timedelta(milliseconds=ev.first_seen_ms)
            ts = ev_dt.strftime("%Y-%m-%dT%H:%M:%S")
            out.append(
                LogEntry(
                    source_kind="rx_log",
                    timestamp_iso=ts,
                    frequency_mhz=ev.frequency_mhz,
                    mode=ev.mode,
                    receiver=ev.receiver,
                    duration_s=round(ev.duration_ms / 1000.0, 3),
                    tone_hz=ev.ctcss_hz,
                    signal_report=f"S{ev.peak_smeter_0_14:02d}",
                    raw_fields={
                        "Date/Time": ts,
                        "Band": ev.receiver,
                        "Freq(MHz)": f"{ev.frequency_mhz:.6f}",
                        "Mode": ev.mode,
                        "Duration(s)": f"{ev.duration_ms / 1000.0:.3f}",
                        "Reopens": str(ev.reopen_count),
                    },
                    extra_fields={"Reopens": str(ev.reopen_count)},
                )
            )
        return out
