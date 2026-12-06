"""Essentials 06 (Issue #34): Radio Profiles offline trace model, editor/rollback engine, and 1x preview.

Traced on official original ID-52A/E 1.26 and 1.27 component1.bin:
- Settings descriptors live in the byte-identical 0x28000..0x33000 68-byte (0x44) record array,
  each mapping EN/JP labels (+0x14/+0x20), option table (+0x28), and exact live RAM byte (+0x2c)
  inside 0x0003d640..0x0003d720 (plus GPS Select at 0x00047684), saved/loaded via stock .icf files.

Strictly offline profile prototype covering verified presentation, audio, and receive-only
scan/power settings across five named presets (Everyday, Airband, Travel, Outdoor, D-STAR).
Transmit parameters, RF calibration, lock/safety controls, and memories are strictly protected.
"""

from dataclasses import dataclass
from pathlib import Path

FRAME_SIZE = (320, 280)


@dataclass(frozen=True)
class SettingSpec:
    key: str
    title_en: str
    title_ru: str
    category: str          # "display", "audio", "scan", "power"
    record_offset: int     # Verified 0x44 record offset in 1.26 & 1.27 component1.bin
    ram_address: int       # Verified RAM setting byte address (+0x2c)
    allowed_values: tuple[str, ...]


# Curated allowlist of verified non-transmit settings (1.26 & 1.27 identical).
VERIFIED_SETTINGS: dict[str, SettingSpec] = {
    "background_color": SettingSpec(
        "background_color", "Background Color", "Фон экрана", "display",
        0x2E11C, 0x0003D715, ("Black", "White"),
    ),
    "backlight": SettingSpec(
        "backlight", "Backlight", "Подсветка", "display",
        0x2DF84, 0x0003D677, ("OFF", "ON", "Auto", "Auto (DC IN:ON)"),
    ),
    "backlight_timer": SettingSpec(
        "backlight_timer", "Backlight Timer", "Таймер подсв.", "display",
        0x2DFC8, 0x0003D67A, ("5sec", "10sec", "30sec"),
    ),
    "contrast": SettingSpec(
        "contrast", "Contrast", "Контраст", "display",
        0x2E160, 0x0003D676, ("Light", "Standard", "Dark"),
    ),
    "busy_led": SettingSpec(
        "busy_led", "Busy LED", "Индикатор RX", "display",
        0x2E1A4, 0x0003D67B, ("OFF", "ON"),
    ),
    "dv_rx_backlight": SettingSpec(
        "dv_rx_backlight", "DV RX Backlight", "Подсв. DV RX", "display",
        0x2E380, 0x0003D67C, ("OFF", "ON"),
    ),
    "voltage_power_on": SettingSpec(
        "voltage_power_on", "Voltage (Power ON)", "Вольт при вкл.", "display",
        0x2E490, 0x0003D685, ("OFF", "ON"),
    ),
    "key_touch_beep": SettingSpec(
        "key_touch_beep", "Key-Touch Beep", "Звук кнопок", "audio",
        0x2E8D0, 0x0003D6DF, ("OFF", "ON"),
    ),
    "scan_stop_beep": SettingSpec(
        "scan_stop_beep", "Scan Stop Beep", "Бип ост. скана", "audio",
        0x2E99C, 0x0003D68A, ("OFF", "ON"),
    ),
    "standby_beep": SettingSpec(
        "standby_beep", "Standby Beep", "Бип ожидания", "audio",
        0x2E9E0, 0x0003D6B7, ("OFF", "ON", "ON (to me:High Tone)", "ON (to me:Alarm/High Tone)"),
    ),
    "beep_vol_link": SettingSpec(
        "beep_vol_link", "Beep/Vol Level Link", "Связь бип/громк.", "audio",
        0x2E88C, 0x0003D688, ("OFF", "ON"),
    ),
    "scan_pause_timer": SettingSpec(
        "scan_pause_timer", "Pause Timer", "Пауза скана", "scan",
        0x2B1D4, 0x0003D66B,
        ("2sec", "4sec", "6sec", "8sec", "10sec", "12sec", "14sec", "16sec", "18sec", "20sec", "HOLD"),
    ),
    "scan_resume_timer": SettingSpec(
        "scan_resume_timer", "Resume Timer", "Возобн. скана", "scan",
        0x2B218, 0x0003D6B8, ("0sec", "1sec", "2sec", "3sec", "4sec", "5sec", "HOLD"),
    ),
    "temp_skip_timer": SettingSpec(
        "temp_skip_timer", "Temporary Skip Timer", "Таймер пропуска", "scan",
        0x2B25C, 0x0003D670, ("5min", "10min", "15min", "While Scanning", "While Powered ON"),
    ),
    "program_skip": SettingSpec(
        "program_skip", "Program Skip", "Прогр. пропуск", "scan",
        0x2B2A0, 0x0003D672, ("OFF", "ON"),
    ),
    "power_save": SettingSpec(
        "power_save", "Power Save", "Энергосбережение", "power",
        0x2B47C, 0x0003D649, ("OFF", "Auto (Short)", "Auto (Middle)", "Auto (Long)"),
    ),
    "gps_select": SettingSpec(
        "gps_select", "GPS Select", "Режим GPS", "power",
        0x2C428, 0x00047684, ("OFF", "ON", "Manual"),
    ),
}

