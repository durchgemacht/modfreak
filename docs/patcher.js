// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 durchgemacht
//
// Web port of tools/build_mnf.py: builds a modified .mnf from the official package
// and the patch lists in mods.json. Runs in the browser and in Node (for the cross-check
// tools/check_web_patcher.js). Pure functions, no network, no DOM.
//
// Output format: the official .mnf is a stored (uncompressed) zip. The result keeps every
// header byte of the original zip and only updates CRC32, sizes and offsets, exactly as
// build_mnf.py does when it copies the original entries' metadata. Same input + same mods
// therefore gives the same bytes as build_mnf.py, which mods/builds.json pins by SHA-256.
"use strict";

(function (root) {
  const HEADER_SIZE = 64;
  const ALLOWED = { main_CM4: 0x08120000, main_CM7: 0x08000000 };
  const ROLES = ["main_CM4", "main_CM7", "fx", "ui_screen", "ui_matrix", "ui_ribbon", "ui_kbd"];
  const SECTOR = 0x20000; // 128 KB, assumed STM32H7 flash sector

  class PatchError extends Error {}
  const die = (msg) => { throw new PatchError(msg); };
  const hex = (n, w = 8) => "0x" + (n >>> 0).toString(16).padStart(w, "0");

  /* ---------- little-endian helpers ---------- */

  const u16 = (b, o) => b[o] | (b[o + 1] << 8);
  const u32 = (b, o) => (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0;
  function put16(b, o, v) { b[o] = v & 0xff; b[o + 1] = (v >>> 8) & 0xff; }
  function put32(b, o, v) { for (let i = 0; i < 4; i++) b[o + i] = (v >>> (8 * i)) & 0xff; }
  function concat(parts) {
    const out = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
    let o = 0;
    for (const p of parts) { out.set(p, o); o += p.length; }
    return out;
  }
  const equal = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);

  /* ---------- CRC32 (zip) ---------- */

  const CRC_TABLE = (() => {
    const t = new Uint32Array(256);
    for (let n = 0; n < 256; n++) {
      let c = n;
      for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
      t[n] = c >>> 0;
    }
    return t;
  })();
  function crc32(b) {
    let c = 0xffffffff;
    for (let i = 0; i < b.length; i++) c = CRC_TABLE[(c ^ b[i]) & 0xff] ^ (c >>> 8);
    return (c ^ 0xffffffff) >>> 0;
  }

  /* ---------- stored zip: read and write ---------- */

  function readZip(buf) {
    const b = buf instanceof Uint8Array ? buf : new Uint8Array(buf);
    let e = -1;
    for (let i = b.length - 22; i >= Math.max(0, b.length - 22 - 0xffff); i--) {
      if (u32(b, i) === 0x06054b50) { e = i; break; }
    }
    if (e < 0) die("not a zip file");
    const count = u16(b, e + 10);
    const cdOff = u32(b, e + 16);
    const entries = [];
    let p = cdOff;
    for (let n = 0; n < count; n++) {
      if (u32(b, p) !== 0x02014b50) die("broken zip directory");
      const nameLen = u16(b, p + 28), extraLen = u16(b, p + 30), commentLen = u16(b, p + 32);
      const central = b.slice(p, p + 46 + nameLen + extraLen + commentLen);
      const name = new TextDecoder().decode(b.subarray(p + 46, p + 46 + nameLen));
      const lho = u32(b, p + 42);
      if (u32(b, lho) !== 0x04034b50) die("broken zip entry");
      if (u16(b, lho + 8) !== 0 || u16(b, p + 10) !== 0) die(`${name}: compressed zip entries are not supported`);
      if (u16(b, lho + 6) & 0x08) die(`${name}: zip data descriptors are not supported`);
      const lNameLen = u16(b, lho + 26), lExtraLen = u16(b, lho + 28);
      const local = b.slice(lho, lho + 30 + lNameLen + lExtraLen);
      const size = u32(b, p + 20);
      const start = lho + local.length;
      const data = b.slice(start, start + size);
      if (crc32(data) !== u32(b, p + 16)) die(`${name}: CRC32 does not match`);
      entries.push({ name, local, central, data });
      p += central.length;
    }
    return { entries, eocd: b.slice(e) };
  }

  function writeZip(zip) {
    const parts = [];
    const centrals = [];
    let offset = 0;
    for (const en of zip.entries) {
      const crc = crc32(en.data);
      const local = en.local.slice();
      put32(local, 14, crc); put32(local, 18, en.data.length); put32(local, 22, en.data.length);
      const central = en.central.slice();
      put32(central, 16, crc); put32(central, 20, en.data.length); put32(central, 24, en.data.length);
      put32(central, 42, offset);
      parts.push(local, en.data);
      centrals.push(central);
      offset += local.length + en.data.length;
    }
    const cdSize = centrals.reduce((n, c) => n + c.length, 0);
    const eocd = zip.eocd.slice();
    put16(eocd, 8, zip.entries.length); put16(eocd, 10, zip.entries.length);
    put32(eocd, 12, cdSize); put32(eocd, 16, offset);
    return concat([...parts, ...centrals, eocd]);
  }

  /* ---------- Thumb-2 branches and patch byte strings ---------- */

  function encodeBranch(kind, src, dst) {
    if (src & 1 || dst & 1) die(`${kind} ${hex(dst)} at ${hex(src)}: addresses must be even`);
    const off = dst - (src + 4);
    if (off < -(1 << 24) || off >= (1 << 24)) die(`${kind} ${hex(dst)} at ${hex(src)}: out of range`);
    const s = (off >> 24) & 1;
    const i1 = (off >> 23) & 1, i2 = (off >> 22) & 1;
    const j1 = (~i1 ^ s) & 1, j2 = (~i2 ^ s) & 1;
    const hw1 = 0xf000 | (s << 10) | ((off >> 12) & 0x3ff);
    const hw2 = (kind === "bl" ? 0xd000 : 0x9000) | (j1 << 13) | (j2 << 11) | ((off >> 1) & 0x7ff);
    const enc = new Uint8Array(4);
    put16(enc, 0, hw1); put16(enc, 2, hw2);
    const back = decodeBranch(enc, src);
    if (!back || back.kind !== kind || back.target !== dst) die(`${kind} ${hex(dst)} at ${hex(src)}: encoding self-check failed`);
    return enc;
  }

  function decodeBranch(enc, src) {
    const hw1 = u16(enc, 0), hw2 = u16(enc, 2);
    if ((hw1 & 0xf800) !== 0xf000) return null;
    const kind = { 0xd000: "bl", 0x9000: "b.w" }[hw2 & 0xd000];
    if (!kind) return null;
    const s = (hw1 >> 10) & 1;
    const i1 = (~((hw2 >> 13) & 1) ^ s) & 1;
    const i2 = (~((hw2 >> 11) & 1) ^ s) & 1;
    let off = (s << 24) | (i1 << 23) | (i2 << 22) | ((hw1 & 0x3ff) << 12) | ((hw2 & 0x7ff) << 1);
    if (s) off -= 1 << 25;
    return { kind, target: src + 4 + off };
  }

  function hexToBytes(text) {
    const t = text.replace(/\s+/g, "");
    if (t.length % 2 || /[^0-9a-fA-F]/.test(t)) die(`bad hex string ${JSON.stringify(text)}`);
    const out = new Uint8Array(t.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = parseInt(t.substr(2 * i, 2), 16);
    return out;
  }

  // addr = address of the first byte (needed for branch tokens)
  function parseBytes(v, addr) {
    if (!v.startsWith("hex:")) {
      if (/[^\x00-\x7f]/.test(v)) die(`non-ASCII text ${JSON.stringify(v)}`);
      return new TextEncoder().encode(v);
    }
    const text = v.slice(4);
    const parts = [];
    let len = 0, pos = 0;
    const re = /\{\s*(bl|b\.w|word)\s+(0x[0-9a-fA-F]+)\s*\}/g;
    let m;
    while ((m = re.exec(text))) {
      const chunk = hexToBytes(text.slice(pos, m.index));
      parts.push(chunk); len += chunk.length;
      const val = parseInt(m[2], 16);
      let enc;
      if (m[1] === "word") { enc = new Uint8Array(4); put32(enc, 0, val); }
      else enc = encodeBranch(m[1], addr + len, val);
      parts.push(enc); len += 4;
      pos = re.lastIndex;
    }
    const rest = text.slice(pos);
    if (rest.includes("{") || rest.includes("}")) die(`unknown token in ${JSON.stringify(v)}`);
    parts.push(hexToBytes(rest));
    return concat(parts);
  }

  /* ---------- images ---------- */

  function xorOf(b, from) { let x = 0; for (let i = from; i < b.length; i++) x ^= b[i]; return x; }
  const lengthOf = (d) => u32(d, 8);
  const payloadSize = (len) => (Math.floor(len / 32) + 1) * 32;
  function roleOf(name) {
    for (const r of ROLES) if (name.includes(`minifreak_${r}__`)) return r;
    die(`unknown image ${name}`);
  }
  function checkImage(d, name) {
    if (d[0] !== 0x80) die(`${name}: byte 0 is not 0x80`);
    if (xorOf(d, HEADER_SIZE) !== d[1]) die(`${name}: XOR checksum does not match`);
    if (lengthOf(d) > d.length - HEADER_SIZE) die(`${name}: length field too large`);
  }

  /* ---------- build ---------- */

  // pkg: bytes of the official .mnf; mods: [{id, patches}] from mods.json
  function build(pkg, mods) {
    const zip = readZip(pkg);
    const infoEntry = zip.entries.find((e) => e.name === "info.json");
    if (!infoEntry) die("info.json is missing");
    const info = JSON.parse(new TextDecoder().decode(infoEntry.data));
    const images = [...info.images].sort((a, b) => a.image_num - b.image_num);
    const expectedNames = ["info.json", ...images.map((i) => i.file_name)];
    if (!equal(zip.entries.map((e) => e.name), expectedNames)) die("unexpected file list in the package");

    const originals = {};
    for (const e of zip.entries.slice(1)) { checkImage(e.data, e.name); originals[e.name] = e.data; }

    const all = [];
    for (const mod of mods) for (const p of mod.patches) all.push({ tag: mod.id, p });

    // overlap check over all patches of all mods, before anything is changed
    const ranges = all.map(({ tag, p }) => {
      if (!(p.image in ALLOWED)) die(`${tag}: image ${p.image} must not be changed`);
      const addr = parseInt(p.address, 16);
      return { role: p.image, start: addr, end: addr + parseBytes(p.new, addr).length, label: `${tag} @ ${p.address}` };
    }).sort((a, b) => (a.role < b.role ? -1 : a.role > b.role ? 1 : a.start - b.start || a.end - b.end));
    for (let i = 1; i < ranges.length; i++) {
      const a = ranges[i - 1], b = ranges[i];
      if (a.role === b.role && b.start < a.end) die(`patches overlap: ${a.label} and ${b.label}`);
    }

    // replace patches first, then append patches in address order
    const order = all.filter((x) => !x.p.append).concat(
      all.filter((x) => x.p.append).sort((a, b) =>
        (a.p.image < b.p.image ? -1 : a.p.image > b.p.image ? 1 : parseInt(a.p.address, 16) - parseInt(b.p.address, 16))));

    const modified = {}, expectedDiff = {}, appended = {};
    for (const n in originals) { modified[n] = originals[n].slice(); expectedDiff[n] = new Set(); appended[n] = []; }

    for (const { tag, p } of order) {
      const role = p.image;
      const name = images.find((i) => roleOf(i.file_name) === role).file_name;
      let data = modified[name];
      const base = ALLOWED[role];
      const addr = parseInt(p.address, 16);
      const length = lengthOf(data);
      const nw = parseBytes(p.new, addr);

      if (p.append) {
        if ("old" in p) die(`${tag} ${p.address}: an append patch has no 'old'`);
        if (addr < base + length) die(`${tag} ${p.address}: append must start at or behind the image end ${hex(base + length)}`);
        if (addr % 4 || nw.length % 4) die(`${tag} ${p.address}: append address and length must be multiples of 4`);
        const origEnd = base + lengthOf(originals[name]);
        const limit = Math.ceil(origEnd / SECTOR) * SECTOR;
        if (addr + nw.length > limit) die(`${tag} ${p.address}: appended code would cross ${hex(limit)}`);
        const gap = new Uint8Array(addr - (base + length));
        const newLen = length + gap.length + nw.length;
        const out = new Uint8Array(HEADER_SIZE + payloadSize(newLen));
        out.set(data.subarray(0, HEADER_SIZE + length), 0);
        out.set(nw, HEADER_SIZE + length + gap.length);
        put32(out, 8, newLen);
        modified[name] = data = out;
        appended[name].push(gap, nw);
        continue;
      }

      const old = parseBytes(p.old, addr);
      if (old.length !== nw.length) die(`${tag} ${p.address}: old and new differ in length`);
      const off = addr - base;
      if (off < 0 || off + old.length > length) die(`${tag} ${p.address}: not inside image ${role}`);
      const foff = HEADER_SIZE + off;
      if (!equal(data.subarray(foff, foff + old.length), old)) die(`${tag} ${p.address}: old bytes do not match`);
      data.set(nw, foff);
      if (off + nw.length > lengthOf(originals[name])) die(`${tag} ${p.address}: replace patches inside appended code are not supported`);
      for (let i = 0; i < nw.length; i++) if (old[i] !== nw[i]) expectedDiff[name].add(foff + i);
    }

    for (const name in modified) {
      const data = modified[name], orig = originals[name];
      const app = concat(appended[name]);
      appended[name] = app;
      if (expectedDiff[name].size || app.length) {
        if (app.length) for (let i = 8; i < 12; i++) if (data[i] !== orig[i]) expectedDiff[name].add(i);
        data[1] = xorOf(data, HEADER_SIZE);
        if (data[1] !== orig[1]) expectedDiff[name].add(1);
      }
    }

    const out = writeZip({
      entries: zip.entries.map((e) => ({ ...e, data: e.name === "info.json" ? e.data : modified[e.name] })),
      eocd: zip.eocd,
    });

    // cross-check: read the result back
    const back = readZip(out);
    if (!equal(back.entries.map((e) => e.name), expectedNames)) die("file list in the result does not match");
    if (!equal(back.entries[0].data, infoEntry.data)) die("info.json changed");
    for (const e of back.entries.slice(1)) {
      const nw = e.data, orig = originals[e.name], app = appended[e.name];
      checkImage(nw, e.name);
      const oldLen = lengthOf(orig), newLen = lengthOf(nw);
      if (newLen !== oldLen + app.length) die(`${e.name}: length field is wrong`);
      let compareTo;
      if (app.length) {
        if (nw.length !== HEADER_SIZE + payloadSize(newLen)) die(`${e.name}: payload size does not follow the padding rule`);
        const start = HEADER_SIZE + oldLen;
        if (!equal(nw.subarray(start, start + app.length), app)) die(`${e.name}: appended bytes do not match`);
        if (nw.subarray(HEADER_SIZE + newLen).some((v) => v)) die(`${e.name}: padding is not zero`);
        compareTo = HEADER_SIZE + oldLen;
      } else {
        if (nw.length !== orig.length) die(`${e.name}: length changed`);
        compareTo = orig.length;
      }
      const exp = expectedDiff[e.name];
      let count = 0;
      for (let i = 0; i < compareTo; i++) {
        if (orig[i] !== nw[i]) { count++; if (!exp.has(i)) die(`${e.name}: unexpected difference at byte ${i}`); }
      }
      if (count !== exp.size) die(`${e.name}: expected differences are missing`);
    }
    return out;
  }

  async function sha256(bytes) {
    const d = await root.crypto.subtle.digest("SHA-256", bytes);
    return [...new Uint8Array(d)].map((v) => v.toString(16).padStart(2, "0")).join("");
  }

  const api = { build, sha256, readZip, writeZip, crc32, parseBytes, encodeBranch, decodeBranch, PatchError };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.MnfPatcher = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
