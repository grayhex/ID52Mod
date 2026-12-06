"""Fixed-size substitutions for confirmed Japanese display strings."""

from dataclasses import dataclass
import struct

from .localization import RUSSIAN


# Each entry identifies a pointer word in a known UI label pair. English
# titles, voice settings, and the shared language option table are excluded.
LABEL_POINTERS = {
    "display.backlight": 0x2DFA4,
    "display.background": 0x2E13C,
    "display.contrast": 0x2E180,
    "display.language": 0x2E714,
    "system.language": 0x2E758,
    "opening-picture": 0x20CC4,
    "scope.quick.open": 0x1C608,
    "scope.quick.off": 0x1C680,
    "scope.quick.mode": 0x1C6BC,
    "scope.quick.single": 0x1C6F8,
    "scope.quick.continuous": 0x1C734,
    "scope.quick.stop": 0x1C770,
    "scope.setup.mode": 0x2B348,
    "scope.setup.steps": 0x2B38C,
    "scope.setup.waterfall": 0x2B3D0,
    "scope.setup.waterfall-speed": 0x2B414,
    "scope.setup.fix-center": 0x28100,
    # UI-04: SET root headers & icon-prefixed list items
    "set.tone.hdr": 0x26D60,
    "set.tone.item": 0x26D64,
    "set.scan.hdr": 0x26D80,
    "set.scan.item": 0x26D84,
    "set.scope.hdr": 0x26DA0,
    "set.scope.item": 0x26DA4,
    "set.function.hdr": 0x26E40,
    "set.function.item": 0x26E44,
    "set.speech.hdr": 0x26EC0,
    "set.speech.item": 0x26EC4,
    "set.callsign.hdr": 0x26F20,
    "set.callsign.item": 0x26F24,
    "set.mystation.hdr": 0x27380,
    "set.mystation.item": 0x27384,
    "set.dv.hdr": 0x274C0,
    "set.dv.item": 0x274C4,
    "set.log.hdr": 0x27540,
    "set.log.item": 0x27544,
    "set.display.hdr": 0x27580,
    "set.display.item": 0x27584,
    "set.sounds.hdr": 0x275C0,
    "set.sounds.item": 0x275C4,
    "set.time.hdr": 0x275E0,
    "set.time.item": 0x275E4,
    "set.sd.hdr": 0x27620,
    "set.sd.item": 0x27624,
    "set.bluetooth.hdr": 0x27A20,
    "set.bluetooth.item": 0x27A24,
    "set.others.hdr": 0x27BA0,
    "set.others.item": 0x27BA4,
    # UI-04: Quick menu (Operating, Scan, Recording, FM Radio, DR, Memory)
    "quick.dup-freq": 0x1C20C,
    "quick.tx-power": 0x1C284,
    "quick.gps-pos": 0x1C338,
    "quick.voltage": 0x1C3EC,
    "quick.temp-skip-set": 0x1C428,
    "quick.temp-skip-clr": 0x1C464,
    "quick.prio-watch": 0x1C518,
    "quick.rec-start": 0x1C7E8,
    "quick.rec-stop": 0x1C824,
    "quick.voice-tx": 0x1C8D8,
    "quick.home-ch": 0x1C914,
    "quick.fm-on": 0x1C950,
    "quick.fm-open": 0x1C98C,
    "quick.fm-off": 0x1C9C8,
    "quick.fm-mode": 0x1CBE4,
    "quick.rpt-detail": 0x1CCD4,
    "quick.skip-all-on": 0x1D6AC,
    "quick.skip-all-off": 0x1D6E8,
    "quick.direct-input": 0x1D9F4,
    "quick.play-folder": 0x1DC88,
    "quick.play-files": 0x1DD00,
    "quick.compass-dir": 0x1DFD0,
    "quick.copy-vfo": 0x1E1B0,
    "quick.manage-mem": 0x1E1EC,
    # UI-04: SD Card, Display, Sounds, Time, D-STAR / DR & Audio settings
    "sd.format": 0x20940,
    "sd.save-setting": 0x20990,
    "sd.load-setting": 0x209CC,
    "sd.fw-update": 0x20A30,
    "display.bl-timer": 0x2DFE8,
    "display.dim-timer": 0x2E0B4,
    "display.dim-bright": 0x2E0F8,
    "display.rx-cs": 0x2E208,
    "display.scroll": 0x2E428,
    "display.open-msg": 0x2E46C,
    "display.voltage-on": 0x2E4B0,
    "display.single-band": 0x2E4F4,
    "sounds.vol-select": 0x2E79C,
    "sounds.fm-level": 0x2E7E0,
    "sounds.beep-level": 0x2E868,
    "sounds.scan-beep": 0x2E9BC,
    "sounds.sub-mute": 0x2EA44,
    "time.gps-correct": 0x2EBDC,
    "time.auto-off": 0x2EC64,
    "dr.your-cs": 0x27F60,
    "dr.rpt1-cs": 0x27F80,
    "dr.rpt2-cs": 0x27FA0,
    "dr.rpt-edit": 0x27420,
    "dr.auto-detect": 0x2DBA8,
    "audio.auto-mute": 0x300D8,
    "audio.fm-save": 0x30160,
}
BASE = 0xFFE00000
SHARED_LANGUAGE_TABLE_VA = 0xFFE29D70
ISOLATED_LANGUAGE_TABLE_OFFSET = 0x18FE00
ISOLATED_LANGUAGE_TABLE_VA = BASE + ISOLATED_LANGUAGE_TABLE_OFFSET
ISOLATED_LANGUAGE_TABLE_SIZE = 48
SPEECH_LANGUAGE_OPTIONS_POINTER = 0x2BDAC
LANGUAGE_OPTION_POINTERS = {
    "display.language-options": 0x2E71C,
    "system.language-options": 0x2E760,
}


