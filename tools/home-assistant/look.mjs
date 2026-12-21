// Looks at the house map in a headless browser, presses what is asked, and saves a picture after each step. Says what the browser complained about.
//
//   PLAYWRIGHT_FROM=<folder of the playwright package> node tools/home-assistant/look.mjs HOME.toml OUT/ [--phone] STEP STEP ...
//
// Steps:  shot:NAME   save OUT/NAME.png          storey:ID   lift a storey off, or put it back        roof        roof on or off
//         show:GROUP  rooms, lights, water ...   tap:U,V     press the picture, in parts of its width and height        wait:MS
//         set:ENTITY=STATE  turn_on/turn_off a switch, or pick an option: to try weather, lamps and alarms
//         zoom:U0,V0,U1,V1  zoom to that part of the picture     home   back to the whole picture
// After each shot it prints which storey is lifted off and whether the house's own weather is drawn.
import { createRequire } from "module";
import fs from "fs";
import path from "path";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_FROM || "playwright");
const args = process.argv.slice(2), phone = args.includes("--phone");
const [file, out, ...steps] = args.filter((a) => !a.startsWith("--"));
const folder = path.dirname(path.resolve(file));
const envFile = path.join(folder, ".env"), saved = fs.existsSync(envFile) ? fs.readFileSync(envFile, "utf8") : "";
const env = { ...Object.fromEntries(saved.split("\n").filter((l) => l.includes("=")).map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1)])), ...Object.fromEntries(Object.entries(process.env).filter(([k]) => k.startsWith("FLOORPLAN_"))) };
if (!env.FLOORPLAN_HA_URL || !env.FLOORPLAN_HA_TOKEN) { console.error(`set FLOORPLAN_HA_URL and FLOORPLAN_HA_TOKEN, in the environment or in ${envFile}`); process.exit(2); }
const url = env.FLOORPLAN_HA_URL, token = env.FLOORPLAN_HA_TOKEN, page_ = fs.readFileSync(file, "utf8").match(/url_path\s*=\s*"([^"]+)"/)[1];
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROME || ["/usr/bin/google-chrome-stable", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].find((f) => fs.existsSync(f)), args: ["--headless=new", "--use-angle=swiftshader"] });
const ctx = await browser.newContext({ viewport: phone ? { width: 384, height: 824 } : { width: 1440, height: 900 }, deviceScaleFactor: phone ? 2 : 1, isMobile: phone, hasTouch: phone, colorScheme: "dark", serviceWorkers: "block" });
await ctx.addInitScript(([t, u]) => localStorage.setItem("hassTokens", JSON.stringify({ access_token: t, token_type: "Bearer", expires_in: 1e9, expires: Date.now() + 1e12, hassUrl: u, clientId: u + "/", refresh_token: "" })), [token, url]);
const page = await ctx.newPage(), said = [];
page.on("console", (m) => ["error", "warning"].includes(m.type()) && said.push(`${m.type()}: ${m.text().slice(0, 200)}`));
page.on("response", (r) => r.status() >= 400 && said.push(`${r.status()} ${r.url()}`));
await page.goto(`${url}/${page_}`, { waitUntil: "commit" });
const find = `(()=>{const w=r=>{for(const e of r.querySelectorAll("*")){if(e.tagName==="HOUSE-MAP-CARD")return e;if(e.shadowRoot){const f=w(e.shadowRoot);if(f)return f}}};return w(document)})()`;
await page.waitForFunction(`${find}?.shadowRoot?.querySelector(".world")`, null, { timeout: 60000 });
await page.waitForTimeout(4000);
const press = (q) => page.evaluate(`(()=>{const e=${find}.shadowRoot.querySelector(${JSON.stringify(q)});if(!e)throw new Error("not there: "+${JSON.stringify(q)});e.click()})()`);
for (const step of steps) {
  const [what, ...rest] = step.split(":"), v = rest.join(":");
  if (what === "shot") {
    await page.screenshot({ path: path.join(out, v + ".png") });
    const [up, fx] = await page.evaluate(`[${find}._lift, ${find}._fxOn]`);
    console.log("saved", path.join(out, v + ".png"), "| lifted off:", up || "nothing", "| the house's own weather:", fx ? "on" : "off");
  }
  else if (what === "zoom") await page.evaluate(`${find}._show(${JSON.stringify(v.split(",").map(Number))})`);
  else if (what === "home") await page.evaluate(`(()=>{const c=${find};c._home();c._apply()})()`);
  else if (what === "storey") await press(`[data-storey="${v}"]`);
  else if (what === "roof") await press("[data-roof]");
  else if (what === "show") await press(`.chip[data-g="${v}"]`);
  else if (what === "tap") {
    const [a, b] = v.split(",").map(Number), r = await page.evaluate(`(()=>{const r=${find}.shadowRoot.querySelector(".world").getBoundingClientRect();return [r.left,r.top,r.width,r.height]})()`);
    await page.mouse.click(r[0] + a * r[2], r[1] + b * r[3]);
  } else if (what === "set") {
    const [e, s] = v.split("="), kind = e.split(".")[0], data = kind === "input_select" ? ["select_option", { entity_id: e, option: s }] : kind === "input_number" ? ["set_value", { entity_id: e, value: +s }] : [s, { entity_id: e }];
    await fetch(`${url}/api/services/${kind}/${data[0]}`, { method: "POST", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" }, body: JSON.stringify(data[1]) });
  } else if (what === "wait") await page.waitForTimeout(+v);
  else throw new Error("no such step: " + step);
  if (what !== "shot") await page.waitForTimeout(1500);
}
const ours = said.filter((s) => /house|\/local\//i.test(s));
console.log(ours.length ? "the browser complained:\n" + [...new Set(ours)].join("\n") : "no complaints from the browser about the house map");
await Promise.race([browser.close(), new Promise((r) => setTimeout(r, 5000))]);
process.exit(ours.length ? 1 : 0);
