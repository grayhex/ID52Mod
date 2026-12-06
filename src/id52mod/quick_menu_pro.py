"""Essentials 01 (Issue #29): Quick Menu Pro offline trace model, prototype, and 1x preview.

Traced on official original ID-52A/E 1.26 and 1.27 component1.bin:
- Master Quick Menu item table: 0xffe1b8f4 (offset 0x1b8f4), 60-byte (0x3c) records.
- Active Quick Menu RAM state: 0x0003f754 (index u16 at +0x00, selection at +0xb0).
- Dispatcher & Band Scope handler: 0xffe922e4..0xffe96870 (+8 byte shift in 1.26).

Strictly offline prototype: models fixed custom ordering of verified non-transmit actions,
context-sensitive visibility, unavailable-action handling, and safe fallback to stock order.
"""

from dataclasses import dataclass
from pathlib import Path
import struct

QM_TABLE_BASE = 0x1B8F4
QM_RECORD_STRIDE = 0x3C
QM_RAM_STATE = 0x0003F754
QM_DISPATCH_RESET_127 = 0xFFE922E4
QM_BAND_SCOPE_HANDLER_127 = 0xFFE95237
QM_CODE_SHIFT_126 = 8

FRAME_SIZE = (320, 280)

# Transmit / RF-affecting stock Quick Menu actions explicitly excluded from customization.
DISALLOWED_TX_ACTIONS = frozenset({
    "tx_power",
    "dtmf_tx",
    "voice_tx",
    "dup",
    "tone",
    "dsql",
})


@dataclass(frozen=True)
class QuickMenuRecord:
    """Raw 60-byte (0x3c) Quick Menu record decoded from verified component1.bin."""

    index: int
    offset: int
    title_en: str | None
    title_jp: str | None
    visibility_mask: int
    flag_ptr1: int
    flag_ptr2: int
    attr_mask: int
    handlers: tuple[int, ...]


@dataclass(frozen=True)
class QuickAction:
    """Verified non-transmit Quick Menu action descriptor."""

    action_id: str
    title_en: str
    title_ru: str
    category: str
    stock_offset: int | None  # Verified offset in 1.26/1.27 component1.bin (None if SET-tree shortcut)
    requires_sd: bool = False
    requires_gps: bool = False
    allowed_modes: tuple[str, ...] = ("vfo", "memory", "dr", "scope")
    requires_scanning_or_memory: bool = False
    is_transmit: bool = False


@dataclass(frozen=True)
class RadioContext:
    """Offline context state governing Quick Menu item availability."""

    mode: str = "vfo"  # "vfo", "memory", "dr", "scope", "fm-radio"
    dual_watch: bool = False
    recording: bool = False
    gps_enabled: bool = True
    sd_present: bool = True
    scanning: bool = False
    language: str = "en"  # "en" or "ru"


@dataclass(frozen=True)
class SkippedAction:
    action_id: str
    reason: str


@dataclass(frozen=True)
class ResolvedQuickMenu:
    """Result of resolving a custom Quick Menu order against a RadioContext."""

    context: RadioContext
    requested_order: tuple[str, ...]
    visible: tuple[QuickAction, ...]
    skipped: tuple[SkippedAction, ...]
    used_fallback: bool
    fallback_reason: str | None = None


