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
# Verified pure-0xFF flash slack in component1.bin across official 1.26 and 1.27
# (well below the resident 0xffffe000 boot block; 0 data-space references).
STRING_POOL_OFFSET = 0x190000
STRING_POOL_VA = BASE + STRING_POOL_OFFSET
STRING_POOL_MAX_SIZE = 0x00F000
PROTECTED_STRING_POINTERS = frozenset({
    SPEECH_LANGUAGE_OPTIONS_POINTER,
    *LANGUAGE_OPTION_POINTERS.values(),
})


def label_text(span):
    return span.split(b"\0", 1)[0].decode("shift_jis")


def _encode_ui_string(text, label, *, allow_newline=False):
    allowed_ctrl = ("\n",) if allow_newline else ()
    if (not isinstance(text, str) or not text
            or any(not (ch.isprintable() or ch in allowed_ctrl) for ch in text)
            or any(not ch.isascii() and ch not in RUSSIAN for ch in text)):
        raise ValueError(f"{label}: use printable ASCII and Russian letters")
    return text.encode("shift_jis") + b"\0"


def encode_prefixed_ui_string(text, label, *, prefix=0, allow_newline=True):
    """Encode an optional 1-byte SET icon prefix (0x01..0x1f) plus Shift-JIS text + NUL."""
    if not (isinstance(prefix, int) and 0 <= prefix <= 0x1F):
        raise ValueError(f"{label}: icon prefix must be 0 or 0x01..0x1f")
    encoded = _encode_ui_string(text, label, allow_newline=allow_newline)
    return (bytes([prefix]) if prefix else b"") + encoded


def decode_relocated_string(component1, va):
    """Decode and validate a NUL-terminated string inside the verified 0x190000 pool."""
    rel = va - STRING_POOL_VA
    if not (0 <= rel < STRING_POOL_MAX_SIZE):
        raise ValueError(f"Relocated string VA 0x{va:08x} is outside verified string pool")
    start = STRING_POOL_OFFSET + rel
    limit = min(len(component1), STRING_POOL_OFFSET + STRING_POOL_MAX_SIZE)
    end = component1.find(b"\0", start, limit)
    if end == -1 or end == start:
        raise ValueError(f"Relocated string VA 0x{va:08x} is empty or unterminated")
    raw = component1[start:end]
    prefix = raw[0] if len(raw) > 1 and 1 <= raw[0] <= 0x1F else 0
    body = raw[1:] if prefix else raw
    try:
        text = body.decode("shift_jis")
    except UnicodeDecodeError as error:
        raise ValueError(f"Relocated string VA 0x{va:08x} is not valid Shift-JIS") from error
    _encode_ui_string(text, f"relocated@0x{va:08x}", allow_newline=True)
    return prefix, text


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


@dataclass(frozen=True)
class StringPoolTarget:
    """Contiguous relocated Russian UI string pool in verified 0xFF flash slack at 0x190000."""

    size: int
    offset: int = STRING_POOL_OFFSET
    label: str = "Relocated Russian UI string pool"
    component: str = "component1"

    def audit(self):
        return {"component": self.component, "offset": self.offset, "size": self.size}

    def encode(self, raw_blob):
        if not isinstance(raw_blob, (bytes, bytearray)) or len(raw_blob) != self.size:
            raise ValueError(f"{self.label}: expected {self.size} bytes")
        return bytes(raw_blob)

    def validate_bytes(self, before, after):
        if len(before) != self.size or len(after) != self.size or before == after:
            raise ValueError(f"{self.label}: expected same-size replacement")
        if before != b"\xff" * self.size:
            raise ValueError(f"{self.label}: target slack span 0x{self.offset:x} is not erased 0xFF")
        pos = 0
        count = 0
        while pos < self.size and after[pos] != 0xFF:
            end = after.find(b"\0", pos)
            if end == -1 or end == pos:
                raise ValueError(f"{self.label}: unterminated or empty entry at +0x{pos:x}")
            raw = after[pos:end]
            body = raw[1:] if len(raw) > 1 and 1 <= raw[0] <= 0x1F else raw
            try:
                text = body.decode("shift_jis")
            except UnicodeDecodeError as error:
                raise ValueError(f"{self.label}: invalid Shift-JIS entry at +0x{pos:x}") from error
            _encode_ui_string(text, f"{self.label}[+0x{pos:x}]", allow_newline=True)
            pos = end + 1
            count += 1
        if count == 0:
            raise ValueError(f"{self.label}: pool contains no strings")
        if after[pos:] != b"\xff" * (self.size - pos):
            raise ValueError(f"{self.label}: non-0xFF trailing bytes after +0x{pos:x}")


