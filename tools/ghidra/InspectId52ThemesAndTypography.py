# Trace the binary theme selector, status widgets, meter colors and frequency masks.
# @category ID52Mod

from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.program.model.address import AddressSet

arguments = getScriptArgs()
if len(arguments) != 1 or arguments[0] not in ("126", "127"):
    raise ValueError("Specify the firmware release as 126 or 127")
if currentProgram.getMinAddress().getOffset() != 0xffe00000:
    raise ValueError("Expected component 1 at 0xffe00000")

delta = 8 if arguments[0] == "126" else 0
for name, first, last in (
    ("Binary theme selection", 0xfff2b6b5, 0xfff2b6f1),
    ("Bluetooth", 0xfff1665c, 0xfff1666b),
    ("Satellite status", 0xfff166f4, 0xfff16711),
    ("SD indicator", 0xfff16763, 0xfff1678b),
    ("Meter palette call A", 0xfff14968, 0xfff14977),
    ("Meter palette call B", 0xfff1b72f, 0xfff1b73e),
    ("S-meter render and palette", 0xfff11cfa, 0xfff11dee),
    ("Operator frequency record", 0xfff1afd1, 0xfff1b0fc),
    ("Frequency glyph selection", 0xfff12129, 0xfff121d6),
    ("Frequency bitmap dispatch", 0xfff127fa, 0xfff12952),
):
    start, end = toAddr(first + delta), toAddr(last + delta)
    bounds = AddressSet(start, end)
    if not DisassembleCommand(start, bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at " + str(start))
    println(name)
    for instruction in currentProgram.getListing().getInstructions(bounds, True):
        println("%s  %s" % (instruction.getAddress(), instruction))

memory = currentProgram.getMemory()
pointer = memory.getInt(toAddr(0xffe2e144)) & 0xffffffff
for index in range(5):
    address = memory.getInt(toAddr(pointer + 4 * index)) & 0xffffffff
    println("Background Color table word %d = 0x%x" % (index, address))

for size in range(7):
    record = toAddr(0xffe4d0e8 + 8 * size)
    height, mode = memory.getByte(record), memory.getByte(record.add(1))
    pointer = memory.getInt(record.add(4))
    println("Frequency size %d height %d mode %d descriptor 0x%x" % (size, height, mode, pointer))
