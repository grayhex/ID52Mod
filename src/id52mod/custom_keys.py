"""Essentials 05 (Issue #33): Custom Keys offline trace model, dispatcher prototype, and 1x preview.

Traced on official original ID-52A/E 1.26 and 1.27 component1.bin:
- Stock programmable key records (68-byte 0x44 structs, already persisted via stock .icf settings):
    [A] Key (0x2b5d0 -> RAM 0x0003d6d2), [B] Key (0x2b614 -> 0x0003d6d3),
    [UP] Key (0x2b658 -> 0x0003d6d4), [DOWN] Key (0x2b69c -> 0x0003d6d8),
    [PLAY] Key (0x2f43c -> 0x0003d6d6), [FWD] Key (0x2f480 -> 0x0003d6d7),
    [RWD] Key (0x2f4c4 -> 0x0003d6f7), Custom Key Beep (0x2f3f8 -> 0x0003d6d5).
- Stock Lock & Front-Panel key behavior records:
    Key Lock (0x2b7f0 -> RAM 0x0003d643: Normal / No SQL / No VOL / ALL),
    PTT Lock (0x2b834 -> RAM 0x0003d644: OFF / ON),
    LO/CALL Key Actions (0x2bc30 -> RAM 0x0003d6ac),
    Screen Capture [PWR]Key (0x2bba8 -> RAM 0x0003d70f).

Strictly offline prototype: enforces a small non-transmit UI allowlist, preserves PTT, PWR,
LOCK, VOL, SQL, MENU, and BACK untouched, and verifies duration, repeat, cancellation,
key lock, screen-specific availability, and stock default behavior.
"""

from dataclasses import dataclass
from pathlib import Path

FRAME_SIZE = (320, 280)
LONG_PRESS_MS = 1000
REPEAT_START_MS = 1200
REPEAT_INTERVAL_MS = 250

# Verified stock settings RAM addresses (1.26 & 1.27 identical).
STOCK_KEY_RAM_MAP: dict[str, tuple[int, int]] = {
    "MIC_A": (0x2B5D0, 0x0003D6D2),
    "MIC_B": (0x2B614, 0x0003D6D3),
    "MIC_UP": (0x2B658, 0x0003D6D4),
    "MIC_DOWN": (0x2B69C, 0x0003D6D8),
    "BT_PLAY": (0x2F43C, 0x0003D6D6),
    "BT_FWD": (0x2F480, 0x0003D6D7),
    "BT_RWD": (0x2F4C4, 0x0003D6F7),
}
RAM_KEY_LOCK_MODE = 0x0003D643  # 0=Normal, 1=No SQL, 2=No VOL, 3=ALL
RAM_PTT_LOCK = 0x0003D644

KEY_LOCK_MODES = ("Normal", "No SQL", "No VOL", "ALL")

# Critical controls and safety keys that may NEVER be remapped.
PROTECTED_KEYS = frozenset({
    "PTT", "PWR", "LOCK", "VOL", "SQL", "MENU", "BACK", "DIAL",
})

ASSIGNABLE_KEYS = frozenset(STOCK_KEY_RAM_MAP.keys()) | frozenset({"QUICK_LONG", "DR_LONG"})


@dataclass(frozen=True)
class KeyActionSpec:
    action_id: str
    title_en: str
    title_ru: str
    repeatable: bool
    allowed_screens: tuple[str, ...]
    is_stock_default: bool = False


ALLOWED_KEY_ACTIONS: dict[str, KeyActionSpec] = {
    "stock_default": KeyActionSpec(
        "stock_default", "Stock Default", "По умолчанию", False,
        ("single-vfo", "dual-watch", "memory", "dr", "scope", "fm-radio", "menu"),
        is_stock_default=True,
    ),
    "brightness": KeyActionSpec(
        "brightness", "Brightness Step", "Яркость экрана", True,
        ("single-vfo", "dual-watch", "memory", "dr", "scope", "fm-radio", "menu"),
    ),
    "scope": KeyActionSpec(
        "scope", "Band Scope Toggle", "Панорама вкл/выкл", False,
        ("single-vfo", "dual-watch", "memory", "dr", "scope"),
    ),
    "favorites": KeyActionSpec(
        "favorites", "Favorite / Home CH", "Избранный канал", False,
        ("single-vfo", "dual-watch", "memory"),
    ),
    "last_recording": KeyActionSpec(
        "last_recording", "Instant Replay Lite", "Последняя запись", False,
        ("single-vfo", "dual-watch", "memory", "dr", "scope"),
    ),
}

