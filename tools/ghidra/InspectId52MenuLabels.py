# Verify UI-04 menu-list text rendering, icon-prefix byte handling, font selection
# and clipping bounds across official original ID-52A/E releases 1.26 and 1.27.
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
    ("List row text renderer (called from 0xfff1e27d)", 0xfff090bc, 0xfff0918d),
    ("Settings list icon + text dispatcher (0xfff1e231)", 0xfff1e231, 0xfff1e2a5),
):
    start, end = toAddr(first + delta), toAddr(last + delta)
    bounds = AddressSet(start, end)
    if not DisassembleCommand(start, bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at " + str(start))
    println("=== %s (0x%x..0x%x) ===" % (name, first + delta, last + delta))
    for instruction in listing.getInstructions(bounds, True):
        println("  %s  %s" % (instruction.getAddress(), instruction))

println("=== Sample Menu-Node Icon Prefix & Label Pointers (release %s) ===" % arguments[0])
for label, ptr_off in (
    ("SET.display.hdr", 0x27580),
    ("SET.display.item", 0x27584),
    ("SET.scan.hdr", 0x26d80),
    ("SET.scan.item", 0x26d84),
    ("SET.sounds.hdr", 0x275c0),
    ("SET.sounds.item", 0x275c4),
    ("SET.bluetooth.hdr", 0x27a20),
    ("SET.bluetooth.item", 0x27a24),
):
    va = memory.getInt(toAddr(0xffe00000 + ptr_off)) & 0xffffffff
    first_byte = memory.getByte(toAddr(va)) & 0xff
    println("  %s: ptr=0x%05x -> 0x%08x first_byte=0x%02x" % (label, ptr_off, va, first_byte))
