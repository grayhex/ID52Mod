# Trace RGB565 image copying, color-keyed draws, and theme image selection.
# @category ID52Mod

from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.program.model.address import AddressSet

args = getScriptArgs()
if len(args) != 1 or args[0] not in ("126", "127"):
    raise ValueError("Specify the firmware release as 126 or 127")
if currentProgram.getMinAddress().getOffset() != 0xffe00000:
    raise ValueError("Expected component 1 at 0xffe00000")

delta = 8 if args[0] == "126" else 0
for name, first, last in [
    ("Opaque draw and coordinate calculation", 0xfff1023d, 0xfff10284),
    ("Color-keyed draw", 0xfff10287, 0xfff102c5),
    ("Descriptor consumer and rectangle", 0xfff11832, 0xfff1187d),
    ("Theme image table and color key", 0xfff119ec, 0xfff11a5e),
]:
    start = toAddr(first + delta)
    bounds = AddressSet(start, toAddr(last + delta))
    if not DisassembleCommand(start, bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at %s" % start)
    println("%s at %s" % (name, start))
    for instruction in currentProgram.getListing().getInstructions(bounds, True):
        println("%s  %s" % (instruction.getAddress(), instruction))
