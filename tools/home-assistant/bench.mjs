// Opens the weather bench (weather-bench.html) in a headless browser, one shot per address, without Home Assistant. Saves a picture of the stage after each,
// and says how many frames a second the mixer drew, which graphics the browser used, and what it complained about.
//
//   PLAYWRIGHT_FROM=<folder of the playwright package> node tools/home-assistant/bench.mjs OUT/ [--size=1440x1078] [--wait=2.5] [--swiftshader] [--world] NAME:QUERY NAME:QUERY ...
//
// QUERY is the bench's own address after the `?`: any field of its form, such as
//   rain:base=/example/build/pictures/&cond=rainy&mm=8&wind=30&from=150&hour=15&closed=0
// Fields: base (the pictures, from the repository's folder), day (0-364), hour, cond (sunny, partlycloudy, cloudy, rainy, pouring, lightning-rainy, fog, windy),
// mm (rain, mm/h), wind (km/h), from (where the wind comes from, degrees), cloud (%), wet (0-1), lamps=1, path=1, closed (1 roof on, 0 off), a storey's name (0-1 lifted),
// z, u, v (zoom, and the point of the picture in the middle).
// The bench is served from the repository's folder by a small server this starts on a free port. It tries the graphics card first (--use-angle=gl) and falls
// back to the processor (swiftshader) when WebGL2 is not there; --swiftshader goes straight to it. --world saves only the picture of the house, without the
// stage round it: at z=1 that can be held against a base picture with `pack.py HOME.toml --against SHOT.png`. Ends with 1 when a shot never drew or the page threw.
import { createRequire } from "module";
import fs from "fs";
import http from "http";
import path from "path";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_FROM || "playwright");
const root = path.resolve(import.meta.dirname, "../.."), args = process.argv.slice(2);
const opt = (k, d) => (args.find((a) => a.startsWith(`--${k}=`)) || "").split("=")[1] || d;
const [out, ...shots] = args.filter((a) => !a.startsWith("--"));
if (!out || !shots.length) { console.error("say where the pictures go, then NAME:QUERY for each shot"); process.exit(2); }
const [w, h] = opt("size", "1440x1078").split("x").map(Number), wait = +opt("wait", "2.5") * 1000;
fs.mkdirSync(out, { recursive: true });

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json", ".webp": "image/webp", ".png": "image/png", ".jpg": "image/jpeg", ".bin": "application/octet-stream" };
const server = http.createServer((req, res) => {
  const file = path.join(root, decodeURIComponent(new URL(req.url, "http://x").pathname));
  if (!file.startsWith(root + path.sep) || !fs.existsSync(file) || !fs.statSync(file).isFile()) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream", "Cache-Control": "no-store" });
  fs.createReadStream(file).pipe(res);
});
await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
const url = `http://127.0.0.1:${server.address().port}/tools/home-assistant/weather-bench.html`;

const executablePath = process.env.CHROME || ["/usr/bin/google-chrome-stable", "/usr/bin/chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].find((f) => fs.existsSync(f));
const open = (gpu) => chromium.launch({ executablePath, args: ["--headless=new", ...(gpu ? ["--use-angle=gl", "--ignore-gpu-blocklist", "--enable-gpu"] : ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])] });
async function webgl2(browser) {
  const p = await browser.newPage(), ok = await p.evaluate(() => !!document.createElement("canvas").getContext("webgl2")).catch(() => false);
  await p.close();
  return ok;
}
let browser = null;
if (!args.includes("--swiftshader")) { browser = await open(true).catch(() => null); if (browser && !(await webgl2(browser))) { await browser.close(); browser = null; } }
if (!browser) { browser = await open(false); console.log("no WebGL2 on the graphics card here: drawing with swiftshader, on the processor"); }

let failed = false;
for (const shot of shots) {
  const at = shot.indexOf(":"), name = shot.slice(0, at), query = shot.slice(at + 1);
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, colorScheme: "dark" }), page = await ctx.newPage(), said = [];
  page.on("console", (m) => ["error", "warning"].includes(m.type()) && said.push(`${m.type()}: ${m.text().slice(0, 300)}`));
  page.on("pageerror", (e) => said.push("threw: " + e.message.slice(0, 300)));
  page.on("response", (r) => r.status() >= 400 && said.push(`${r.status()} ${r.url()}`));
  await page.goto(`${url}?${query}`);
  const drew = await page.waitForFunction(() => window.drew === true, null, { timeout: 30000 }).then(() => true, () => false);
  await page.waitForTimeout(wait);
  const t = await page.evaluate(async () => {
    const a = window.frames_, n = performance.now();
    await new Promise((r) => setTimeout(r, 1500));
    const g = HouseFx.gl, e = g?.getExtension("WEBGL_debug_renderer_info");
    return { fps: (window.frames_ - a) / ((performance.now() - n) / 1000), gpu: g ? (e ? g.getParameter(e.UNMASKED_RENDERER_WEBGL) : g.getParameter(g.RENDERER)) : "no WebGL2", drew: window.drew };
  });
  const file = path.join(out, name + ".png");
  await page.locator(args.includes("--world") ? ".world" : ".stage").screenshot({ path: file });
  console.log(`${file}: ${drew ? "drew the weather" : "NEVER DREW the weather"}, ${t.fps.toFixed(0)} frames a second, ${t.gpu}`);
  for (const s of [...new Set(said)]) console.log("  " + s);
  failed ||= !drew || said.some((s) => s.startsWith("threw"));
  await ctx.close();
}
await Promise.race([browser.close(), new Promise((r) => setTimeout(r, 5000))]);
server.close();
process.exit(failed ? 1 : 0);
