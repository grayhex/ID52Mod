"""Essentials 02 (Issue #30): Battery Pro offline trace model, prototype, and 1x preview.

Traced on official original ID-52A/E 1.26 and 1.27 component1.bin:
- Voltage info screen numeric formatter: 0xfff1610e..0xfff16231 (+8 shift in 1.26).
  Voltage is stored as an unsigned 8-bit integer in tenths of a volt (decivolts, 0.1 V):
    0x00 -> " ---V" (unavailable)
    0xFF -> "HI Voltage" (over-voltage warning)
    1..254 -> exact 5-char fixed-width "%4.1fV" (e.g. " 7.8V", "13.8V") via DIVU #0xa.
- Battery pack IDs (0xfff16233): BP-271, BP-272, BP-307 (plus Dry Battery / External / No Battery).
- Status-strip battery dispatcher: 0xfff16599..0xfff165c9 indexing 0xffe3d94c (8 roles) at (3, 1, 36, 22).

Strictly offline voltage-only readout: retains voltage-only display because stock firmware carries
no chemistry-calibrated state-of-charge percentage table. Preserves factory calibration, charging,
and battery protection behavior untouched.
"""

from dataclasses import dataclass
from pathlib import Path

FRAME_SIZE = (320, 280)
STATUS_BATTERY_TABLE = 0x3D94C
STATUS_BATTERY_RECT = (3, 1, 36, 22)
STATUS_USB_COM_RECT = (40, 1, 69, 22)
STATUS_VOX_RECT = (74, 1, 108, 22)

# Verified collision-free readout slots derived from 0x159a8 geometry table:
# 1. Compact status-strip slot when USB-COM is inactive (between battery x<=36 and VOX x>=74).
SLOT_STATUS_STRIP = (40, 2, 72, 21)
# 2. Operating top-right row fallback when USB-COM occupies (40..69), clear of ATT and REC (302..317).
SLOT_OPERATING_TOP = (242, 26, 298, 42)

VOLTAGE_BLANK = 0x00
VOLTAGE_HI = 0xFF
DEFAULT_LOW_BATTERY_DECIVOLTS = 66  # 6.6 V nominal warning display highlight (display-only)
DEFAULT_CADENCE_MS = 1000

STATUS_NIBBLE_ROLES: dict[int, tuple[int, str]] = {
    0: (445, "blank"),
    1: (121, "empty"),
    2: (122, "one"),
    3: (123, "two"),
    4: (124, "three"),
    5: (126, "blue"),   # external DC / full blue
    6: (127, "bolt"),   # charging
    7: (125, "low"),    # low battery red
}

PACK_TYPES = ("BP-271", "BP-272", "BP-307", "DRY", "EXTERNAL", "NONE")


@dataclass(frozen=True)
class BatteryReading:
    """Verified stock-shaped battery/voltage reading."""

    decivolts: int  # 0=blank, 1..254=0.1V..25.4V, 255=HI Voltage
    source: str = "li-ion"  # "li-ion", "dry", "external", "none"
    charging: bool = False
    pack: str = "BP-272"
    status_nibble: int = 4  # upper nibble of status byte (0..7)
    usb_com_active: bool = False
    timestamp_ms: int = 0


@dataclass(frozen=True)
class CompactBatteryReadout:
    """Formatted compact voltage readout ready for native 320x280 placement."""

    stock_text: str        # Exact 0xfff1610e text (" 7.8V", " ---V", "HI Voltage")
    compact_text: str      # Compact display text ("7.8V", "CHG", "HI V", "---V")
    state: str             # "normal", "low", "charging", "external", "hi-voltage", "unavailable"
    tone: str              # "normal", "warn", "accent", "external", "muted"
    slot_name: str         # "status-strip" or "operating-top"
    bounds: tuple[int, int, int, int]
    fits_bounds: bool
    percentage_supported: bool = False
    percentage_note: str = "Voltage-only: uncalibrated percentage withheld pending measured pack discharge curves."


def decode_status_nibble(status_byte: int) -> tuple[int, str]:
    """Decode bits 7..4 of the status-strip byte matching 0xfff16599 (SHLR #0x4)."""
    nibble = (status_byte >> 4) & 0x0F
    if nibble not in STATUS_NIBBLE_ROLES:
        raise ValueError(f"Unsupported battery status nibble: {nibble}")
    return STATUS_NIBBLE_ROLES[nibble]


