# Exhaustively map all 53 theme palette words (0..52), all 35 text ramps (0..34),
# menu text draw call sites (fonts, ramps, clipping), and language-setting option callers
# in original ID-52A/E component1.bin (1.26 and 1.27).
# @category ID52Mod

import jarray
import json
import re
import struct


def read_bytes(addr_val, length):
    buf = jarray.zeros(length, "b")
    currentProgram.getMemory().getBytes(toAddr(addr_val), buf)
    return bytearray(b & 0xFF for b in buf)


def read_u16_be(addr_val):
    return struct.unpack(">H", read_bytes(addr_val, 2))[0]


def read_logical_code(start_va=0xFFE80000, end_va=0xFFF90000):
    raw = read_bytes(start_va, end_va - start_va)
    # Unswap every 4-byte aligned word into logical RX instruction byte stream.
    logical = bytearray(len(raw))
    logical[0::4] = raw[3::4]
    logical[1::4] = raw[2::4]
    logical[2::4] = raw[1::4]
    logical[3::4] = raw[0::4]
    return bytes(logical)


def find_bsra_callers(logical, target_va, start_va=0xFFE80000):
    callers = []
    pos = 0
    n = len(logical)
    while True:
        off = logical.find("\x05", pos)
        if off < 0 or off + 4 > n:
            break
        d = (ord(logical[off + 1]) | (ord(logical[off + 2]) << 8) | (ord(logical[off + 3]) << 16))
        if d & 0x800000:
            d -= 0x1000000
        va = start_va + off
        if (va + d) == target_va:
            callers.append(va)
        pos = off + 1
    return callers


def ensure_disasm(va, back=32):
    listing = currentProgram.getListing()
    ins = listing.getInstructionAt(toAddr(va))
    if ins is None:
        disassemble(toAddr(va))
        ins = listing.getInstructionAt(toAddr(va))
    return ins


def disasm_from(va, count=35):
    listing = currentProgram.getListing()
    ensure_disasm(va)
    ins = listing.getInstructionAt(toAddr(va))
    out = []
    for _ in range(count):
        if ins is None:
            break
        out.append("0x%08x: %s" % (ins.getAddress().getOffset(), str(ins)))
        ins = ins.getNext()
    return out


def find_reg_imm(call_va, reg_name):
    listing = currentProgram.getListing()
    ins = ensure_disasm(call_va)
    if ins is None:
        return None
    cur = ins.getPrevious()
    for _ in range(14):
        if cur is None:
            break
        s = str(cur)
        s_norm = re.sub(r"\s*,\s*", ",", s)
        m = re.match(r"MOV(?:\.[BWL])?\s+#(-?(?:0x[0-9a-fA-F]+|\d+))," + reg_name + r"$", s_norm)
        if m:
            return int(m.group(1), 0)
        res_objs = [str(obj) for obj in cur.getResultObjects()]
        if reg_name in res_objs or s_norm.endswith("," + reg_name) or s.startswith(("BSR", "RTS", "BRA", "JSR")):
            return None
        cur = cur.getPrevious()
    return None


def find_literal32_in_logical(logical, start_va, value):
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


