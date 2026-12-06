"""Essentials 04 (Issue #32): Instant Replay Lite offline trace model, prototype, and 1x preview.

Traced on official original ID-52A/E 1.26 and 1.27 component1.bin:
- FATFS Voice Recorder directory: "C:\\ID-52\\VoiceRec" (0x647f8 / 0x64850 -> 0xfff6ca73,
  0xfff71007, 0xfff71a43, 0xfff72654, 0xfff72c56) and ".wav" (0x647e4 -> 0xfff6c816).
- Live player transport UI (0xfff297d9..0xfff29846, +8 byte shift in 1.26):
    0x00ff803c (u32): current playback position
    0x00ff8040 (u32): total track duration
    0x00ff8044 (u8):  file-valid flag
    0x00ff8046 (u8):  playback-active flag (progress bar at 0xffe159a8 + 0x37a0)
    Transport icon roles: 408 (play), 409 (pause), 410, 411.

Strictly offline read-only shortcut prototype: reuses the stock completed-file WAV player
instead of allocating a rolling audio buffer. Never alters or deletes recordings, and never
interferes with live receive or active recording.
"""

from dataclasses import dataclass, replace
from pathlib import Path

FRAME_SIZE = (320, 280)
FATFS_VOICEREC_PATH = r"C:\ID-52\VoiceRec"
WAV_MIN_HEADER_BYTES = 44

RAM_PLAYER_POS = 0x00FF803C
RAM_PLAYER_TOTAL = 0x00FF8040
RAM_PLAYER_VALID = 0x00FF8044
RAM_PLAYER_PLAYING = 0x00FF8046
PLAYER_PROGRESS_RECT_OFFSET = 0x37A0
TRANSPORT_ROLES = {"play": 408, "pause": 409, "stop": 410, "rec": 411}


@dataclass(frozen=True)
class RecordingEntry:
    """Immutable metadata for a stock microSD QSO recording under ID-52/VoiceRec."""

    filename: str
    folder: str              # e.g. "20261206"
    timestamp_iso: str       # e.g. "2026-12-06T12:30:15"
    duration_ms: int
    size_bytes: int
    completed: bool = True   # False while file is still open for active recording
    frequency_label: str | None = None

    @property
    def is_playable(self) -> bool:
        return (
            self.completed
            and self.filename.lower().endswith(".wav")
            and self.size_bytes >= WAV_MIN_HEADER_BYTES
            and self.duration_ms > 0
        )


@dataclass(frozen=True)
class SDCardState:
    present: bool = True
    full: bool = False
    recordings: tuple[RecordingEntry, ...] = ()


@dataclass(frozen=True)
class RadioAudioState:
    recording_active: bool = False
    playback_active: bool = False
    live_rx_active: bool = False
    previous_screen: str = "single-vfo"


@dataclass(frozen=True)
class ReplayResult:
    status: str                  # "playing", "paused-for-rx", "empty", "no-sd", "conflict-recording", "conflict-playback"
    message_en: str
    message_ru: str
    selected: RecordingEntry | None
    return_screen: str
    sd_full_advisory: bool = False
    uses_rolling_buffer: bool = False
    mutated_sd: bool = False


def select_latest_completed(sd: SDCardState) -> RecordingEntry | None:
    """Return the newest completed, valid .wav recording without mutating SD state."""
    playable = [rec for rec in sd.recordings if rec.is_playable]
    if not playable:
        return None
    return max(playable, key=lambda r: (r.timestamp_iso, r.folder, r.filename))


