"""Essentials 03 (Issue #31): S-Meter Pro offline trace model, prototype, and 1x preview.

Traced on official original ID-52A/E 1.26 and 1.27 component1.bin:
- 14-segment S-meter draw primitive: 0xfff11cfa..0xfff11dec (+8 shift in 1.26), reading segment table
  0xffe073e4 = (8, 6, 8, 9, 8, 12) (138x12 px total with 2 px gaps) and theme words 6 (idle) / 7 (active).
- Operating S-meter dispatcher: 0xfff1b741 -> 0xfff1b6b2 (+8 shift in 1.26), reading live RAM snapshot
  at 0x00ff8000 vs cached previous snapshot at 0x00ff8a38 (stride 0xa38):
    Single VFO (bit 6 of 0x00ff8008 == 0): meter byte at 0x00ff8073, left-mute flags at 0x00ff8072.
    Dual Watch (bit 6 of 0x00ff8008 == 1, band stride 0xb4):
      Band A (band=0): meter byte 0x00ff8127, flags 0x00ff8126.
      Band B (band=1): meter byte 0x00ff81db, flags 0x00ff81da.
- Packed S-meter byte bit layout (0xfff1b6c1..0xfff1b73e):
    bits 7..4: relative receive/TX level 0..14 (0..0xe)
    bit 3:     segment-0 blanking / squelch-closed flag (passed as R2 to 0xfff11cfa)
    bits 2..1: meter active/visible gate (TST #0x6; 0 = hidden/idle)

Strictly offline prototype using relative S-meter segment units (0..14) only — never claims
calibrated dBm without hardware RF signal-generator measurements.
"""

from collections import deque
from dataclasses import dataclass
from pathlib import Path

FRAME_SIZE = (320, 280)
RAM_LIVE_SNAPSHOT = 0x00FF8000
RAM_PREV_SNAPSHOT = 0x00FF8A38
RAM_SNAPSHOT_STRIDE = 0x0A38
SINGLE_SMETER_OFFSET = 0x073
DUAL_BAND_A_SMETER_OFFSET = 0x127
DUAL_BAND_B_SMETER_OFFSET = 0x1DB
DUAL_BAND_STRIDE = 0xB4

SEGMENTS_TABLE = (8, 6, 8, 9, 8, 12)
MAX_SEGMENTS = 14
METER_WIDTH_PX = 138
METER_HEIGHT_PX = 12
UNITS_LABEL = "relative S-segments (0..14, uncalibrated)"

MIN_HISTORY_LEN = 8
MAX_HISTORY_LEN = 64
DEFAULT_HISTORY_LEN = 32
DEFAULT_PEAK_HOLD_MS = 2000
DEFAULT_DECAY_STEP_MS = 250


@dataclass(frozen=True)
class DecodedSMeterByte:
    """Bitfield decode matching 0xfff1b6c1..0xfff1b73e."""

    level: int                # 0..14 (clamped to 14 if raw upper nibble == 15)
    squelch_seg0_blank: bool  # bit 3: forces segment 0 idle when True
    active_visible: bool      # bits 2..1 != 0

    @property
    def is_rx_active(self) -> bool:
        return self.active_visible and (not self.squelch_seg0_blank) and self.level > 0


def decode_smeter_byte(raw: int) -> DecodedSMeterByte:
    if not isinstance(raw, int) or not (0 <= raw <= 0xFF):
        raise ValueError(f"S-meter byte must be in 0..255, got {raw!r}")
    level = min(MAX_SEGMENTS, (raw >> 4) & 0x0F)
    squelch_blank = bool((raw >> 3) & 0x01)
    active = bool(raw & 0x06)
    return DecodedSMeterByte(level=level, squelch_seg0_blank=squelch_blank, active_visible=active)


def encode_smeter_byte(level: int, *, squelch_seg0_blank: bool = False, active_visible: bool = True) -> int:
    if not (0 <= level <= MAX_SEGMENTS):
        raise ValueError(f"level must be in 0..{MAX_SEGMENTS}, got {level}")
    return (level << 4) | (0x08 if squelch_seg0_blank else 0) | (0x02 if active_visible else 0)


