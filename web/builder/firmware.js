import { applyId52Patch, sha256Hex } from "./id52_patcher.js";

export const maxDatBytes = 32 * 1024 * 1024;

export async function inspectFirmware(file, sources) {
  if (!file || !/\.dat$/i.test(file.name) || !file.size || file.size > maxDatBytes) {
    throw new Error("invalidFile");
  }
  const bytes = await file.arrayBuffer();
  const sha256 = await sha256Hex(bytes);
  const source = sources.find(entry => entry.sha256 === sha256);
  if (!source) throw new Error("unknownFile");
  return { bytes, source };
}

export async function buildFirmware(stock, patch, release) {
  if (patch.byteLength !== release.patchSize || await sha256Hex(patch) !== release.patchSha256) {
    throw new Error("invalidPatch");
  }
  const result = await applyId52Patch(stock, patch);
  if (result.sourceSha256 !== release.sourceSha256 ||
      result.header.release !== release.base ||
      result.header.mod_version !== release.label ||
      result.outputDat.byteLength !== release.outputSize ||
      result.outputSha256 !== release.outputSha256) {
    throw new Error("invalidOutput");
  }
  return result.outputDat;
}
