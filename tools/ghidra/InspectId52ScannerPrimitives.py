# Trace stock ID-52A/E scan settings, Quick Menu scan/skip handlers, squelch/scan state
# code references, and WAV LIST/ICMT writer references across official 1.26 and 1.27.
# @category ID52Mod

import jarray
import json
import struct


def read_bytes(addr_val, length):
    buf = jarray.zeros(length, "b")
    currentProgram.getMemory().getBytes(toAddr(addr_val), buf)
    return bytearray(b & 0xFF for b in buf)


def read_u32_be(addr_val):
    return struct.unpack(">I", read_bytes(addr_val, 4))[0]


def read_cstr(va, max_len=64):
    if not (0xFFE00000 <= va < 0xFFF00000):
        return ""
    raw = read_bytes(va, max_len)
    nul = raw.find(b"\x00")
    if nul >= 0:
        raw = raw[:nul]
    try:
        return raw.decode("shift_jis", "replace")
    except Exception:
        return ""


def read_logical_code(start_va=0xFFE80000, end_va=0xFFF90000):
    raw = read_bytes(start_va, end_va - start_va)
    logical = bytearray(len(raw))
    logical[0::4] = raw[3::4]
    logical[1::4] = raw[2::4]
    logical[2::4] = raw[1::4]
    logical[3::4] = raw[0::4]
    return bytes(logical)


def find_literal32(logical, start_va, value):
    needle = struct.pack("<I", value)
    hits = []
    pos = 0
    while True:
        idx = logical.find(needle, pos)
        if idx < 0:
            break
        hits.append("0x%08x" % (start_va + idx))
        pos = idx + 1
    return hits


def decode_option_table(opt_va, max_opts=16):
    if not (0xFFE00000 <= opt_va < 0xFFE80000):
        return []
    # Option table entries are pairs or arrays of string pointers; read up to max_opts EN labels
    # until a non-string pointer is encountered.
    opts = []
    for i in range(max_opts):
        p = read_u32_be(opt_va + i * 4)
        if not (0xFFE40000 <= p < 0xFFE80000):
            break
        s = read_cstr(p, 48)
        if not s:
            break
        opts.append(s)
    return opts