def format_rx_duration(duration_ms: int) -> str:
    """Format RX duration as MM:SS clamped to 99:59 (5 fixed chars)."""
    total_sec = max(0, duration_ms // 1000)
    minutes = min(99, total_sec // 60)
    seconds = 59 if total_sec >= 99 * 60 + 59 else total_sec % 60
    return f"{minutes:02d}:{seconds:02d}"


@dataclass(frozen=True)
class VfoSnapshot:
    vfo: str
    level: int
    peak_level: int
    rx_active: bool
    current_rx_ms: int
    last_rx_ms: int
    rx_event_count: int
    history: tuple[int, ...]
    units: str = UNITS_LABEL


class _VfoChannel:
    def __init__(self, vfo: str, history_len: int):
        self.vfo = vfo
        self.history: deque[int] = deque((0,) * history_len, maxlen=history_len)
        self.level = 0
        self.peak_level = 0
        self.peak_timestamp_ms = 0
        self.last_decay_ms = 0
        self._decay_started = False
        self.rx_active = False
        self.rx_start_ms = 0
        self.current_rx_ms = 0
        self.last_rx_ms = 0
        self.rx_event_count = 0

    def reset_peak(self, timestamp_ms: int = 0) -> None:
        self.peak_level = self.level
        self.peak_timestamp_ms = timestamp_ms
        self.last_decay_ms = timestamp_ms
        self._decay_started = False

    def update(self, decoded: DecodedSMeterByte, timestamp_ms: int,
               peak_hold_ms: int, decay_step_ms: int) -> VfoSnapshot:
        effective_level = decoded.level if decoded.is_rx_active else 0
        self.level = effective_level
        self.history.append(effective_level)

        # RX start / hold / end transition tracking
        if decoded.is_rx_active:
            if not self.rx_active:
                self.rx_active = True
                self.rx_start_ms = timestamp_ms
                self.current_rx_ms = 0
                self.rx_event_count += 1
            else:
                self.current_rx_ms = max(0, timestamp_ms - self.rx_start_ms)
        else:
            if self.rx_active:
                self.last_rx_ms = max(0, timestamp_ms - self.rx_start_ms)
                self.rx_active = False
                self.current_rx_ms = 0

        # Peak hold with bounded hold window and cadence-invariant deterministic decay
        if effective_level >= self.peak_level:
            self.peak_level = effective_level
            self.peak_timestamp_ms = timestamp_ms
            self.last_decay_ms = timestamp_ms
            self._decay_started = False
        elif self.peak_level > effective_level:
            hold_end = self.peak_timestamp_ms + peak_hold_ms
            if timestamp_ms >= hold_end:
                if not self._decay_started:
                    extra_steps = (timestamp_ms - hold_end) // decay_step_ms
                    steps = 1 + extra_steps
                    self.peak_level = max(effective_level, self.peak_level - steps)
                    self.last_decay_ms = hold_end + extra_steps * decay_step_ms
                    self._decay_started = True
                else:
                    steps = (timestamp_ms - self.last_decay_ms) // decay_step_ms
                    if steps > 0:
                        self.peak_level = max(effective_level, self.peak_level - steps)
                        self.last_decay_ms += steps * decay_step_ms

        return self.snapshot()

    def snapshot(self) -> VfoSnapshot:
        return VfoSnapshot(
            vfo=self.vfo,
            level=self.level,
            peak_level=self.peak_level,
            rx_active=self.rx_active,
            current_rx_ms=self.current_rx_ms,
            last_rx_ms=self.last_rx_ms,
            rx_event_count=self.rx_event_count,
            history=tuple(self.history),
        )


class SMeterProTracker:
    """Bounded dual-VFO S-Meter Pro engine (peak hold, relative history, RX duration)."""

    def __init__(
        self,
        *,
        history_len: int = DEFAULT_HISTORY_LEN,
        peak_hold_ms: int = DEFAULT_PEAK_HOLD_MS,
        decay_step_ms: int = DEFAULT_DECAY_STEP_MS,
    ):
        if not (MIN_HISTORY_LEN <= history_len <= MAX_HISTORY_LEN):
            raise ValueError(f"history_len must be in {MIN_HISTORY_LEN}..{MAX_HISTORY_LEN}")
        if peak_hold_ms < 0 or decay_step_ms <= 0:
            raise ValueError("peak_hold_ms must be >= 0 and decay_step_ms > 0")
        self.history_len = history_len
        self.peak_hold_ms = peak_hold_ms
        self.decay_step_ms = decay_step_ms
        self._vfos = {
            "A": _VfoChannel("A", history_len),
            "B": _VfoChannel("B", history_len),
        }

    def update(self, vfo: str, raw_smeter_byte: int, timestamp_ms: int) -> VfoSnapshot:
        if vfo not in self._vfos:
            raise ValueError(f"Unknown VFO {vfo!r}; expected 'A' or 'B'")
        decoded = decode_smeter_byte(raw_smeter_byte)
        return self._vfos[vfo].update(decoded, timestamp_ms, self.peak_hold_ms, self.decay_step_ms)

    def snapshot(self, vfo: str) -> VfoSnapshot:
        if vfo not in self._vfos:
            raise ValueError(f"Unknown VFO {vfo!r}; expected 'A' or 'B'")
        return self._vfos[vfo].snapshot()

    def reset_peak(self, vfo: str | None = None, timestamp_ms: int = 0) -> None:
        targets = (self._vfos[vfo],) if vfo is not None else tuple(self._vfos.values())
        for ch in targets:
            ch.reset_peak(timestamp_ms)

    def memory_budget(self) -> dict:
        """Return exact static C-struct RAM footprint (zero heap allocation)."""
        # Per VFO: history_len uint8 ring + uint8 head/level/peak/flags (4 B) + 3x uint32 timestamps/durations (12 B)
        per_vfo_bytes = self.history_len + 16
        return {
            "history_samples_per_vfo": self.history_len,
            "bytes_per_vfo": per_vfo_bytes,
            "total_dual_vfo_bytes": per_vfo_bytes * 2,
            "dynamic_heap_bytes": 0,
            "recommended_sample_cadence_ms": 100,
            "units": UNITS_LABEL,
        }


def render_smeter_pro_preview(
    tracker: SMeterProTracker,
    *,
    bank: int = 1,
    freq_a: str = "145.500",
    freq_b: str = "433.500",
    font_path: Path | None = None,
):
    """Render a 1x native 320x280 Dual-Watch S-Meter Pro preview for both VFOs and both themes."""
    from PIL import Image, ImageDraw, ImageFont

    day = bank == 0
    colors = {
        "bg": "#ffffff" if day else "#000000",
        "strip": "#a4a5a4" if day else "#393c39",
        "divider": "#7b797b",
        "ink": "#142024" if day else "#eec26a",
        "muted": "#5c6f73" if day else "#9b8e7e",
        "active": "#0d7a7a" if day else "#f5a623",
        "active_ink": "#ffffff" if day else "#0e1012",
        "idle_chip": "#76898c" if day else "#211d18",
        "idle_ink": "#f4f6f5" if day else "#9e886e",
        "meter_active": "#10857b" if day else "#f6a520",
        "meter_idle": "#cddad5" if day else "#312820",
        "peak": "#d56920" if day else "#ffe294",
        "hist_bg": "#eef3f2" if day else "#15181c",
        "hist_border": "#8ba5a4" if day else "#5a5041",
    }
    if font_path and Path(font_path).is_file():
        font_big = ImageFont.truetype(str(font_path), 40)
        font_med = ImageFont.truetype(str(font_path), 28)
        font_small = ImageFont.truetype(str(font_path), 10)
        font_badge = ImageFont.truetype(str(font_path), 11)
    else:
        font_big = font_med = font_small = font_badge = ImageFont.load_default()

    canvas = Image.new("RGB", FRAME_SIZE, colors["bg"])
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, 319, 23), fill=colors["strip"])
    draw.text((8, 6), "S-METER PRO · RELATIVE 0..14", font=font_small,
              fill="#142024" if day else "#d8cfc0")
    draw.text((312, 6), "12:34", font=font_small, anchor="ra",
              fill="#142024" if day else "#d8cfc0")

    def draw_meter_and_history(snap: VfoSnapshot, meter_y: int, hist_y: int):
        # 14-segment traced S-meter at x=58..195 (138x12 px)
        x = 58
        for seg in range(MAX_SEGMENTS):
            w, h = SEGMENTS_TABLE[(seg // 5) * 2:(seg // 5) * 2 + 2]
            top = meter_y + SEGMENTS_TABLE[5] - h
            bot = meter_y + SEGMENTS_TABLE[5] - 1
            fill = colors["meter_active"] if seg < snap.level else colors["meter_idle"]
            draw.rectangle((x, top, x + w - 1, bot), fill=fill)
            # Peak-hold cap directly above the peak segment (zero overlap)
            if snap.peak_level > 0 and seg == snap.peak_level - 1:
                draw.rectangle((x, meter_y - 3, x + w - 1, meter_y - 1), fill=colors["peak"])
            x += w + 2

        # Bounded relative signal history sparkline directly beneath meter (58..195, height 16 px)
        hx0, hy0, hx1, hy1 = 58, hist_y, 195, hist_y + 16
        draw.rectangle((hx0, hy0, hx1, hy1), fill=colors["hist_bg"], outline=colors["hist_border"])
        n = len(snap.history)
        inner_w = hx1 - hx0 - 2
        inner_h = hy1 - hy0 - 2
        for i, val in enumerate(snap.history):
            px0 = hx0 + 1 + (i * inner_w) // n
            px1 = max(px0, hx0 + 1 + ((i + 1) * inner_w) // n - 1)
            bar_h = (val * inner_h) // MAX_SEGMENTS
            if bar_h > 0:
                draw.rectangle((px0, hy1 - 1 - bar_h, px1, hy1 - 1), fill=colors["meter_active"])

        # RX duration / peak status on right (x=204..314, strictly within 320 px frame)
        if snap.rx_active:
            rx_text = f"RX {format_rx_duration(snap.current_rx_ms)}"
            rx_color = colors["peak"]
        elif snap.last_rx_ms > 0:
            rx_text = f"LAST {format_rx_duration(snap.last_rx_ms)}"
            rx_color = colors["muted"]
        else:
            rx_text = "IDLE"
            rx_color = colors["muted"]
        draw.text((204, meter_y + 1), rx_text, font=font_small, fill=rx_color)
        draw.text((204, hist_y + 3), f"S{snap.level:02d} PK {snap.peak_level:02d}",
                  font=font_small, fill=colors["ink"])

    # Band A (upper, y=24..183)
    draw.rounded_rectangle((2, 26, 50, 41), radius=3, fill=colors["active"])
    draw.text((26, 33), "A", font=font_badge, anchor="mm", fill=colors["active_ink"])
    draw.text((58, 28), "FM", font=font_badge, fill=colors["ink"])
    draw.text((160, 82), freq_a, font=font_big, anchor="mm", fill=colors["ink"])
    draw_meter_and_history(tracker.snapshot("A"), meter_y=138, hist_y=156)

    # Traced Dual Watch horizontal divider at (0, 184, 319, 185)
    draw.rectangle((0, 184, 319, 185), fill=colors["divider"])

    # Band B (lower, y=186..279)
    draw.rounded_rectangle((2, 188, 50, 203), radius=3, fill=colors["idle_chip"])
    draw.text((26, 195), "B", font=font_badge, anchor="mm", fill=colors["idle_ink"])
    draw.text((58, 190), "DV", font=font_badge, fill=colors["muted"])
    draw.text((150, 218), freq_b, font=font_med, anchor="mm", fill=colors["ink"])
    draw_meter_and_history(tracker.snapshot("B"), meter_y=244, hist_y=260)
    return canvas