def label_text(span):
    return span.split(b"\0", 1)[0].decode("shift_jis")


def _encode_ui_string(text, label):
    if (not isinstance(text, str) or not text or not text.isprintable()
            or any(not character.isascii() and character not in RUSSIAN for character in text)):
        raise ValueError(f"{label}: use printable ASCII and Russian letters")
    return text.encode("shift_jis") + b"\0"


@dataclass(frozen=True)
class LabelTarget:
    offset: int
    size: int
    label: str
    component: str = "component1"

    def audit(self):
        return {"component": self.component, "offset": self.offset, "size": self.size}

    def encode(self, text):
        encoded = _encode_ui_string(text, self.label)
        if len(encoded) > self.size:
            raise ValueError(f"{self.label}: needs {len(encoded)} bytes, slot holds {self.size}")
        return encoded.ljust(self.size, b"\0")

    def validate_bytes(self, before, after):
        if len(before) != self.size or len(after) != self.size or before == after:
            raise ValueError(f"{self.label}: expected an actual, same-size byte replacement")
        if self.encode(label_text(after)) != after:
            raise ValueError(f"{self.label}: invalid terminator or padding")


@dataclass(frozen=True)
class LanguageOptionTableTarget:
    """Isolated 4-pointer option table written into verified 0xFF flash slack at 0x18FE00."""

    offset: int = ISOLATED_LANGUAGE_TABLE_OFFSET
    size: int = ISOLATED_LANGUAGE_TABLE_SIZE
    label: str = "Isolated Display/System Language option table"
    component: str = "component1"

    def audit(self):
        return {"component": self.component, "offset": self.offset, "size": self.size}

    def encode(self, options):
        if not isinstance(options, dict) or set(options) != {"en", "ru"}:
            raise ValueError(f"{self.label}: expected {{'en': [opt0, opt1], 'ru': [opt0, opt1]}}")
        en_opts, ru_opts = options["en"], options["ru"]
        if (not isinstance(en_opts, list) or not isinstance(ru_opts, list)
                or len(en_opts) != 2 or len(ru_opts) != 2):
            raise ValueError(f"{self.label}: each branch requires exactly 2 option strings")
        strings = [en_opts[0], en_opts[1], ru_opts[0], ru_opts[1]]
        pool = bytearray()
        intern = {}
        pointers = []
        for idx, text in enumerate(strings):
            raw = _encode_ui_string(text, f"{self.label}[{idx}]")
            if raw not in intern:
                intern[raw] = ISOLATED_LANGUAGE_TABLE_VA + 16 + len(pool)
                pool.extend(raw)
            pointers.append(intern[raw])
        if 16 + len(pool) > self.size:
            raise ValueError(
                f"{self.label}: encoded table ({16 + len(pool)} B) exceeds {self.size} B"
            )
        out = bytearray(struct.pack(">4I", *pointers))
        out.extend(pool)
        return bytes(out).ljust(self.size, b"\xff")

    def decode_labels(self, block):
        if len(block) != self.size:
            raise ValueError(f"{self.label}: unexpected block length")
        ptrs = struct.unpack_from(">4I", block, 0)
        labels = []
        for ptr in ptrs:
            rel = ptr - ISOLATED_LANGUAGE_TABLE_VA
            if not 16 <= rel < self.size:
                raise ValueError(f"{self.label}: pointer 0x{ptr:08x} outside table string pool")
            end = block.find(b"\0", rel)
            if end == -1:
                raise ValueError(f"{self.label}: unterminated string at +0x{rel:x}")
            text = block[rel:end].decode("shift_jis")
            _encode_ui_string(text, self.label)
            labels.append(text)
        return labels

    def validate_bytes(self, before, after):
        if len(before) != self.size or len(after) != self.size or before == after:
            raise ValueError(f"{self.label}: expected same-size replacement")
        if before != b"\xff" * self.size:
            raise ValueError(f"{self.label}: target slack span 0x{self.offset:x} is not erased 0xFF")
        self.decode_labels(after)