def main():
    args = getScriptArgs()
    out_path = args[0] if args else None

    rel_str = read_bytes(0xFFE00000, 12).split(b"\x00")[0].decode("ascii", "replace")
    is_126 = rel_str.startswith("1.26")
    shift = 8 if is_126 else 0

    theme_word_fn = 0xFFF11CB9 + shift
    text_clip_fn = 0xFFF121D7 + shift
    text_draw_fn = 0xFFF12219 + shift
    text_core_fn = 0xFFF10FAE + shift

    logical = read_logical_code(0xFFE80000, 0xFFF90000)
    pal_callers = find_bsra_callers(logical, theme_word_fn)
    by_word = {}
    for va in pal_callers:
        idx = find_reg_imm(va, "R1")
        key = str(idx) if idx is not None else "dynamic"
        by_word.setdefault(key, []).append("0x%08x" % va)

    # Also find callers of 0xfff11d02 / 0xfff11dfe / 0xfff11eec (nearby theme color helpers around 0xfff11d20/e16/f04)
    text_clip_callers = find_bsra_callers(logical, text_clip_fn)
    text_draw_callers = find_bsra_callers(logical, text_draw_fn)
    text_core_callers = find_bsra_callers(logical, text_core_fn)
    fonts_used = {}
    for va in text_clip_callers + text_draw_callers:
        fid = find_reg_imm(va, "R3")
        k = str(fid) if fid is not None else "dynamic"
        fonts_used[k] = fonts_used.get(k, 0) + 1

    theme_base = 0xFFE41790
    theme_stride = 0xBBC
    palette_words = []
    for idx in range(53):
        w0 = read_u16_be(theme_base + idx * 2)
        w1 = read_u16_be(theme_base + theme_stride + idx * 2)
        callers = by_word.get(str(idx), [])
        palette_words.append({
            "word": idx,
            "offset_in_theme": "0x%02x" % (idx * 2),
            "bank0_rgb565": "0x%04x" % w0,
            "bank1_rgb565": "0x%04x" % w1,
            "caller_count": len(callers),
            "sample_callers": callers[:8],
        })

    # Also locate all code refs to THEME_BASE (0xffe41790) and language RAM variables
    code_literals = {}
    for name, val in (
        ("THEME_BASE", 0xFFE41790),
        ("OPT_LANG_TBL", 0xFFE29D70),
        ("RAM_DISP_LANG", 0x0003D684),
        ("RAM_SYS_LANG", 0x0003D6BA),
        ("RAM_SPEECH", 0x0003D6B1),
        ("SET_REC_STRIDE_BASE_PROBE", 0xFFE2BD84),
        ("REC_DISP_LANG", 0xFFE2E6F4),
        ("REC_SYS_LANG", 0xFFE2E738),
    ):
        hits = find_literal32_in_logical(logical, 0xFFE80000, val)
        code_literals[name] = ["0x%08x" % h for h in hits]

    # Disassemble theme_word_fn (0xfff11cb9), text_core_fn (0xfff10fae) first 45 insns,
    # and the first hit for each language RAM variable!
    theme_word_disasm = disasm_from(theme_word_fn, 35)
    text_core_disasm = disasm_from(text_core_fn, 45)
    lang_disasm = {}
    for name in ("RAM_DISP_LANG", "RAM_SYS_LANG", "RAM_SPEECH"):
        if code_literals[name]:
            first = int(code_literals[name][0], 16)
            # Back up slightly to nearest instruction start
            lang_disasm[name] = disasm_from(first - 8, 25)

    # Remove duplicate text caller scan
    other_theme_helpers = {
        "0x%08x" % (0xFFF11CFB + shift): disasm_from(0xFFF11CFB + shift, 30),
        "0x%08x" % (0xFFF11DF0 + shift): disasm_from(0xFFF11DF0 + shift, 30),
        "0x%08x" % (0xFFF11EE0 + shift): disasm_from(0xFFF11EE0 + shift, 30),
    }

    # Check if any 32-bit literal in logical code across startup, main app, and resident boot
    # points into candidate erased flash slack 0xfff8fdcc..0xffffd800.
    slack_scan_regions = [
        ("startup_data_code", 0xFFE00430, 0xFFE80000),
        ("main_code", 0xFFE80000, 0xFFF90000),
        ("resident_boot", 0xFFFFE000, 0x100000000),
    ]
    slack_literal_hits = {}
    for region_name, r_start, r_end in slack_scan_regions:
        buf = logical if (r_start == 0xFFE80000 and r_end == 0xFFF90000) else read_logical_code(r_start, r_end)
        hits = []
        pos = 0
        while True:
            idx = buf.find("\xff", pos)
            if idx < 0:
                break
            if idx >= 3:
                v = struct.unpack_from("<I", buf, idx - 3)[0]
                if 0xFFF8FDCC <= v < 0xFFFFD800:
                    hits.append({"at": "0x%08x" % (r_start + idx - 3), "value": "0x%08x" % v})
            pos = idx + 1
        slack_literal_hits[region_name] = hits

    report = {
        "release": rel_str,
        "shift": shift,
        "theme_word_fn": "0x%08x" % theme_word_fn,
        "total_theme_word_callers": len(pal_callers),
        "dynamic_theme_word_callers": len(by_word.get("dynamic", [])),
        "used_palette_word_indices": [p["word"] for p in palette_words if p["caller_count"] > 0],
        "palette_words": palette_words,
        "text_clip_fn_callers": len(text_clip_callers),
        "text_draw_fn_callers": len(text_draw_callers),
        "text_core_fn_callers": len(text_core_callers),
        "text_fonts_r3": fonts_used,
        "code_literals": code_literals,
        "slack_range": "0xfff8fdcc..0xffffd800",
        "slack_literal_hits": slack_literal_hits,
        "other_theme_helpers": other_theme_helpers,
        "theme_word_disasm": theme_word_disasm,
        "text_core_disasm": text_core_disasm,
        "lang_disasm": lang_disasm,
    }
    text = json.dumps(report, indent=2)
    if out_path:
        with open(out_path, "w") as fh:
            fh.write(text + "\n")
    print("OK release=%s pal_callers=%d used_words=%d text_clip=%d text_draw=%d text_core=%d" % (
        rel_str, len(pal_callers), len(report["used_palette_word_indices"]),
        len(text_clip_callers), len(text_draw_callers), len(text_core_callers),
    ))


if __name__ == "__main__":
    main()