# Curated catalog of verified existing non-transmit actions (1.26 & 1.27 offsets).
NON_TX_ACTIONS: dict[str, QuickAction] = {
    "backlight": QuickAction(
        "backlight", "Backlight", "Подсветка", "display", 0x2DF98,
        allowed_modes=("vfo", "memory", "dr", "scope", "fm-radio"),
    ),
    "band_scope": QuickAction(
        "band_scope", "Band Scope", "Панорама", "scope", 0x1C5F4,
        allowed_modes=("vfo", "memory", "dr", "scope"),
    ),
    "scope_mode": QuickAction(
        "scope_mode", "Scope Mode", "Режим панорамы", "scope", 0x1C6A8,
        allowed_modes=("scope",),
    ),
    "voice_rec": QuickAction(
        "voice_rec", "<<REC Start/Stop>>", "Запись вкл/выкл", "recorder", 0x1C7D4,
        requires_sd=True,
        allowed_modes=("vfo", "memory", "dr", "scope", "fm-radio"),
    ),
    "voice_player": QuickAction(
        "voice_player", "Voice Recorder", "Плеер записей", "recorder", 0x264D8,
        requires_sd=True,
        allowed_modes=("vfo", "memory", "dr", "scope"),
    ),
    "gps_position": QuickAction(
        "gps_position", "GPS Position", "Позиция GPS", "gps", 0x1C324,
        requires_gps=True,
        allowed_modes=("vfo", "memory", "dr", "scope"),
    ),
    "gps_info": QuickAction(
        "gps_info", "GPS Information", "Инфо GPS", "gps", 0x1C360,
        requires_gps=True,
        allowed_modes=("vfo", "memory", "dr", "scope"),
    ),
    "scan_skip": QuickAction(
        "scan_skip", "SKIP", "Пропуск канала", "scan", 0x1C2E8,
        allowed_modes=("memory",),
        requires_scanning_or_memory=True,
    ),
    "temp_skip": QuickAction(
        "temp_skip", "Temp Skip Set", "Врем. пропуск", "scan", 0x1C414,
        allowed_modes=("vfo", "memory", "dr"),
        requires_scanning_or_memory=True,
    ),
    "voltage": QuickAction(
        "voltage", "Voltage", "Напряжение", "power", 0x1C3D8,
        allowed_modes=("vfo", "memory", "dr", "scope", "fm-radio"),
    ),
    "weather_alert": QuickAction(
        "weather_alert", "Weather Alert", "Погодн. тревога", "rx", 0x1C540,
        allowed_modes=("vfo", "memory"),
    ),
    "att": QuickAction(
        "att", "ATT", "Аттенюатор", "rx", 0x1C2AC,
        allowed_modes=("vfo", "memory", "dr", "scope"),
    ),
    "display_type": QuickAction(
        "display_type", "Display Type", "Тип экрана", "display", 0x1C57C,
        allowed_modes=("vfo", "memory", "dr"),
    ),
    "home_ch": QuickAction(
        "home_ch", "Home CH Set", "Домашний канал", "rx", 0x1C900,
        allowed_modes=("vfo", "memory"),
    ),
    "fm_radio": QuickAction(
        "fm_radio", "<<FM Radio>>", "FM Радио", "rx", 0x1C978,
        allowed_modes=("vfo", "memory", "dr", "fm-radio"),
    ),
}

# Fixed reordered Essentials 01 preset (all non-transmit actions).
DEFAULT_PRO_ORDER: tuple[str, ...] = (
    "backlight",
    "band_scope",
    "voice_rec",
    "voice_player",
    "gps_position",
    "scan_skip",
    "temp_skip",
    "voltage",
    "att",
)

# Stock per-mode fallback lists when a custom list is empty or completely unavailable.
STOCK_FALLBACK_ORDER: dict[str, tuple[str, ...]] = {
    "vfo": ("band_scope", "gps_position", "voltage", "att", "voice_rec", "fm_radio"),
    "memory": ("scan_skip", "band_scope", "gps_position", "voltage", "att", "voice_rec"),
    "dr": ("band_scope", "gps_position", "voltage", "voice_rec"),
    "scope": ("scope_mode", "band_scope", "voltage", "att"),
    "fm-radio": ("backlight", "voltage", "voice_rec", "fm_radio"),
}


def _read_cstr(component1: bytes, va: int) -> str | None:
    if not (0xFFE00000 <= va < 0xFFE80000):
        return None
    off = va - 0xFFE00000
    end = component1.find(b"\x00", off, off + 64)
    if end <= off:
        return None
    try:
        return component1[off:end].decode("shift_jis")
    except UnicodeDecodeError:
        return None


def extract_quick_menu_records(
    component1: bytes,
    start_offset: int = 0x1BF28,
    end_offset: int = 0x1EFE0,
) -> list[QuickMenuRecord]:
    """Decode verified 60-byte (0x3c) stock Quick Menu records from component1.bin."""
    if len(component1) < end_offset:
        raise ValueError("component1 image is smaller than Quick Menu table extent")
    rem = 0x1C5F4 % QM_RECORD_STRIDE
    first = start_offset + ((rem - start_offset) % QM_RECORD_STRIDE)
    records: list[QuickMenuRecord] = []
    for idx, off in enumerate(range(first, end_offset, QM_RECORD_STRIDE)):
        vis, f1, f2, attr = struct.unpack_from(">4I", component1, off)
        en_va, jp_va = struct.unpack_from(">2I", component1, off + 0x10)
        handlers = struct.unpack_from(">5I", component1, off + 0x24)
        en = _read_cstr(component1, en_va)
        jp = _read_cstr(component1, jp_va)
        if en is None and jp is None and all(h == 0 for h in handlers):
            continue
        records.append(QuickMenuRecord(
            index=idx,
            offset=off,
            title_en=en,
            title_jp=jp,
            visibility_mask=vis,
            flag_ptr1=f1,
            flag_ptr2=f2,
            attr_mask=attr,
            handlers=handlers,
        ))
    return records


