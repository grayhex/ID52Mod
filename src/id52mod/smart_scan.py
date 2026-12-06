"""SC-03: Smart Scan & Quick Groups offline prototype built around stock ID-52A/E scan primitives.

Clean-room architecture informed by SC-01 comparison (ID-52A/E 1.26/1.27 traced primitives +
IC-R15 Group Link / Favorite Mode concepts, zero proprietary donor code copied):
- Reuses stock ID-52 Pause Timer (0x0003d66b), Resume Timer (0x0003d6b8), Temporary Skip Timer
  (0x0003d670), SKIP/PSKIP (0x00044e8c), Program Scan Edges (0x0003d675), and PRIO Watch
  (0x0003d66e/6f) rather than duplicating stock scanner mechanics.
- Adds named multi-group Quick Groups, favorites filtering, quick group toggles, non-persistent
  temporary avoids with stock TTL expiration, and validated hold/resume presets.
- Guarantees deterministic selection, zero unsupported channels, and unchanged priority/receive
  timing. Dynamic SD-backed active sets remain explicitly gated on storage/memory ownership.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Sequence

from id52mod.channelbook import (
    ALLOWED_RX_MODES,
    ALLOWED_TUNING_STEPS_KHZ,
    ChannelBook,
    ChannelEntry,
    MAX_GROUPS,
    stock_rx_band_for_frequency,
    validate_channel,
)
from id52mod.scanner_primitives import (
    STOCK_PAUSE_TIMER_OPTIONS,
    STOCK_RESUME_TIMER_OPTIONS,
    STOCK_TEMP_SKIP_TIMER_OPTIONS,
)

FRAME_SIZE = (320, 280)

TEMP_SKIP_TTL_MS: dict[str, int | None] = {
    "5min": 5 * 60 * 1000,
    "10min": 10 * 60 * 1000,
    "15min": 15 * 60 * 1000,
    "While Scanning": None,
    "While Powered ON": None,
}


@dataclass(frozen=True)
class HoldResumePreset:
    """Validated hold/resume timer preset using only traced stock ID-52A/E option values."""

    name: str
    pause_timer: str
    resume_timer: str
    temp_skip_timer: str

    def __post_init__(self) -> None:
        if self.pause_timer not in STOCK_PAUSE_TIMER_OPTIONS:
            raise ValueError(f"Unsupported Pause Timer {self.pause_timer!r}")
        if self.resume_timer not in STOCK_RESUME_TIMER_OPTIONS:
            raise ValueError(f"Unsupported Resume Timer {self.resume_timer!r}")
        if self.temp_skip_timer not in STOCK_TEMP_SKIP_TIMER_OPTIONS:
            raise ValueError(f"Unsupported Temporary Skip Timer {self.temp_skip_timer!r}")


BUILTIN_HOLD_RESUME_PRESETS: dict[str, HoldResumePreset] = {
    "balanced": HoldResumePreset("Balanced", "10sec", "2sec", "10min"),
    "fast-sweep": HoldResumePreset("Fast Sweep", "4sec", "1sec", "5min"),
    "monitor-hold": HoldResumePreset("Monitor Hold", "HOLD", "HOLD", "While Scanning"),
}


@dataclass(frozen=True)
class ProgramScanEdge:
    """Validated receive-only Program Scan Edge pair within stock ID-52A/E bands."""

    edge_id: str
    name: str
    start_mhz: float
    end_mhz: float
    mode: str = "FM"
    step_khz: float = 12.5

    def __post_init__(self) -> None:
        if self.end_mhz <= self.start_mhz:
            raise ValueError(f"Scan edge end_mhz ({self.end_mhz}) must exceed start_mhz ({self.start_mhz})")
        b0 = stock_rx_band_for_frequency(self.start_mhz)
        b1 = stock_rx_band_for_frequency(self.end_mhz)
        if b0 is None or b1 is None or b0 != b1:
            raise ValueError(
                f"Scan edge {self.start_mhz}-{self.end_mhz} MHz must lie within a single stock ID-52A/E RX band"
            )
        if self.mode not in ALLOWED_RX_MODES:
            raise ValueError(f"Unsupported scan edge mode {self.mode!r}")
        if self.step_khz not in ALLOWED_TUNING_STEPS_KHZ:
            raise ValueError(f"Unsupported scan edge tuning step {self.step_khz} kHz")


@dataclass(frozen=True)
class QuickGroupPreset:
    """Named multi-group selection (clean-room evolution of IC-R15 Group Link 1/2/3 + Favorites)."""

    preset_id: str
    name: str
    groups: tuple[int, ...] = ()
    favorites_only: bool = False
    categories: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    edges: tuple[ProgramScanEdge, ...] = ()
    hold_resume_id: str = "balanced"
    priority_channel_id: str | None = None

    def __post_init__(self) -> None:
        for g in self.groups:
            if not (0 <= g < MAX_GROUPS):
                raise ValueError(f"Group {g} out of stock range 0..{MAX_GROUPS - 1}")
        if self.hold_resume_id not in BUILTIN_HOLD_RESUME_PRESETS:
            raise ValueError(f"Unknown hold_resume_id {self.hold_resume_id!r}")


@dataclass(frozen=True)
class TempAvoidEntry:
    channel_id: str
    added_ms: int
    expires_ms: int | None  # None => lasts while scanning / powered on
    scope: str              # e.g. "10min", "While Scanning", "While Powered ON"


@dataclass(frozen=True)
class SkippedScanChannel:
    channel_id: str
    name: str
    reason: str


@dataclass(frozen=True)
class ResolvedSmartScan:
    preset_id: str
    preset_name: str
    active_groups: tuple[int, ...]
    favorites_only: bool
    hold_resume: HoldResumePreset
    active_channels: tuple[ChannelEntry, ...]
    skipped_channels: tuple[SkippedScanChannel, ...]
    active_edges: tuple[ProgramScanEdge, ...]
    priority_channel: ChannelEntry | None
    priority_watch_preserved: bool = True
    sd_backed_active_sets_enabled: bool = False
    active_temp_avoid_count: int = 0


DEFAULT_QUICK_GROUP_PRESETS: tuple[QuickGroupPreset, ...] = (
    QuickGroupPreset(
        preset_id="link-1-local",
        name="Link 1: Local VHF/UHF",
        groups=(0, 2),
        hold_resume_id="balanced",
    ),
    QuickGroupPreset(
        preset_id="link-2-airband",
        name="Link 2: Airband",
        groups=(1,),
        categories=("airband",),
        edges=(ProgramScanEdge("air-atc", "VHF Air ATC", 118.0, 136.975, mode="AM", step_khz=8.33),),
        hold_resume_id="fast-sweep",
    ),
    QuickGroupPreset(
        preset_id="link-3-favorites",
        name="Link 3: Favorites",
        favorites_only=True,
        hold_resume_id="monitor-hold",
    ),
)


class SmartScanController:
    """Stateful offline Smart Scan / Quick Groups controller wrapping stock ID-52 scan behavior."""

    def __init__(self, presets: Sequence[QuickGroupPreset] = DEFAULT_QUICK_GROUP_PRESETS):
        self._presets: dict[str, QuickGroupPreset] = {p.preset_id: p for p in presets}
        if not self._presets:
            raise ValueError("At least one QuickGroupPreset is required")
        self._active_preset_id = next(iter(self._presets))
        self._override_groups: set[int] | None = None
        self._override_favorites: bool | None = None
        self._override_hold_resume: str | None = None
        self._temp_avoids: dict[str, TempAvoidEntry] = {}

    @property
    def active_preset(self) -> QuickGroupPreset:
        return self._presets[self._active_preset_id]

    def define_preset(self, preset: QuickGroupPreset) -> None:
        self._presets[preset.preset_id] = preset

    def select_preset(self, preset_id: str) -> QuickGroupPreset:
        if preset_id not in self._presets:
            raise KeyError(f"Unknown QuickGroupPreset {preset_id!r}")
        self._active_preset_id = preset_id
        self._override_groups = None
        self._override_favorites = None
        self._override_hold_resume = None
        return self.active_preset

    def toggle_group(self, group_no: int) -> tuple[int, ...]:
        if not (0 <= group_no < MAX_GROUPS):
            raise ValueError(f"Group {group_no} out of stock range 0..{MAX_GROUPS - 1}")
        if self._override_groups is None:
            self._override_groups = set(self.active_preset.groups)
        if group_no in self._override_groups:
            self._override_groups.remove(group_no)
        else:
            self._override_groups.add(group_no)
        return tuple(sorted(self._override_groups))

    def toggle_favorites_only(self) -> bool:
        cur = self._override_favorites if self._override_favorites is not None else self.active_preset.favorites_only
        self._override_favorites = not cur
        return self._override_favorites

    def set_hold_resume(self, hold_resume_id: str) -> HoldResumePreset:
        if hold_resume_id not in BUILTIN_HOLD_RESUME_PRESETS:
            raise ValueError(f"Unknown hold_resume_id {hold_resume_id!r}")
        self._override_hold_resume = hold_resume_id
        return BUILTIN_HOLD_RESUME_PRESETS[hold_resume_id]

    def current_hold_resume(self) -> HoldResumePreset:
        hid = self._override_hold_resume or self.active_preset.hold_resume_id
        return BUILTIN_HOLD_RESUME_PRESETS[hid]

    def add_temp_avoid(self, channel_id: str, now_ms: int) -> TempAvoidEntry:
        """Temporarily avoid a channel using the active stock Temporary Skip Timer policy."""
        hr = self.current_hold_resume()
        ttl = TEMP_SKIP_TTL_MS[hr.temp_skip_timer]
        entry = TempAvoidEntry(
            channel_id=channel_id,
            added_ms=now_ms,
            expires_ms=(now_ms + ttl) if ttl is not None else None,
            scope=hr.temp_skip_timer,
        )
        self._temp_avoids[channel_id] = entry
        return entry

    def expire_temp_avoids(self, now_ms: int) -> int:
        expired = [
            cid for cid, entry in self._temp_avoids.items()
            if entry.expires_ms is not None and now_ms >= entry.expires_ms
        ]
        for cid in expired:
            del self._temp_avoids[cid]
        return len(expired)

    def end_scan_session(self) -> int:
        """Clear 'While Scanning' temporary avoids when scanning stops (stock ID-52 semantics)."""
        to_drop = [cid for cid, e in self._temp_avoids.items() if e.scope == "While Scanning"]
        for cid in to_drop:
            del self._temp_avoids[cid]
        return len(to_drop)

    def clear_all_temp_avoids(self) -> int:
        cnt = len(self._temp_avoids)
        self._temp_avoids.clear()
        return cnt

    def resolve_active_set(self, catalog: ChannelBook, *, now_ms: int = 0) -> ResolvedSmartScan:
        """Deterministically resolve the active scan channel list without unsupported channels."""
        self.expire_temp_avoids(now_ms)
        preset = self.active_preset
        active_groups = tuple(sorted(self._override_groups)) if self._override_groups is not None else preset.groups
        favorites_only = (
            self._override_favorites if self._override_favorites is not None else preset.favorites_only
        )
        hr = self.current_hold_resume()
        group_set = set(active_groups)
        filter_by_groups = (self._override_groups is not None) or bool(preset.groups)
        cat_set = {c.lower() for c in preset.categories}
        tag_set = {t.lower() for t in preset.tags}

        active: list[ChannelEntry] = []
        skipped: list[SkippedScanChannel] = []
        ordered = sorted(catalog.entries, key=lambda e: (e.group_no, e.frequency_mhz, e.channel_id))

        for entry in ordered:
            # Always reject channels unsupported by stock ID-52A/E RX hardware.
            errors = [i for i in validate_channel(entry) if i.severity == "error"]
            if errors:
                skipped.append(SkippedScanChannel(entry.channel_id, entry.name, f"unsupported: {errors[0].message}"))
                continue
            if entry.avoid == "permanent":
                skipped.append(SkippedScanChannel(entry.channel_id, entry.name, "permanent PSKIP"))
                continue
            if entry.avoid == "temporary" or entry.channel_id in self._temp_avoids:
                skipped.append(SkippedScanChannel(entry.channel_id, entry.name, "temporary avoid"))
                continue
            if favorites_only and not entry.favorite:
                skipped.append(SkippedScanChannel(entry.channel_id, entry.name, "not in favorites"))
                continue
            if filter_by_groups and entry.group_no not in group_set:
                skipped.append(SkippedScanChannel(entry.channel_id, entry.name, f"group {entry.group_no:02d} inactive"))
                continue
            if cat_set and entry.category.lower() not in cat_set:
                skipped.append(SkippedScanChannel(entry.channel_id, entry.name, f"category {entry.category} excluded"))
                continue
            if tag_set and not (tag_set & {t.lower() for t in entry.tags}):
                skipped.append(SkippedScanChannel(entry.channel_id, entry.name, "missing required tag"))
                continue
            active.append(entry)

        prio_entry: ChannelEntry | None = None
        if preset.priority_channel_id is not None:
            cand = catalog.get(preset.priority_channel_id)
            if cand is not None and not [i for i in validate_channel(cand) if i.severity == "error"]:
                prio_entry = cand

        return ResolvedSmartScan(
            preset_id=preset.preset_id,
            preset_name=preset.name,
            active_groups=active_groups,
            favorites_only=favorites_only,
            hold_resume=hr,
            active_channels=tuple(active),
            skipped_channels=tuple(skipped),
            active_edges=preset.edges,
            priority_channel=prio_entry,
            priority_watch_preserved=True,
            sd_backed_active_sets_enabled=False,
            active_temp_avoid_count=len(self._temp_avoids),
        )


def render_smart_scan_preview(
    plan: ResolvedSmartScan,
    *,
    bank: int = 1,
    font_path: Path | None = None,
):
    """Render a 1x native 320x280 Smart Scan / Quick Groups offline preview for both themes."""
    from PIL import Image, ImageDraw, ImageFont

    day = bank == 0
    colors = {
        "bg": "#ffffff" if day else "#000000",
        "strip": "#a4a5a4" if day else "#393c39",
        "card": "#f4f6f5" if day else "#15181c",
        "accent": "#0d7a7a" if day else "#f5a623",
        "accent_ink": "#ffffff" if day else "#0e1012",
        "ink": "#142024" if day else "#eec26a",
        "muted": "#5c6f73" if day else "#9b8e7e",
        "border": "#0d7a7a" if day else "#5a5041",
    }
    if font_path and Path(font_path).is_file():
        font_hdr = ImageFont.truetype(str(font_path), 12)
        font_row = ImageFont.truetype(str(font_path), 13)
        font_small = ImageFont.truetype(str(font_path), 10)
    else:
        font_hdr = font_row = font_small = ImageFont.load_default()

    canvas = Image.new("RGB", FRAME_SIZE, colors["bg"])
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, 319, 23), fill=colors["strip"])
    draw.text((8, 6), "SMART SCAN · QUICK GROUPS", font=font_small, fill="#142024" if day else "#d8cfc0")
    draw.text((312, 6), "FAV" if plan.favorites_only else "GRP", font=font_small, anchor="ra", fill=colors["accent"])

    # Active preset card
    draw.rounded_rectangle((8, 30, 311, 82), radius=4, fill=colors["card"], outline=colors["accent"], width=2)
    draw.text((16, 36), plan.preset_name[:30], font=font_hdr, fill=colors["accent"])
    grp_txt = ",".join(f"{g:02d}" for g in plan.active_groups) if plan.active_groups else "ALL"
    draw.text(
        (16, 56),
        f"Groups: {grp_txt} · Pause {plan.hold_resume.pause_timer} · Res {plan.hold_resume.resume_timer}",
        font=font_small,
        fill=colors["ink"],
    )

    # Active channels preview list (max 6 rows inside 320x280)
    y = 92
    for ch in plan.active_channels[:6]:
        draw.rectangle((8, y, 311, y + 22), fill=colors["card"], outline=colors["border"])
        draw.text((14, y + 4), f"{ch.frequency_mhz:8.3f}", font=font_row, fill=colors["ink"])
        draw.text((104, y + 4), ch.mode, font=font_small, fill=colors["accent"])
        draw.text((142, y + 4), ch.name[:16], font=font_row, fill=colors["ink"])
        draw.text((305, y + 5), f"G{ch.group_no:02d}", font=font_small, anchor="ra", fill=colors["muted"])
        y += 25

    footer = (
        f"Active: {len(plan.active_channels)} · Skipped: {len(plan.skipped_channels)} · "
        f"TmpAvoid: {plan.active_temp_avoid_count}"
    )
    draw.text((10, 250), footer, font=font_small, fill=colors["muted"])
    draw.text((10, 264), "Offline prototype · Stock PRIO/RX timing preserved", font=font_small, fill=colors["muted"])
    return canvas
