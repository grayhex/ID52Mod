# Trace Quick Menu (Issue #29), Battery Voltage / Status Strip (Issue #30),
# and 14-segment S-Meter / RX-level callers (Issue #31) across original ID-52A/E 1.26 and 1.27.
# @category ID52Mod

import jarray
import json

from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.program.model.address import AddressSet


def read_bytes(addr_val, length):
    buf = jarray.zeros(length, "b")
    currentProgram.getMemory().getBytes(toAddr(addr_val), buf)
    return bytearray(b & 0xFF for b in buf)


def disasm_range(first_va, last_va):
    start, end = toAddr(first_va), toAddr(last_va)
    bounds = AddressSet(start, end)
    DisassembleCommand(start, bounds, True).applyTo(currentProgram)
    listing = currentProgram.getListing()
    out = []
    for ins in listing.getInstructions(bounds, True):
        out.append("0x%08x: %s" % (ins.getAddress().getOffset(), str(ins)))
    return out


def find_bsra_callers(target_va, start_va=0xFFE80000, end_va=0xFFF90000):
    raw = read_bytes(start_va, end_va - start_va)
    logical = bytearray(len(raw))
    logical[0::4], logical[1::4], logical[2::4], logical[3::4] = raw[3::4], raw[2::4], raw[1::4], raw[0::4]
    data = bytes(logical)
    callers, pos, n = [], 0, len(data)
    while True:
        off = data.find("\x05", pos)
        if off < 0 or off + 4 > n:
            break
        d = ord(data[off + 1]) | (ord(data[off + 2]) << 8) | (ord(data[off + 3]) << 16)
        if d & 0x800000:
            d -= 0x1000000
        if (start_va + off + d) == target_va:
            callers.append("0x%08x" % (start_va + off))
        pos = off + 1
    return callers


def main():
    args = getScriptArgs()
    out_path = args[0] if args else None

    rel_str = bytes(read_bytes(0xFFE00000, 12)).split("\x00")[0]
    shift = 8 if rel_str.startswith("1.26") else 0

    ranges = {
        # Issue #29: Quick Menu core visibility/dispatch & Band Scope handler
        "qm_visibility_loop": (0xFFE922E4 + shift, 0xFFE92460 + shift),
        "qm_action_dispatch": (0xFFE92500 + shift, 0xFFE92640 + shift),
        "qm_band_scope_h1": (0xFFE95237 + shift, 0xFFE952B0 + shift),
        # Issue #30: Voltage numeric formatter (between 0xfff160d4 and 0xfff16233) & status-strip battery (0xfff165a0..0xfff16640)
        "volt_numeric_fmt": (0xFFF160D4 + shift, 0xFFF16232 + shift),
        "volt_screen_main": (0xFFF162EE + shift, 0xFFF163F0 + shift),
        "batt_status_strip": (0xFFF16599 + shift, 0xFFF16650 + shift),
        # Issue #31: 14-segment S-meter primitive (around 0xfff11d3f) & operating S-meter renderer (0xfff1b6b0..0xfff1b880)
        "smeter_primitive": (0xFFF11CFE + shift, 0xFFF11DE0 + shift),
        "smeter_operating_2": (0xFFF1B6C0 + shift, 0xFFF1B860 + shift),
    }
    blocks = {}
    for name, (a, b) in ranges.items():
        blocks[name] = disasm_range(a, b)

    # Also find exact callers of the 14-segment S-meter primitive (let's check entry at 0xfff11cfe..0xfff11d18)
    smeter_entry = None
    for line in blocks["smeter_primitive"]:
        if "PUSHM" in line:
            smeter_entry = int(line.split(":")[0], 16)
            break
    smeter_callers = find_bsra_callers(smeter_entry) if smeter_entry else []

    report = {
        "release": rel_str,
        "shift": shift,
        "smeter_primitive_entry": ("0x%08x" % smeter_entry) if smeter_entry else None,
        "smeter_primitive_callers": smeter_callers,
        "blocks": blocks,
    }
    text = json.dumps(report, indent=2)
    if out_path:
        with open(out_path, "w") as fh:
            fh.write(text + "\n")
    print("OK release=%s smeter_entry=%s smeter_callers=%d counts=%r" % (
        rel_str, report["smeter_primitive_entry"], len(smeter_callers),
        {k: len(v) for k, v in blocks.items()},
    ))


if __name__ == "__main__":
    main()