def trigger_instant_replay(
    sd: SDCardState,
    audio: RadioAudioState,
    *,
    yield_on_live_rx: bool = True,
) -> ReplayResult:
    """Evaluate stock-player entry guards and select the newest completed recording."""
    if not sd.present:
        return ReplayResult(
            status="no-sd",
            message_en="No microSD card inserted",
            message_ru="Нет microSD карты",
            selected=None,
            return_screen=audio.previous_screen,
        )
    if audio.recording_active:
        return ReplayResult(
            status="conflict-recording",
            message_en="Active recording in progress — stop REC first",
            message_ru="Идёт запись — сначала остановите REC",
            selected=None,
            return_screen=audio.previous_screen,
            sd_full_advisory=sd.full,
        )
    if audio.playback_active:
        return ReplayResult(
            status="conflict-playback",
            message_en="Player already active — returning to player",
            message_ru="Плеер уже активен",
            selected=None,
            return_screen=audio.previous_screen,
            sd_full_advisory=sd.full,
        )

    latest = select_latest_completed(sd)
    if latest is None:
        msg_en = "No completed recordings (SD full)" if sd.full else "No completed recordings"
        msg_ru = "Нет записей (SD заполнена)" if sd.full else "Нет завершённых записей"
        return ReplayResult(
            status="empty",
            message_en=msg_en,
            message_ru=msg_ru,
            selected=None,
            return_screen=audio.previous_screen,
            sd_full_advisory=sd.full,
        )

    if yield_on_live_rx and audio.live_rx_active:
        return ReplayResult(
            status="paused-for-rx",
            message_en="Yielded to live RX — press PLAY when squelch closes",
            message_ru="Пауза на время приёма (RX приоритет)",
            selected=latest,
            return_screen=audio.previous_screen,
            sd_full_advisory=sd.full,
        )

    return ReplayResult(
        status="playing",
        message_en=f"Playing {latest.filename}",
        message_ru=f"Воспроизведение {latest.filename}",
        selected=latest,
        return_screen=audio.previous_screen,
        sd_full_advisory=sd.full,
    )


class InstantReplayController:
    """Stateful wrapper managing playback start, live-RX yield, and return to previous screen."""

    def __init__(self, sd: SDCardState, audio: RadioAudioState, *, yield_on_live_rx: bool = True):
        self._sd = sd
        self._audio = audio
        self.yield_on_live_rx = yield_on_live_rx
        self.active_screen = audio.previous_screen
        self.result: ReplayResult | None = None
        self.position_ms = 0
        self.paused = False
        self._active = False

    def open_replay(self) -> ReplayResult:
        self.result = trigger_instant_replay(self._sd, self._audio, yield_on_live_rx=self.yield_on_live_rx)
        self.position_ms = 0
        self._active = self.result.status in ("playing", "paused-for-rx")
        if self.result.status in ("playing", "paused-for-rx", "empty", "no-sd"):
            self.active_screen = "instant-replay"
            self.paused = self.result.status == "paused-for-rx"
        return self.result

    def resume(self) -> str:
        """Resume playback after a live-RX pause, keeping result.status synchronized."""
        if not self._active or self.result is None or self.result.selected is None:
            return "idle"
        self.paused = False
        self.result = replace(
            self.result,
            status="playing",
            message_en=f"Playing {self.result.selected.filename}",
            message_ru=f"Воспроизведение {self.result.selected.filename}",
        )
        return "playing"

    def advance(self, delta_ms: int, *, live_rx_active: bool = False) -> str:
        if not self._active or self.result is None or self.result.selected is None:
            return "idle"
        if self.yield_on_live_rx and live_rx_active:
            self.paused = True
            self.result = replace(
                self.result,
                status="paused-for-rx",
                message_en="Yielded to live RX — press PLAY when squelch closes",
                message_ru="Пауза на время приёма (RX приоритет)",
            )
            return "paused-for-rx"
        if self.paused:
            return "paused"
        if self.result.status != "playing":
            self.result = replace(
                self.result,
                status="playing",
                message_en=f"Playing {self.result.selected.filename}",
                message_ru=f"Воспроизведение {self.result.selected.filename}",
            )
        self.position_ms = min(self.result.selected.duration_ms, self.position_ms + max(0, delta_ms))
        if self.position_ms >= self.result.selected.duration_ms:
            self.close_and_return()
            return "completed-returned"
        return "playing"

    def close_and_return(self) -> str:
        target = self.result.return_screen if self.result else self._audio.previous_screen
        self.active_screen = target
        self.paused = False
        self._active = False
        return self.active_screen


