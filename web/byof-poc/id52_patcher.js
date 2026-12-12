/**
 * ID52Mod Browser-Native BYOF Patcher (Issue #54 Proof of Concept)
 *
 * Pure ES module with zero third-party dependencies. Runs in modern browsers and Node.js 20+.
 * Applies a compact, zero-proprietary .id52patch container to a user-supplied official
 * Icom ID-52A/E .dat firmware file completely offline and produces a bit-for-bit identical
 * output .dat matching the Python reference pipeline (src/id52mod/byof_patch.py).
 *
 * Autokey and LZSS codecs are based on public SQ6EMM Icom firmware research;
 * see THIRD_PARTY_NOTICES.md for attribution.
 */

const DAT_MAGIC = new Uint8Array([0x33, 0x88, 0x66, 0x77]);
const PATCH_MAGIC = "ID52P01\0";
const HEADER_SIZE = 0x5c;
const HEADER_FIELD_COUNT = 7;
const HEADER_FIELD_SIZE = 8;
const COMP1_BOOT_BLOCK_OFFSET = 0x1fe000;
const MAX_DECODED_SIZE = 32 * 1024 * 1024;

// --- Minimal RFC 1321 MD5 (Web Crypto API intentionally omits MD5) ---
const MD5_S = [
  7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22, 7, 12, 17, 22,
  5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20, 5, 9, 14, 20,
  4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23, 4, 11, 16, 23,
  6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21, 6, 10, 15, 21,
];
const MD5_K = new Uint32Array(64);
for (let i = 0; i < 64; i++) {
  MD5_K[i] = Math.floor(Math.abs(Math.sin(i + 1)) * 0x100000000) >>> 0;
}

export function md5Bytes(data) {
  const len = data.length;
  const paddedLen = (((len + 8) >> 6) + 1) << 6;
  const buf = new Uint8Array(paddedLen);
  buf.set(data);
  buf[len] = 0x80;
  const view = new DataView(buf.buffer);
  const bitLenLo = (len << 3) >>> 0;
  const bitLenHi = Math.floor(len / 0x20000000) >>> 0;
  view.setUint32(paddedLen - 8, bitLenLo, true);
  view.setUint32(paddedLen - 4, bitLenHi, true);

  let a0 = 0x67452301;
  let b0 = 0xefcdab89;
  let c0 = 0x98badcfe;
  let d0 = 0x10325476;
  const m = new Uint32Array(16);

  for (let off = 0; off < paddedLen; off += 64) {
    for (let j = 0; j < 16; j++) {
      m[j] = view.getUint32(off + j * 4, true);
    }
    let a = a0, b = b0, c = c0, d = d0;
    for (let i = 0; i < 64; i++) {
      let f, g;
      if (i < 16) {
        f = (b & c) | (~b & d);
        g = i;
      } else if (i < 32) {
        f = (d & b) | (~d & c);
        g = (5 * i + 1) & 15;
      } else if (i < 48) {
        f = b ^ c ^ d;
        g = (3 * i + 5) & 15;
      } else {
        f = c ^ (b | ~d);
        g = (7 * i) & 15;
      }
      const tmp = d;
      d = c;
      c = b;
      const sum = (a + f + MD5_K[i] + m[g]) >>> 0;
      const rot = (sum << MD5_S[i]) | (sum >>> (32 - MD5_S[i]));
      b = (b + rot) >>> 0;
      a = tmp;
    }
    a0 = (a0 + a) >>> 0;
    b0 = (b0 + b) >>> 0;
    c0 = (c0 + c) >>> 0;
    d0 = (d0 + d) >>> 0;
  }

  const out = new Uint8Array(16);
  const outView = new DataView(out.buffer);
  outView.setUint32(0, a0, true);
  outView.setUint32(4, b0, true);
  outView.setUint32(8, c0, true);
  outView.setUint32(12, d0, true);
  return out;
}

export function toHex(bytes) {
  let s = "";
  for (let i = 0; i < bytes.length; i++) {
    s += bytes[i].toString(16).padStart(2, "0");
  }
  return s;
}

export function fromHex(hex) {
  const out = new Uint8Array(hex.length / 2);
  for (let i = 0; i < out.length; i++) {
    out[i] = parseInt(hex.slice(i * 2, i * 2 + 2), 16);
  }
  return out;
}

export async function sha256Hex(bytes) {
  const hash = await globalThis.crypto.subtle.digest("SHA-256", bytes);
  return toHex(new Uint8Array(hash));
}

