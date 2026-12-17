// SPDX-License-Identifier: GPL-3.0-or-later
// Page behaviour. The patching itself is in patcher.js.
"use strict";

const SVG_NS = "http://www.w3.org/2000/svg";

function svgEl(name, attrs) {
  const el = document.createElementNS(SVG_NS, name);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  return el;
}

/* ---------- Make your file: mods, firmware file, acknowledgement, patching ---------- */

const ack = document.getElementById("ack");
const actions = document.getElementById("actions");
const downloadBtn = document.getElementById("download");
const downloadNote = document.getElementById("download-note");
const modBoxes = [...document.querySelectorAll('input[name="mod"]')];
const drop = document.getElementById("drop");
const fileInput = document.getElementById("file");
const fileStatus = document.getElementById("file-status");

// "none" = no file yet, "checking" = hash being computed, "ok" = official firmware, "bad" = rejected
let fileState = "none";
let firmware = null;          // bytes of the checked official package
let siteData = null;          // mods.json: firmware hash, patch lists, tested builds
let dataError = "";
let busy = false;

const selectedIds = () => modBoxes.filter((b) => b.checked).map((b) => b.value).sort();
const testedBuild = (ids) =>
  siteData && siteData.builds.find((b) => b.mods.join("+") === ids.join("+"));

function update() {
  actions.hidden = !ack.checked;   // no download button without the acknowledgement

  const ids = selectedIds();
  const missing = [];
  if (ids.length === 0) missing.push("choose at least one mod");
  else if (siteData && !testedBuild(ids)) missing.push("choose a tested combination of mods");
  if (fileState === "none" || fileState === "bad") missing.push("add the official firmware file");
  if (fileState === "checking") missing.push("wait until the firmware file is checked");

  if (dataError) {
    downloadBtn.disabled = true;
    downloadNote.textContent = dataError;
    return;
  }
  downloadBtn.disabled = busy || missing.length > 0;
  if (missing.length === 0) {
    downloadNote.textContent = "";
  } else {
    const text = missing.join(" and ");
    downloadNote.textContent = text[0].toUpperCase() + text.slice(1) + ".";
  }
}

function setStatus(kind, text) {
  fileStatus.className = kind ? `status ${kind}` : "status";
  fileStatus.textContent = text;
}

const dataReady = fetch("mods.json", { cache: "no-cache" })
  .then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then((d) => { siteData = d; })
  .catch(() => { dataError = "The mod data could not be loaded. Please reload the page."; })
  .finally(update);

async function checkFile(f) {
  firmware = null;
  if (!f) { fileState = "none"; setStatus("", ""); update(); return; }
  fileState = "checking";
  setStatus("", `Checking ${f.name} …`);
  update();
  try {
    const bytes = new Uint8Array(await f.arrayBuffer());
    const hash = await MnfPatcher.sha256(bytes);
    await dataReady;
    if (fileInput.files[0] !== f) return;          // another file was chosen meanwhile
    if (!siteData) throw new Error("no data");
    if (hash !== siteData.firmware.sha256) {
      fileState = "bad";
      setStatus("error", `${f.name} is not the official MiniFreak firmware 5.0.1. Use the unchanged file from the Arturia website.`);
    } else {
      firmware = bytes;
      fileState = "ok";
      setStatus("ok", `${f.name}: official firmware 5.0.1, checked.`);
    }
  } catch (e) {
    fileState = "bad";
    setStatus("error", `${f.name} could not be read.`);
  }
  update();
}

