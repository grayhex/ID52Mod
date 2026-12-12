import { buildFirmware, inspectFirmware } from "./firmware.js";

self.onmessage = async ({ data: { file, sources, release, options } }) => {
  try {
    const { bytes, source } = await inspectFirmware(file, sources);
    if (!release) {
      self.postMessage({ source });
      return;
    }
    if (source.sha256 !== release.sourceSha256) throw new Error("wrongSource");
    const patchUrl = new URL(release.patchPath, self.location.href);
    if (patchUrl.origin !== self.location.origin) throw new Error("invalidPatch");
    const response = await fetch(patchUrl, { redirect: "error", credentials: "same-origin" });
    if (!response.ok) throw new Error("patchUnavailable");
    const output = await buildFirmware(bytes, await response.arrayBuffer(), release, options);
    self.postMessage({ output }, [output.buffer]);
  } catch (error) {
    self.postMessage({ error: error.message });
  }
};