# Transmit, RF, calibration, lock, and safety keys strictly forbidden from Radio Profiles.
PROTECTED_SETTINGS = frozenset({
    "tx_power",
    "repeater_tone",
    "tone_burst",
    "ptt_lock",
    "busy_lockout",
    "gps_auto_tx",
    "charging_power_on",
    "rf_calibration",
    "memories",
})


@dataclass(frozen=True)
class RadioProfile:
    name: str
    description: str
    values: dict[str, str]


PRESET_PROFILES: dict[str, RadioProfile] = {
    "Everyday": RadioProfile(
        "Everyday",
        "Balanced daily VHF/UHF monitoring in Night / Amber",
        {
            "background_color": "Black",
            "backlight": "Auto",
            "backlight_timer": "10sec",
            "contrast": "Standard",
            "busy_led": "ON",
            "key_touch_beep": "ON",
            "scan_stop_beep": "OFF",
            "scan_pause_timer": "4sec",
            "scan_resume_timer": "2sec",
            "power_save": "Auto (Short)",
        },
    ),
    "Airband": RadioProfile(
        "Airband",
        "Fast AM aviation scan with zero power-save latency",
        {
            "background_color": "Black",
            "backlight": "Auto",
            "backlight_timer": "10sec",
            "busy_led": "ON",
            "key_touch_beep": "OFF",
            "scan_stop_beep": "OFF",
            "scan_pause_timer": "2sec",
            "scan_resume_timer": "0sec",
            "temp_skip_timer": "While Scanning",
            "program_skip": "ON",
            "power_save": "OFF",
        },
    ),
    "Travel": RadioProfile(
        "Travel",
        "Long-autonomy portable monitoring with GPS and quiet audio",
        {
            "background_color": "Black",
            "backlight": "Auto",
            "backlight_timer": "5sec",
            "voltage_power_on": "ON",
            "key_touch_beep": "OFF",
            "scan_stop_beep": "OFF",
            "power_save": "Auto (Long)",
            "gps_select": "ON",
        },
    ),
    "Outdoor": RadioProfile(
        "Outdoor",
        "High-contrast Daylight / Teal readability in direct sun",
        {
            "background_color": "White",
            "backlight": "Auto (DC IN:ON)",
            "backlight_timer": "10sec",
            "contrast": "Dark",
            "busy_led": "ON",
            "voltage_power_on": "ON",
            "power_save": "Auto (Middle)",
            "gps_select": "ON",
        },
    ),
    "D-STAR": RadioProfile(
        "D-STAR",
        "Digital voice repeater/reflector alerts and GPS position",
        {
            "background_color": "Black",
            "backlight": "Auto",
            "backlight_timer": "10sec",
            "dv_rx_backlight": "ON",
            "standby_beep": "ON (to me:High Tone)",
            "key_touch_beep": "ON",
            "gps_select": "ON",
            "power_save": "Auto (Short)",
        },
    ),
}


@dataclass(frozen=True)
class SettingChange:
    key: str
    ram_address: int
    before: str | None
    after: str


@dataclass(frozen=True)
class ProfileTransaction:
    profile_name: str
    changes: tuple[SettingChange, ...]
    before_subset: dict[str, str]
    after_state: dict[str, object]


def validate_profile(profile: RadioProfile) -> RadioProfile:
    """Validate every setting key and value against stock ID-52 option tables."""
    if not profile.name or not profile.values:
        raise ValueError("Profile must have a non-empty name and at least one setting")
    for key, val in profile.values.items():
        if key in PROTECTED_SETTINGS:
            raise ValueError(f"Protected TX/calibration/safety setting is forbidden in profiles: {key}")
        if key not in VERIFIED_SETTINGS:
            raise ValueError(f"Unsupported or unverified setting key: {key}")
        spec = VERIFIED_SETTINGS[key]
        if val not in spec.allowed_values:
            raise ValueError(f"Invalid value {val!r} for {key}; allowed: {spec.allowed_values}")
    return profile