def _unavailability_reason(action: QuickAction, context: RadioContext) -> str | None:
    if context.mode not in action.allowed_modes:
        return f"not available in {context.mode} mode"
    if action.requires_sd and not context.sd_present:
        return "microSD card absent"
    if action.requires_gps and not context.gps_enabled:
        return "GPS disabled"
    if action.requires_scanning_or_memory and not (context.scanning or context.mode == "memory"):
        return "requires Memory or active Scan"
    return None


def validate_custom_order(order: list[str] | tuple[str, ...]) -> tuple[str, ...]:
    """Validate fixed custom Quick Menu order: non-TX only, known IDs, no duplicates."""
    seen: set[str] = set()
    cleaned: list[str] = []
    for action_id in order:
        if action_id in DISALLOWED_TX_ACTIONS:
            raise ValueError(f"Transmit/RF action is not permitted in Quick Menu Pro: {action_id}")
        if action_id not in NON_TX_ACTIONS:
            raise ValueError(f"Unknown Quick Menu action: {action_id}")
        if action_id in seen:
            raise ValueError(f"Duplicate Quick Menu action: {action_id}")
        seen.add(action_id)
        cleaned.append(action_id)
    return tuple(cleaned)


def resolve_quick_menu(
    order: list[str] | tuple[str, ...] | None,
    context: RadioContext,
    *,
    fallback_to_stock: bool = True,
) -> ResolvedQuickMenu:
    """Filter and order Quick Menu actions for the current context with safe stock fallback."""
    if context.mode not in STOCK_FALLBACK_ORDER:
        raise ValueError(f"Unsupported radio mode: {context.mode}")

    if not order:
        if not fallback_to_stock:
            return ResolvedQuickMenu(context, (), (), (), False)
        stock_order = STOCK_FALLBACK_ORDER[context.mode]
        return _resolve_order(stock_order, context, used_fallback=True,
                              fallback_reason="empty custom order; fell back to stock")

    validated = validate_custom_order(order)
    resolved = _resolve_order(validated, context, used_fallback=False, fallback_reason=None)
    if resolved.visible or not fallback_to_stock:
        return resolved

    stock_order = STOCK_FALLBACK_ORDER[context.mode]
    fallback = _resolve_order(stock_order, context, used_fallback=True,
                              fallback_reason="all custom items unavailable in current context")
    return ResolvedQuickMenu(
        context=context,
        requested_order=validated,
        visible=fallback.visible,
        skipped=resolved.skipped,
        used_fallback=True,
        fallback_reason=fallback.fallback_reason,
    )


def _resolve_order(
    order: tuple[str, ...],
    context: RadioContext,
    *,
    used_fallback: bool,
    fallback_reason: str | None,
) -> ResolvedQuickMenu:
    visible: list[QuickAction] = []
    skipped: list[SkippedAction] = []
    for action_id in order:
        action = NON_TX_ACTIONS[action_id]
        reason = _unavailability_reason(action, context)
        if reason is not None:
            skipped.append(SkippedAction(action_id, reason))
        else:
            if action_id == "voice_rec":
                # Reflect live recording state dynamically, matching stock <<REC Start>> / <<REC Stop>>.
                title_en = "<<REC Stop>>" if context.recording else "<<REC Start>>"
                title_ru = "<<Стоп записи>>" if context.recording else "<<Старт записи>>"
                action = QuickAction(
                    action.action_id, title_en, title_ru, action.category,
                    0x1C810 if context.recording else 0x1C7D4,
                    requires_sd=action.requires_sd,
                    requires_gps=action.requires_gps,
                    allowed_modes=action.allowed_modes,
                    requires_scanning_or_memory=action.requires_scanning_or_memory,
                )
            visible.append(action)
    return ResolvedQuickMenu(
        context=context,
        requested_order=order,
        visible=tuple(visible),
        skipped=tuple(skipped),
        used_fallback=used_fallback,
        fallback_reason=fallback_reason,
    )


class QuickMenuNavigator:
    """Stateful navigation controller for offline fixture tests."""

    def __init__(self, resolved: ResolvedQuickMenu):
        self.resolved = resolved
        self.cursor = 0 if resolved.visible else -1
        self.is_open = True

    def move(self, delta: int) -> int:
        if not self.is_open or not self.resolved.visible:
            return -1
        self.cursor = (self.cursor + delta) % len(self.resolved.visible)
        return self.cursor

    def current(self) -> QuickAction | None:
        if not self.is_open or self.cursor < 0 or self.cursor >= len(self.resolved.visible):
            return None
        return self.resolved.visible[self.cursor]

    def select(self) -> dict:
        item = self.current()
        if item is None:
            raise ValueError("No selectable Quick Menu item")
        self.is_open = False
        return {
            "dispatched": item.action_id,
            "title_en": item.title_en,
            "title_ru": item.title_ru,
            "stock_offset": item.stock_offset,
            "mode": self.resolved.context.mode,
            "used_fallback": self.resolved.used_fallback,
        }

    def cancel(self) -> None:
        self.is_open = False
        self.cursor = -1


