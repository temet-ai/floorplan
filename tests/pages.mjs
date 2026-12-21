// The two pages the owner uses, in a real browser, on a copy of the example: a mark lands where it was put, and a lawn given to another station is saved.
//
//   PLAYWRIGHT_FROM=<folder of the playwright package> node tests/pages.mjs [FOLDER FOR PICTURES]        needs the example's pictures and its garden from above
import { createRequire } from "module";
import { spawn } from "child_process";
import assert from "assert";
import fs from "fs";
import os from "os";
import path from "path";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_FROM || "playwright");
const root = path.resolve(import.meta.dirname, ".."), house = fs.mkdtempSync(path.join(os.tmpdir(), "fp")), shots = process.argv[2];
for (const f of ["home.toml", "garden", "build/pictures/base_day.webp"]) fs.cpSync(path.join(root, "example", f), path.join(house, f), { recursive: true });
fs.rmSync(path.join(house, "garden/garden-map.json"), { force: true });
const run = (script, port) => new Promise((ok) => { const p = spawn(path.join(root, ".venv/bin/python"), [path.join(root, script), path.join(house, "home.toml"), port]); p.stdout.once("data", () => ok(p)); p.stderr.on("data", (d) => console.error(String(d))); });
const read = (f) => JSON.parse(fs.readFileSync(path.join(house, f), "utf8"));
const browser = await chromium.launch({ executablePath: process.env.CHROME || ["/usr/bin/google-chrome-stable", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].find((f) => fs.existsSync(f)), args: ["--headless=new"] });
const servers = [await run("tools/marks/serve.py", "18766"), await run("tools/garden-map/serve.py", "18765")];
try {
  for (const phone of [false, true]) {
    const page = await (await browser.newContext({ viewport: phone ? { width: 384, height: 780 } : { width: 1440, height: 900 }, hasTouch: phone })).newPage(), wrong = [];
    page.on("pageerror", (e) => wrong.push(e.message));
    await page.goto("http://localhost:18766/");
    await page.waitForSelector(".item");
    const tap = async (u, v) => { const r = await page.locator("#picture").boundingBox(); await page.mouse.click(r.x + u * r.width, r.y + v * r.height); };
    await page.click(".item:has-text('Wi-Fi point')");
    await tap(.5, .4);
    await page.click("#in");                                         // zoomed in, a mark must still land on the same place of the picture
    await page.click(".item:has-text('Gate camera')");
    await tap(.52, .55); await tap(.6, .6);
    await page.click("#out");
    await page.click(".item:has-text('Garden beam')");
    for (const p of [[.4, .6], [.6, .6], [.6, .7], [.4, .7]]) await tap(...p);
    await page.click("#finish");
    await page.waitForFunction(() => document.querySelector("#saved").textContent === "Saved");
    const seen = await page.locator("#over circle").first().boundingBox(), pic = await page.locator("#picture").boundingBox();      // the first is the camera's aim: drawn where it was tapped
    assert(Math.hypot(seen.x + seen.width / 2 - pic.x - .6 * pic.width, seen.y + seen.height / 2 - pic.y - .6 * pic.height) < 3, "a mark is drawn beside where it was put");
    const m = read("marks.json"), near = (a, b) => assert(Math.hypot(a[0] - b[0], a[1] - b[1]) < .006, `${a} is not ${b}`);
    near(m.wifi.point, [.5, .4]); near(m.camera_gate.point, [.52, .55]); near(m.camera_gate.aim, [.6, .6]); near(m.z3.shapes[0][2], [.6, .7]);
    if (shots) await page.screenshot({ path: path.join(shots, `marks${phone ? "-phone" : ""}.png`) });
    fs.rmSync(path.join(house, "marks.json"));

    await page.goto("http://localhost:18765/");
    await page.waitForSelector(".area");
    if (shots) await page.screenshot({ path: path.join(shots, `garden${phone ? "-phone" : ""}.png`) });
    await page.click("#stations button[data-key=S2]");
    const b = await page.locator(".area[data-id='1']").boundingBox();
    await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2);
    await page.waitForTimeout(900);
    const g = read("garden/garden-map.json");
    assert.equal(g.areas.find((a) => a.id === 1).station, "S2"); assert.equal(g.areas.length, 8); assert(!("view" in g));
    fs.rmSync(path.join(house, "garden/garden-map.json"));
    assert.deepEqual(wrong, []);
  }
  console.log("both pages work, on a desk and on a phone");
} finally { servers.forEach((s) => s.kill()); await Promise.race([browser.close(), new Promise((r) => setTimeout(r, 4000))]); fs.rmSync(house, { recursive: true, force: true }); }
process.exit(0);
