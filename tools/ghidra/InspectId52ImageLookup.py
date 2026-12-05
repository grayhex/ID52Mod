# Disassemble the image descriptor lookup in decoded ID-52 component 1.
# @category ID52Mod

from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.program.model.address import AddressSet

arguments = getScriptArgs()
if len(arguments) != 1 or arguments[0] not in ("126", "127"):
    raise ValueError("Specify the firmware release as 126 or 127")
if currentProgram.getMinAddress().getOffset() != 0xffe00000:
    raise ValueError("Expected component 1 at 0xffe00000")

start = toAddr({"126": 0xfff102ed, "127": 0xfff102e5}[arguments[0]])
bounds = AddressSet(start, start.add(0x24))
if not DisassembleCommand(start, bounds, True).applyTo(currentProgram):
    raise ValueError("Descriptor lookup disassembly failed")

for instruction in currentProgram.getListing().getInstructions(bounds, True):
    println("%s  %s" % (instruction.getAddress(), instruction))
