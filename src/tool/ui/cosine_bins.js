// Verdicts and unhighlightable pairs by cosine bin, per dataset.
// usage: cd mnt/tool/ui_0917/data && node ../cosine_bins.js a   (or b, t)
const vm = require("vm"), fs = require("fs");
const ds = process.argv[2] || "a";
global.CT_DATA = {};
vm.runInThisContext(fs.readFileSync("index.js", "utf8"));
for (const f of fs.readdirSync(ds)) vm.runInThisContext(fs.readFileSync(ds + "/" + f, "utf8"));
const bins = {}, order = ["0.80-0.85", "0.85-0.90", "0.90-0.95", "0.95-0.99", "0.99+"];
const B = x => x >= 0.99 ? "0.99+" : x >= 0.95 ? "0.95-0.99" : x >= 0.9 ? "0.90-0.95" : x >= 0.85 ? "0.85-0.90" : "0.80-0.85";
for (const [k, TD] of Object.entries(CT_DATA)) {
  if (k === "index" || !TD.pairs || !k.startsWith(ds + "/")) continue;
  for (const p of TD.pairs) for (const m of p.m) {
    const an = TD.an[m.k]; if (!an || an.err) continue;
    const b = bins[B(m.sc)] = bins[B(m.sc)] || { n: 0, diff: 0, noHL: 0 };
    b.n++; if (an.sm === false) b.diff++;
    // nothing highlightable: no contrast group with a valid or allowed-absence status, and no grounding quote passes
    if (!an.co.some(g => g.st !== "invalid") && !(an.g && an.g.gr)) b.noHL++;
  }
}
console.log(`dataset ${ds}\n| cosine | pairs | model says different | nothing highlightable |\n|---|---|---|---|`);
for (const o of order) { const x = bins[o]; if (!x) continue;
  console.log(`| ${o} | ${x.n.toLocaleString("en")} | ${(100 * x.diff / x.n).toFixed(0)}% | ${(100 * x.noHL / x.n).toFixed(1)}% |`); }
