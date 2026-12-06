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
    ("S-meter displacement selector", 0xfff1b50a, 0xfff1b606),
    ("Operating S-meter placement", 0xfff1b6b2, 0xfff1b73e),
    ("Operator frequency record", 0xfff1afd1, 0xfff1b0fc),
    ("Secondary band origin adjustment", 0xfff319a4, 0xfff31a15),
    ("Frequency glyph selection", 0xfff12129, 0xfff121d6),
    ("Frequency bitmap dispatch", 0xfff127fa, 0xfff12952),
    ("Main-menu outer rules", 0xfff2e09e, 0xfff2e0d6),
):
    start, end = toAddr(first + delta), toAddr(last + delta)
    bounds = AddressSet(start, end)
    if not DisassembleCommand(start, bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at " + str(start))
    println(name)
    for instruction in currentProgram.getListing().getInstructions(bounds, True):
        println("%s  %s" % (instruction.getAddress(), instruction))

memory = currentProgram.getMemory()


def rectangle(offset):
    base = toAddr(0xffe159a8 + offset)
    return tuple(memory.getShort(base.add(i * 2)) for i in range(4))


shift = memory.getShort(toAddr(0xffe15b8a))
for row, y_shift in ((0, 0), (3, shift)):
    record = toAddr(0xffe3de20 + row * 28)
    index = memory.getInt(record.add(4))
    size = memory.getInt(record.add(0x10))
    style = memory.getInt(record.add(0x14))
    println("Dual Watch row %d rectangle %r, Y shift %d, size %d, ramp %d" %
            (row, rectangle(index * 8), y_shift, size, style))

x, y, _, _ = rectangle(0x248)
segments = [memory.getByte(toAddr(0xffe073e4 + i)) for i in range(6)]
for case in (0, 5):
    index = memory.getInt(toAddr(0xffe5a960 + case * 4))
    println("Meter case %d at %r with segment dimensions %r" %
            (case, (x, y + rectangle(index * 8)[1]), segments))

println("Menu rules %r and %r" % (rectangle(0x3830), rectangle(0x3838)))

pointer = memory.getInt(toAddr(0xffe2e144)) & 0xffffffff
for index in range(5):
    address = memory.getInt(toAddr(pointer + 4 * index)) & 0xffffffff
    println("Background Color table word %d = 0x%x" % (index, address))

for size in range(7):
    record = toAddr(0xffe4d0e8 + 8 * size)
    height, mode = memory.getByte(record), memory.getByte(record.add(1))
    pointer = memory.getInt(record.add(4))
    println("Frequency size %d height %d mode %d descriptor 0x%x" % (size, height, mode, pointer))
