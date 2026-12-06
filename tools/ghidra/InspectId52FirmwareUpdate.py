# Trace the ID-52 Firmware Update flow, DAT validation, trailer (38 67),
# header fields 1-7, Autokey/LZSS/MD5 primitives, and resident boot block.
# @category ID52Mod

import json
from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.program.model.address import AddressSet

arguments = getScriptArgs()
if len(arguments) != 2 or arguments[0] not in ("125", "126", "127"):
    raise ValueError("Usage: InspectId52FirmwareUpdate.py <125|126|127> <report.json>")

release = arguments[0]
report_path = arguments[1]

if currentProgram.getMinAddress().getOffset() != 0xffe00000:
    raise ValueError("Expected decoded component 1 at 0xffe00000")

memory = currentProgram.getMemory()
listing = currentProgram.getListing()

# Verified per-release address tables (base 0xffe00000).
# 1.26 and 1.27 share identical core-updater, codec, MD5, and boot addresses;
# only the SD worker dispatcher and library memcmp shift by +8 bytes in 1.26.
LAYOUTS = {
    "127": {
        "menu_record": 0xffe20a2c,
        "menu_label": 0xffe535da,
        "menu_exec": 0xffeaad1a,
        "menu_query": 0xffeaad08,
        "menu_impl": 0xffeaad1e,
        "ui_state_machine": 0xffea81d8,
        "ui_call_start_update": 0xffea834b,
        "sd_dispatch_validate": 0xfff75313,
        "sd_dispatch_md5": 0xfff75318,
        "memcmp": 0xfff8bb06,
        "md5_init": 0xffe72cbe,
        "md5_update": 0xffe72ce1,
        "md5_final": 0xffe72d59,
        "md5_transform": 0xffe72dd6,
        "autokey_init": 0xffe9f339,
        "autokey_encrypt": 0xffe9f349,
        "autokey_decrypt": 0xffe9f379,
        "lzss_init": 0xffeb6bf7,
        "lzss_decompress": 0xffeb6c13,
        "bypass_flag_getter": 0xffeb6dd7,
        "check_magic_and_trailer": 0xffeac780,
        "check_sub_ver_cmp": 0xffeac7b4,
        "check_sub_ver_eligible": 0xffeac7e1,
        "check_edition_tag": 0xffeac805,
        "check_dsp_ver_cmp": 0xffeac84d,
        "validate_dat_header_trailer": 0xffeac862,
        "verify_dat_md5s": 0xffeacc3f,
        "check_min_version": 0xffeacf8b,
        "start_firmware_update": 0xffeacffb,
        "poll_update_ready": 0xffead080,
        "run_firmware_update": 0xffead14f,
        "read_dat_header_table": 0xffead59c,
        "recheck_component_versions": 0xffead713,
        "post_boot_version_audit": 0xffead7c2,
        "stage_main_cpu_comp1": 0xffead94e,
        "stream_comp_md5_autokey": 0xffeadd1b,
        "update_sub_cpu_comp2": 0xffe6539b,
        "sub_stream_wrapper": 0xffe659b3,
        "update_dsp_comp3": 0xffe8f60b,
        "dsp_stream_wrapper": 0xffe8f240,
        "update_extrom_comp4": 0xffe80ca3,
        "extrom_stream_wrapper": 0xffe80c1e,
        "extrom_sector_dirty": 0xffe80c5a,
        "main_loop_poll_ready": 0xffeb8cc8,
        "shutdown_call_updater": 0xffeb8ee8,
        "trailer_const": 0xffe034b4,
        "magic_const": 0xffe034b6,
        "wildcard_tag": 0xffe54414,
        "expected_release": "1.27-000",
        "expected_dx_marker": "DX3867 V4.01    ",
    },
    "126": {
        "menu_record": 0xffe20a2c,
        "menu_label": 0xffe535da,
        "menu_exec": 0xffeaad1a,
        "menu_query": 0xffeaad08,
        "menu_impl": 0xffeaad1e,
        "ui_state_machine": 0xffea81d8,
        "ui_call_start_update": 0xffea834b,
        "sd_dispatch_validate": 0xfff7531b,
        "sd_dispatch_md5": 0xfff75320,
        "memcmp": 0xfff8bb0e,
        "md5_init": 0xffe72cbe,
        "md5_update": 0xffe72ce1,
        "md5_final": 0xffe72d59,
        "md5_transform": 0xffe72dd6,
        "autokey_init": 0xffe9f339,
        "autokey_encrypt": 0xffe9f349,
        "autokey_decrypt": 0xffe9f379,
        "lzss_init": 0xffeb6bf7,
        "lzss_decompress": 0xffeb6c13,
        "bypass_flag_getter": 0xffeb6dd7,
        "check_magic_and_trailer": 0xffeac780,
        "check_sub_ver_cmp": 0xffeac7b4,
        "check_sub_ver_eligible": 0xffeac7e1,
        "check_edition_tag": 0xffeac805,
        "check_dsp_ver_cmp": 0xffeac84d,
        "validate_dat_header_trailer": 0xffeac862,
        "verify_dat_md5s": 0xffeacc3f,
        "check_min_version": 0xffeacf8b,
        "start_firmware_update": 0xffeacffb,
        "poll_update_ready": 0xffead080,
        "run_firmware_update": 0xffead14f,
        "read_dat_header_table": 0xffead59c,
        "recheck_component_versions": 0xffead713,
        "post_boot_version_audit": 0xffead7c2,
        "stage_main_cpu_comp1": 0xffead94e,
        "stream_comp_md5_autokey": 0xffeadd1b,
        "update_sub_cpu_comp2": 0xffe6539b,
        "sub_stream_wrapper": 0xffe659b3,
        "update_dsp_comp3": 0xffe8f60b,
        "dsp_stream_wrapper": 0xffe8f240,
        "update_extrom_comp4": 0xffe80ca3,
        "extrom_stream_wrapper": 0xffe80c1e,
        "extrom_sector_dirty": 0xffe80c5a,
        "main_loop_poll_ready": 0xffeb8cc8,
        "shutdown_call_updater": 0xffeb8ee8,
        "trailer_const": 0xffe034b4,
        "magic_const": 0xffe034b6,
        "wildcard_tag": 0xffe54414,
        "expected_release": "1.26-000",
        "expected_dx_marker": "DX3867 V3.91    ",
    },
    "125": {
        "menu_record": 0xffe20a2c,
        "menu_label": 0xffe535da,
        "menu_exec": 0xffeaacd3,
        "menu_query": 0xffeaacc1,
        "menu_impl": 0xffeaacd7,
        "ui_state_machine": 0xffea818f,
        "ui_call_start_update": 0xffea8304,
        "sd_dispatch_validate": 0xfff75101,
        "sd_dispatch_md5": 0xfff75106,
        "memcmp": 0xfff8b8f4,
        "md5_init": 0xffe72cba,
        "md5_update": 0xffe72cdd,
        "md5_final": 0xffe72d55,
        "md5_transform": 0xffe72dd2,
        "autokey_init": 0xffe9f306,
        "autokey_encrypt": 0xffe9f316,
        "autokey_decrypt": 0xffe9f346,
        "lzss_init": 0xffeb6b93,
        "lzss_decompress": 0xffeb6baf,
        "bypass_flag_getter": 0xffeb6d73,
        "check_magic_and_trailer": 0xffeac71c,
        "check_sub_ver_cmp": 0xffeac750,
        "check_sub_ver_eligible": 0xffeac77d,
        "check_edition_tag": 0xffeac7a1,
        "check_dsp_ver_cmp": 0xffeac7e9,
        "validate_dat_header_trailer": 0xffeac7fe,
        "verify_dat_md5s": 0xffeacbdb,
        "check_min_version": 0xffeacf27,
        "start_firmware_update": 0xffeacf97,
        "poll_update_ready": 0xffead01c,
        "run_firmware_update": 0xffead0eb,
        "read_dat_header_table": 0xffead538,
        "recheck_component_versions": 0xffead6af,
        "post_boot_version_audit": 0xffead75e,
        "stage_main_cpu_comp1": 0xffead8ea,
        "stream_comp_md5_autokey": 0xffeadcb7,
        "update_sub_cpu_comp2": 0xffe65397,
        "sub_stream_wrapper": 0xffe659af,
        "update_dsp_comp3": 0xffe8f5d8,
        "dsp_stream_wrapper": 0xffe8f20d,
        "update_extrom_comp4": 0xffe80c70,
        "extrom_stream_wrapper": 0xffe80beb,
        "extrom_sector_dirty": 0xffe80c27,
        "main_loop_poll_ready": 0xffeb8c60,
        "shutdown_call_updater": 0xffeb8e80,
        "trailer_const": 0xffe034b4,
        "magic_const": 0xffe034b6,
        "wildcard_tag": 0xffe54414,
        "expected_release": "1.25-000",
        "expected_dx_marker": "DX3867 V3.81    ",
    },
}