def render_quick_menu_preview(
    resolved: ResolvedQuickMenu,
    *,
    bank: int = 1,
    selected_index: int = 0,
    font_path: Path | None = None,
):
    """Render a 1x native 320x280 Quick Menu Pro preview for Daylight/Teal (0) or Night/Amber (1)."""
    from PIL import Image, ImageDraw, ImageFont

    day = bank == 0
    palette = {
        "bg": "#ffffff" if day else "#000000",
        "strip": "#a4a5a4" if day else "#393c39",
        "panel": "#f4f6f5" if day else "#15181c",
        "border": "#0d7a7a" if day else "#f5a623",
        "header": "#085757" if day else "#241b0e",
        "header_ink": "#ffffff" if day else "#f5a623",
        "row_sel": "#0d7a7a" if day else "#f5a623",
        "row_sel_ink": "#ffffff" if day else "#0e1012",
        "ink": "#142024" if day else "#eec26a",
        "muted": "#5c6f73" if day else "#9b8e7e",
        "rule": "#cdd9d8" if day else "#2a2e33",
    }
    if font_path and Path(font_path).is_file():
        font_hdr = ImageFont.truetype(str(font_path), 12)
        font_row = ImageFont.truetype(str(font_path), 14)
        font_small = ImageFont.truetype(str(font_path), 10)
    else:
        font_hdr = ImageFont.load_default()
        font_row = ImageFont.load_default()
        font_small = ImageFont.load_default()

    canvas = Image.new("RGB", FRAME_SIZE, palette["bg"])
    draw = ImageDraw.Draw(canvas)
    # 24 px native status strip
    draw.rectangle((0, 0, 319, 23), fill=palette["strip"])
    draw.text((8, 6), "QUICK MENU PRO", font=font_small, fill="#142024" if day else "#d8cfc0")
    draw.text((312, 6), resolved.context.mode.upper(), font=font_small,
              fill="#142024" if day else "#f5a623", anchor="ra")

    # Quick Menu overlay sheet (native right-aligned sheet leaving left frequency context visible)
    panel = (64, 28, 315, 274)
    draw.rounded_rectangle(panel, radius=4, fill=palette["panel"], outline=palette["border"], width=2)
    draw.rectangle((66, 30, 313, 52), fill=palette["header"])
    hdr = "БЫСТРОЕ МЕНЮ" if resolved.context.language == "ru" else "QUICK MENU"
    if resolved.used_fallback:
        hdr += " (STOCK)"
    draw.text((74, 34), hdr, font=font_hdr, fill=palette["header_ink"])

    row_y = 58
    row_h = 28
    max_rows = 7
    total = len(resolved.visible)
    sel = max(0, min(selected_index, total - 1)) if total else -1
    start = max(0, min(sel - max_rows + 1, total - max_rows)) if total > max_rows else 0
    visible = resolved.visible[start:start + max_rows]
    local_sel = sel - start
    for idx, item in enumerate(visible):
        top = row_y + idx * row_h
        bottom = top + row_h - 3
        is_sel = idx == local_sel
        if is_sel:
            draw.rounded_rectangle((70, top, 309, bottom), radius=3, fill=palette["row_sel"])
        else:
            draw.line((74, bottom + 1, 305, bottom + 1), fill=palette["rule"])
        label = item.title_ru if resolved.context.language == "ru" else item.title_en
        draw.text((78, top + 5), label, font=font_row,
                  fill=palette["row_sel_ink"] if is_sel else palette["ink"])
        draw.text((303, top + 7), item.category.upper(), font=font_small,
                  fill=palette["row_sel_ink"] if is_sel else palette["muted"], anchor="ra")

    scroll_suffix = f" · {start + 1}-{start + len(visible)}/{total}" if total > max_rows else ""
    footer = (f"{total} active · {len(resolved.skipped)} hidden{scroll_suffix}"
              if resolved.context.language == "en"
              else f"Доступно: {total} · Скрыто: {len(resolved.skipped)}{scroll_suffix}")
    draw.text((74, 258), footer, font=font_small, fill=palette["muted"])
    return canvas
