# Trace operator widgets and visual-only Band Scope color fields.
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
    ("Battery status slot", 0xfff165a4, 0xfff165c9),
    ("USB COM status", 0xfff165ca, 0xfff165fe),
    ("VOX status", 0xfff165ff, 0xfff16634),
    ("Keyboard status", 0xfff1666c, 0xfff166a2),
    ("Picture status", 0xfff166a3, 0xfff166d9),
    ("Sound status", 0xfff16712, 0xfff16748),
    ("Clock status", 0xfff1678c, 0xfff167c2),
    ("Status row dispatcher", 0xfff1684c, 0xfff168c9),
    ("A/B status chip and band origin", 0xfff1a8e9, 0xfff1a943),
    ("Secondary band origin adjustment", 0xfff319a4, 0xfff31a15),
    ("Mode chip table", 0xfff1b99c, 0xfff1b9d4),
    ("Opaque widget dispatch", 0xfff11a61, 0xfff11b7e),
    ("Raw rectangle fill", 0xfff11c8e, 0xfff11cb8),
    ("Themed rectangle fill", 0xfff11cb9, 0xfff11cf8),
    ("Band Scope level and center colors", 0xfff0b4a3, 0xfff0b58d),
    ("Band Scope clipped grid", 0xfff0b618, 0xfff0b6b7),
    ("Band Scope grid setup", 0xfff0bb23, 0xfff0bb5e),
    ("Waterfall palette lookup", 0xfff0b8b3, 0xfff0b8c5),
    ("Waterfall sample loop", 0xfff0b8c6, 0xfff0b972),
    ("Band Scope route with waterfall", 0xfff0c11c, 0xfff0c1d5),
):
    start, end = toAddr(first + delta), toAddr(last + delta)
    bounds = AddressSet(start, end)
    if not DisassembleCommand(start, bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at " + str(start))
    println(name)
    for instruction in currentProgram.getListing().getInstructions(bounds, True):
        println("%s  %s" % (instruction.getAddress(), instruction))

memory = currentProgram.getMemory()
for name, start, count in (
    ("Battery", 0xffe3d954, 7),
    ("Complete status strip", 0xffe3d98c, 21),
    ("Channel", 0xffe40a08, 10),
    ("Full and compact modes", 0xffe40d58, 12),
):
    for i in range(count):
        record = toAddr(start + i * 8)
        role = memory.getInt(record)
        x, y = memory.getShort(record.add(4)), memory.getShort(record.add(6))
        if role == 445:
            println("%s empty widget at +%d,+%d" % (name, x, y))
            continue
        ids = [memory.getInt(toAddr(0xffe41c5c + bank * 0xbbc + role * 4)) for bank in range(2)]
        println("%s role %d at +%d,+%d -> %r" % (name, role, x, y, ids))

for bank in range(2):
    theme = 0xffe41790 + bank * 0xbbc
    words = [memory.getShort(toAddr(theme + index * 2)) & 0xffff for index in (8, 9, 10)]
    heat = 0xffe154f2 + 0x200 * bank
    boundaries = [memory.getShort(toAddr(heat + 2 * index)) & 0xffff for index in (0, 255)]
    println("Bank %d scope words %r and heat endpoints %r" % (bank, words, boundaries))
