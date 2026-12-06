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
    # Preserve the 1-byte SET list icon prefix (0x01..0x1f) untouched when present.
    if start < stop and 1 <= data[start] < 0x20:
        start += 1
    return LabelTarget(start, stop + 1 - start, label)
