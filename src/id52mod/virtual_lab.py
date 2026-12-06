"""P0.3 — ID52 Virtual Lab: shared interactive event/state simulation harness.

Integrates all six Essentials models (`quick_menu_pro`, `battery_pro`, `smeter_pro`,
`instant_replay`, `custom_keys`, `radio_profiles`) plus `smart_scan` and `rf_event_log`
into one deterministic offline simulation harness with native 320x280 preview rendering.

Explicit boundary:
- This is a behavioral state/event SIMULATION HARNESS — NOT Renesas RX CPU emulation.
- All radio inputs (keys, dual RX, battery, GPS, SD, playback) are simulated locally.
- Zero firmware modification, zero live radio writes, zero RF/TX changes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
from typing import Any, Sequence

from id52mod.battery_pro import BatteryMonitor, BatteryReading, compact_battery_readout, render_battery_pro_preview
from id52mod.channelbook import ChannelBook
from id52mod.companion_io import build_synthetic_memory_csv
from id52mod.custom_keys import DEFAULT_KEY_MAP, KeyDispatchResult, KeyEventDispatcher
from id52mod.instant_replay import (
    InstantReplayController,
    RadioAudioState,
    RecordingEntry,
    SDCardState,
    render_instant_replay_preview,
)
from id52mod.quick_menu_pro import (
    DEFAULT_PRO_ORDER,
    QuickMenuNavigator,
    RadioContext,
    render_quick_menu_preview,
    resolve_quick_menu,
)
from id52mod.radio_profiles import (
    PRESET_PROFILES,
    ProfileTransaction,
    apply_profile,
    default_radio_state,
    render_profile_preview,
    rollback_profile,
)
from id52mod.rf_event_log import RfEventLogger, RxObservation
from id52mod.smart_scan import SmartScanController, render_smart_scan_preview
from id52mod.smeter_pro import SMeterProTracker, encode_smeter_byte, render_smeter_pro_preview

SIMULATION_NOTICE = "SIMULATION HARNESS — NOT CPU EMULATION · OFFLINE ONLY"
FRAME_SIZE = (320, 280)


@dataclass(frozen=True)
class LabEvent:
    """Single deterministic input event fed into ID52 Virtual Lab."""

    timestamp_ms: int
    kind: str  # "rx", "battery", "sd", "gps", "lock", "key", "quick_menu", "profile", "replay_advance", "smart_scan", "screen", "theme", "language"
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LabStepRecord:
    index: int
    timestamp_ms: int
    kind: str
    summary: str
    active_screen: str


@dataclass(frozen=True)
class ReplayTranscript:
    steps: tuple[LabStepRecord, ...]
    final_state: dict[str, Any]
    state_sha256: str
    is_cpu_emulation: bool = False
    notice: str = SIMULATION_NOTICE


def default_lab_recordings() -> tuple[RecordingEntry, ...]:
    return (
        RecordingEntry("20261206_101500.wav", "20261206", "2026-12-06T10:15:00", 12000, 192044, True, "145.500"),
        RecordingEntry("20261206_123015.wav", "20261206", "2026-12-06T12:30:15", 24000, 384044, True, "433.500"),
    )


class ID52VirtualLab:
    """Unified offline event/state harness integrating all 6 Essentials + SC-02/SC-03 models."""

    def __init__(
        self,
        *,
        catalog: ChannelBook | None = None,
        recordings: Sequence[RecordingEntry] | None = None,
    ):
        self.catalog = catalog if catalog is not None else ChannelBook.from_memory_csv(build_synthetic_memory_csv())
        for idx in (0, 2):
            if idx < len(self.catalog.entries):
                self.catalog.set_favorite(self.catalog.entries[idx].channel_id, True)

        self.clock_ms: int = 0
        self.active_screen: str = "dual-watch"
        self.previous_screen: str = "dual-watch"
        self.language: str = "ru"
        self.theme_bank: int = 1  # 0=Daylight/Teal, 1=Night/Amber
        self.radio_mode: str = "memory"

        # Integrated models
        self.radio_state: dict[str, object] = default_radio_state()
        self.last_profile_tx: ProfileTransaction | None = None
        self.battery_reading = BatteryReading(decivolts=78, source="li-ion", pack="BP-272", status_nibble=4, timestamp_ms=0)
        self.battery_monitor = BatteryMonitor(cadence_ms=1000)
        _, self.battery_readout = self.battery_monitor.poll(self.battery_reading)

        self.smeter = SMeterProTracker(history_len=32, peak_hold_ms=2000, decay_step_ms=250)
        self.vfo_freq_hz: dict[str, int] = {"A": 145_500_000, "B": 433_500_000}
        self.vfo_mode: dict[str, str] = {"A": "FM", "B": "DV"}
        self.rf_logger = RfEventLogger(capacity=64, min_active_ms=150, merge_gap_ms=3000)

        self.sd_present: bool = True
        self.sd_full: bool = False
        self.recording_active: bool = False
        self.recordings: tuple[RecordingEntry, ...] = tuple(recordings if recordings is not None else default_lab_recordings())

        self.gps_enabled: bool = True
        self.gps_fix: bool = True
        self.gps_lat: float = 55.7558
        self.gps_lon: float = 37.6173

        self.key_locked: bool = False
        self.lock_mode: str = "Normal"
        self.ptt_active: bool = False
        self.key_dispatcher = KeyEventDispatcher(DEFAULT_KEY_MAP)
        self.last_key_result: KeyDispatchResult | None = None

        self.quick_menu_nav: QuickMenuNavigator | None = None
        self.replay_ctrl: InstantReplayController | None = None
        self.smart_scan = SmartScanController()
        self.history: list[LabStepRecord] = []

    def _live_rx_active(self) -> bool:
        return self.smeter.snapshot("A").rx_active or self.smeter.snapshot("B").rx_active

    def _radio_context(self) -> RadioContext:
        return RadioContext(
            mode=self.radio_mode,
            sd_present=self.sd_present,
            gps_enabled=self.gps_enabled,
            recording=self.recording_active,
            scanning=(self.active_screen == "smart-scan"),
            language=self.language,
        )

    def _open_quick_menu(self) -> str:
        if self.active_screen != "quick-menu":
            self.previous_screen = self.active_screen
        resolved = resolve_quick_menu(DEFAULT_PRO_ORDER, self._radio_context())
        self.quick_menu_nav = QuickMenuNavigator(resolved)
        self.active_screen = "quick-menu"
        return f"quick-menu opened ({len(resolved.visible)} items)"

    def _refresh_open_quick_menu(self) -> str:
        """Re-resolve an open Quick Menu when language, SD, or GPS state changes."""
        if self.active_screen != "quick-menu" or self.quick_menu_nav is None:
            return ""
        prev_item = self.quick_menu_nav.current()
        prev_action_id = prev_item.action_id if prev_item is not None else None
        prev_index = self.quick_menu_nav.cursor
        resolved = resolve_quick_menu(DEFAULT_PRO_ORDER, self._radio_context())
        nav = QuickMenuNavigator(resolved)
        if prev_action_id is not None:
            for idx, item in enumerate(resolved.visible):
                if item.action_id == prev_action_id:
                    nav.cursor = idx
                    break
            else:
                nav.cursor = min(prev_index, max(0, len(resolved.visible) - 1))
        self.quick_menu_nav = nav
        return f" -> quick-menu refreshed ({len(resolved.visible)} items)"

    def _open_instant_replay(self, *, return_screen: str | None = None) -> str:
        if return_screen is not None:
            self.previous_screen = return_screen
        elif self.active_screen not in ("instant-replay", "quick-menu"):
            self.previous_screen = self.active_screen
        sd = SDCardState(present=self.sd_present, full=self.sd_full, recordings=self.recordings)
        audio = RadioAudioState(
            recording_active=self.recording_active,
            playback_active=False,
            live_rx_active=self._live_rx_active(),
            previous_screen=self.previous_screen,
        )
        self.replay_ctrl = InstantReplayController(sd, audio, yield_on_live_rx=True)
        res = self.replay_ctrl.open_replay()
        self.active_screen = self.replay_ctrl.active_screen
        return f"instant-replay:{res.status}"

    def apply_event(self, event: LabEvent) -> LabStepRecord:
        """Apply a single simulated input event and return a deterministic step record."""
        self.clock_ms = max(self.clock_ms, int(event.timestamp_ms))
        p = event.payload
        kind = event.kind
        summary = ""

        if kind == "rx":
            vfo = str(p.get("vfo", "A")).upper()
            level = int(p.get("level", 0))
            sq_open = bool(p.get("squelch_open", level > 0))
            if "frequency_hz" in p:
                self.vfo_freq_hz[vfo] = int(p["frequency_hz"])
            if "mode" in p:
                self.vfo_mode[vfo] = str(p["mode"]).upper()
            raw_byte = encode_smeter_byte(
                max(0, min(14, level)),
                squelch_seg0_blank=not sq_open,
                active_visible=sq_open or level > 0,
            )
            snap = self.smeter.update(vfo, raw_byte, self.clock_ms)
            self.rf_logger.ingest(
                RxObservation(
                    timestamp_ms=self.clock_ms,
                    receiver=vfo,
                    frequency_hz=self.vfo_freq_hz[vfo],
                    mode=self.vfo_mode[vfo],
                    raw_smeter_byte=raw_byte,
                )
            )
            # Cross-feature guard: active RX automatically yields Instant Replay playback!
            replay_note = ""
            if self.active_screen == "instant-replay" and self.replay_ctrl is not None and snap.rx_active:
                st = self.replay_ctrl.advance(0, live_rx_active=True)
                replay_note = f" -> replay:{st}"
            summary = f"RX {vfo} {self.vfo_freq_hz[vfo]/1e6:.3f}MHz S{snap.level:02d}/PK{snap.peak_level:02d}{replay_note}"

        elif kind == "battery":
            dv = int(p.get("decivolts", self.battery_reading.decivolts))
            source = str(p.get("source", self.battery_reading.source))
            charging = bool(p.get("charging", self.battery_reading.charging))
            usb = bool(p.get("usb_com_active", self.battery_reading.usb_com_active))
            nibble = 6 if charging else (5 if source == "external" else (7 if 0 < dv <= 66 else 4))
            self.battery_reading = BatteryReading(
                decivolts=dv,
                source=source,
                charging=charging,
                pack=self.battery_reading.pack,
                status_nibble=nibble,
                usb_com_active=usb,
                timestamp_ms=self.clock_ms,
            )
            redrew, self.battery_readout = self.battery_monitor.poll(self.battery_reading)
            summary = f"battery {self.battery_readout.compact_text} ({self.battery_readout.state}, redrew={redrew})"

        elif kind == "sd":
            if "present" in p:
                self.sd_present = bool(p["present"])
            if "full" in p:
                self.sd_full = bool(p["full"])
            if "recording_active" in p:
                self.recording_active = bool(p["recording_active"])
            replay_note = ""
            if self.replay_ctrl is not None and self.replay_ctrl._active:
                if not self.sd_present:
                    self.active_screen = self.replay_ctrl.close_and_return()
                    replay_note = " -> replay-aborted:no-sd"
                elif self.recording_active:
                    self.active_screen = self.replay_ctrl.close_and_return()
                    replay_note = " -> replay-aborted:conflict-recording"
            qm_note = self._refresh_open_quick_menu()
            summary = f"sd present={self.sd_present} full={self.sd_full} rec={self.recording_active}{replay_note}{qm_note}"

        elif kind == "gps":
            if "enabled" in p:
                self.gps_enabled = bool(p["enabled"])
            if "fix" in p:
                self.gps_fix = bool(p["fix"])
            if "lat" in p and "lon" in p:
                self.gps_lat = float(p["lat"])
                self.gps_lon = float(p["lon"])
            qm_note = self._refresh_open_quick_menu()
            summary = f"gps enabled={self.gps_enabled} fix={self.gps_fix}{qm_note}"

        elif kind == "lock":
            if "key_locked" in p:
                self.key_locked = bool(p["key_locked"])
            if "lock_mode" in p:
                self.lock_mode = str(p["lock_mode"])
            if "ptt_active" in p:
                self.ptt_active = bool(p["ptt_active"])
            summary = f"lock={self.key_locked} ({self.lock_mode}) ptt={self.ptt_active}"

        elif kind == "key":
            key = str(p["key"])
            dur_ms = int(p.get("duration_ms", 150))
            cancelled = bool(p.get("cancelled", False))
            if key == "QUICK":
                summary = self._open_quick_menu()
            elif key == "BACK":
                if self.active_screen == "instant-replay" and self.replay_ctrl is not None:
                    self.active_screen = self.replay_ctrl.close_and_return()
                elif self.active_screen == "quick-menu" and self.quick_menu_nav is not None:
                    self.quick_menu_nav.cancel()
                    self.active_screen = self.previous_screen
                else:
                    self.active_screen = "dual-watch"
                summary = f"BACK -> {self.active_screen}"
            else:
                screen_ctx = self.active_screen if self.active_screen in ("single-vfo", "dual-watch", "memory", "dr", "scope", "fm-radio", "menu") else "dual-watch"
                res = self.key_dispatcher.dispatch(
                    key,
                    dur_ms,
                    screen=screen_ctx,
                    key_locked=self.key_locked,
                    lock_mode=self.lock_mode,
                    ptt_active=self.ptt_active,
                    cancelled=cancelled,
                )
                self.last_key_result = res
                if res.outcome in ("dispatched", "repeated") and res.action_id == "last_recording":
                    summary = f"{key}:{res.outcome} -> {self._open_instant_replay()}"
                elif res.outcome in ("dispatched", "repeated") and res.action_id == "favorites":
                    self.smart_scan.select_preset("link-3-favorites")
                    self.active_screen = "smart-scan"
                    summary = f"{key}:{res.outcome} -> smart-scan(favorites)"
                else:
                    summary = f"{key}:{res.outcome} ({res.action_id})"

        elif kind == "quick_menu":
            op = str(p.get("op", "open"))
            if op == "open":
                summary = self._open_quick_menu()
            elif op == "move" and self.quick_menu_nav is not None:
                idx = self.quick_menu_nav.move(int(p.get("delta", 1)))
                cur = self.quick_menu_nav.current()
                summary = f"quick-menu move -> idx={idx} ({cur.action_id if cur else 'none'})"
            elif op == "select" and self.quick_menu_nav is not None:
                dispatched = self.quick_menu_nav.select()
                aid = dispatched["dispatched"]
                if aid == "voice_player":
                    summary = f"quick-menu select {aid} -> {self._open_instant_replay(return_screen=self.previous_screen)}"
                elif aid == "voltage":
                    self.active_screen = "battery"
                    summary = f"quick-menu select {aid} -> battery"
                else:
                    self.active_screen = self.previous_screen
                    summary = f"quick-menu select {aid}"
            else:
                summary = "quick-menu noop"

        elif kind == "profile":
            if p.get("rollback") and self.last_profile_tx is not None:
                self.radio_state = rollback_profile(self.radio_state, self.last_profile_tx)
                self.theme_bank = 0 if self.radio_state.get("background_color") == "White" else 1
                name = self.last_profile_tx.profile_name
                self.last_profile_tx = None
                summary = f"profile rollback {name}"
            else:
                name = str(p["name"])
                prof = PRESET_PROFILES[name]
                tx = apply_profile(self.radio_state, prof)
                self.radio_state = tx.after_state
                self.last_profile_tx = tx
                self.theme_bank = 0 if self.radio_state.get("background_color") == "White" else 1
                summary = f"profile applied {name} ({len(tx.changes)} changes, bank={self.theme_bank})"

        elif kind == "replay_advance":
            if self.replay_ctrl is not None and self.replay_ctrl._active:
                if not self.sd_present:
                    self.active_screen = self.replay_ctrl.close_and_return()
                    summary = "replay aborted -> no-sd"
                elif self.recording_active:
                    self.active_screen = self.replay_ctrl.close_and_return()
                    summary = "replay aborted -> conflict-recording"
                else:
                    if p.get("resume"):
                        self.replay_ctrl.resume()
                    st = self.replay_ctrl.advance(int(p.get("delta_ms", 1000)), live_rx_active=self._live_rx_active())
                    self.active_screen = self.replay_ctrl.active_screen
                    summary = f"replay advance -> {st} (pos={self.replay_ctrl.position_ms}ms)"
            else:
                summary = "replay idle"

        elif kind == "smart_scan":
            op = str(p.get("op", "open"))
            if op == "preset":
                self.smart_scan.select_preset(str(p["preset_id"]))
                self.active_screen = "smart-scan"
                summary = f"smart-scan preset={self.smart_scan.active_preset.preset_id}"
            elif op == "toggle_group":
                grps = self.smart_scan.toggle_group(int(p["group_no"]))
                self.active_screen = "smart-scan"
                summary = f"smart-scan groups={grps}"
            elif op == "temp_avoid":
                self.smart_scan.add_temp_avoid(str(p["channel_id"]), self.clock_ms)
                summary = f"smart-scan temp-avoid {p['channel_id']}"
            else:
                self.active_screen = "smart-scan"
                summary = "smart-scan opened"

        elif kind == "screen":
            target = str(p["screen"])
            if target == "quick-menu":
                summary = self._open_quick_menu()
            elif target == "instant-replay":
                summary = self._open_instant_replay()
            else:
                self.previous_screen = self.active_screen
                self.active_screen = target
                summary = f"screen -> {target}"

        elif kind == "theme":
            self.theme_bank = 0 if int(p.get("bank", 1)) == 0 else 1
            self.radio_state["background_color"] = "White" if self.theme_bank == 0 else "Black"
            summary = f"theme bank={self.theme_bank}"

        elif kind == "language":
            lang = str(p.get("language", "ru"))
            if lang not in ("en", "ru"):
                raise ValueError(f"Unsupported language {lang!r}")
            self.language = lang
            qm_note = self._refresh_open_quick_menu()
            summary = f"language={lang}{qm_note}"

        else:
            raise ValueError(f"Unsupported Virtual Lab event kind: {kind!r}")

        rec = LabStepRecord(len(self.history), self.clock_ms, kind, summary, self.active_screen)
        self.history.append(rec)
        return rec

    def snapshot_state(self) -> dict[str, Any]:
        """Return a deterministic JSON-serializable state snapshot."""
        sa = self.smeter.snapshot("A")
        sb = self.smeter.snapshot("B")
        scan_plan = self.smart_scan.resolve_active_set(self.catalog, now_ms=self.clock_ms)
        return {
            "notice": SIMULATION_NOTICE,
            "is_cpu_emulation": False,
            "clock_ms": self.clock_ms,
            "active_screen": self.active_screen,
            "theme_bank": self.theme_bank,
            "language": self.language,
            "vfo_a": {"freq_mhz": self.vfo_freq_hz["A"] / 1e6, "mode": self.vfo_mode["A"], "level": sa.level, "peak": sa.peak_level, "rx_active": sa.rx_active},
            "vfo_b": {"freq_mhz": self.vfo_freq_hz["B"] / 1e6, "mode": self.vfo_mode["B"], "level": sb.level, "peak": sb.peak_level, "rx_active": sb.rx_active},
            "battery": {"compact": self.battery_readout.compact_text, "state": self.battery_readout.state, "slot": self.battery_readout.slot_name},
            "sd": {"present": self.sd_present, "full": self.sd_full, "recording_active": self.recording_active},
            "gps": {"enabled": self.gps_enabled, "fix": self.gps_fix, "lat": self.gps_lat, "lon": self.gps_lon},
            "lock": {"key_locked": self.key_locked, "lock_mode": self.lock_mode, "ptt_active": self.ptt_active},
            "profile": self.last_profile_tx.profile_name if self.last_profile_tx else "Default",
            "protected_tx_power": self.radio_state.get("tx_power"),
            "rf_events_logged": len(self.rf_logger.events),
            "smart_scan_active_count": len(scan_plan.active_channels),
            "replay": {
                "active": bool(self.replay_ctrl and self.replay_ctrl._active),
                "status": self.replay_ctrl.result.status if (self.replay_ctrl and self.replay_ctrl.result) else "idle",
                "paused": self.replay_ctrl.paused if self.replay_ctrl else False,
                "position_ms": self.replay_ctrl.position_ms if self.replay_ctrl else 0,
                "selected_file": (
                    self.replay_ctrl.result.selected.filename
                    if (self.replay_ctrl and self.replay_ctrl.result and self.replay_ctrl.result.selected)
                    else None
                ),
            },
            "quick_menu": {
                "open": bool(self.quick_menu_nav and self.quick_menu_nav.is_open),
                "language": (
                    self.quick_menu_nav.resolved.context.language
                    if self.quick_menu_nav is not None
                    else self.language
                ),
                "cursor": self.quick_menu_nav.cursor if self.quick_menu_nav else -1,
                "selected_action": (
                    self.quick_menu_nav.current().action_id
                    if (self.quick_menu_nav and self.quick_menu_nav.current() is not None)
                    else None
                ),
                "visible_actions": (
                    [a.action_id for a in self.quick_menu_nav.resolved.visible]
                    if self.quick_menu_nav
                    else []
                ),
            },
            "smart_scan": {
                "preset_id": scan_plan.preset_id,
                "active_groups": list(scan_plan.active_groups),
                "favorites_only": scan_plan.favorites_only,
                "hold_resume": scan_plan.hold_resume.name,
                "temp_avoid_count": scan_plan.active_temp_avoid_count,
                "active_channel_ids": [c.channel_id for c in scan_plan.active_channels],
            },
            "events_processed": len(self.history),
        }

    def state_sha256(self) -> str:
        """Canonical behavioral fingerprint including navigator, Smart Scan, S-meter history, and settings."""
        sa = self.smeter.snapshot("A")
        sb = self.smeter.snapshot("B")
        canonical = {
            "snapshot": self.snapshot_state(),
            "previous_screen": self.previous_screen,
            "smeter_history_a": list(sa.history),
            "smeter_history_b": list(sb.history),
            "radio_state": {k: str(v) for k, v in sorted(self.radio_state.items())},
            "last_key_outcome": self.last_key_result.outcome if self.last_key_result else None,
            "last_key_action": self.last_key_result.action_id if self.last_key_result else None,
        }
        blob = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()

    def render_current_frame(self, *, font_path: Path | None = None):
        """Render the current Virtual Lab active screen at exact native 1x 320x280 resolution."""
        if self.active_screen == "quick-menu":
            resolved = self.quick_menu_nav.resolved if self.quick_menu_nav else resolve_quick_menu(DEFAULT_PRO_ORDER, self._radio_context())
            sel = self.quick_menu_nav.cursor if self.quick_menu_nav else 0
            return render_quick_menu_preview(resolved, bank=self.theme_bank, selected_index=sel, font_path=font_path)
        if self.active_screen == "instant-replay" and self.replay_ctrl and self.replay_ctrl.result:
            return render_instant_replay_preview(
                self.replay_ctrl.result,
                position_ms=self.replay_ctrl.position_ms,
                bank=self.theme_bank,
                language=self.language,
                font_path=font_path,
            )
        if self.active_screen == "battery":
            return render_battery_pro_preview(self.battery_reading, bank=self.theme_bank, font_path=font_path)
        if self.active_screen == "smart-scan":
            plan = self.smart_scan.resolve_active_set(self.catalog, now_ms=self.clock_ms)
            return render_smart_scan_preview(plan, bank=self.theme_bank, font_path=font_path)
        if self.active_screen == "profile" and self.last_profile_tx is not None:
            return render_profile_preview(self.last_profile_tx, bank=self.theme_bank, language=self.language, font_path=font_path)
        # Default operating screen: Dual Watch with live S-Meter Pro + Battery Pro status
        return render_smeter_pro_preview(
            self.smeter,
            bank=self.theme_bank,
            freq_a=f"{self.vfo_freq_hz['A']/1e6:.3f}",
            freq_b=f"{self.vfo_freq_hz['B']/1e6:.3f}",
            font_path=font_path,
        )


def replay_scenario(events: Sequence[LabEvent]) -> ReplayTranscript:
    """Deterministically execute a sequence of LabEvents from a clean Virtual Lab instance."""
    lab = ID52VirtualLab()
    steps = tuple(lab.apply_event(ev) for ev in events)
    return ReplayTranscript(
        steps=steps,
        final_state=lab.snapshot_state(),
        state_sha256=lab.state_sha256(),
    )


def default_demo_scenario() -> tuple[LabEvent, ...]:
    """Cross-feature regression scenario exercising keys, dual RX, battery, SD, replay, and profiles."""
    return (
        LabEvent(1000, "battery", {"decivolts": 78, "source": "li-ion"}),
        LabEvent(1500, "rx", {"vfo": "A", "level": 11, "squelch_open": True, "frequency_hz": 145_500_000, "mode": "FM"}),
        LabEvent(3200, "rx", {"vfo": "A", "level": 0, "squelch_open": False}),
        LabEvent(4000, "key", {"key": "MIC_B", "duration_ms": 1200}),  # long press -> Instant Replay Lite
        LabEvent(6000, "replay_advance", {"delta_ms": 2000}),
        # Live RX arrives on VFO B -> automatically pauses Instant Replay!
        LabEvent(7000, "rx", {"vfo": "B", "level": 9, "squelch_open": True, "frequency_hz": 438_200_000, "mode": "FM"}),
        LabEvent(9500, "rx", {"vfo": "B", "level": 0, "squelch_open": False}),
        LabEvent(10000, "key", {"key": "BACK"}),
        LabEvent(11000, "profile", {"name": "Outdoor"}),  # Switches to Daylight / Teal (White)
        LabEvent(12000, "battery", {"decivolts": 64, "source": "li-ion"}),  # Low battery alert
        LabEvent(13000, "key", {"key": "QUICK"}),
        LabEvent(14000, "quick_menu", {"op": "move", "delta": 2}),
    )