def _fmt_mmss(ms: int) -> str:
    sec = max(0, ms // 1000)
    return f"{min(99, sec // 60):02d}:{sec % 60:02d}"


def render_instant_replay_preview(
    result: ReplayResult,
    *,
    position_ms: int = 0,
    bank: int = 1,
    language: str = "ru",
    font_path: Path | None = None,
):
    """Render a 1x native 320x280 Instant Replay Lite overlay for both themes."""
    from PIL import Image, ImageDraw, ImageFont

    day = bank == 0
    colors = {
        "bg": "#ffffff" if day else "#000000",
        "strip": "#a4a5a4" if day else "#393c39",
        "card": "#f4f6f5" if day else "#15181c",
        "border": "#0d7a7a" if day else "#f5a623",
        "accent": "#0d7a7a" if day else "#f5a623",
        "warn": "#c93b32" if day else "#e85444",
        "ink": "#142024" if day else "#eec26a",
        "muted": "#5c6f73" if day else "#9b8e7e",
        "bar_bg": "#cddad5" if day else "#312820",
    }
    from .preview_fonts import load_preview_font_set

    font_hdr, font_big, font_small = load_preview_font_set(
        font_path, (13, 18, 11), require_cyrillic=(language == "ru"),
    )

    canvas = Image.new("RGB", FRAME_SIZE, colors["bg"])
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, 319, 23), fill=colors["strip"])
    draw.text((8, 6), "INSTANT REPLAY LITE", font=font_small, fill="#142024" if day else "#d8cfc0")
    draw.text((312, 6), "SD RO" if result.sd_full_advisory else "SD", font=font_small,
              anchor="ra", fill=colors["warn"] if result.sd_full_advisory else colors["accent"])

    draw.rounded_rectangle((12, 36, 307, 256), radius=6, fill=colors["card"],
                           outline=colors["warn"] if result.selected is None else colors["border"], width=2)
    title = "ПОСЛЕДНЯЯ ЗАПИСЬ" if language == "ru" else "LAST RECORDING"
    draw.text((24, 48), title, font=font_hdr, fill=colors["accent"])

    if result.selected is not None:
        rec = result.selected
        draw.text((24, 78), rec.filename, font=font_big, fill=colors["ink"])
        sub = f"{rec.folder} · {rec.frequency_label or 'QSO WAV'} · {rec.size_bytes // 1024} KB"
        draw.text((24, 106), sub, font=font_small, fill=colors["muted"])
        # Progress bar
        bx0, by0, bx1, by1 = 24, 142, 294, 156
        draw.rectangle((bx0, by0, bx1, by1), fill=colors["bar_bg"])
        frac = min(1.0, max(0.0, position_ms / rec.duration_ms)) if rec.duration_ms else 0.0
        fill_w = int((bx1 - bx0) * frac)
        if fill_w > 0:
            draw.rectangle((bx0, by0, bx0 + fill_w, by1), fill=colors["accent"])
        draw.text((24, 166), f"{_fmt_mmss(position_ms)} / {_fmt_mmss(rec.duration_ms)}",
                  font=font_hdr, fill=colors["ink"])
        badge = ("ПАУЗА (RX)" if result.status == "paused-for-rx" else "ВОСПР.") if language == "ru" else result.status.upper()
        draw.text((294, 166), badge, font=font_hdr, anchor="ra",
                  fill=colors["warn"] if result.status == "paused-for-rx" else colors["accent"])
    else:
        msg = result.message_ru if language == "ru" else result.message_en
        draw.text((160, 134), msg, font=font_hdr, anchor="mm", fill=colors["warn"])

    ret_hint = (f"BACK -> {result.return_screen}" if language == "en"
                else f"НАЗАД -> {result.return_screen}")
    draw.text((24, 214), ret_hint, font=font_small, fill=colors["muted"])
    draw.text((24, 232), "Stock WAV player · Read-only", font=font_small, fill=colors["muted"])
    return canvas