@dataclass(frozen=True)
class LanguageOptionPointerTarget:
    """Single 4-byte aligned option-table pointer in Display or System Language record."""

    offset: int
    label: str
    size: int = 4
    component: str = "component1"

    def audit(self):
        return {"component": self.component, "offset": self.offset, "size": self.size}

    def encode(self, target_id):
        if target_id != "display-system-en-ru":
            raise ValueError(f"{self.label}: unsupported target table {target_id!r}")
        return struct.pack(">I", ISOLATED_LANGUAGE_TABLE_VA)

    def validate_bytes(self, before, after):
        if before != struct.pack(">I", SHARED_LANGUAGE_TABLE_VA):
            raise ValueError(
                f"{self.label}: expected stock shared table pointer 0x{SHARED_LANGUAGE_TABLE_VA:08x}"
            )
        if after != struct.pack(">I", ISOLATED_LANGUAGE_TABLE_VA):
            raise ValueError(
                f"{self.label}: expected isolated table pointer 0x{ISOLATED_LANGUAGE_TABLE_VA:08x}"
            )


def resolve_language_option_table(data, table_id):
    if table_id != "display-system-en-ru":
        raise ValueError(f"Unknown language option table ID: {table_id!r}")
    end = ISOLATED_LANGUAGE_TABLE_OFFSET + ISOLATED_LANGUAGE_TABLE_SIZE
    if end > len(data):
        raise ValueError("Isolated language option table offset is outside component 1")
    return LanguageOptionTableTarget()


def resolve_language_option_pointer(data, pointer_id):
    if not isinstance(pointer_id, str) or pointer_id not in LANGUAGE_OPTION_POINTERS:
        raise ValueError(f"Unknown language option pointer ID: {pointer_id!r}")
    offset = LANGUAGE_OPTION_POINTERS[pointer_id]
    if offset + 4 > len(data):
        raise ValueError("Language option pointer is outside component 1")
    return LanguageOptionPointerTarget(offset=offset, label=pointer_id)


def resolve_label(data, label):
    if not isinstance(label, str) or label not in LABEL_POINTERS:
        raise ValueError("Unknown Japanese display label")
    pointer, = struct.unpack_from(">I", data, LABEL_POINTERS[label])
    start = pointer - BASE
    if not 0 <= start < len(data):
        raise ValueError("Japanese label pointer is outside component 1")
    stop = data.find(b"\0", start, start + 64)
    if stop == -1:
        raise ValueError("Japanese label is unterminated")
    # Preserve the 1-byte SET list icon prefix (0x01..0x1f) untouched when present.
    if start < stop and 1 <= data[start] < 0x20:
        start += 1
    return LabelTarget(start, stop + 1 - start, label)
