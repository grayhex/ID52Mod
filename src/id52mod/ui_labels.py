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
}
BASE = 0xFFE00000


def label_text(span):
    return span.split(b"\0", 1)[0].decode("shift_jis")


@dataclass(frozen=True)
class LabelTarget:
    offset: int
    size: int
    label: str
    component: str = "component1"

    def audit(self):
        return {"component": self.component, "offset": self.offset, "size": self.size}

    def encode(self, text):
        if (not isinstance(text, str) or not text or not text.isprintable()
                or any(not character.isascii() and character not in RUSSIAN for character in text)):
            raise ValueError(f"{self.label}: use printable ASCII and Russian letters")
        encoded = text.encode("shift_jis") + b"\0"
        if len(encoded) > self.size:
            raise ValueError(f"{self.label}: needs {len(encoded)} bytes, slot holds {self.size}")
        return encoded.ljust(self.size, b"\0")

    def validate_bytes(self, before, after):
        if len(before) != self.size or len(after) != self.size or before == after:
            raise ValueError(f"{self.label}: expected an actual, same-size byte replacement")
        if self.encode(label_text(after)) != after:
            raise ValueError(f"{self.label}: invalid terminator or padding")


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
    return LabelTarget(start, stop + 1 - start, label)