def main():
    args = getScriptArgs()
    out_path = args[0] if args else None

    rel_str = read_bytes(0xFFE00000, 12).split(b"\x00")[0].decode("ascii", "replace")
    is_126 = rel_str.startswith("1.26")
    shift = 8 if is_126 else 0

    logical = read_logical_code(0xFFE80000, 0xFFF90000)

    # 1. Decode scan, skip, recorder, and log settings records (68-byte stride in 0x2b000..0x30500)
    target_recs = [
        ("Pause Timer", 0xFFE2B1D4),
        ("Resume Timer", 0xFFE2B218),
        ("Temporary Skip Timer", 0xFFE2B25C),
        ("Program Skip", 0xFFE2B2A0),
        ("RX REC Condition", 0xFFE2C1C4),
        ("REC Operation", 0xFFE2C24C),
        ("QSO Log", 0xFFE2DEFC),
        ("RX History Log", 0xFFE2DF40),
        ("Scan Stop Beep", 0xFFE2E99C),
        ("SKIP", 0xFFE2F6A0),
    ]
    settings_records = []
    for label, rec_va in target_recs:
        en_ptr = read_u32_be(rec_va + 0x14)
        jp_ptr = read_u32_be(rec_va + 0x20)
        opt_ptr = read_u32_be(rec_va + 0x28)
        ram_addr = read_u32_be(rec_va + 0x2C)
        flags = read_u32_be(rec_va + 0x3C)
        opts = decode_option_table(opt_ptr, 16)
        ram_refs = find_literal32(logical, 0xFFE80000, ram_addr)
        settings_records.append({
            "expected": label,
            "record_va": "0x%08x" % rec_va,
            "title_en": read_cstr(en_ptr),
            "opt_va": "0x%08x" % opt_ptr,
            "ram_addr": "0x%08x" % ram_addr,
            "flags": "0x%08x" % flags,
            "options_sample": opts,
            "code_refs_to_ram": ram_refs[:16],
            "code_ref_count": len(ram_refs),
        })

    # 2. Scan Quick Menu master table (first 60-byte record at 0xffe1b910 = 0xffe1b8f4 + 0x1c)
    qm_base = 0xFFE1B910
    qm_stride = 0x3C
    scan_qm_items = []
    for idx in range(215):
        rec_va = qm_base + idx * qm_stride
        en_ptr = read_u32_be(rec_va + 0x10)
        if not (0xFFE40000 <= en_ptr < 0xFFE80000):
            continue
        title = read_cstr(en_ptr)
        tl = title.lower()
        if any(k in tl for k in ("scan", "skip", "rec", "group", "link", "edge", "scope", "dual", "vfo", "bank", "prio", "hold")):
            vis_mask = read_u32_be(rec_va + 0x00)
            flag_a = read_u32_be(rec_va + 0x04)
            flag_b = read_u32_be(rec_va + 0x08)
            handlers = ["0x%08x" % read_u32_be(rec_va + 0x24 + i * 4) for i in range(5)]
            scan_qm_items.append({
                "index": idx,
                "offset": "0x%05x" % (rec_va - 0xFFE00000),
                "title_en": title,
                "visibility_mask": "0x%08x" % vis_mask,
                "flag_a": "0x%08x" % flag_a,
                "flag_b": "0x%08x" % flag_b,
                "handlers": handlers,
            })

    # 3. Disassemble key stock scan/skip/recorder Quick Menu handlers and SD logger call sites
    def disasm_at(va, count=24):
        listing = currentProgram.getListing()
        ins = listing.getInstructionAt(toAddr(va))
        if ins is None:
            disassemble(toAddr(va))
            ins = listing.getInstructionAt(toAddr(va))
        lines = []
        for _ in range(count):
            if ins is None:
                break
            lines.append("0x%08x: %s" % (ins.getAddress().getOffset(), str(ins)))
            ins = ins.getNext()
        return lines

    handler_disasm = {
        "qm_skip_toggle": disasm_at(0xFFE93524, 24),
        "qm_temp_skip_set": disasm_at(0xFFE94E6B, 24),
        "qm_temp_skip_cancel": disasm_at(0xFFE94ED0, 24),
        "qm_add_skip_mr_group": disasm_at(0xFFE94FC5, 24),
        "qm_prio_watch": disasm_at(0xFFE95226, 24),
        "qm_edge_select": disasm_at(0xFFE95A1D, 24),
        "qm_rec_stop": disasm_at(0xFFE9654D, 24),
        "sd_rxlog_writer_site": disasm_at(0xFFF6C188 + shift, 28),
    }

    # 3. Code references to WAV LIST/ICMT writer and scan/squelch RAM addresses
    extra_literals = {}
    for name, val in (
        ("WAV_RIFF_TEMPLATE", 0xFFE08A45),
        ("WAV_ICMT_STRINGS", 0xFFE63CB0),
        ("SD_RXLOG_PATH", 0xFFE647A4),
        ("SD_QSOLOG_PATH", 0xFFE647B3),
        ("SD_VOICEREC_PATH", 0xFFE647F8),
        ("RAM_LIVE_SNAPSHOT", 0x00FF8000),
        ("RAM_SINGLE_SMETER", 0x00FF8073),
        ("RAM_DUAL_A_SMETER", 0x00FF8127),
        ("RAM_DUAL_B_SMETER", 0x00FF81DB),
        ("SCAN_SKIP_TABLE", 0xFFE3FFE0),
    ):
        hits = find_literal32(logical, 0xFFE80000, val)
        extra_literals[name] = {"count": len(hits), "refs": hits[:12]}

    report = {
        "release": rel_str,
        "shift": shift,
        "settings_records": settings_records,
        "scan_quick_menu_items": scan_qm_items,
        "extra_literals": extra_literals,
        "handler_disasm": handler_disasm,
    }
    text = json.dumps(report, indent=2)
    if out_path:
        with open(out_path, "w") as fh:
            fh.write(text + "\n")
    print("OK release=%s settings=%d qm_scan=%d" % (rel_str, len(settings_records), len(scan_qm_items)))


if __name__ == "__main__":
    main()
