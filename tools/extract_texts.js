#!/usr/bin/env node
/* Reads ../index.html, evaluates only its DATA block, and prints every unique
   text the page can speak (the "say" value of each tile and item) as JSON.
   Usage: node tools/extract_texts.js [path/to/index.html] > texts.json */
"use strict";
const fs = require("fs");
const path = require("path");
const file = process.argv[2] || path.join(__dirname, "..", "index.html");
const html = fs.readFileSync(file, "utf8");
const a = html.indexOf("/* ---------- DATA ---------- */");
const b = html.indexOf("/* ---------- AUDIO ---------- */");
if (a < 0 || b < 0) { console.error("DATA/AUDIO markers not found in " + file); process.exit(1); }
const block = html.slice(a, b);
const sections = new Function(block + "\nreturn SECTIONS;")();
const seen = new Set();
const out = [];
function add(it) { if (it && it.say && !seen.has(it.say)) { seen.add(it.say); out.push(it.say); } }
sections.forEach((sec) => sec.sets.forEach((set) => {
  (set.items || []).forEach(add);
  (set.extra || []).forEach(add);
  (set.pairs || []).forEach((p) => { add(p[0]); add(p[1]); });
}));
process.stdout.write(JSON.stringify(out, null, 0) + "\n");
