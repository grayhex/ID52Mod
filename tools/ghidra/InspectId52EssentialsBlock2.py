# Trace QSO Recorder / .wav Player (Issue #32), Custom Key / Key-Lock settings (Issue #33),
# and Presentation / Audio / Scan settings records (Issue #34) across original ID-52A/E 1.26 and 1.27.
# @category ID52Mod

import jarray
import json
import struct

from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.program.model.address import AddressSet


def read_bytes(addr_val, length):
    buf = jarray.zeros(length, "b")
    currentProgram.getMemory().getBytes(toAddr(addr_val), buf)
    return bytearray(b & 0xFF for b in buf)


def cstr(va):
    if not (0xFFE00000 <= va < 0xFFE80000):
        return None
    raw = bytes(read_bytes(va, 48))
    end = raw.find("\x00")
    if end <= 0:
        return None
    try:
        return raw[:end].decode("shift_jis")
    except Exception:
        return None


def disasm_range(first_va, last_va):
    start, end = toAddr(first_va), toAddr(last_va)
    bounds = AddressSet(start, end)
    DisassembleCommand(start, bounds, True).applyTo(currentProgram)
    listing = currentProgram.getListing()
    return ["0x%08x: %s" % (ins.getAddress().getOffset(), str(ins))
            for ins in listing.getInstructions(bounds, True)]


def read_setting_record(off):
    raw = bytes(read_bytes(0xFFE00000 + off, 0x44))
    hdr, = struct.unpack_from(">I", raw, 0x08)
    en_va, = struct.unpack_from(">I", raw, 0x14)
    jp_va, = struct.unpack_from(">I", raw, 0x20)
    opt_va, = struct.unpack_from(">I", raw, 0x28)
    ram_va, = struct.unpack_from(">I", raw, 0x2C)
    flags, = struct.unpack_from(">I", raw, 0x3C)
    opt_count = (flags >> 24) & 0xFF
    opts_en = []
    if 0xFFE00000 <= opt_va < 0xFFE80000:
        # Read English options (stop when JP or non-ASCII begins or max 32)
        for i in range(32):
            p = struct.unpack_from(">I", bytes(read_bytes(opt_va + i * 4, 4)), 0)[0]
            s = cstr(p)
            if not s:
                break
            opts_en.append(s)
    return {
        "offset": "0x%05x" % off,
        "en": cstr(en_va),
        "jp": cstr(jp_va),
        "ram": "0x%08x" % ram_va,
        "hdr": "0x%08x" % hdr,
        "flags": "0x%08x" % flags,
        "opt_table": "0x%08x" % opt_va,
        "raw_strings": opts_en[:16],
    }


def main():
    args = getScriptArgs()
    out_path = args[0] if args else None

    rel_str = bytes(read_bytes(0xFFE00000, 12)).split("\x00")[0]
    shift = 8 if rel_str.startswith("1.26") else 0

    # Disassemble key recorder/player & VoiceRec path functions
    blocks = {
        "wav_ext_caller": disasm_range(0xFFF6C7F0 + shift, 0xFFF6C858 + shift),
        "voicerec_dir_caller": disasm_range(0xFFF6CA48 + shift, 0xFFF6CAB0 + shift),
        "voicerec_file_open": disasm_range(0xFFF70FF0 + shift, 0xFFF71058 + shift),
        "player_transport_ui": disasm_range(0xFFF297D8 + shift, 0xFFF29848 + shift),
    }

    # Verify settings records for Issue #33 (Custom Keys & Lock) and Issue #34 (Radio Profiles)
    setting_offsets = (
        0x2B1D4, 0x2B218, 0x2B25C, 0x2B2A0, 0x2B47C,
        0x2B5D0, 0x2B614, 0x2B658, 0x2B69C,
        0x2B7F0, 0x2B834, 0x2BC30, 0x2BBA8,
        0x2C208, 0x2C428, 0x2DBCC,
        0x2DF84, 0x2DFC8, 0x2E11C, 0x2E160, 0x2E1A4, 0x2E380, 0x2E490,
        0x2E848, 0x2E88C, 0x2E8D0, 0x2E99C, 0x2E9E0,
        0x2F3F8, 0x2F43C, 0x2F480, 0x2F4C4,
    )
    settings = [read_setting_record(off) for off in setting_offsets]

    report = {
        "release": rel_str,
        "shift": shift,
        "blocks": blocks,
        "settings": settings,
    }
    text = json.dumps(report, indent=2)
    if out_path:
        with open(out_path, "w") as fh:
            fh.write(text + "\n")
    print("ESSENTIALS B2 OK release=%s blocks=%r settings=%d" % (
        rel_str, {k: len(v) for k, v in blocks.items()}, len(settings),
    ))


if __name__ == "__main__":
    main()