@dataclass(frozen=True)
class StringPointerTarget:
    """Single 4-byte aligned big-endian string pointer (plus optional adjacent u8 length byte)."""

    offset: int
    expected_target: int
    label: str
    expected_length: int | None = None
    component: str = "component1"

    @property
    def size(self):
        return 5 if self.expected_length is not None else 4

    def audit(self):
        return {"component": self.component, "offset": self.offset, "size": self.size}

    def encode(self, va, length=None):
        if not (isinstance(va, int) and STRING_POOL_VA <= va < STRING_POOL_VA + STRING_POOL_MAX_SIZE):
            raise ValueError(f"{self.label}: target VA 0x{va:08x} outside string pool")
        if self.expected_length is not None:
            if type(length) is not int or not (1 <= length <= 200):
                raise ValueError(f"{self.label}: string descriptor length must be 1..200")
            return struct.pack(">IB", va, length)
        if length is not None:
            raise ValueError(f"{self.label}: unexpected length field on 4-byte string pointer")
        return struct.pack(">I", va)

    def validate_bytes(self, before, after):
        if self.expected_length is not None:
            expected_before = struct.pack(">IB", BASE + self.expected_target, self.expected_length)
            if before != expected_before:
                raise ValueError(
                    f"{self.label}: expected stock pointer+len "
                    f"(0x{BASE + self.expected_target:08x}, {self.expected_length})"
                )
            after_va, after_len = struct.unpack(">IB", after)
            if not (1 <= after_len <= 200):
                raise ValueError(f"{self.label}: relocated descriptor length {after_len} out of range")
        else:
            expected_before = struct.pack(">I", BASE + self.expected_target)
            if before != expected_before:
                raise ValueError(
                    f"{self.label}: expected stock pointer 0x{BASE + self.expected_target:08x}"
                )
            after_va, = struct.unpack(">I", after)
        if not (STRING_POOL_VA <= after_va < STRING_POOL_VA + STRING_POOL_MAX_SIZE):
            raise ValueError(
                f"{self.label}: relocated pointer 0x{after_va:08x} outside verified string pool"
            )


def resolve_string_pool(data, pool_id, size):
    if pool_id != "ru-ui-strings":
        raise ValueError(f"Unknown string pool ID: {pool_id!r}")
    if type(size) is not int or not (1 <= size <= STRING_POOL_MAX_SIZE):
        raise ValueError(f"String pool size must be 1..{STRING_POOL_MAX_SIZE}")
    if STRING_POOL_OFFSET + size > len(data):
        raise ValueError("String pool offset is outside component 1")
    return StringPoolTarget(size=size)


def resolve_string_pointer(data, offset, expected_target, expected_length=None):
    if type(offset) is not int or offset < 0 or offset % 4 != 0 or offset + 4 > 0x80000 or offset + 4 > len(data):
        raise ValueError(f"String pointer offset 0x{offset:x} must be 4-byte aligned in data space (<0x80000)")
    if offset in PROTECTED_STRING_POINTERS:
        raise ValueError(f"String pointer 0x{offset:x} is protected (language/speech option table)")
    if type(expected_target) is not int or not (0x4F000 <= expected_target < 0x65000):
        raise ValueError(f"Expected stock string target 0x{expected_target:x} outside UI string section")
    if expected_target in (0x55B18, 0x55B1D):
        raise ValueError("Cannot redirect SPEECH Language shared option strings")
    if expected_length is not None:
        if type(expected_length) is not int or not (1 <= expected_length <= 200):
            raise ValueError(f"Expected string descriptor length {expected_length!r} must be 1..200")
        if offset + 8 > len(data) or data[offset + 5:offset + 8] != b"\x00\x00\x00":
            raise ValueError(f"String pointer 0x{offset:x} is not a verified {{ptr, u8_len, 0, 0, 0}} descriptor")
    return StringPointerTarget(offset, expected_target, f"UI string pointer 0x{offset:05x}", expected_length)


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