def default_radio_state() -> dict[str, object]:
    """Build a synthetic baseline radio state including unrelated TX & memory fields."""
    state: dict[str, object] = {
        key: spec.allowed_values[0] for key, spec in VERIFIED_SETTINGS.items()
    }
    state.update({
        "background_color": "Black",
        "backlight": "Auto",
        "backlight_timer": "5sec",
        "contrast": "Standard",
        # Unrelated protected fields that must remain byte/value-identical across profile switches:
        "tx_power": "HIGH",
        "repeater_tone": "88.5Hz",
        "rf_calibration": {"vhf_ref": 0x42, "uhf_ref": 0x57},
        "memories": ["CH001 145.500", "CH002 433.500"],
    })
    return state


def apply_profile(current_state: dict[str, object], profile: RadioProfile) -> ProfileTransaction:
    """Deterministically apply a validated profile without modifying unrelated or protected keys."""
    validate_profile(profile)
    after = dict(current_state)
    before_subset: dict[str, str] = {}
    changes: list[SettingChange] = []
    for key in sorted(profile.values):
        spec = VERIFIED_SETTINGS[key]
        prev = current_state.get(key)
        new_val = profile.values[key]
        if prev is not None:
            before_subset[key] = str(prev)
        after[key] = new_val
        if prev != new_val:
            changes.append(SettingChange(key, spec.ram_address, None if prev is None else str(prev), new_val))
    return ProfileTransaction(
        profile_name=profile.name,
        changes=tuple(changes),
        before_subset=before_subset,
        after_state=after,
    )


def rollback_profile(state: dict[str, object], transaction: ProfileTransaction) -> dict[str, object]:
    """Restore the exact pre-profile values for every touched key while preserving unrelated keys."""
    restored = dict(state)
    for change in transaction.changes:
        if change.key in transaction.before_subset:
            restored[change.key] = transaction.before_subset[change.key]
        else:
            restored.pop(change.key, None)
    return restored


def render_profile_preview(
    transaction: ProfileTransaction,
    *,
    bank: int | None = None,
    language: str = "ru",
    font_path: Path | None = None,
):
    """Render a 1x native 320x280 Radio Profiles diff preview matching target or selected theme."""
    from PIL import Image, ImageDraw, ImageFont

    if bank is None:
        bank = 0 if transaction.after_state.get("background_color") == "White" else 1
    day = bank == 0
    colors = {
        "bg": "#ffffff" if day else "#000000",
        "strip": "#a4a5a4" if day else "#393c39",
        "card": "#f4f6f5" if day else "#15181c",
        "border": "#0d7a7a" if day else "#f5a623",
        "accent": "#0d7a7a" if day else "#f5a623",
        "ink": "#142024" if day else "#eec26a",
        "muted": "#5c6f73" if day else "#9b8e7e",
        "rule": "#cdd9d8" if day else "#2a2e33",
    }
    if font_path and Path(font_path).is_file():
        font_hdr = ImageFont.truetype(str(font_path), 13)
        font_row = ImageFont.truetype(str(font_path), 11)
        font_small = ImageFont.truetype(str(font_path), 10)
    else:
        font_hdr = font_row = font_small = ImageFont.load_default()

    canvas = Image.new("RGB", FRAME_SIZE, colors["bg"])
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0, 0, 319, 23), fill=colors["strip"])
    draw.text((8, 6), f"PROFILE · {transaction.profile_name.upper()}", font=font_small,
              fill="#142024" if day else "#d8cfc0")
    draw.text((312, 6), f"{len(transaction.changes)} DIFFS", font=font_small,
              anchor="ra", fill=colors["accent"])

    draw.rounded_rectangle((10, 32, 309, 268), radius=5, fill=colors["card"], outline=colors["border"], width=2)
    hdr = f"ПРОФИЛЬ: {transaction.profile_name}" if language == "ru" else f"PROFILE: {transaction.profile_name}"
    draw.text((20, 42), hdr, font=font_hdr, fill=colors["accent"])

    y = 66
    for ch in transaction.changes[:6]:
        spec = VERIFIED_SETTINGS[ch.key]
        label = spec.title_ru if language == "ru" else spec.title_en
        draw.text((20, y), label, font=font_row, fill=colors["ink"])
        diff_txt = f"{ch.before or '-'} -> {ch.after}"
        draw.text((298, y), diff_txt, font=font_row, anchor="ra", fill=colors["accent"])
        draw.line((20, y + 18, 298, y + 18), fill=colors["rule"])
        y += 26

    draw.text((20, 246), "TX / Calibration / Memories: UNTOUCHED", font=font_small, fill=colors["muted"])
    return canvas