DEFAULT_KEY_MAP: dict[tuple[str, str], str] = {
    ("MIC_A", "short"): "brightness",
    ("MIC_A", "long"): "scope",
    ("MIC_B", "short"): "favorites",
    ("MIC_B", "long"): "last_recording",
    ("BT_PLAY", "short"): "last_recording",
}


@dataclass(frozen=True)
class KeyBinding:
    key: str
    gesture: str      # "short" or "long"
    action_id: str
    persisted_in_stock_icf: bool


@dataclass(frozen=True)
class KeyDispatchResult:
    key: str
    gesture: str
    action_id: str
    outcome: str      # "dispatched", "repeated", "blocked-lock", "blocked-tx", "blocked-screen", "cancelled", "preserved-critical", "stock-default"
    reason: str
    repeat_count: int = 0


def validate_key_bindings(bindings: dict[tuple[str, str], str]) -> dict[tuple[str, str], KeyBinding]:
    """Validate custom key assignments against protected-key and non-TX allowlist rules."""
    validated: dict[tuple[str, str], KeyBinding] = {}
    for (key, gesture), action_id in bindings.items():
        if key in PROTECTED_KEYS:
            raise ValueError(f"Critical/safety key cannot be remapped: {key}")
        if key not in ASSIGNABLE_KEYS:
            raise ValueError(f"Unknown or unsupported key slot: {key}")
        if gesture not in ("short", "long"):
            raise ValueError(f"Gesture must be 'short' or 'long', got {gesture!r}")
        if action_id not in ALLOWED_KEY_ACTIONS:
            raise ValueError(f"Action not permitted in non-TX Custom Keys allowlist: {action_id}")
        validated[(key, gesture)] = KeyBinding(
            key=key,
            gesture=gesture,
            action_id=action_id,
            persisted_in_stock_icf=(key in STOCK_KEY_RAM_MAP),
        )
    return validated


class KeyEventDispatcher:
    """Offline key-event state machine verifying duration, repeat, cancel, lock, and screen guards."""

    def __init__(
        self,
        bindings: dict[tuple[str, str], str] | None = None,
        *,
        long_press_ms: int = LONG_PRESS_MS,
        repeat_start_ms: int = REPEAT_START_MS,
        repeat_interval_ms: int = REPEAT_INTERVAL_MS,
    ):
        self.bindings = validate_key_bindings(bindings if bindings is not None else DEFAULT_KEY_MAP)
        self.long_press_ms = long_press_ms
        self.repeat_start_ms = repeat_start_ms
        self.repeat_interval_ms = repeat_interval_ms

    def dispatch(
        self,
        key: str,
        duration_ms: int,
        *,
        screen: str = "single-vfo",
        key_locked: bool = False,
        lock_mode: str = "Normal",
        ptt_active: bool = False,
        cancelled: bool = False,
    ) -> KeyDispatchResult:
        if lock_mode not in KEY_LOCK_MODES:
            raise ValueError(f"Unsupported Key Lock mode: {lock_mode}")
        if duration_ms < 0:
            raise ValueError("duration_ms must be >= 0")

        gesture = "long" if duration_ms >= self.long_press_ms else "short"

        # Critical controls & safety actions always route to stock hardware handlers unchanged.
        if key in PROTECTED_KEYS:
            if key == "LOCK" and gesture == "long":
                return KeyDispatchResult(key, gesture, "stock_lock_toggle", "preserved-critical",
                                         "LOCK long-press always toggles key lock")
            if key == "PTT":
                return KeyDispatchResult(key, gesture, "stock_ptt", "preserved-critical",
                                         "PTT is strictly preserved (never remapped)")
            if key == "SQL" and key_locked and lock_mode == "No SQL":
                return KeyDispatchResult(key, gesture, "stock_sql", "preserved-critical",
                                         "SQL remains active under Key Lock = No SQL")
            if key == "VOL" and key_locked and lock_mode == "No VOL":
                return KeyDispatchResult(key, gesture, "stock_vol", "preserved-critical",
                                         "VOL remains active under Key Lock = No VOL")
            if key_locked and key != "PWR":
                return KeyDispatchResult(key, gesture, "stock_blocked", "blocked-lock",
                                         f"Blocked by Key Lock ({lock_mode})")
            return KeyDispatchResult(key, gesture, f"stock_{key.lower()}", "preserved-critical",
                                     f"Critical control {key} uses stock handler")

        if cancelled:
            return KeyDispatchResult(key, gesture, "none", "cancelled",
                                     "Key gesture cancelled before release/trigger")
        if ptt_active:
            return KeyDispatchResult(key, gesture, "none", "blocked-tx",
                                     "Custom UI shortcuts are inhibited while PTT is active")
        if key_locked:
            return KeyDispatchResult(key, gesture, "none", "blocked-lock",
                                     f"Custom key blocked by Key Lock ({lock_mode})")

        binding = self.bindings.get((key, gesture))
        if binding is None or binding.action_id == "stock_default":
            return KeyDispatchResult(key, gesture, "stock_default", "stock-default",
                                     "No custom mapping; falling back to stock behavior")

        spec = ALLOWED_KEY_ACTIONS[binding.action_id]
        if screen not in spec.allowed_screens:
            return KeyDispatchResult(key, gesture, binding.action_id, "blocked-screen",
                                     f"{binding.action_id} unavailable on screen {screen}")

        repeats = 0
        if spec.repeatable and duration_ms >= self.repeat_start_ms:
            repeats = 1 + (duration_ms - self.repeat_start_ms) // self.repeat_interval_ms
            return KeyDispatchResult(key, gesture, binding.action_id, "repeated",
                                     f"Dispatched with {repeats} repeat step(s)", repeat_count=repeats)

        return KeyDispatchResult(key, gesture, binding.action_id, "dispatched",
                                 f"Dispatched {binding.action_id} ({gesture})")


