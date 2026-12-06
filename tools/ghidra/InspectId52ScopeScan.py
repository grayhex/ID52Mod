# Verify Band Scope and Scan presentation tables, theme words, and widget roles across 1.26 and 1.27.
# @category ID52Mod

from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.program.model.address import AddressSet

arguments = getScriptArgs()
if len(arguments) != 1 or arguments[0] not in ("126", "127"):
    raise ValueError("Specify the firmware release as 126 or 127")
if currentProgram.getMinAddress().getOffset() != 0xffe00000:
    raise ValueError("Expected component 1 at 0xffe00000")

delta = 8 if arguments[0] == "126" else 0
memory = currentProgram.getMemory()
listing = currentProgram.getListing()

for name, first, last in (
    ("Band Scope active focus border (word 46 / 0x2e)", 0xfff0b782, 0xfff0b7a2),
    ("Band Scope color-keyed arrow dispatcher (roles 412..414)", 0xfff0b7a5, 0xfff0b833),
    ("Band Scope [F] FIX badge (role 415)", 0xfff0b836, 0xfff0b853),
    ("Band Scope [S] Scroll badge & left arrow (role 416)", 0xfff0b854, 0xfff0b8b0),
    ("Band Scope active sweep cursor (word 11 / 0x0b)", 0xfff0b975, 0xfff0b9e1),
    ("Band Scope waterfall side time-ticks", 0xfff0b9e4, 0xfff0ba87),
    ("Band Scope edge frequency labels (font 3, ramp 0/33)", 0xfff0b6b8, 0xfff0b77f),
    ("Band Scope border tail call", 0xfff0c285, 0xfff0c28e),
    ("Operating top-row EMR/BK/L/A-bolt (role 231)", 0xfff1ad0e, 0xfff1ad8d),
    ("Operating SKIP/PSKIP indicator (0xffe3ffe0 / ramp 2)", 0xfff1b2ea, 0xfff1b36b),
    ("Operating S-meter left label & mute badge (role 390)", 0xfff1b607, 0xfff1b6af),
):
    start, end = toAddr(first + delta), toAddr(last + delta)
    bounds = AddressSet(start, end)
    if not DisassembleCommand(start, bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at " + str(start))
    println("=== %s (%s) ===" % (name, arguments[0]))
    for instruction in listing.getInstructions(bounds, True):
        println("%s  %s" % (instruction.getAddress(), instruction))

for name, base, count in (
    ("Scope UP arrow (role 412)", 0xffe59f34, 2),
    ("Scope LEFT arrow (role 413)", 0xffe59f44, 2),
    ("Scope RIGHT arrow (role 414)", 0xffe59f54, 2),
    ("Scope [F] FIX badge (role 415)", 0xffe3aa28, 2),
    ("Scope [S] Scroll badge (role 416)", 0xffe3aa38, 2),
    ("Operating S-meter mute (role 390)", 0xffe40d0c, 2),
    ("Operating top A-bolt (role 231)", 0xffe40be8, 5),
):
    for i in range(count):
        rec = toAddr(base + i * 8)
        role = memory.getInt(rec)
        x, y = memory.getShort(rec.add(4)), memory.getShort(rec.add(6))
        if role == 445:
            continue
        ids = [memory.getInt(toAddr(0xffe41c5c + bank * 0xbbc + role * 4)) for bank in range(2)]
        println("%s[%d]: role %d (+%d,+%d) -> image IDs %r" % (name, i, role, x, y, ids))

for bank in range(2):
    theme = 0xffe41790 + bank * 0xbbc
    words = {idx: memory.getShort(toAddr(theme + idx * 2)) & 0xffff for idx in (8, 9, 10, 11, 46)}
    println("Theme %d Band Scope words: %r" % (bank, words))