// --- ID-52 Autokey & Deterministic LZSS Codecs (exact match to src/id52mod/codecs.py) ---
export function autokeyEncode(data, initial) {
  let previous = initial & 0xff;
  const out = new Uint8Array(data.length);
  for (let pos = 0; pos < data.length; pos++) {
    const plain = data[pos];
    out[pos] = (plain ^ ((previous + pos - 0xbd) & 0xff)) & 0xff;
    previous = plain;
  }
  return out;
}

export function autokeyDeobfuscate(data) {
  if (!data.length) throw new Error("Empty Autokey input");
  let previous = ((data[0] ^ 0xff) + 0xbd) & 0xff;
  const initial = previous;
  const out = new Uint8Array(data.length);
  for (let pos = 0; pos < data.length; pos++) {
    previous = (data[pos] ^ ((previous + pos - 0xbd) & 0xff)) & 0xff;
    out[pos] = previous;
  }
  return { data: out, initial };
}

export function lzssDecompress(data, length) {
  if (!(length > 0 && length <= MAX_DECODED_SIZE)) {
    throw new Error("Unexpected LZSS output size");
  }
  const ring = new Uint8Array(4096);
  let cursor = 0xfee;
  let pos = 0;
  const out = new Uint8Array(length);
  let outPos = 0;

  while (outPos < length) {
    if (pos >= data.length) throw new Error("Truncated LZSS flag");
    const flags = data[pos++];
    for (let bit = 0; bit < 8; bit++) {
      if (outPos === length) break;
      if (flags & (1 << bit)) {
        if (pos >= data.length) throw new Error("Truncated LZSS literal");
        const v = data[pos++];
        out[outPos++] = v;
        ring[cursor] = v;
        cursor = (cursor + 1) & 4095;
      } else {
        if (pos + 2 > data.length) throw new Error("Truncated LZSS match");
        const lo = data[pos++];
        const hi = data[pos++];
        const start = lo | ((hi & 0xf0) << 4);
        const count = (hi & 15) + 3;
        if (outPos + count > length) throw new Error("LZSS match exceeds declared length");
        for (let j = 0; j < count; j++) {
          const v = ring[(start + j) & 4095];
          out[outPos++] = v;
          ring[cursor] = v;
          cursor = (cursor + 1) & 4095;
        }
      }
    }
  }
  if (pos !== data.length) {
    throw new Error(`Unconsumed LZSS compressed bytes: ${data.length - pos}`);
  }
  return out;
}

export function lzssCompress(data) {
  const n = data.length;
  if (!(n > 0 && n <= MAX_DECODED_SIZE)) {
    throw new Error("Unexpected LZSS input size");
  }
  // Flat 24-bit 3-byte hash table (64 MiB Int32Array) — O(1) lookup, bit-exact with codecs.py
  const latest = new Int32Array(1 << 24);
  latest.fill(-1);
  // Worst-case compressed size is ceil(n / 8) * 9
  const out = new Uint8Array(n + ((n >> 3) + 2) * 2);
  let outPos = 0;
  let position = 0;

  while (position < n) {
    const flagOffset = outPos++;
    let flags = 0xff;
    for (let bit = 0; bit < 8; bit++) {
      if (position === n) break;
      let count = 1;
      if (position >= 8 && position + 2 < n) {
        const key = (data[position] << 16) | (data[position + 1] << 8) | data[position + 2];
        const previous = latest[key];
        const dist = position - previous;
        if (previous >= 0 && dist >= 1 && dist <= 4078) {
          count = 3;
          const limit = Math.min(18, n - position);
          while (count < limit && data[previous + count] === data[position + count]) {
            count++;
          }
          const start = (0xfee + previous) & 4095;
          out[outPos++] = start & 0xff;
          out[outPos++] = ((start >> 4) & 0xf0) | (count - 3);
          flags &= ~(1 << bit);
        } else {
          out[outPos++] = data[position];
        }
      } else {
        out[outPos++] = data[position];
      }
      const endIdx = Math.min(position + count, n - 2);
      for (let idx = position; idx < endIdx; idx++) {
        const k = (data[idx] << 16) | (data[idx + 1] << 8) | data[idx + 2];
        latest[k] = idx;
      }
      position += count;
    }
    out[flagOffset] = flags;
  }
  return out.subarray(0, outPos);
}

// --- ID-52 DAT Container Unpack / Pack ---
export function encodeHeaderFields(versions) {
  if (versions.length !== HEADER_FIELD_COUNT) {
    throw new Error(`Expected ${HEADER_FIELD_COUNT} header version fields`);
  }
  const encoder = new TextEncoder();
  return versions.map((val, idx) => {
    const raw = encoder.encode(String(val));
    if (raw.length > HEADER_FIELD_SIZE) {
      throw new Error(`Header field ${idx + 1} exceeds 8 bytes`);
    }
    const field = new Uint8Array(HEADER_FIELD_SIZE);
    field.fill(0x20);
    field.set(raw, 0);
    return field;
  });
}

