#!/usr/bin/env node
// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 durchgemacht
//
// Cross-check of the web patcher (docs/patcher.js) against the device-tested builds.
//
// Usage (from the repository root, needs Node 18 or newer):
//     node tools/check_web_patcher.js <official-5.0.1-package.mnf> [<build_mnf.py-output.mnf> ...]
//
// Checks that docs/mods.json is what tools/build_site_data.py would write (by comparing it with
// mods/builds.json and the patch.json files), that the package has the SHA-256 from builds.json,
// then builds every combination listed in builds.json with docs/patcher.js and compares the SHA-256
// of each result with the tested hash. Any further .mnf files given (built with tools/build_mnf.py)
// must be byte-identical to one of the web patcher's results.
"use strict";

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const patcher = require(path.join(ROOT, "docs", "patcher.js"));

async function main() {
  const args = process.argv.slice(2);
  if (args.length < 1) {
    console.error("usage: node tools/check_web_patcher.js <official-5.0.1-package.mnf> [<build.mnf> ...]");
    process.exit(2);
  }
  const builds = JSON.parse(fs.readFileSync(path.join(ROOT, "mods", "builds.json"), "utf8"));
  const site = JSON.parse(fs.readFileSync(path.join(ROOT, "docs", "mods.json"), "utf8"));

  // docs/mods.json must carry the same patches as the source files
  for (const m of builds.mods) {
    const spec = JSON.parse(fs.readFileSync(path.join(ROOT, "mods", m.folder, "patch.json"), "utf8"));
    const s = site.mods.find((x) => x.id === m.id);
    if (!s || JSON.stringify(s.patches) !== JSON.stringify(spec.patches)) {
      throw new Error(`docs/mods.json is out of date for mod ${m.id}: run python3 -I tools/build_site_data.py`);
    }
  }
  if (JSON.stringify(site.builds.map((b) => b.sha256)) !== JSON.stringify(builds.builds.map((b) => b.sha256))) {
    throw new Error("docs/mods.json builds differ from mods/builds.json: run python3 -I tools/build_site_data.py");
  }

  const pkg = new Uint8Array(fs.readFileSync(args[0]));
  const inHash = await patcher.sha256(pkg);
  if (inHash !== builds.firmware.sha256) throw new Error(`package SHA-256 ${inHash} is not the official ${builds.firmware.version}`);
  console.log(`input  ok  ${inHash}`);

  const results = new Map();
  let failed = 0;
  for (const b of builds.builds) {
    const mods = b.mods.map((id) => site.mods.find((m) => m.id === id));
    for (const order of [mods, [...mods].reverse()]) {   // result must not depend on the order
      const out = patcher.build(pkg, order);
      const h = await patcher.sha256(out);
      const ok = h === b.sha256;
      if (!ok) failed++;
      results.set(h, out);
      console.log(`${ok ? "build  ok " : "build FAIL"}  ${h}  mods ${order.map((m) => m.id).join("+")}`);
    }
  }
  for (const f of args.slice(1)) {
    const h = await patcher.sha256(new Uint8Array(fs.readFileSync(f)));
    const ok = results.has(h);
    if (!ok) failed++;
    console.log(`${ok ? "same   ok " : "same  FAIL"}  ${h}  ${path.basename(f)}`);
  }
  if (failed) { console.error(`${failed} check(s) failed`); process.exit(1); }
  console.log("OK: the web patcher reproduces every tested build");
}

main().catch((e) => { console.error(`ERROR: ${e.message}`); process.exit(1); });
