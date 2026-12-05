# Trace verified main-menu image roles, geometry and opaque drawing.
# @category ID52Mod

from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.program.model.address import AddressSet

arguments = getScriptArgs()
if len(arguments) != 1 or arguments[0] not in ("126", "127"):
    raise ValueError("Specify the firmware release as 126 or 127")
if currentProgram.getMinAddress().getOffset() != 0xffe00000:
    raise ValueError("Expected component 1 at 0xffe00000")

shift = 8 if arguments[0] == "126" else 0
for label, first, last in (
    ("Main-menu slot and role selection", 0xfff2e0a0, 0xfff2e1c5),
    ("Themed opaque image entry", 0xfff117b4, 0xfff1180f),
    ("Opaque image descriptor and draw", 0xfff11810, 0xfff11885),
    ("Opaque framebuffer row copy", 0xfff1023d, 0xfff10286),
    ("Dirty rectangle test", 0xfff2d8a4, 0xfff2d944),
):
    start, end = toAddr(first + shift), toAddr(last + shift)
    bounds = AddressSet(start, end)
    if not DisassembleCommand(start, bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at " + str(start))
    println(label)
    for instruction in currentProgram.getListing().getInstructions(bounds, True):
        println("%s  %s" % (instruction.getAddress(), instruction))

memory = currentProgram.getMemory()
for slot in range(9):
    icon = memory.getInt(toAddr(0xffe430d4 + slot * 8))
    label = memory.getInt(toAddr(0xffe430d8 + slot * 8))
    rectangles = [tuple(memory.getShort(toAddr(0xffe159a8 + index * 8 + column * 2))
                        for column in range(4)) for index in (icon, label)]
    println("Slot %d icon %r label %r" % (slot, rectangles[0], rectangles[1]))

for index in range(10):
    roles = [memory.getInt(toAddr(0xffe4311c + index * 24 + field * 4)) for field in range(6)]
    banks = [[memory.getInt(toAddr(0xffe41c5c + bank * 0xbbc + role * 4))
              for role in roles] for bank in range(2)]
    println("Menu ID %d roles %r images %r" % (index + 1, roles, banks))
