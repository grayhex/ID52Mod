# Comparative RE probe for official IC-R15 1.02E component1.bin (RX:BE:32:RXv2 at 0xFFE00000).
# Extracts startup disassembly, SD logger call sites, scanner UI string pointer tables,
# and call-graph evidence to compare against original ID-52A/E 1.26/1.27 without copying code.
# @category ID52Mod

import jarray
import json
import struct


def read_bytes(addr_val, length):
    buf = jarray.zeros(length, "b")
    currentProgram.getMemory().getBytes(toAddr(addr_val), buf)
    return bytearray(b & 0xFF for b in buf)


def read_logical_code(start_va, end_va):
    raw = read_bytes(start_va, end_va - start_va)
    logical = bytearray(len(raw))
    logical[0::4] = raw[3::4]
    logical[1::4] = raw[2::4]
    logical[2::4] = raw[1::4]
    logical[3::4] = raw[0::4]
    return bytes(logical)


def disasm_at(va, count=24):
    listing = currentProgram.getListing()
    ins = listing.getInstructionAt(toAddr(va))
    if ins is None:
        disassemble(toAddr(va))
        ins = listing.getInstructionAt(toAddr(va))
    out = []
    for _ in range(count):
        if ins is None:
            break
        out.append("0x%08x: %s" % (ins.getAddress().getOffset(), str(ins)))
        ins = ins.getNext()
    return out


def find_ascii_va(raw_buf, base_va, needle):
    hits = []
    pos = 0
    while True:
        idx = raw_buf.find(needle, pos)
        if idx < 0:
            break
        hits.append(base_va + idx)
        pos = idx + 1
    return hits


def find_literal32_le(logical, start_va, value):
    needle = struct.pack("<I", value)
    hits = []
    pos = 0
    while True:
        idx = logical.find(needle, pos)
        if idx < 0:
            break
        hits.append(start_va + idx)
        pos = idx + 1
    return hits


def find_ptr32_be(raw_buf, base_va, value):
    needle = struct.pack(">I", value)
    hits = []
    pos = 0
    while True:
        idx = raw_buf.find(needle, pos)
        if idx < 0:
            break
        if (idx % 4) == 0:
            hits.append(base_va + idx)
        pos = idx + 1
    return hits


def main():
    args = getScriptArgs()
    out_path = args[0] if args else None

    base_va = 0xFFE08000  # Confirmed by 0xffe08439: MOV.L #0xffe08030, R14; MVTC R14, INTB!
    rel_str = read_bytes(base_va, 12).split(b"\x00")[0].decode("ascii", "replace")
    model_str = read_bytes(base_va + 0x1C, 16).split(b"\x00")[0].decode("ascii", "replace")

    # Data region: 0xffe08000..0xffe88000, main code: 0xffe88000..0xffff0000
    data_raw = bytes(read_bytes(base_va, 0x80000))
    code_start = base_va + 0x80000
    code_end = base_va + 0x188000
    logical = read_logical_code(code_start, code_end)

    startup_disasm = disasm_at(base_va + 0x430, 18)

    # Locate key scanner & SD strings and trace both data-table pointers and direct code literals.
    probes = [
        "C:\\IC-R15\\RxLog",
        "C:\\IC-R15\\QsoLog",
        "C:\\IC-R15\\VoiceRec",
        "Auto MW SCAN",
        "Group Link 1",
        "Group Link 2",
        "Group Link 3",
        "Favorite Mode",
        "Add to Favorites",
        "SKIP Select Mode",
        "Set Temp SKIP",
        "Cancel Temp SKIP",
        "Pause Timer",
        "Resume Timer",
        "CI-V Address",
    ]
    string_trace = {}
    sd_writer_disasm = {}
    for label in probes:
        vas = find_ascii_va(data_raw, base_va, label.encode("ascii"))
        entries = []
        for va in vas[:4]:
            code_refs = find_literal32_le(logical, code_start, va)
            data_refs = find_ptr32_be(data_raw, base_va, va)
            entries.append({
                "va": "0x%08x" % va,
                "code_refs": ["0x%08x" % r for r in code_refs[:8]],
                "data_ptr_refs": ["0x%08x" % r for r in data_refs[:8]],
            })
            if label in ("C:\\IC-R15\\RxLog", "C:\\IC-R15\\VoiceRec") and code_refs and label not in sd_writer_disasm:
                sd_writer_disasm[label] = disasm_at(code_refs[0] - 8, 28)
        string_trace[label] = entries

    # Count total BSR.A instructions targeting main code for call-graph density
    bsra_targets = {}
    pos = 0
    n = len(logical)
    while True:
        off = logical.find("\x05", pos)
        if off < 0 or off + 4 > n:
            break
        d = ord(logical[off + 1]) | (ord(logical[off + 2]) << 8) | (ord(logical[off + 3]) << 16)
        if d & 0x800000:
            d -= 0x1000000
        tgt = (code_start + off + d) & 0xFFFFFFFF
        if code_start <= tgt < code_end:
            bsra_targets[tgt] = bsra_targets.get(tgt, 0) + 1
        pos = off + 1
    top_hubs = sorted(bsra_targets.items(), key=lambda kv: kv[1], reverse=True)[:12]

    report = {
        "base_va": "0x%08x" % base_va,
        "release": rel_str,
        "model_tag": model_str,
        "startup_0xffe08430": startup_disasm,
        "string_trace": string_trace,
        "sd_writer_disasm": sd_writer_disasm,
        "bsra_distinct_targets": len(bsra_targets),
        "top_call_hubs": [{"target": "0x%08x" % t, "callers": c} for t, c in top_hubs],
    }
    text = json.dumps(report, indent=2)
    if out_path:
        with open(out_path, "w") as fh:
            fh.write(text + "\n")
    print("OK model=%s rel=%s hubs=%d" % (model_str, rel_str, len(bsra_targets)))


if __name__ == "__main__":
    main()
