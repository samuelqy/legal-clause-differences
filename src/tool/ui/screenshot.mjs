// Ch 7 figure screenshots: headless Chrome driven over the DevTools protocol
// (no puppeteer / playwright needed; Node >= 22 for the built-in WebSocket).
//
// 1. Build the site:   bash src/tool/runs/0917_ui/run.sh
// 2. Serve it:         python3 -m http.server -d mnt/tool/ui_0917 8765 &
// 3. Shoot:            node src/tool/ui/screenshot.mjs <url> <out.png> [clickSelector] [width] [viewportHeight] [columnHeightPx]
//
// The url is the page with its state in the hash (#tab=..&ds=..&type=..&a=..&b=..).
// clickSelector is clicked after load: '.text[data-col="L"] .pm' opens the first
// matched pair of the left column (pair 1), 'g.bub[data-k="E"][data-year="2002"]'
// selects a temporal bubble. The three thesis figures (Sep 2026):
//   node src/tool/ui/screenshot.mjs 'http://localhost:8765/index.html#tab=compare&ds=a_qwen38&type=non_lowering_of_standards_nls&a=nls:61&b=nls:16' \
//        figures/tool_ui_nls_same_values.png '.text[data-col="L"] .pm[data-mi="1"]' 1500
//   node src/tool/ui/screenshot.mjs 'http://localhost:8765/index.html#tab=compare&ds=t_qwen38&type=canada_czech_republic_bit_1990_vs_canada_czech_republic_bit_2009&a=7c3dc606-4f94-4d17-b1c2-e399592906f1:III&b=8040545e-ff6d-4e90-8e3e-e2b3348cf90a:III' \
//        figures/tool_ui_czech_text_layer.png '.text[data-col="L"] .pm' 1500
//   node src/tool/ui/screenshot.mjs 'http://localhost:8765/index.html#tab=compare&ds=a_qwen38&type=non_lowering_of_standards_nls&a=nls:19&b=nls:50' \
//        figures/tool_ui_nls_schema_only.png '' 1500 560 260
//   node src/tool/ui/screenshot.mjs 'http://localhost:8765/index.html#tab=temporal&ds=a_qwen38&type=non_lowering_of_standards_nls' \
//        figures/tool_ui_temporal.png 'g.bub[data-k="E"][data-year="2002"]' 1500 720
// Appendix (worked examples 2 and 4):
//   node src/tool/ui/screenshot.mjs 'http://localhost:8765/index.html#tab=compare&ds=a_qwen38&type=expropriation&a=57da6a56-5d41-4909-ae5d-117c6f8afe0b:11&b=d15e4f5d-0310-4db4-a1ed-85e5d19f8ee1:13' \
//        figures/tool_ui_benin_rewording.png '.text[data-col="L"] .pm[data-mi="4"]' 1500
//   node src/tool/ui/screenshot.mjs 'http://localhost:8765/index.html#tab=compare&ds=t_qwen38&type=argentina_canada_bit_1991_vs_barbados_canada_bit_1996&a=b2771579-ebf6-420a-8293-9cb581590fc1:IV&b=36b7e9b1-ed28-4eb4-b5f8-1b348d9f1ace:III' \
//        figures/tool_ui_treaty_pair_unaligned.png '.text[data-col="L"] .pm' 1500 1000 300
import { spawn } from "node:child_process";
import { writeFileSync } from "node:fs";

const [url, out, clickSel, widthArg, hArg, colhArg] = process.argv.slice(2); const H0 = +(hArg || 1000);
const colh = +(colhArg || 600); // height of the two article columns in px
const width = +(widthArg || 1500);
const CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const port = 9333;
const chrome = spawn(CHROME, [
  "--headless=new", `--remote-debugging-port=${port}`, "--no-first-run", "--no-default-browser-check",
  `--user-data-dir=${process.env.TMPDIR || "/tmp"}/ch7-shot-profile`,
  `--window-size=${width},1000`, "--hide-scrollbars", "--force-device-scale-factor=2", "about:blank",
], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));
try {
  let targets;
  for (let i = 0; i < 40; i++) { try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); if (targets.length) break; } catch {} await sleep(250); }
  const ws = new WebSocket(targets.find(t => t.type === "page").webSocketDebuggerUrl);
  await new Promise(r => ws.onopen = r);
  let id = 0; const pending = new Map();
  ws.onmessage = ev => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
  const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
  const evalJs = async expr => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
  await send("Page.enable");
  await send("Emulation.setDeviceMetricsOverride", { width, height: H0, deviceScaleFactor: 2, mobile: false });
  await send("Page.navigate", { url });
  await sleep(2500);
  await evalJs(`document.documentElement.style.setProperty('--colh', '${colh}px'); 1`);
  await sleep(300);
  if (clickSel) {
    const ok = await evalJs(`(() => { const e = document.querySelector(${JSON.stringify(clickSel)}); if (!e) return "MISSING"; e.dispatchEvent(new MouseEvent("click", {bubbles:true})); return "clicked"; })()`);
    console.log("click:", ok);
    await sleep(800);
    await evalJs(`(() => { const d = document.querySelector("details.more"); if (d) d.open = true; return 1; })()`);
    await sleep(300);
  }
  const h = await evalJs("Math.min(document.documentElement.scrollHeight, 2600)");
  await send("Emulation.setDeviceMetricsOverride", { width, height: h, deviceScaleFactor: 2, mobile: false });
  await sleep(500);
  const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
  writeFileSync(out, Buffer.from(shot.result.data, "base64"));
  console.log("wrote", out, width + "x" + h);
  ws.close();
} finally { chrome.kill(); }