L = LAYOUTS[release]


def read_bytes(addr, length):
    buf = bytearray(length)
    for idx in range(length):
        buf[idx] = memory.getByte(toAddr(addr + idx)) & 0xff
    return bytes(buf)


def read_cstr(addr, maxlen=64):
    chars = []
    for idx in range(maxlen):
        b = memory.getByte(toAddr(addr + idx)) & 0xff
        if b == 0:
            break
        chars.append(chr(b))
    return "".join(chars)


def disasm_block(first, last):
    bounds = AddressSet(toAddr(first), toAddr(last))
    if not DisassembleCommand(toAddr(first), bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at " + hex(first))
    # Fill any interior jump-table/branch targets within the bounded block
    addr = first
    while addr <= last:
        a = toAddr(addr)
        if listing.getInstructionAt(a) is None:
            DisassembleCommand(a, bounds, True).applyTo(currentProgram)
        ins = listing.getInstructionAt(a)
        addr = (ins.getMaxAddress().getOffset() + 1) if ins is not None else (addr + 1)
    out = []
    for ins in listing.getInstructions(bounds, True):
        out.append({
            "address": ins.getAddress().getOffset(),
            "instruction": str(ins),
            "flows": [f.getOffset() for f in ins.getFlows()],
        })
    return out


def assert_contains(insns, substr, context):
    for item in insns:
        if substr in item["instruction"]:
            return item["address"]
    raise ValueError("Missing expected pattern %r in %s" % (substr, context))


def assert_calls(insns, target, context):
    for item in insns:
        if target in item["flows"]:
            return item["address"]
    raise ValueError("Missing expected flow to %s in %s" % (hex(target), context))


# 1. Verify Component 1 header metadata and DAT magic/trailer constants
comp1_release = read_cstr(0xffe00000, 16)
comp1_min_ver = read_cstr(0xffe00009, 16)
comp1_tag = read_cstr(0xffe00012, 16)
comp1_dx_marker = read_cstr(0xffe0001c, 24)
if comp1_release != L["expected_release"]:
    raise ValueError("Release mismatch: got %r expected %r" % (comp1_release, L["expected_release"]))
if comp1_dx_marker != L["expected_dx_marker"]:
    raise ValueError("DX marker mismatch: got %r expected %r" % (comp1_dx_marker, L["expected_dx_marker"]))

trailer_bytes = read_bytes(L["trailer_const"], 2)
magic_bytes = read_bytes(L["magic_const"], 4)
wildcard_tag = read_cstr(L["wildcard_tag"], 16)
if trailer_bytes != "\x38\x67":
    raise ValueError("Unexpected trailer constant bytes")
if magic_bytes != "\x33\x88\x66\x77":
    raise ValueError("Unexpected DAT magic constant bytes")
if wildcard_tag != "P-SCAN ON":
    raise ValueError("Unexpected wildcard edition tag: %r" % (wildcard_tag,))

# 2. Verify menu descriptor -> handler chain
menu_str_ptr = getInt(toAddr(L["menu_record"])) & 0xffffffff
menu_exec_ptr = getInt(toAddr(L["menu_record"] + 8)) & 0xffffffff
menu_query_ptr = getInt(toAddr(L["menu_record"] + 12)) & 0xffffffff
menu_label = read_cstr(menu_str_ptr, 32)
if menu_str_ptr != L["menu_label"] or menu_label != "Firmware Update":
    raise ValueError("Unexpected Firmware Update menu label at %s" % hex(menu_str_ptr))
if menu_exec_ptr != L["menu_exec"] or menu_query_ptr != L["menu_query"]:
    raise ValueError("Unexpected menu handlers: %s, %s" % (hex(menu_exec_ptr), hex(menu_query_ptr)))

menu_insns = disasm_block(L["menu_query"], L["menu_impl"] + 0x79)
assert_contains(menu_insns, "#0x433a5c49", "menu_impl C:\\ID-52\\ prefix")
assert_contains(menu_insns, "#0x442d3532", "menu_impl D-52 prefix")
assert_contains(menu_insns, "#0x58", "menu_impl state 0x58")

# 3. Verify SD worker dispatch & UI state machine -> start_firmware_update
ui_call_insns = disasm_block(L["ui_call_start_update"], L["ui_call_start_update"] + 4)
assert_calls(ui_call_insns, L["start_firmware_update"], "ui_call_start_update")

sd_val_insns = disasm_block(L["sd_dispatch_validate"], L["sd_dispatch_md5"] + 4)
assert_calls(sd_val_insns, L["validate_dat_header_trailer"], "sd_dispatch_validate")
assert_calls(sd_val_insns, L["verify_dat_md5s"], "sd_dispatch_md5")

# 4. Verify magic & trailer check (0xffeac780)
magic_trailer_insns = disasm_block(L["check_magic_and_trailer"], L["check_magic_and_trailer"] + 0x33)
assert_contains(magic_trailer_insns, "#0xffe034b6", "check_magic_and_trailer magic ptr")
assert_contains(magic_trailer_insns, "#0xffe034b4", "check_magic_and_trailer trailer ptr")
assert_calls(magic_trailer_insns, L["memcmp"], "check_magic_and_trailer memcmp")

# 5. Verify header + trailer + edition tag + min-version validation (0xffeac862)
val_insns = disasm_block(L["validate_dat_header_trailer"], L["validate_dat_header_trailer"] + 0x3dc)
assert_calls(val_insns, L["check_magic_and_trailer"], "validate_dat_header_trailer magic/trailer")
assert_calls(val_insns, L["check_edition_tag"], "validate_dat_header_trailer edition tag")
assert_calls(val_insns, L["check_min_version"], "validate_dat_header_trailer min version")
assert_calls(val_insns, L["bypass_flag_getter"], "validate_dat_header_trailer bypass flag")
assert_calls(val_insns, L["autokey_init"], "validate_dat_header_trailer autokey_init")
assert_calls(val_insns, L["autokey_decrypt"], "validate_dat_header_trailer autokey_decrypt")
assert_calls(val_insns, L["lzss_init"], "validate_dat_header_trailer lzss_init")
assert_calls(val_insns, L["lzss_decompress"], "validate_dat_header_trailer lzss_decompress")
# Confirm all four Component 4 external-flash markers in order (fields 4, 5, 6, 7)
bank_marker_addrs = []
for marker_hex in ("#0x501fff0", "#0x5effff0", "#0x5f9fff0", "#0x5fbfff0"):
    bank_marker_addrs.append(assert_contains(val_insns, marker_hex, "validate_dat_header_trailer " + marker_hex))
if bank_marker_addrs != sorted(bank_marker_addrs):
    raise ValueError("Component 4 field 4-7 marker checks are not in expected order")
# Confirm SEEK_END -2 for trailer read
assert_contains(val_insns, "#-0x2,R2", "validate_dat_header_trailer seek -2")

# Verify edition tag check (0xffeac805) and min version check (0xffeacf8b)
tag_insns = disasm_block(L["check_edition_tag"], L["check_edition_tag"] + 0x47)
assert_contains(tag_insns, "#0xffe54414", "check_edition_tag wildcard P-SCAN ON")
assert_contains(tag_insns, "#0xffe00012", "check_edition_tag installed tag")

minver_insns = disasm_block(L["check_min_version"], L["check_min_version"] + 0x14)
assert_contains(minver_insns, "#0xffe00009", "check_min_version baseline 0xffe00009")

# 6. Verify pre-flash MD5 verification loop (0xffeacc3f)
md5_verify_insns = disasm_block(L["verify_dat_md5s"], L["verify_dat_md5s"] + 0x257)
assert_calls(md5_verify_insns, L["md5_init"], "verify_dat_md5s md5_init")
assert_calls(md5_verify_insns, L["md5_update"], "verify_dat_md5s md5_update")
assert_calls(md5_verify_insns, L["md5_final"], "verify_dat_md5s md5_final")
assert_calls(md5_verify_insns, L["memcmp"], "verify_dat_md5s memcmp")

# 7. Verify MD5, Autokey, and LZSS primitives
md5_insns = disasm_block(L["md5_init"], L["md5_init"] + 0x23)
for iv in ("#0x67452301", "#0xefcdab89", "#0x98badcfe", "#0x10325476"):
    assert_contains(md5_insns, iv, "md5_init IV " + iv)

autokey_insns = disasm_block(L["autokey_init"], L["autokey_init"] + 0x6a)
assert_contains(autokey_insns, "XOR [R2].UB,R1", "autokey_decrypt XOR")

lzss_insns = disasm_block(L["lzss_init"], L["lzss_init"] + 0x1b)
assert_contains(lzss_insns, "#0xfee,0x4[R4]", "lzss_init ring cursor 0xfee")

# 8. Verify update executor & component 1-4 flashers
run_insns = disasm_block(L["run_firmware_update"], L["run_firmware_update"] + 0x3c6)
assert_calls(run_insns, L["update_sub_cpu_comp2"], "run_firmware_update comp2")
assert_calls(run_insns, L["update_dsp_comp3"], "run_firmware_update comp3")
assert_calls(run_insns, L["update_extrom_comp4"], "run_firmware_update comp4")
assert_calls(run_insns, 0x0007d300, "run_firmware_update RAM flasher commit")
assert_calls(run_insns, 0x0007d442, "run_firmware_update staging abort erase")
# Verify Component 4 bank sector ranges constructed in run_firmware_update
assert_contains(run_insns, "#0x7f,[R1]", "comp4 max sector 0x7f")
assert_contains(run_insns, "#0x177,[R1]", "comp4 bank1 sectors 0x01..0x77")
assert_contains(run_insns, "#0x78,0x1e[SP]", "comp4 bank2 start sector 0x78")
assert_contains(run_insns, "#0x7c7c,[R1]", "comp4 bank2 end/marker sector 0x7c")
assert_contains(run_insns, "#0x7d7d,[R1]", "comp4 bank3 start/end sector 0x7d")

stage_c1_insns = disasm_block(L["stage_main_cpu_comp1"], L["stage_main_cpu_comp1"] + 0x288)
assert_calls(stage_c1_insns, L["md5_init"], "stage_main_cpu_comp1 md5_init")
assert_calls(stage_c1_insns, L["md5_update"], "stage_main_cpu_comp1 md5_update")
assert_calls(stage_c1_insns, L["md5_final"], "stage_main_cpu_comp1 md5_final")
assert_calls(stage_c1_insns, L["autokey_init"], "stage_main_cpu_comp1 autokey_init")
assert_contains(stage_c1_insns, "#0x43,R3", "stage_main_cpu_comp1 autokey counter 0x43")
assert_contains(stage_c1_insns, "#-0x400000,R11", "stage_main_cpu_comp1 staging addr 0xffc00000")

# Verify shared stream helper (0xffeadd1b) called by comp2, comp3, comp4
stream_insns = disasm_block(L["stream_comp_md5_autokey"], L["stream_comp_md5_autokey"] + 0xda)
assert_calls(stream_insns, L["md5_update"], "stream_comp_md5_autokey md5_update")
assert_calls(stream_insns, L["md5_final"], "stream_comp_md5_autokey md5_final")
assert_calls(stream_insns, L["autokey_decrypt"], "stream_comp_md5_autokey autokey_decrypt")
assert_calls(stream_insns, L["memcmp"], "stream_comp_md5_autokey md5 memcmp")

for label, addr in (
    ("sub_stream_wrapper", L["sub_stream_wrapper"]),
    ("dsp_stream_wrapper", L["dsp_stream_wrapper"]),
    ("extrom_stream_wrapper", L["extrom_stream_wrapper"]),
):
    w_insns = disasm_block(addr, addr + 0x28)
    assert_calls(w_insns, L["stream_comp_md5_autokey"], label)

# Verify Autokey counter 0x43 in comp2, comp3, comp4 updaters
for label, addr, span in (
    ("update_sub_cpu_comp2", L["update_sub_cpu_comp2"], 0x90),
    ("update_dsp_comp3", L["update_dsp_comp3"], 0x70),
    ("update_extrom_comp4", L["update_extrom_comp4"], 0x70),
):
    u_insns = disasm_block(addr, addr + span)
    assert_calls(u_insns, L["autokey_init"], label)
    assert_contains(u_insns, "#0x43,R3", label + " counter 0x43")

# 9. Audit resident boot block (0xffffe000..0xffffffff)
boot_version = read_bytes(0xfffffaf0, 16)
if boot_version != "DX3867 V0.10-000":
    raise ValueError("Unexpected boot block version string: %r" % (boot_version,))

boot_reset_insns = disasm_block(0xffffe281, 0xffffe2f2)
assert_calls(boot_reset_insns, 0xffffe89f, "boot_reset staging check call")
assert_calls(boot_reset_insns, 0xffe00430, "boot_reset app startup call")

# Confirm every flow out of boot_reset stays inside 0xffffe000..0xfffffaff except 0xffe00430
external_boot_flows = []
for item in boot_reset_insns:
    for tgt in item["flows"]:
        if not (0xffffe000 <= tgt <= 0xfffffaff):
            external_boot_flows.append({"from": item["address"], "to": tgt})
if external_boot_flows != [{"from": 0xffffe2ed, "to": 0xffe00430}]:
    raise ValueError("Unexpected external boot flow: %r" % (external_boot_flows,))

boot_stage_insns = disasm_block(0xffffe89f, 0xffffe901)
assert_contains(boot_stage_insns, "#-0x200010,R1", "boot staging marker 0xffdffff0")
assert_contains(boot_stage_insns, "#0x3b4,R3", "boot RAM flasher size 0x3b4")
assert_contains(boot_stage_insns, "#0xfffff3e0,R2", "boot RAM flasher src 0xfffff3e0")
assert_contains(boot_stage_insns, "#0x7d300,R1", "boot RAM flasher dst 0x0007d300")
assert_calls(boot_stage_insns, 0xffffe20c, "boot FCU init")
assert_calls(boot_stage_insns, 0x0007d348, "boot RAM flasher resume entry")

# 10. Whole-image negative crypto constant scan (raw BE + 32-bit word-swapped instruction stream)
raw_image = read_bytes(0xffe00000, 0x200000)
swapped = bytearray(len(raw_image))
for off in range(0, len(raw_image), 4):
    swapped[off] = raw_image[off + 3]
    swapped[off + 1] = raw_image[off + 2]
    swapped[off + 2] = raw_image[off + 1]
    swapped[off + 3] = raw_image[off]
swapped_bytes = bytes(swapped)


def find_u32_hits(val):
    be = "".join(chr((val >> s) & 0xff) for s in (24, 16, 8, 0))
    le = be[::-1]
    hits = {}
    for label, hay, pat in (
        ("raw_be", raw_image, be),
        ("raw_le", raw_image, le),
        ("swp_le", swapped_bytes, le),
    ):
        found = []
        pos = hay.find(pat)
        while pos >= 0:
            found.append(0xffe00000 + pos)
            pos = hay.find(pat, pos + 1)
        hits[label] = found
    return hits


crypto_scan = {
    "MD5_IV_A_0x67452301": find_u32_hits(0x67452301),
    "MD5_T0_0xd76aa478": find_u32_hits(0xd76aa478),
    "MD5_T63_0xeb86d391": find_u32_hits(0xeb86d391),
    "SHA1_K0_0x5a827999": find_u32_hits(0x5a827999),
    "SHA1_K1_0x6ed9eba1": find_u32_hits(0x6ed9eba1),
    "SHA1_K2_0x8f1bbcdc": find_u32_hits(0x8f1bbcdc),
    "SHA1_K3_0xca62c1d6": find_u32_hits(0xca62c1d6),
    "SHA256_H0_0x6a09e667": find_u32_hits(0x6a09e667),
    "SHA256_K0_0x428a2f98": find_u32_hits(0x428a2f98),
    "AES_SBOX_0x637c777b": find_u32_hits(0x637c777b),
    "XTEA_DELTA_0x9e3779b9": find_u32_hits(0x9e3779b9),
}

for absent_name in (
    "SHA1_K0_0x5a827999",
    "SHA1_K1_0x6ed9eba1",
    "SHA1_K2_0x8f1bbcdc",
    "SHA1_K3_0xca62c1d6",
    "SHA256_H0_0x6a09e667",
    "SHA256_K0_0x428a2f98",
    "AES_SBOX_0x637c777b",
    "XTEA_DELTA_0x9e3779b9",
):
    h = crypto_scan[absent_name]
    if h["raw_be"] or h["raw_le"] or h["swp_le"]:
        raise ValueError("Unexpected crypto constant hit for %s: %r" % (absent_name, h))

report = {
    "release": release,
    "base": 0xffe00000,
    "component1_header": {
        "public_version": comp1_release,
        "min_version_floor": comp1_min_ver,
        "edition_tag": comp1_tag,
        "dx_marker": comp1_dx_marker,
    },
    "dat_constants": {
        "magic_address": L["magic_const"],
        "magic_hex": magic_bytes.encode("hex"),
        "trailer_address": L["trailer_const"],
        "trailer_hex": trailer_bytes.encode("hex"),
        "wildcard_tag_address": L["wildcard_tag"],
        "wildcard_tag": wildcard_tag,
    },
    "verified_addresses": dict(
        (k, v) for k, v in L.items() if isinstance(v, (int, long))
    ),
    "component4_bank_marker_check_sites": {
        "field4_0x0501fff0": bank_marker_addrs[0],
        "field5_0x05effff0": bank_marker_addrs[1],
        "field6_0x05f9fff0": bank_marker_addrs[2],
        "field7_0x05fbfff0": bank_marker_addrs[3],
    },
    "boot_block": {
        "range": [0xffffe000, 0xffffffff],
        "version_string": boot_version,
        "reset_vector": getInt(toAddr(0xfffffffc)) & 0xffffffff,
        "external_flows_from_reset": external_boot_flows,
        "staging_marker_address": 0xffdffff0,
        "ram_flasher_source": 0xfffff3e0,
        "ram_flasher_destination": 0x0007d300,
        "ram_flasher_length": 0x3b4,
        "ram_flasher_resume_entry": 0x0007d348,
    },
    "crypto_constant_scan": crypto_scan,
}

with open(report_path, "w") as out:
    json.dump(report, out, indent=2, sort_keys=True)
    out.write("\n")

println("Verified firmware update & boot recovery probe for release %s -> %s" % (release, report_path))
