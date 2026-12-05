# Inspect the native font lookup, string measurement, and text color path.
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
    ("Glyph bitmap geometry and stride", 0xfff10817, 0xfff1091f),
    ("Character decoder", 0xfff10f3a, 0xfff10ffe),
    ("4 bpp color ramp", 0xfff11063, 0xfff11131),
    ("Glyph descriptor lookup", 0xfff120a8, 0xfff12128),
    ("Encoded string measurement", 0xfff122a3, 0xfff122ec),
]:
    start = toAddr(first + delta)
    bounds = AddressSet(start, toAddr(last + delta))
    if not DisassembleCommand(start, bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at %s" % start)
    println("%s at %s" % (name, start))
    for instruction in currentProgram.getListing().getInstructions(bounds, True):
        println("%s  %s" % (instruction.getAddress(), instruction))
