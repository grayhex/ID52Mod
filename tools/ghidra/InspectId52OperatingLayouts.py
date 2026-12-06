# Trace UI-02 operating-screen layouts (Single/Dual VFO, Memory, DR, Scope)
# and the call sites for the six partially patched duplicate-pixel groups.
# @category ID52Mod

from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.program.model.address import AddressSet

arguments = getScriptArgs()
if len(arguments) != 1 or arguments[0] not in ("126", "127"):
    raise ValueError("Specify the firmware release as 126 or 127")
if currentProgram.getMinAddress().getOffset() != 0xffe00000:
    raise ValueError("Expected component 1 at 0xffe00000")

delta = 8 if arguments[0] == "126" else 0
listing = currentProgram.getListing()
memory = currentProgram.getMemory()

for name, first, last in (
    ("Master operating screen dispatcher", 0xfff1cc79, 0xfff1d16e),
    ("Band top-row indicator dispatcher", 0xfff1ae3e, 0xfff1af20),
    ("VFO and Memory frequency/name dispatcher", 0xfff1b36e, 0xfff1b509),
    ("Memory channel name renderer", 0xfff1b0fd, 0xfff1b25d),
    ("S-meter and TX-power dispatcher", 0xfff1b741, 0xfff1b79b),
    ("Mode chip and channel-number dispatcher", 0xfff1bdb0, 0xfff1be36),
    ("Memory channel number formatter", 0xfff1b9d5, 0xfff1ba8c),
    ("Single-band bottom-panel dispatcher", 0xfff1c2a2, 0xfff1c347),
    ("Single DR mode dispatcher", 0xfff0f096, 0xfff0f0df),
    ("Single DR frame and dividers", 0xfff0e4ef, 0xfff0e5c7),
    ("Single DR TO widget", 0xfff0e5c8, 0xfff0e74f),
    ("Single DR FROM widget", 0xfff0e9d3, 0xfff0eaed),
    ("Dual Watch active DR dispatcher", 0xfff0e489, 0xfff0e4ee),
    ("Dual Watch inactive DR dispatcher", 0xfff0f500, 0xfff0f5d6),
    ("Band Scope entry and layout selector", 0xfff0bc33, 0xfff0bd8f),
    ("List right-indicator helper (roles 11 and 175)", 0xfff0918e, 0xfff091e3),
    ("Channel detail badge caller (roles 148 and 174)", 0xfff2f05c, 0xfff2f0ad),
    ("Opaque image draw wrapper", 0xfff117b4, 0xfff1187f),
):
    start, end = toAddr(first + delta), toAddr(last + delta)
    bounds = AddressSet(start, end)
    if not DisassembleCommand(start, bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at " + str(start))
    println("=== %s (0x%x..0x%x) ===" % (name, first + delta, last + delta))
    for instruction in listing.getInstructions(bounds, True):
        println("  %s  %s" % (instruction.getAddress(), instruction))


def rect_index(index):
    base = toAddr(0xffe159a8 + index * 8)
    return tuple(memory.getShort(base.add(i * 2)) for i in range(4))


def rect_offset(offset):
    base = toAddr(0xffe159a8 + offset)
    return tuple(memory.getShort(base.add(i * 2)) for i in range(4))


println("=== Key Operating Screen Tables (release %s) ===" % arguments[0])
for label, table_va, rows in (
    ("Freq normal", 0xffe3de20, (0, 1, 2, 3)),
    ("Freq scope/compact", 0xffe3e600, (0, 1, 2, 3)),
):
    for row in rows:
        rec = toAddr(table_va + row * 28)
        slot = memory.getInt(rec.add(4))
        size = memory.getInt(rec.add(0x10))
        ramp = memory.getInt(rec.add(0x14))
        println("%s row %d: rect=%r size=%d ramp=%d" % (label, row, rect_index(slot), size, ramp))

mem_name = toAddr(0xffe3e9f0)
println("Memory name row 0: rect=%r font=%d ramp=%d" % (
    rect_index(memory.getInt(mem_name.add(4))),
    memory.getInt(mem_name.add(0x10)),
    memory.getInt(mem_name.add(0x14)),
))

println("Dual Watch divider (normal A/B): %r / %r" % (
    rect_index(memory.getInt(toAddr(0xffe40e9c))),
    rect_index(memory.getInt(toAddr(0xffe40ea0))),
))

for label, va in (
    ("Single DR outer frame", 0xffe3b700),
    ("Single DR horiz divider", 0xffe3b6c0),
    ("Single DR vert divider", 0xffe3b6e0),
    ("Single DR TO icon", 0xffe3bd40),
    ("Single DR FROM icon", 0xffe3c160),
):
    println("%s: %r" % (label, rect_index(memory.getInt(toAddr(va)))))

for layout_bank in range(3):
    shifts = [rect_index(memory.getInt(toAddr(0xffe5a960 + layout_bank * 0x30 + i * 4)))[1]
              for i in range(12)]
    println("Meter shifts layout %d: %r" % (layout_bank, shifts))

println("Band Scope 31-bin WF rect=%r, 41-bin WF rect=%r, no-WF top border=%r" % (
    rect_offset(0x1a18), rect_offset(0x1a28), rect_offset(0x17e8),
))

for role in (11, 175, 130, 148, 389, 174):
    ids = [memory.getInt(toAddr(0xffe41c5c + bank * 0xbbc + role * 4)) for bank in range(2)]
    println("Duplicate-group role %d -> image IDs %r" % (role, ids))