async function makeFile() {
  const ids = selectedIds();
  const tested = testedBuild(ids);
  if (!firmware || !tested) return;
  busy = true;
  downloadBtn.textContent = "Patching …";
  update();
  try {
    const mods = ids.map((id) => siteData.mods.find((m) => m.id === id));
    const out = MnfPatcher.build(firmware, mods);
    const hash = await MnfPatcher.sha256(out);
    if (hash !== tested.sha256) {
      throw new Error("The result does not match the tested build. Nothing was downloaded.");
    }
    const name = `minifreak_5_0_1_modfreak_${ids.join("_")}.mnf`;
    const url = URL.createObjectURL(new Blob([out], { type: "application/octet-stream" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    busy = false;
    update();
    downloadNote.textContent = `Saved as ${name}. It matches the tested build.`;
  } catch (e) {
    busy = false;
    update();
    downloadNote.textContent = e instanceof MnfPatcher.PatchError
      ? `Patching failed: ${e.message}. Nothing was downloaded.`
      : e.message;
  } finally {
    downloadBtn.textContent = "Download patched .mnf";
  }
}

ack.addEventListener("change", update);
modBoxes.forEach((b) => b.addEventListener("change", update));
downloadBtn.addEventListener("click", makeFile);

/* ---------- File drop (the input covers the zone, dropping works natively) ---------- */

["dragenter", "dragover"].forEach((t) => drop.addEventListener(t, () => drop.classList.add("is-over")));
["dragleave", "drop"].forEach((t) => drop.addEventListener(t, () => drop.classList.remove("is-over")));
fileInput.addEventListener("change", () => checkFile(fileInput.files[0]));

update();

/* ---------- Mod 003 demo: our own 5x7 dot-matrix font on a 128x64 "display" ---------- */

const FONT = {
  "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
  "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
  "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
  "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
  "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
  "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
  "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
  "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
  "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
  "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
  "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
  "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
  "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
  "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
  "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
  "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
  "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
  "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
  " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
};

function drawText(svg, text, scale, y, fill) {
  const advance = 6 * scale;
  const width = text.length * advance - scale;
  let x = Math.round((128 - width) / 2);
  for (const ch of text) {
    const rows = FONT[ch] || FONT[" "];
    rows.forEach((row, ry) => {
      [...row].forEach((bit, rx) => {
        if (bit === "1") {
          svg.appendChild(svgEl("rect", { x: x + rx * scale, y: y + ry * scale, width: scale, height: scale, fill }));
        }
      });
    });
    x += advance;
  }
}

const oled = document.getElementById("oled");
const shiftKey = document.getElementById("demo-shift");
const stepRow = document.getElementById("step-row");
const stepKeys = [];

function showChannel(n) {
  oled.replaceChildren();
  drawText(oled, "MIDI OUT", 2, 6, "#9aa0a8");
  drawText(oled, `CH ${n}`, 4, 28, "#f2f1ec");
  stepKeys.forEach((k, i) => k.classList.toggle("is-on", i + 1 === n));
}

for (let n = 1; n <= 16; n++) {
  const k = document.createElement("span");
  k.className = "key";
  k.textContent = n;
  stepRow.appendChild(k);
  stepKeys.push(k);
}

// Looping animation, not interactive (a still picture for reduced motion).
showChannel(5);
shiftKey.classList.add("is-on");
if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  const seq = [5, 10, 16, 3, 1];
  let i = 0;
  setInterval(() => {
    i = (i + 1) % seq.length;
    shiftKey.classList.add("is-on");
    showChannel(seq[i]);
    setTimeout(() => shiftKey.classList.remove("is-on"), 900);
  }, 1600);
}

/* ---------- Mod 002 demo: schematic before/after (own shapes, x positions from the mod) ---------- */

function drawLayout(svg, items) {
  const ink = "#f2f1ec", accent = "#f57c2b";
  // icons: outlined boxes; bar: outlined with a fill level
  items.forEach((it) => {
    const y = 40 - 6 - it.h;
    if (it.bar) {
      svg.appendChild(svgEl("rect", { x: it.x, y, width: it.w, height: it.h, fill: "none", stroke: ink, "stroke-width": 1 }));
      const fillH = Math.round(it.h * 0.6);
      svg.appendChild(svgEl("rect", { x: it.x + 1, y: y + it.h - fillH, width: Math.max(it.w - 2, 1), height: fillH - 1, fill: accent }));
    } else {
      svg.appendChild(svgEl("rect", { x: it.x + 0.5, y: y + 0.5, width: it.w - 1, height: it.h - 1, fill: "none", stroke: ink, "stroke-width": 1 }));
    }
  });
  // gaps between neighbours (and to the edges) as thin orange lines
  const edges = [0, ...items.flatMap((it) => [it.x, it.x + it.w]), 128];
  for (let i = 0; i < edges.length; i += 2) {
    const a = edges[i], b = edges[i + 1];
    if (b - a >= 2) svg.appendChild(svgEl("rect", { x: a + 1, y: 37, width: b - a - 2, height: 1, fill: accent }));
  }
}

// Left edges from the firmware (before: 17/56/95/125, after: 10/38/72/112); widths measured on the device.
drawLayout(document.getElementById("layout-before"), [
  { x: 17, w: 11, h: 22 }, { x: 56, w: 19, h: 22 }, { x: 95, w: 25, h: 22 }, { x: 125, w: 3, h: 28, bar: true },
]);
drawLayout(document.getElementById("layout-after"), [
  { x: 10, w: 11, h: 22 }, { x: 38, w: 19, h: 22 }, { x: 72, w: 25, h: 22 }, { x: 112, w: 6, h: 28, bar: true },
]);

