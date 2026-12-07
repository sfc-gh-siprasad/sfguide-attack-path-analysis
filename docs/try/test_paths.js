// Parity test: browser choke points and what-if must match the Python app.
//   python scripts/build_try_data.py && node docs/try/test_paths.js
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ctx = { window: {} };
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "data.js"), "utf8"), ctx);
const D = ctx.window.AP_DATA;
const S = require("./paths.js");

let failures = 0;
function check(name, got, want) {
  const ok = JSON.stringify(got) === JSON.stringify(want);
  console.log((ok ? "ok   " : "FAIL ") + name);
  if (!ok) { failures++; console.log("  got ", JSON.stringify(got).slice(0, 300)); console.log("  want", JSON.stringify(want).slice(0, 300)); }
}

const cp = S.chokePoints(D.paths, D.edges);
check("choke point ranking (" + cp.length + " fixes)", cp.map(c => c.fix_id), D.check.choke.map(c => c.fix_id));
check("paths cut and jewels cut", cp.map(c => [c.paths_cut, c.jewels_cut, c.jewels_cut_list]),
  D.check.choke.map(c => [c.paths_cut, c.jewels_cut, c.jewels_cut_list]));
for (const w of D.check.whatif) {
  const left = S.applyFixes(D.paths, D.edges, new Set(w.fixes));
  check("what-if " + w.fixes.join("+"), [left.length, new Set(left.map(p => p.jewel)).size], [w.paths_left, w.jewels_left]);
}
process.exit(failures ? 1 : 0);
