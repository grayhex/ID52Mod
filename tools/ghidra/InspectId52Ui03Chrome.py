# Trace UI-03 status, scan, recording, settings, audio and badge callers
# across official original ID-52A/E releases 1.26 and 1.27.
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
    ("List right-indicator helper (roles 11, 175, 176)", 0xfff091b7, 0xfff091e3),
    ("FM Radio header badge (roles 421, 422)", 0xfff1aa18, 0xfff1aa60),
    ("Recording/Pause status strip widget (0x40c58: roles 406, 407)", 0xfff1adf0, 0xfff1ae3d),
    ("Band Scope mini indicator (roles 401, 403)", 0xfff18e60, 0xfff18ea4),
    ("Settings list icon renderer A (role 369 + icon table)", 0xfff1de00, 0xfff1de50),
    ("Settings list icon renderer B (selected +26)", 0xfff1e150, 0xfff1e1a0),
    ("Settings list icon renderer C", 0xfff1e230, 0xfff1e280),
    ("Settings list icon renderer D", 0xfff1e320, 0xfff1e370),
    ("Settings list icon renderer E", 0xfff1e750, 0xfff1e7a0),
    ("Settings checkbox renderer (roles 281, 282, 307, 308)", 0xfff1ea00, 0xfff1ea50),
    ("Operating/GPS/WX badge renderer (roles 135..139)", 0xfff25905, 0xfff25995),
    ("Voice recorder playback/mic/cancel/key caps (408..411, 245, 246)", 0xfff297c0, 0xfff29a35),
    ("Channel detail 144/430 compact badges (roles 149, 150)", 0xfff2f082, 0xfff2f0b0),
    ("Speaker ON/MUTE widget table (0x433f8: roles 426..429)", 0xfff2f780, 0xfff2f7e0),
):
    start, end = toAddr(first + delta), toAddr(last + delta)
    bounds = AddressSet(start, end)
    if not DisassembleCommand(start, bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at " + str(start))
    println("=== %s (0x%x..0x%x) ===" % (name, first + delta, last + delta))
    for instruction in listing.getInstructions(bounds, True):
        println("  %s  %s" % (instruction.getAddress(), instruction))

println("=== UI-03 Widget Tables (release %s) ===" % arguments[0])
for label, va, count in (
    ("Rec/Pause 0x40c58", 0xffe40c58, 3),
    ("Band 144/430 0x40db0", 0xffe40db0, 6),
    ("Speaker 0x433f8", 0xffe433f8, 4),
):
    entries = []
    for i in range(count):
        base = toAddr(va + i * 8)
        entries.append((memory.getInt(base), memory.getShort(base.add(4)), memory.getShort(base.add(6))))
    println("%s: %r" % (label, entries))
