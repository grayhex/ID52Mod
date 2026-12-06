# Trace the RX reset path through the direct application startup call.
# @category ID52Mod

import json
from ghidra.app.cmd.disassemble import DisassembleCommand
from ghidra.program.model.address import AddressSet

arguments = getScriptArgs()
if len(arguments) != 1:
    raise ValueError("Specify a private JSON report path")
if currentProgram.getMinAddress().getOffset() != 0xffe00000:
    raise ValueError("Expected decoded component 1 at 0xffe00000")
reset = getInt(toAddr(0xfffffffc)) & 0xffffffff
if reset != 0xffffe281:
    raise ValueError("Unexpected reset vector for the researched releases")

listing = currentProgram.getListing()
report = {"base": 0xffe00000, "reset": reset, "blocks": []}
for name, first, last in (("reset", reset, 0xffffe2f2),
                          ("application-startup", 0xffe00430, 0xffe00460)):
    bounds = AddressSet(toAddr(first), toAddr(last))
    if not DisassembleCommand(toAddr(first), bounds, True).applyTo(currentProgram):
        raise ValueError("Disassembly failed at " + hex(first))
    instructions = []
    for instruction in listing.getInstructions(bounds, True):
        address = instruction.getAddress().getOffset()
        println("%s  %s" % (instruction.getAddress(), instruction))
        instructions.append({"address": address, "instruction": str(instruction),
                             "flows": [flow.getOffset() for flow in instruction.getFlows()]})
    report["blocks"].append({"name": name, "instructions": instructions})

call = listing.getInstructionAt(toAddr(0xffffe2ed))
if (call is None or not call.getFlowType().isCall()
        or [flow.getOffset() for flow in call.getFlows()] != [0xffe00430]):
    raise ValueError("Expected direct application startup call")
report["application_call"] = {"address": 0xffffe2ed, "target": 0xffe00430}
with open(arguments[0], "w") as output:
    json.dump(report, output, indent=2)
    output.write("\n")
