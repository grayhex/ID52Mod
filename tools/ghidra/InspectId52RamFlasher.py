# Disassemble and verify the 948-byte RAM-resident flasher copied from
# 0xfffff3e0..0xfffff793 to RAM 0x0007d300 by both the updater and boot block.
# @category ID52Mod

import json
from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.program.model.address import AddressSet

arguments = getScriptArgs()
if len(arguments) != 1:
    raise ValueError("Specify a private JSON report path")

if currentProgram.getMinAddress().getOffset() != 0x0007d300:
    raise ValueError("Expected RAM flasher slice imported at 0x0007d300")
if currentProgram.getMaxAddress().getOffset() != 0x0007d6b3:
    raise ValueError("Expected exact 0x3b4-byte slice ending at 0x0007d6b3")

listing = currentProgram.getListing()
bounds = AddressSet(toAddr(0x0007d300), toAddr(0x0007d6b3))

for ep in (0x0007d300, 0x0007d348, 0x0007d383, 0x0007d3a2, 0x0007d3b3,
           0x0007d442, 0x0007d477, 0x0007d4d0, 0x0007d53d, 0x0007d603,
           0x0007d61c, 0x0007d661, 0x0007d682):
    if not DisassembleCommand(toAddr(ep), bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at " + hex(ep))

instructions = []
for ins in listing.getInstructions(bounds, True):
    instructions.append({
        "address": ins.getAddress().getOffset(),
        "instruction": str(ins),
        "flows": [f.getOffset() for f in ins.getFlows()],
    })


def require(addr, expected_substr):
    ins = listing.getInstructionAt(toAddr(addr))
    if ins is None or expected_substr not in str(ins):
        raise ValueError("At %s expected %r, got %r" % (hex(addr), expected_substr, str(ins)))


# Entry 1 (0x0007d300): active updater commit -> copy bank -> SWRR reset
require(0x0007d30c, "BSR.W 0x0007d3b3")
require(0x0007d330, "MOV.L #0x800c2,R14")
require(0x0007d342, "MOV.W #-0x5aff,[R14]")

# Entry 2 (0x0007d348): resident boot block resume -> copy bank -> SWRR reset
require(0x0007d358, "BSR.W 0x0007d3b3")
require(0x0007d36b, "MOV.L #0x800c2,R14")
require(0x0007d37d, "MOV.W #-0x5aff,[R14]")

# Bank copy loop (0x0007d3b3): 0xffc00000 -> 0xffe00000, 32 KiB then 8 KiB at 0xffff0000,
# skipping unchanged blocks, then erasing staging marker block 0xffdf8000.
require(0x0007d3b5, "MOV.L #0x8000,R6")
require(0x0007d3ba, "MOV.L #-0x400000,R7")
require(0x0007d3bf, "MOV.L #-0x200000,R8")
require(0x0007d3e7, "CMP #-0x10000,R8")
require(0x0007d3ee, "STZ #0x2000,R6")
require(0x0007d3f7, "BSR.W 0x0007d383")
require(0x0007d400, "BSR.W 0x0007d442")
require(0x0007d40d, "BSR.W 0x0007d477")
require(0x0007d42b, "MOV.L #-0x208000,R1")
require(0x0007d430, "BSR.W 0x0007d442")

# Erase bounds check (0x0007d442): permits 0xffc00000 .. 0xffffe000 inclusive
require(0x0007d444, "ADD #0x400000,R1,R14")
require(0x0007d449, "CMP #0x3fe000,R14")

report = {
    "base": 0x0007d300,
    "length": 0x3b4,
    "entries": {
        "updater_commit": 0x0007d300,
        "boot_resume": 0x0007d348,
        "copy_bank": 0x0007d3b3,
        "erase_block": 0x0007d442,
        "program_block": 0x0007d477,
    },
    "staging_source": 0xffc00000,
    "active_destination": 0xffe00000,
    "staging_marker_erase_block": 0xffdf8000,
    "erase_upper_offset_inclusive": 0x3fe000,
    "swrr_register": 0x000800c2,
    "swrr_reset_value": 0xa501,
    "instruction_count": len(instructions),
    "instructions": instructions,
}

with open(arguments[0], "w") as out:
    json.dump(report, out, indent=2)
    out.write("\n")

println("Verified RAM flasher probe (%d instructions) -> %s" % (len(instructions), arguments[0]))