export function headerFeedbacks(fields) {
  const sumMod = (arrs) => {
    let s = 0;
    for (const a of arrs) for (let i = 0; i < a.length; i++) s = (s + a[i]) & 0xff;
    return s;
  };
  return [
    sumMod([fields[0]]),
    sumMod([fields[1]]),
    sumMod([fields[2]]),
    sumMod(fields.slice(3, 7)),
  ];
}

export function unpackDat(raw) {
  if (raw.length < HEADER_SIZE) throw new Error("DAT file too small");
  for (let i = 0; i < 4; i++) {
    if (raw[i] !== DAT_MAGIC[i]) throw new Error("Unexpected DAT magic signature");
  }
  const view = new DataView(raw.buffer, raw.byteOffset, raw.byteLength);
  let pos = HEADER_SIZE;
  const components = [];
  const storedBlocks = [];
  for (let i = 0; i < 4; i++) {
    const compLen = view.getUint32(0x3c + i * 8, false);
    const decLen = view.getUint32(0x3c + i * 8 + 4, false);
    if (!compLen || pos + compLen + 16 > raw.length) {
      throw new Error(`Component ${i + 1}: invalid length`);
    }
    const block = raw.subarray(pos, pos + compLen);
    const expectedMd5 = toHex(raw.subarray(pos + compLen, pos + compLen + 16));
    const actualMd5 = toHex(md5Bytes(block));
    if (actualMd5 !== expectedMd5) {
      throw new Error(`Component ${i + 1}: MD5 checksum mismatch`);
    }
    const { data: lzss } = autokeyDeobfuscate(block);
    const decoded = lzssDecompress(lzss, decLen);
    storedBlocks.push(block);
    components.push(decoded);
    pos += compLen + 16;
  }
  return { components, storedBlocks };
}

export function packDat(components, headerVersions, trailerBytes, preservedBlocks = [null, null, null, null]) {
  const fields = encodeHeaderFields(headerVersions);
  const feedbacks = headerFeedbacks(fields);
  const blocks = [];
  const md5s = [];
  let totalSize = HEADER_SIZE + 2;

  for (let i = 0; i < 4; i++) {
    let block;
    if (preservedBlocks[i]) {
      block = preservedBlocks[i];
    } else {
      const compressed = lzssCompress(components[i]);
      if (compressed[0] !== 0xff) {
        throw new Error(`Component ${i + 1}: LZSS stream did not start with 0xff`);
      }
      block = autokeyEncode(compressed, feedbacks[i]);
    }
    blocks.push(block);
    const digest = md5Bytes(block);
    md5s.push(digest);
    totalSize += block.length + 16;
  }

  const out = new Uint8Array(totalSize);
  const view = new DataView(out.buffer);
  out.set(DAT_MAGIC, 0);
  for (let i = 0; i < HEADER_FIELD_COUNT; i++) {
    out.set(fields[i], 4 + i * HEADER_FIELD_SIZE);
  }
  for (let i = 0; i < 4; i++) {
    view.setUint32(0x3c + i * 8, blocks[i].length, false);
    view.setUint32(0x3c + i * 8 + 4, components[i].length, false);
  }
  let pos = HEADER_SIZE;
  for (let i = 0; i < 4; i++) {
    out.set(blocks[i], pos);
    pos += blocks[i].length;
    out.set(md5s[i], pos);
    pos += 16;
  }
  out.set(trailerBytes, pos);
  return out;
}

async function gunzip(bytes) {
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
  const buf = await new Response(stream).arrayBuffer();
  return new Uint8Array(buf);
}

