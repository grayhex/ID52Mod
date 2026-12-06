"""ST-02 & ST-05: ID52 Studio / RF Activity Center, Replay Index, and Discovery Review.

Strictly local-only companion analysis over imported ST-01 logs, GPS traces, and WAV clips:
- Deterministic import with exact deduplication and preservation of unknown CSV fields.
- Conservative timestamp linking of WAV recordings and GPS fixes (never fabricates missing links).
- Explicit flagging of incomplete sessions and stock WAV recordings that lack frequency metadata.
- Per-frequency hit aggregation, filtering, CSV export, and self-contained offline HTML view.
- Discovery session comparison against an offline ChannelBook, ranked by hit count and duration,
  with safe promotion to ChannelBook favorites.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import html
import io
import json
from typing import Sequence

from id52mod.channelbook import ChannelBook, ChannelEntry, stock_rx_band_for_frequency, validate_channel
from id52mod.companion_io import GpsFix, LogEntry, WavRecordingInfo

STOCK_WAV_METADATA_NOTICE = (
    "Stock ID-52 VoiceRec WAV files do not embed frequency or mode metadata. "
    "Unlinked recordings remain marked with frequency=unknown rather than inferred."
)


def _parse_iso_epoch(ts: str | None) -> float | None:
    if not ts:
        return None
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _entry_dedup_key(entry: LogEntry) -> str:
    payload = {
        "source_kind": entry.source_kind,
        "timestamp_iso": entry.timestamp_iso,
        "frequency_mhz": round(entry.frequency_mhz, 6) if entry.frequency_mhz is not None else None,
        "mode": entry.mode,
        "receiver": entry.receiver,
        "duration_s": entry.duration_s,
        "caller": entry.caller,
        "called": entry.called,
        "channel_name": entry.channel_name,
        "raw_fields": entry.raw_fields,
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()[:16]


@dataclass(frozen=True)
class ActivitySession:
    session_id: str
    entry: LogEntry
    linked_wav: WavRecordingInfo | None = None
    wav_link_delta_s: float | None = None
    linked_gps: GpsFix | None = None
    gps_link_delta_s: float | None = None


@dataclass(frozen=True)
class FrequencyHitSummary:
    frequency_mhz: float
    band: str
    hit_count: int
    total_duration_s: float
    first_seen: str | None
    last_seen: str | None
    modes: tuple[str, ...]
    receivers: tuple[str, ...]
    channel_names: tuple[str, ...]
    linked_recordings: int


@dataclass(frozen=True)
class ReplayClipItem:
    wav: WavRecordingInfo
    linked_session_id: str | None
    linked_frequency_mhz: float | None
    linked_mode: str | None
    linked_channel_name: str | None
    metadata_limitation: str | None


@dataclass(frozen=True)
class DiscoveryCandidate:
    frequency_mhz: float
    band: str
    modes: tuple[str, ...]
    hit_count: int
    total_duration_s: float
    first_seen: str | None
    last_seen: str | None
    known_in_catalog: bool
    matched_channel_names: tuple[str, ...]


@dataclass(frozen=True)
class DiscoveryReport:
    unknown_discoveries: tuple[DiscoveryCandidate, ...]
    known_activity: tuple[DiscoveryCandidate, ...]
    incomplete_session_count: int
    unlinked_wav_count: int
    wav_metadata_notice: str | None


class RFActivityStudio:
    """Offline RF Activity Center aggregating imported ID-52 logs, WAVs, and GPS fixes."""

    def __init__(
        self,
        *,
        wav_tolerance_s: float = 5.0,
        gps_tolerance_s: float = 60.0,
    ):
        self.wav_tolerance_s = float(wav_tolerance_s)
        self.gps_tolerance_s = float(gps_tolerance_s)
        self._entries_by_id: dict[str, LogEntry] = {}
        self._wavs_by_path: dict[str, WavRecordingInfo] = {}
        self._gps_fixes: list[GpsFix] = []
        self._gps_seen: set[str] = set()
        self.duplicates_skipped: int = 0

    def import_entries(self, entries: Sequence[LogEntry]) -> dict[str, int]:
        added = 0
        skipped = 0
        for entry in entries:
            sid = _entry_dedup_key(entry)
            if sid in self._entries_by_id:
                skipped += 1
                self.duplicates_skipped += 1
            else:
                self._entries_by_id[sid] = entry
                added += 1
        return {"added": added, "duplicates_skipped": skipped}

    def import_wavs(self, wavs: Sequence[WavRecordingInfo]) -> int:
        added = 0
        for wav in wavs:
            key = f"{wav.folder}/{wav.filename}:{wav.size_bytes}"
            if key not in self._wavs_by_path:
                self._wavs_by_path[key] = wav
                added += 1
        return added

    def import_gps_fixes(self, fixes: Sequence[GpsFix]) -> int:
        added = 0
        for fix in fixes:
            if not fix.checksum_valid:
                continue
            if fix.raw_sentence not in self._gps_seen:
                self._gps_seen.add(fix.raw_sentence)
                self._gps_fixes.append(fix)
                added += 1
        return added

    def _resolve_wav_links(
        self,
        ordered: list[tuple[str, LogEntry]],
    ) -> tuple[dict[str, tuple[WavRecordingInfo, float]], dict[str, tuple[float, ...]]]:
        """Conservatively link WAV clips to sessions; leave multi-frequency ambiguities unresolved."""
        wav_items = sorted(self._wavs_by_path.items(), key=lambda kv: (kv[1].timestamp_iso or "", kv[1].filename))
        sess_epochs = [(sid, entry, _parse_iso_epoch(entry.timestamp_iso)) for sid, entry in ordered]

        # First evaluate every WAV against all sessions within wav_tolerance_s.
        candidate_for_session: dict[str, list[tuple[str, WavRecordingInfo, float]]] = {}
        ambiguous_wavs: dict[str, tuple[float, ...]] = {}
        for w_key, wav in wav_items:
            w_ep = _parse_iso_epoch(wav.timestamp_iso)
            if w_ep is None:
                continue
            matches: list[tuple[str, LogEntry, float]] = []
            for sid, entry, ep in sess_epochs:
                if ep is None:
                    continue
                delta = round(abs(w_ep - ep), 3)
                if delta <= self.wav_tolerance_s:
                    matches.append((sid, entry, delta))
            if not matches:
                continue
            distinct_freqs = sorted({round(e.frequency_mhz, 6) for _, e, _ in matches if e.frequency_mhz is not None})
            min_delta = min(d for _, _, d in matches)
            best_matches = [m for m in matches if m[2] == min_delta]
            # If multiple distinct frequencies (or multiple tied sessions) fall inside the window,
            # do NOT guess attribution because stock WAVs carry no frequency metadata.
            if len(distinct_freqs) > 1 or len(best_matches) > 1:
                ambiguous_wavs[w_key] = tuple(distinct_freqs)
                continue
            best_sid, _, best_delta = best_matches[0]
            candidate_for_session.setdefault(best_sid, []).append((w_key, wav, best_delta))

        session_links: dict[str, tuple[WavRecordingInfo, float]] = {}
        for sid, wav_list in candidate_for_session.items():
            wav_list.sort(key=lambda item: (item[2], item[1].filename))
            if len(wav_list) > 1 and wav_list[0][2] == wav_list[1][2]:
                # Two WAVs equally close to the same session -> leave unresolved.
                for w_key, _, _ in wav_list:
                    ambiguous_wavs[w_key] = ()
                continue
            session_links[sid] = (wav_list[0][1], wav_list[0][2])
        return session_links, ambiguous_wavs

    def sessions(self) -> list[ActivitySession]:
        """Return deterministically ordered sessions with conservative WAV and GPS linking."""
        gps_epochs = [
            (fix, _parse_iso_epoch(fix.timestamp_iso))
            for fix in self._gps_fixes
        ]
        ordered = sorted(
            self._entries_by_id.items(),
            key=lambda kv: (kv[1].timestamp_iso or "9999", kv[1].frequency_mhz or 0.0, kv[0]),
        )
        wav_links, _ = self._resolve_wav_links(ordered)

        out: list[ActivitySession] = []
        for sid, entry in ordered:
            ep = _parse_iso_epoch(entry.timestamp_iso)
            linked = wav_links.get(sid)
            best_wav = linked[0] if linked is not None else None
            best_wav_delta = linked[1] if linked is not None else None
            best_gps: GpsFix | None = None
            best_gps_delta: float | None = None

            if ep is not None:
                for fix, g_ep in gps_epochs:
                    if g_ep is None:
                        continue
                    delta = abs(g_ep - ep)
                    if delta <= self.gps_tolerance_s and (best_gps_delta is None or delta < best_gps_delta):
                        best_gps = fix
                        best_gps_delta = round(delta, 3)

            out.append(
                ActivitySession(
                    session_id=sid,
                    entry=entry,
                    linked_wav=best_wav,
                    wav_link_delta_s=best_wav_delta,
                    linked_gps=best_gps,
                    gps_link_delta_s=best_gps_delta,
                )
            )
        return out

    def filter_sessions(
        self,
        *,
        mode: str | None = None,
        band: str | None = None,
        min_freq_mhz: float | None = None,
        max_freq_mhz: float | None = None,
        query: str = "",
        include_incomplete: bool = True,
    ) -> list[ActivitySession]:
        q = query.strip().lower()
        result: list[ActivitySession] = []
        for sess in self.sessions():
            e = sess.entry
            if not include_incomplete and e.incomplete:
                continue
            if mode is not None and (e.mode or "").upper() != mode.upper():
                continue
            if band is not None:
                b = stock_rx_band_for_frequency(e.frequency_mhz) if e.frequency_mhz is not None else None
                if (b or "").upper() != band.upper():
                    continue
            if min_freq_mhz is not None and (e.frequency_mhz is None or e.frequency_mhz < min_freq_mhz):
                continue
            if max_freq_mhz is not None and (e.frequency_mhz is None or e.frequency_mhz > max_freq_mhz):
                continue
            if q:
                hay = " ".join(
                    str(x)
                    for x in (
                        e.channel_name or "",
                        e.caller or "",
                        e.called or "",
                        f"{e.frequency_mhz:.4f}" if e.frequency_mhz is not None else "",
                        e.mode or "",
                        " ".join(e.extra_fields.values()),
                    )
                ).lower()
                if q not in hay:
                    continue
            result.append(sess)
        return result

    def aggregate_by_frequency(
        self,
        sessions: Sequence[ActivitySession] | None = None,
    ) -> list[FrequencyHitSummary]:
        target = self.sessions() if sessions is None else list(sessions)
        buckets: dict[int, list[ActivitySession]] = {}
        for sess in target:
            if sess.entry.frequency_mhz is None:
                continue
            key = round(sess.entry.frequency_mhz * 10000)
            buckets.setdefault(key, []).append(sess)

        summaries: list[FrequencyHitSummary] = []
        for key, items in buckets.items():
            freq = key / 10000.0
            timestamps = sorted(s.entry.timestamp_iso for s in items if s.entry.timestamp_iso)
            modes = tuple(sorted({s.entry.mode.upper() for s in items if s.entry.mode}))
            receivers = tuple(sorted({s.entry.receiver for s in items if s.entry.receiver}))
            ch_names = tuple(sorted({s.entry.channel_name for s in items if s.entry.channel_name}))
            total_dur = round(sum(s.entry.duration_s or 0.0 for s in items), 3)
            rec_cnt = sum(1 for s in items if s.linked_wav is not None)
            summaries.append(
                FrequencyHitSummary(
                    frequency_mhz=freq,
                    band=stock_rx_band_for_frequency(freq) or "OUT-OF-BAND",
                    hit_count=len(items),
                    total_duration_s=total_dur,
                    first_seen=timestamps[0] if timestamps else None,
                    last_seen=timestamps[-1] if timestamps else None,
                    modes=modes,
                    receivers=receivers,
                    channel_names=ch_names,
                    linked_recordings=rec_cnt,
                )
            )
        summaries.sort(key=lambda s: (-s.hit_count, -s.total_duration_s, s.frequency_mhz))
        return summaries

    def recent_replay_index(self) -> list[ReplayClipItem]:
        """ST-05: Return recent WAV recordings newest-first, flagging missing or ambiguous metadata."""
        ordered = sorted(
            self._entries_by_id.items(),
            key=lambda kv: (kv[1].timestamp_iso or "9999", kv[1].frequency_mhz or 0.0, kv[0]),
        )
        _, ambiguous_wavs = self._resolve_wav_links(ordered)
        sess_by_wav_key: dict[str, ActivitySession] = {}
        for sess in self.sessions():
            if sess.linked_wav is not None:
                w = sess.linked_wav
                sess_by_wav_key[f"{w.folder}/{w.filename}:{w.size_bytes}"] = sess

        items: list[ReplayClipItem] = []
        for w_key, wav in self._wavs_by_path.items():
            linked = sess_by_wav_key.get(w_key)
            if linked is not None and linked.entry.frequency_mhz is not None:
                items.append(
                    ReplayClipItem(
                        wav=wav,
                        linked_session_id=linked.session_id,
                        linked_frequency_mhz=linked.entry.frequency_mhz,
                        linked_mode=linked.entry.mode,
                        linked_channel_name=linked.entry.channel_name,
                        metadata_limitation=None,
                    )
                )
            elif w_key in ambiguous_wavs:
                cand_freqs = ambiguous_wavs[w_key]
                freq_list = ", ".join(f"{f:.4f} MHz" for f in cand_freqs) if cand_freqs else "multiple sessions"
                items.append(
                    ReplayClipItem(
                        wav=wav,
                        linked_session_id=None,
                        linked_frequency_mhz=None,
                        linked_mode=None,
                        linked_channel_name=None,
                        metadata_limitation=(
                            f"Ambiguous timestamp match across competing sessions ({freq_list}); "
                            "frequency left unknown rather than guessed."
                        ),
                    )
                )
            else:
                items.append(
                    ReplayClipItem(
                        wav=wav,
                        linked_session_id=linked.session_id if linked else None,
                        linked_frequency_mhz=None,
                        linked_mode=linked.entry.mode if linked else None,
                        linked_channel_name=linked.entry.channel_name if linked else None,
                        metadata_limitation=STOCK_WAV_METADATA_NOTICE,
                    )
                )
        items.sort(key=lambda i: (i.wav.timestamp_iso or "", i.wav.filename), reverse=True)
        return items

    def discovery_report(self, catalog: ChannelBook) -> DiscoveryReport:
        """ST-05: Compare observed frequencies against a known ChannelBook and rank discoveries."""
        all_sessions = self.sessions()
        incomplete_cnt = sum(1 for s in all_sessions if s.entry.incomplete)
        agg = self.aggregate_by_frequency(all_sessions)
        unknowns: list[DiscoveryCandidate] = []
        knowns: list[DiscoveryCandidate] = []
        for summary in agg:
            matches = catalog.find_by_frequency(summary.frequency_mhz)
            cand = DiscoveryCandidate(
                frequency_mhz=summary.frequency_mhz,
                band=summary.band,
                modes=summary.modes,
                hit_count=summary.hit_count,
                total_duration_s=summary.total_duration_s,
                first_seen=summary.first_seen,
                last_seen=summary.last_seen,
                known_in_catalog=bool(matches),
                matched_channel_names=tuple(m.name for m in matches),
            )
            if matches:
                knowns.append(cand)
            else:
                unknowns.append(cand)

        replay_idx = self.recent_replay_index()
        unlinked_wavs = sum(1 for item in replay_idx if item.linked_frequency_mhz is None)
        notice = STOCK_WAV_METADATA_NOTICE if unlinked_wavs > 0 else None
        return DiscoveryReport(
            unknown_discoveries=tuple(unknowns),
            known_activity=tuple(knowns),
            incomplete_session_count=incomplete_cnt,
            unlinked_wav_count=unlinked_wavs,
            wav_metadata_notice=notice,
        )

    def promote_discovery_to_favorites(
        self,
        catalog: ChannelBook,
        frequency_mhz: float,
        *,
        name: str | None = None,
        mode: str | None = None,
        group_no: int = 0,
        group_name: str = "Discovery",
        tags: Sequence[str] = ("discovery",),
    ) -> ChannelEntry:
        """ST-05: Promote an observed discovery frequency into the offline ChannelBook as a favorite."""
        summaries = [
            s for s in self.aggregate_by_frequency()
            if abs(s.frequency_mhz - frequency_mhz) <= 0.0005
        ]
        chosen_mode = (mode or (summaries[0].modes[0] if summaries and summaries[0].modes else "FM")).upper()
        chosen_name = (name or f"DISC {frequency_mhz:.3f}")[:16]
        cid = f"disc-{frequency_mhz:.4f}-{chosen_mode.lower()}"
        entry = ChannelEntry(
            channel_id=cid,
            name=chosen_name,
            frequency_mhz=round(frequency_mhz, 6),
            mode=chosen_mode,
            step_khz=8.33 if 108.0 <= frequency_mhz < 137.0 and chosen_mode == "AM" else 12.5,
            group_no=group_no,
            group_name=group_name,
            category="discovery",
            tags=tuple(tags),
            favorite=True,
            avoid="none",
            notes="Promoted from offline ID52 Studio discovery review",
        )
        errors = [i for i in validate_channel(entry) if i.severity == "error"]
        if errors:
            raise ValueError(f"Cannot promote invalid channel: {'; '.join(e.message for e in errors)}")
        catalog.add(entry)
        return entry

    def export_activity_csv(self, sessions: Sequence[ActivitySession] | None = None) -> str:
        target = self.sessions() if sessions is None else list(sessions)
        extra_keys = sorted({k for s in target for k in s.entry.extra_fields})
        fieldnames = [
            "session_id",
            "timestamp_iso",
            "frequency_mhz",
            "mode",
            "receiver",
            "duration_s",
            "channel_name",
            "caller",
            "called",
            "incomplete",
            "incomplete_reason",
            "linked_wav",
            "linked_gps_lat",
            "linked_gps_lon",
        ] + extra_keys

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for sess in target:
            e = sess.entry
            row = {
                "session_id": sess.session_id,
                "timestamp_iso": e.timestamp_iso or "",
                "frequency_mhz": f"{e.frequency_mhz:.6f}" if e.frequency_mhz is not None else "",
                "mode": e.mode or "",
                "receiver": e.receiver or "",
                "duration_s": f"{e.duration_s:.3f}" if e.duration_s is not None else "",
                "channel_name": e.channel_name or "",
                "caller": e.caller or "",
                "called": e.called or "",
                "incomplete": "true" if e.incomplete else "false",
                "incomplete_reason": e.incomplete_reason or "",
                "linked_wav": sess.linked_wav.filename if sess.linked_wav else "",
                "linked_gps_lat": f"{sess.linked_gps.latitude:.6f}" if sess.linked_gps else "",
                "linked_gps_lon": f"{sess.linked_gps.longitude:.6f}" if sess.linked_gps else "",
            }
            for k in extra_keys:
                row[k] = e.extra_fields.get(k, "")
            writer.writerow(row)
        return buf.getvalue()

    def export_studio_html(self, *, title: str = "ID52 Studio — Offline RF Activity Center") -> str:
        """Generate a self-contained, local-only HTML report (zero external network assets)."""
        all_sessions = self.sessions()
        hits = self.aggregate_by_frequency(all_sessions)
        clips = self.recent_replay_index()
        incomplete_cnt = sum(1 for s in all_sessions if s.entry.incomplete)

        hit_rows = []
        for h in hits:
            hit_rows.append(
                "<tr>"
                f"<td>{h.frequency_mhz:.4f} MHz</td>"
                f"<td>{html.escape(h.band)}</td>"
                f"<td>{html.escape(', '.join(h.modes) or '-')}</td>"
                f"<td>{h.hit_count}</td>"
                f"<td>{h.total_duration_s:.1f}s</td>"
                f"<td>{html.escape(h.first_seen or '-')}</td>"
                f"<td>{html.escape(h.last_seen or '-')}</td>"
                f"<td>{h.linked_recordings}</td>"
                "</tr>"
            )

        timeline_rows = []
        for s in all_sessions:
            e = s.entry
            badge = "INCOMPLETE" if e.incomplete else "OK"
            wav_cell = html.escape(s.linked_wav.filename) if s.linked_wav else "-"
            gps_cell = (
                f"{s.linked_gps.latitude:.4f}, {s.linked_gps.longitude:.4f}"
                if s.linked_gps
                else "-"
            )
            timeline_rows.append(
                "<tr>"
                f"<td>{html.escape(e.timestamp_iso or '(missing)')}</td>"
                f"<td>{f'{e.frequency_mhz:.4f}' if e.frequency_mhz is not None else '(missing)'}</td>"
                f"<td>{html.escape(e.mode or '-')}</td>"
                f"<td>{html.escape(e.channel_name or '-')}</td>"
                f"<td>{badge}</td>"
                f"<td>{wav_cell}</td>"
                f"<td>{gps_cell}</td>"
                "</tr>"
            )

        clip_rows = []
        for c in clips:
            freq_txt = f"{c.linked_frequency_mhz:.4f} MHz" if c.linked_frequency_mhz is not None else "unknown (not in WAV)"
            clip_rows.append(
                "<tr>"
                f"<td>{html.escape(c.wav.filename)}</td>"
                f"<td>{html.escape(c.wav.timestamp_iso or '-')}</td>"
                f"<td>{c.wav.duration_s:.2f}s</td>"
                f"<td>{html.escape(freq_txt)}</td>"
                f"<td>{html.escape(c.metadata_limitation or 'Corroborated via log')}</td>"
                "</tr>"
            )

        return (
            "<!doctype html>\n<html lang='en'><head><meta charset='utf-8'>"
            f"<title>{html.escape(title)}</title>"
            "<style>"
            "body{font-family:system-ui,sans-serif;background:#111418;color:#ece7dc;margin:24px;}"
            "h1,h2{color:#f5a623;}table{border-collapse:collapse;width:100%;margin:12px 0 24px;}"
            "th,td{border:1px solid #2b3138;padding:6px 10px;text-align:left;font-size:13px;}"
            "th{background:#1b2026;color:#f5c26b;}.meta{color:#9aa3ad;font-size:13px;}"
            "</style></head><body>"
            f"<h1>{html.escape(title)}</h1>"
            f"<p class='meta'>Local-only offline report · Sessions: {len(all_sessions)} · "
            f"Incomplete: {incomplete_cnt} · Duplicates skipped: {self.duplicates_skipped} · "
            f"WAV clips: {len(clips)}</p>"
            "<h2>Hits per Frequency</h2>"
            "<table><thead><tr><th>Frequency</th><th>Band</th><th>Modes</th><th>Hits</th>"
            "<th>Duration</th><th>First Seen</th><th>Last Seen</th><th>WAVs</th></tr></thead>"
            f"<tbody>{''.join(hit_rows)}</tbody></table>"
            "<h2>Timeline</h2>"
            "<table><thead><tr><th>Timestamp</th><th>Freq (MHz)</th><th>Mode</th><th>Channel</th>"
            "<th>Status</th><th>Linked WAV</th><th>Linked GPS</th></tr></thead>"
            f"<tbody>{''.join(timeline_rows)}</tbody></table>"
            "<h2>Recent WAV Recordings (Replay Index)</h2>"
            "<table><thead><tr><th>File</th><th>Timestamp</th><th>Duration</th><th>Frequency</th><th>Note</th></tr></thead>"
            f"<tbody>{''.join(clip_rows)}</tbody></table>"
            "</body></html>\n"
        )
