// Shows the dashboard before it is deployed: the real Home Assistant frontend with live states, but the dashboard, the map, the card and the pictures
// come from this machine. Home Assistant is only read: every message that could change something is dropped, and said.
//
//   .venv/bin/python tools/home-assistant/build_map.py HOME.toml                  # first: writes house-map.json and dashboard.json beside the pictures
//   PLAYWRIGHT_FROM=<folder of the playwright package> node tools/home-assistant/preview.mjs HOME.toml OUT/ [--phone] STEP STEP ...
//
// Steps are look.mjs's:  shot:NAME  storey:ID  roof  show:GROUP  tap:U,V  zoom:U0,V0,U1,V1  home  wait:MS
//         set:ENTITY=STATE  asks the frontend to switch it, as a tap would; the preview drops the call and prints the state before and after
// Answers the frontend's own lovelace/config for [home_assistant] url_path with dashboard.json, and serves everything under `base` from the pictures
// folder (the card and house-fx.js from here). Dropped: call_service, execute_script, fire_event, frontend/set_user_data, and any */save, */create,
// */update, */delete, */set, */remove and the like; and every request to /api/ that is not a GET. The dashboard need not exist in Home Assistant yet.
import { createRequire } from "module";
import fs from "fs";
import path from "path";
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_FROM || "playwright");
const HERE = path.dirname(new URL(import.meta.url).pathname);
const args = process.argv.slice(2), phone = args.includes("--phone");
const [file, out, ...steps] = args.filter((a) => !a.startsWith("--"));
if (!file || !out) { console.error("usage: node tools/home-assistant/preview.mjs HOME.toml OUT/ [--phone] STEP ..."); process.exit(2); }
const folder = path.dirname(path.resolve(file)), toml = fs.readFileSync(file, "utf8");
const envFile = path.join(folder, ".env"), saved = fs.existsSync(envFile) ? fs.readFileSync(envFile, "utf8") : "";
const env = { ...Object.fromEntries(saved.split("\n").filter((l) => l.includes("=") && !l.startsWith("#")).map((l) => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1).trim().replace(/^["']|["']$/g, "")])),
  ...Object.fromEntries(Object.entries(process.env).filter(([k]) => k.startsWith("FLOORPLAN_"))) };
if (!env.FLOORPLAN_HA_URL || !env.FLOORPLAN_HA_TOKEN) { console.error(`set FLOORPLAN_HA_URL and FLOORPLAN_HA_TOKEN, in the environment or in ${envFile}`); process.exit(2); }
const url = env.FLOORPLAN_HA_URL.replace(/\/$/, ""), token = env.FLOORPLAN_HA_TOKEN;
const said = (re, d) => (toml.match(re) || [])[1] ?? d;
const board = said(/^url_path\s*=\s*"([^"]+)"/m), base = said(/^base\s*=\s*"([^"]+)"/m, "/local/house/");
const pictures = path.resolve(folder, said(/^pictures\s*=\s*"([^"]+)"/m, "build/pictures"));
const dash = path.join(pictures, "dashboard.json");
if (!fs.existsSync(dash)) { console.error(`no ${dash}: run build_map.py ${file} first`); process.exit(2); }
const dashboard = JSON.parse(fs.readFileSync(dash, "utf8")), card = base + "house-map-card.js";
// anything whose last part is a verb that changes things, and the few that change things without one
const writes = (type) => /^(call_service|execute_script|fire_event)$/.test(type) || /(^|_)(save|create|update|delete|set|remove|start|stop|reload|restart|enable|disable|clear|reset|move|rename|import|toggle|turn)(_|$)/.test(type.split("/").pop());
const dropped = [];
fs.mkdirSync(out, { recursive: true });

const browser = await chromium.launch({ executablePath: process.env.CHROME || ["/usr/bin/google-chrome-stable", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"].find((f) => fs.existsSync(f)), args: ["--headless=new", "--use-angle=swiftshader"] });
const ctx = await browser.newContext({ viewport: phone ? { width: 384, height: 824 } : { width: 1440, height: 900 }, deviceScaleFactor: phone ? 2 : 1, isMobile: phone, hasTouch: phone, colorScheme: "dark", serviceWorkers: "block" });
await ctx.addInitScript(([t, u]) => localStorage.setItem("hassTokens", JSON.stringify({ access_token: t, token_type: "Bearer", expires_in: 1e9, expires: Date.now() + 1e12, hassUrl: u, clientId: u + "/", refresh_token: "" })), [token, url]);

// the local files in place of what is deployed
const types = { ".webp": "image/webp", ".png": "image/png", ".json": "application/json", ".js": "text/javascript", ".bin": "application/octet-stream" };
await ctx.route((u) => u.href.startsWith(url + base), (r) => {
  const name = decodeURIComponent(new URL(r.request().url()).pathname.slice(base.length));
  const local = ["house-map-card.js", "house-fx.js"].includes(name) ? path.join(HERE, name) : path.join(pictures, name);
  if (!local.startsWith(pictures + path.sep) && path.dirname(local) !== HERE || !fs.existsSync(local)) return r.fulfill({ status: 404, body: "not in the local build: " + name });
  return r.fulfill({ contentType: types[path.extname(local)] || "application/octet-stream", body: fs.readFileSync(local), headers: { "cache-control": "no-store" } });
});
// Home Assistant's REST API: reads only
await ctx.route((u) => u.href.startsWith(url + "/api/"), (r) => {
  if (r.request().method() === "GET") return r.continue();
  dropped.push(`${r.request().method()} ${new URL(r.request().url()).pathname}`);
  return r.fulfill({ status: 403, body: "read-only preview" });
});
await ctx.routeWebSocket(/\/api\/websocket/, (ws) => {
  const server = ws.connectToServer(), config = new Set(), resources = new Set(), panels = new Set();
  ws.onMessage((m) => {
    const list = [].concat(JSON.parse(m)), keep = [];
    for (const x of list) {
      if (x.type && writes(x.type)) {
        dropped.push(x.type + (x.domain ? ` ${x.domain}.${x.service} ${JSON.stringify(x.target || x.service_data || {})}` : x.key ? ` ${x.key}` : ""));
        ws.send(JSON.stringify({ id: x.id, type: "result", success: false, error: { code: "read_only", message: "dropped by the read-only preview" } }));
        continue;
      }
      if (x.type === "lovelace/config" && x.url_path === board) config.add(x.id);
      if (x.type === "lovelace/resources") resources.add(x.id);
      if (x.type === "get_panels") panels.add(x.id);
      keep.push(x);
    }
    if (keep.length) server.send(JSON.stringify(keep.length === 1 ? keep[0] : keep));
  });
  server.onMessage((m) => {
    const list = [].concat(JSON.parse(m)).map((x) => {
      if (x.type !== "result") return x;
      if (config.has(x.id)) return { id: x.id, type: "result", success: true, result: dashboard };
      if (resources.has(x.id) && x.success && !x.result.some((r) => r.url.split("?")[0] === card)) return { ...x, result: [...x.result, { id: "house-map-card", type: "module", url: card }] };
      if (panels.has(x.id) && x.success && !x.result[board]) // not deployed yet: a dashboard panel for it
        return { ...x, result: { ...x.result, [board]: { component_name: "lovelace", icon: "mdi:home-modern", title: dashboard.title, config: { mode: "storage" }, url_path: board, require_admin: false, config_panel_domain: null } } };
      return x;
    });
    ws.send(JSON.stringify(list.length === 1 ? list[0] : list));
  });
});

const page = await ctx.newPage(), complaints = [];
page.on("console", (m) => ["error", "warning"].includes(m.type()) && complaints.push(`${m.type()}: ${m.text().slice(0, 200)}`));
page.on("response", (r) => r.status() >= 400 && !r.url().startsWith(url + "/api/") && complaints.push(`${r.status()} ${r.url()}`));
await page.goto(`${url}/${board}`, { waitUntil: "commit" });
const find = `(()=>{const w=r=>{for(const e of r.querySelectorAll("*")){if(e.tagName==="HOUSE-MAP-CARD")return e;if(e.shadowRoot){const f=w(e.shadowRoot);if(f)return f}}};return w(document)})()`;
await page.waitForFunction(`${find}?.shadowRoot?.querySelector(".world")`, null, { timeout: 60000 });
await page.waitForTimeout(4000);
const press = (q) => page.evaluate(`(()=>{const e=${find}.shadowRoot.querySelector(${JSON.stringify(q)});if(!e)throw new Error("not there: "+${JSON.stringify(q)});e.click()})()`);
const state = (e) => page.evaluate((e) => document.querySelector("home-assistant")?.hass?.states[e]?.state, e);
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
    const [e, s] = v.split("="), kind = e.split(".")[0], before = await state(e);
    const data = kind === "input_select" ? ["select_option", { entity_id: e, option: s }] : kind === "input_number" ? ["set_value", { entity_id: e, value: +s }] : [s, { entity_id: e }];
    const err = await page.evaluate(([k, d]) => document.querySelector("home-assistant").hass.callService(k, d[0], d[1]).then(() => "", (x) => x.message || String(x)), [kind, data]);
    await page.waitForTimeout(1500);
    console.log(`set ${e}: ${before} before, ${await state(e)} after${err ? ` (${err})` : ""}`);
  } else if (what === "wait") await page.waitForTimeout(+v);
  else throw new Error("no such step: " + step);
  if (what !== "shot") await page.waitForTimeout(1500);
}
console.log(dropped.length ? "dropped, so Home Assistant was not changed:\n  " + dropped.join("\n  ") : "nothing tried to change Home Assistant");
const ours = complaints.filter((s) => /house|\/local\//i.test(s));
console.log(ours.length ? "the browser complained:\n" + [...new Set(ours)].join("\n") : "no complaints from the browser about the house map");
await Promise.race([browser.close(), new Promise((r) => setTimeout(r, 5000))]);
process.exit(ours.length ? 1 : 0);
