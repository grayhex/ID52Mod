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

export async function buildFirmware(stock, patch, release, options = {}) {
  if (patch.byteLength !== release.patchSize || await sha256Hex(patch) !== release.patchSha256) {
    throw new Error("invalidPatch");
  }
  const preloadPacksMr = Boolean(options && options.preloadPacksMr);
  const opt = preloadPacksMr ? release.optionalFeatures?.preloadPacksMr : null;
  if (preloadPacksMr && !opt) {
    throw new Error("invalidOutput");
  }
  const result = await applyId52Patch(stock, patch, () => {}, { preloadPacksMr });
  const expectedSize = opt ? opt.outputSize : release.outputSize;
  const expectedSha = opt ? opt.outputSha256 : release.outputSha256;
  if (result.sourceSha256 !== release.sourceSha256 ||
      result.header.release !== release.base ||
      result.header.mod_version !== release.label ||
      result.outputDat.byteLength !== expectedSize ||
      result.outputSha256 !== expectedSha) {
    throw new Error("invalidOutput");
  }
  return result.outputDat;
}