def format_stock_voltage(decivolts: int) -> str:
    """Reproduce 0xfff16160..0xfff16231 integer decivolt formatting byte-for-byte."""
    if not isinstance(decivolts, int) or not (0 <= decivolts <= 255):
        raise ValueError(f"decivolts must be an integer in 0..255, got {decivolts!r}")
    if decivolts == VOLTAGE_BLANK:
        return " ---V"
    if decivolts == VOLTAGE_HI:
        return "HI Voltage"
    tenths = decivolts % 10
    ones = (decivolts // 10) % 10
    tens = (decivolts // 100) % 10
    tens_ch = str(tens) if decivolts >= 100 else " "
    return f"{tens_ch}{ones}.{tenths}V"


def _rects_overlap(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def compact_battery_readout(
    reading: BatteryReading,
    *,
    low_threshold_dv: int = DEFAULT_LOW_BATTERY_DECIVOLTS,
) -> CompactBatteryReadout:
    """Build a bounded, collision-free compact voltage readout from a traced reading."""
    if reading.pack not in PACK_TYPES:
        raise ValueError(f"Unsupported pack type: {reading.pack}")
    if reading.status_nibble not in STATUS_NIBBLE_ROLES:
        raise ValueError(f"Unsupported status nibble: {reading.status_nibble}")

    stock_text = format_stock_voltage(reading.decivolts)
    if reading.usb_com_active:
        slot_name, bounds = "operating-top", SLOT_OPERATING_TOP
    else:
        slot_name, bounds = "status-strip", SLOT_STATUS_STRIP

    if reading.decivolts == VOLTAGE_HI:
        state, tone, compact = "hi-voltage", "warn", "HI V"
    elif reading.charging or reading.status_nibble == 6:
        state, tone = "charging", "accent"
        compact = "CHG" if slot_name == "status-strip" else (
            f"CHG {stock_text.strip()}" if reading.decivolts not in (0, 255) else "CHG"
        )
    elif reading.decivolts == VOLTAGE_BLANK or reading.source == "none":
        state, tone, compact = "unavailable", "muted", "---V"
    elif reading.source == "external" or reading.status_nibble == 5:
        state, tone = "external", "external"
        compact = stock_text.strip() if slot_name == "status-strip" else f"EXT {stock_text.strip()}"
    elif reading.status_nibble in (1, 7) or reading.decivolts <= low_threshold_dv:
        state, tone, compact = "low", "warn", stock_text.strip()
    else:
        state, tone, compact = "normal", "normal", stock_text.strip()

    box_w = bounds[2] - bounds[0] + 1
    # Compact 10 px Inter characters average <= 6 px; enforce conservative pixel-width ceiling.
    max_chars = box_w // 6
    fits = len(compact) <= max_chars and bounds[0] >= 0 and bounds[2] < FRAME_SIZE[0]
    if slot_name == "status-strip":
        fits = fits and not _rects_overlap(bounds, STATUS_BATTERY_RECT) and not _rects_overlap(bounds, STATUS_VOX_RECT)
    return CompactBatteryReadout(
        stock_text=stock_text,
        compact_text=compact,
        state=state,
        tone=tone,
        slot_name=slot_name,
        bounds=bounds,
        fits_bounds=fits,
        percentage_supported=False,
    )


class BatteryMonitor:
    """Cadence-gated dirty-diff monitor mirroring stock event-driven status updates."""

    def __init__(self, *, cadence_ms: int = DEFAULT_CADENCE_MS):
        if cadence_ms <= 0:
            raise ValueError("cadence_ms must be positive")
        self.cadence_ms = cadence_ms
        self._last_readout: CompactBatteryReadout | None = None
        self._last_update_ms: int | None = None
        self.redraw_count = 0

    def poll(self, reading: BatteryReading) -> tuple[bool, CompactBatteryReadout]:
        """Return (should_redraw, readout). Redraws immediately on state/alert change or cadence."""
        readout = compact_battery_readout(reading)
        if self._last_readout is None:
            self._last_readout = readout
            self._last_update_ms = reading.timestamp_ms
            self.redraw_count += 1
            return True, readout

        urgent = (
            readout.state != self._last_readout.state
            or readout.slot_name != self._last_readout.slot_name
        )
        elapsed = reading.timestamp_ms - (self._last_update_ms or 0)
        changed_text = readout.compact_text != self._last_readout.compact_text
        if urgent or (changed_text and elapsed >= self.cadence_ms):
            self._last_readout = readout
            self._last_update_ms = reading.timestamp_ms
            self.redraw_count += 1
            return True, readout
        return False, self._last_readout


def render_battery_pro_preview(
    reading: BatteryReading,
    *,
    bank: int = 1,
    font_path: Path | None = None,
):
    """Render a 1x native 320x280 operator frame with the Battery Pro compact voltage readout."""
    from PIL import Image, ImageDraw, ImageFont

    day = bank == 0
    readout = compact_battery_readout(reading)
    colors = {
        "bg": "#ffffff" if day else "#000000",
        "strip": "#a4a5a4" if day else "#393c39",
        "well": "#eef3f2" if day else "#181b1f",
        "border": "#5c6f73" if day else "#6d5b44",
        "normal": "#142024" if day else "#eec26a",
        "accent": "#085757" if day else "#f5a623",
        "warn": "#c93b32" if day else "#e85444",
        "external": "#1f5a9e" if day else "#5bb4e8",
        "muted": "#36464a" if day else "#9b8e7e",
    }
    if font_path and Path(font_path).is_file():
        font_pill = ImageFont.truetype(str(font_path), 10)
        font_freq = ImageFont.truetype(str(font_path), 44)
        font_meta = ImageFont.truetype(str(font_path), 12)
    else:
        font_pill = ImageFont.load_default()
        font_freq = ImageFont.load_default()
        font_meta = ImageFont.load_default()

    canvas = Image.new("RGB", FRAME_SIZE, colors["bg"])
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, 319, 23), fill=colors["strip"])

    # Stock battery glyph outline at (3, 1, 36, 22)
    batt_outline = colors["warn"] if readout.state in ("low", "hi-voltage") else colors["accent"]
    draw.rounded_rectangle((5, 6, 30, 17), radius=2, fill=colors["well"], outline=batt_outline)
    draw.rectangle((31, 9, 33, 14), fill=batt_outline)
    if readout.state == "external":
        draw.rectangle((7, 8, 28, 15), fill=colors["external"])
    elif readout.state == "charging":
        draw.polygon(((19, 7), (14, 12), (18, 12), (16, 16), (23, 11), (19, 11)), fill=colors["accent"])
    elif readout.state in ("low", "hi-voltage"):
        draw.rectangle((23, 8, 28, 15), fill=colors["warn"])
    elif readout.state == "normal":
        for left in (23, 15, 7):
            draw.rectangle((left, 8, left + 5, 15), fill=colors["accent"])

    if reading.usb_com_active:
        draw.rounded_rectangle((41, 3, 68, 20), radius=2, fill=colors["well"], outline=colors["border"])
        draw.text((54, 11), "USB", font=font_pill, anchor="mm", fill=colors["accent"])

    # Compact Battery Pro voltage pill inside verified non-overlapping bounds
    bx0, by0, bx1, by1 = readout.bounds
    pill_fg = colors[readout.tone]
    pill_edge = colors["warn"] if readout.tone == "warn" else colors["border"]
    draw.rounded_rectangle((bx0, by0, bx1, by1), radius=3, fill=colors["well"], outline=pill_edge)
    draw.text(((bx0 + bx1) // 2, (by0 + by1) // 2), readout.compact_text,
              font=font_pill, anchor="mm", fill=pill_fg)

    draw.text((314, 12), "12:34", font=font_pill, anchor="rm", fill=colors["normal"])
    # Operator VFO context
    draw.rounded_rectangle((2, 26, 50, 41), radius=3, fill=colors["accent"])
    draw.text((26, 33), "MAIN", font=font_pill, anchor="mm", fill="#ffffff" if day else "#0e1012")
    draw.text((58, 28), "FM", font=font_meta, fill=colors["normal"])
    draw.text((160, 88), "145.500", font=font_freq, anchor="mm", fill=colors["normal"])
    info_line = f"{reading.pack} · {readout.stock_text.strip()} · {readout.state.upper()}"
    draw.text((160, 232), info_line, font=font_meta, anchor="mm", fill=colors["muted"])
    draw.text((160, 250), "Voltage-only (no uncalibrated %)", font=font_pill, anchor="mm", fill=colors["muted"])
    return canvas