def render_custom_keys_preview(
    dispatcher: KeyEventDispatcher,
    *,
    bank: int = 1,
    language: str = "ru",
    key_locked: bool = False,
    font_path: Path | None = None,
):
    """Render a 1x native 320x280 Custom Keys mapping summary for both themes."""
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
        "rule": "#cdd9d8" if day else "#2a2e33",
    }
    if font_path and Path(font_path).is_file():
        font_hdr = ImageFont.truetype(str(font_path), 12)
        font_row = ImageFont.truetype(str(font_path), 12)
        font_small = ImageFont.truetype(str(font_path), 10)
    else:
        font_hdr = font_row = font_small = ImageFont.load_default()

    canvas = Image.new("RGB", FRAME_SIZE, colors["bg"])
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, 319, 23), fill=colors["strip"])
    draw.text((8, 6), "CUSTOM KEYS · NON-TX", font=font_small, fill="#142024" if day else "#d8cfc0")
    lock_txt = "LOCKED" if key_locked else "UNLOCKED"
    draw.text((312, 6), lock_txt, font=font_small, anchor="ra",
              fill=colors["warn"] if key_locked else colors["accent"])

    draw.rounded_rectangle((10, 32, 309, 268), radius=5, fill=colors["card"], outline=colors["border"], width=2)
    hdr = "НАЗНАЧЕНИЕ КНОПОК" if language == "ru" else "CUSTOM KEY ASSIGNMENTS"
    draw.text((20, 42), hdr, font=font_hdr, fill=colors["accent"])

    y = 66
    for (_, _), b in sorted(dispatcher.bindings.items())[:6]:
        spec = ALLOWED_KEY_ACTIONS[b.action_id]
        label = spec.title_ru if language == "ru" else spec.title_en
        slot = f"{b.key} ({b.gesture[0].upper()})"
        draw.text((20, y), slot, font=font_row, fill=colors["ink"])
        draw.text((298, y), label, font=font_row, anchor="ra", fill=colors["accent"])
        draw.line((20, y + 20, 298, y + 20), fill=colors["rule"])
        y += 28

    draw.text((20, 246), "Protected: PTT · PWR · LOCK · VOL · SQL · MENU", font=font_small, fill=colors["muted"])
    return canvas
