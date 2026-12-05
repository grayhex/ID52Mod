# Inspect the candidate Cortex-M reset vector in a raw component 2 import.
# @category ID52Mod

from ghidra.program.model.lang import RegisterValue
from java.math import BigInteger

base = currentProgram.getMinAddress()
if base.getOffset() != 0x08000000:
    raise ValueError("Expected component 2 at 0x08000000")

stack = getInt(base) & 0xffffffff
reset = getInt(base.add(4)) & 0xffffffff
target = toAddr(reset & ~1)
if not (reset & 1 and currentProgram.getMemory().contains(target)):
    raise ValueError("Expected a candidate Thumb reset entry inside the component")

context = currentProgram.getProgramContext()
thumb = context.getRegister("TMode")
context.setRegisterValue(target, target, RegisterValue(thumb, BigInteger.ONE))
if not disassemble(target):
    raise ValueError("Thumb disassembly failed")
println("Candidate initial stack 0x%08x, candidate reset word 0x%08x" % (stack, reset))
listing = currentProgram.getListing()
instruction = listing.getInstructionAt(target)
for index in range(12):
    if instruction is None:
        break
    println("%s  %s" % (instruction.getAddress(), instruction))
    if instruction.getFallThrough() is None:
        break
    instruction = listing.getInstructionAt(instruction.getFallThrough())