// --- Public BYOF Patch Application API ---
export async function applyId52Patch(stockDatBytes, patchBytes, onProgress = () => {}, options = {}) {
  let progressFn = onProgress;
  let opts = options;
  if (onProgress && typeof onProgress === "object") {
    opts = onProgress;
    progressFn = () => {};
  }
  const stock = stockDatBytes instanceof Uint8Array ? stockDatBytes : new Uint8Array(stockDatBytes);
  const patch = patchBytes instanceof Uint8Array ? patchBytes : new Uint8Array(patchBytes);
  const preloadPacksMr = Boolean(opts && opts.preloadPacksMr);
  onProgress = typeof progressFn === "function" ? progressFn : () => {};

  onProgress("Parsing .id52patch header...");
  if (patch.length < 12) throw new Error("Invalid .id52patch file (too short)");
  const magic = new TextDecoder().decode(patch.subarray(0, 8));
  if (magic !== PATCH_MAGIC) throw new Error("Invalid .id52patch magic header");
  const pView = new DataView(patch.buffer, patch.byteOffset, patch.byteLength);
  const hdrLen = pView.getUint32(8, false);
  const header = JSON.parse(new TextDecoder().decode(patch.subarray(12, 12 + hdrLen)));
  if (header.schema !== 1 || header.format !== "id52mod-byof-patch-v1") {
    throw new Error(`Unsupported patch format: ${header.format}`);
  }

  const payloadGz = patch.subarray(12 + hdrLen);
  const payloadSha = await sha256Hex(payloadGz);
  if (payloadSha !== header.payload_sha256) {
    throw new Error("Patch payload SHA-256 mismatch (corrupt .id52patch)");
  }

  onProgress("Verifying official stock .dat SHA-256...");
  const srcSha = await sha256Hex(stock);
  if (srcSha !== header.source_dat_sha256) {
    throw new Error(
      `Stock DAT SHA-256 mismatch: expected ${header.source_dat_sha256}, got ${srcSha}`
    );
  }

  onProgress("Unpacking official stock .dat...");
  const { components, storedBlocks } = unpackDat(stock);

  onProgress("Decompressing sparse BYOF patch stream...");
  const rawStream = await gunzip(payloadGz);
  const sView = new DataView(rawStream.buffer, rawStream.byteOffset, rawStream.byteLength);
  const editCount = sView.getUint32(0, false);
  if (editCount !== header.edit_count) {
    throw new Error(`Patch edit count mismatch: ${editCount} != ${header.edit_count}`);
  }

  let pos = 4;
  for (let i = 0; i < editCount; i++) {
    const compIdx = rawStream[pos];
    const offset = sView.getUint32(pos + 1, false);
    const length = sView.getUint32(pos + 5, false);
    pos += 9;
    if (compIdx !== 0 && compIdx !== 3) {
      throw new Error(`Patch attempts forbidden edit on component ${compIdx + 1}`);
    }
    if (compIdx === 0 && offset + length > COMP1_BOOT_BLOCK_OFFSET) {
      throw new Error("Patch attempts forbidden edit inside resident boot block");
    }
    components[compIdx].set(rawStream.subarray(pos, pos + length), offset);
    pos += length;
  }

  onProgress("Verifying patched component hashes...");
  for (let i = 0; i < 4; i++) {
    const actualC = await sha256Hex(components[i]);
    const expectedC = header.target_components_sha256[`component${i + 1}`];
    if (actualC !== expectedC) {
      throw new Error(`Component ${i + 1} SHA-256 mismatch after patch apply`);
    }
  }

  let expectedDatSha = header.target_dat_sha256;
  if (preloadPacksMr) {
    const feat = header.optional_features && header.optional_features.preload_packs_mr;
    if (!feat) {
      throw new Error("This .id52patch does not support optional preload_packs_mr");
    }
    if (feat.component !== 0 || !(feat.offset >= 0 && feat.offset < COMP1_BOOT_BLOCK_OFFSET)) {
      throw new Error("Invalid preload_packs_mr feature offset in .id52patch");
    }
    onProgress("Enabling optional first-boot Frequency Packs MR preload (00..10)...");
    components[0][feat.offset] = feat.enabled_byte & 0xff;
    const c1Sha = await sha256Hex(components[0]);
    if (c1Sha !== feat.enabled_component1_sha256) {
      throw new Error("Component 1 SHA-256 mismatch after enabling preload_packs_mr");
    }
    expectedDatSha = feat.enabled_dat_sha256;
  }

  onProgress("Re-packing ID-52 .dat container (LZSS + Autokey + MD5)...");
  const trailer = fromHex(header.trailer_hex || "3867");
  const outDat = packDat(
    components,
    header.header_versions,
    trailer,
    [null, storedBlocks[1], storedBlocks[2], null]
  );

  onProgress("Verifying final output .dat SHA-256...");
  const outSha = await sha256Hex(outDat);
  if (outSha !== expectedDatSha) {
    throw new Error(
      `Output DAT SHA-256 mismatch: expected ${expectedDatSha}, got ${outSha}`
    );
  }

  onProgress(`Done! Bit-exact match verified (${outSha.slice(0, 16)}...)`);
  return {
    outputDat: outDat,
    header,
    sourceSha256: srcSha,
    outputSha256: outSha,
    preloadPacksMr,
    bitExactMatch: true,
  };
}
