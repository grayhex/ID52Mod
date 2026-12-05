# Inspect the candidate reset vector in a raw component 1 import.
# @category ID52Mod

memory = currentProgram.getMemory()
base = currentProgram.getMinAddress()
if base.getOffset() != 0xffe00000 or not memory.contains(toAddr(0xffffffff)):
    raise ValueError("Expected component 1 at 0xffe00000 through 0xffffffff")

raw_target = getInt(toAddr(0xfffffffc)) & 0xffffffff
target = toAddr(raw_target)
if not memory.contains(target):
    raise ValueError("Reset word points outside the imported image")

listing = currentProgram.getListing()
for label, entry in [
    ("Reset", target),
    ("Candidate application entry", toAddr(0xffe00430)),
    ("Repeated candidate application vector target", toAddr(0xffe9f3a3)),
]:
    println("%s: %s" % (label, entry))
    if not disassemble(entry):
        raise ValueError("Disassembly failed at %s" % entry)
    instruction = listing.getInstructionAt(entry)
    for index in range(12):
        if instruction is None:
            break
        println("%s  %s" % (instruction.getAddress(), instruction))
        if instruction.getFallThrough() is None:
            break
        instruction = listing.getInstructionAt(instruction.getFallThrough())

for address in [0xfffffb00, 0xfffffc00, 0xffffff00, 0xffffff9c]:
    println("Word at 0x%08x: 0x%08x" % (address, getInt(toAddr(address)) & 0xffffffff))
