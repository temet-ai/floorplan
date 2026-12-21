/* house-map-card: the isometric house with live state. Tap a room, a lawn or
 * bed, an alarm zone or an icon to get its controls; pinch, scroll or
 * double-tap to zoom; chips show or hide each group; HA cards in a drawer; a
 * room over other rooms lifts off; the roof goes on and off.
 *
 *   type: custom:house-map-card
 *   map: /local/house/house-map.json      all it knows about the house, written by build_map.py
 *   weather: weather.home                 optional
 *   cards: [...]                          optional, cards for the drawer
 *   auto_lift: true                       optional: zooming into a storey lifts it off; by default only its button does
 *
 * Cameras that stream only when asked are listed in house-map.json:
 *   cameras: {"camera.x": {"start": "domain.service", "stop": "domain.service", "limit": 120}}
 * An area or icon with streams: ["camera.x"] starts them while its sheet is open, for at most limit seconds.
 * A camera with no entry is left to Home Assistant's own streaming.
 */
const VERSION = "1.13.0";
const LOG_MAX = 20; // lines a page load may write to the Home Assistant log
let logged = 0;

const GROUPS = [
  ["rooms", "Rooms", "mdi:floor-plan"],
  ["lights", "Lights", "mdi:lightbulb-group"],
  ["water", "Water", "mdi:sprinkler-variant"],
  ["climate", "Climate", "mdi:air-conditioner"],
  ["cameras", "Cameras", "mdi:cctv"],
  ["wifi", "Wi-Fi", "mdi:access-point"],
  ["alarm", "Alarm", "mdi:shield-home"],
  ["energy", "Energy", "mdi:solar-power-variant"],
  ["movement", "Movement", "mdi:walk"],
];
const TRAIL_MIN = 5; // minutes a triggered zone keeps glowing on the movement trail
const WATERING = new Set(["program", "manual", "once_program", "running"]);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const clean = (c) => { const { battery, ...rest } = c; return rest; }; // our own keys stay out of HA's cards
const GRID_W = 600, GRID_H = 400; // hit-test resolution for room masks

function inPoly(u, v, pts) {
  let c = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [xi, yi] = pts[i], [xj, yj] = pts[j];
    if ((yi > v) !== (yj > v) && u < ((xj - xi) * (v - yi)) / (yj - yi) + xi) c = !c;
  }
  return c;
}

class HouseMapCard extends HTMLElement {
  setConfig(config) {
    if (!config.map) throw new Error("house-map-card needs map: /local/house/house-map.json");
    if (this._config && this._z !== 1) this._note("setConfig again", { from: this._view() });
    this._config = config;
    this._shown = new Set(this._load("groups", []));
    this._drawer = this._load("drawer", matchMedia("(max-width: 700px)").matches);
    this._closedOn = this._load("closed", false);
    this._lift = null; // the storey that is lifted off, by id
    this._liftBy = null; // "button" holds it as pressed, "off" keeps it down while zoomed in; else, with auto_lift, zooming into a storey lifts it
    this._z = 1; this._tx = 0; this._ty = 0;
    this._sel = null;
    this._sheetCards = new Map();
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this._fetchMap();
  }

  _see(hass) { // remember when each trail source last switched on
    if (!this._map || !hass) return;
    this._seen = this._seen || {};
    for (const t of this._map.trail || []) {
      const s = hass.states[t.entity]; if (!s) continue;
      if (s.state === "on") this._seen[t.entity] = Date.now();
      else if (!this._seen[t.entity]) { const lc = Date.parse(s.last_changed); if (Date.now() - lc < TRAIL_MIN * 60000) this._seen[t.entity] = lc; }
    }
  }

  set hass(hass) {
    this._hass = hass;
    this._see(hass);
    if (this._map && !this._built) this._build();
    if (this._built) this._update();
    (this._cards || []).forEach((c) => (c.hass = hass));
    this._sheetCards.forEach((list, key) => list.forEach((c, i) => {
      if (c.classList?.contains("camwait")) {
        if (hass.states[c.dataset.cam]?.state !== "streaming" || (c._battery && !(this._live || []).includes(c.dataset.cam))) return;
        const el = c._helpers.createCardElement(clean(c._conf)); el.classList.add("wide"); el._camFor = c.dataset.cam; el.hass = hass;
        list[i] = el; c.replaceWith(el); return;
      }
      c.hass = hass;
    }));
  }

  getCardSize() { return 12; }

  _load(k, d) { try { const v = localStorage.getItem("house-map:" + k); return v === null ? d : JSON.parse(v); } catch { return d; } }
  _save(k, v) { try { localStorage.setItem("house-map:" + k, JSON.stringify(v)); } catch {} }

  async _fetchMap() {
    try {
      const r = await fetch(this._config.map, { cache: "no-cache" });
      if (!r.ok) throw new Error(r.status);
      this._map = await r.json();
    } catch (e) {
      this.shadowRoot.innerHTML = `<ha-card><div style="padding:16px">Couldn't load ${esc(this._config.map)}: ${esc(e)}</div></ha-card>`;
      return;
    }
    if (this._hass) { this._see(this._hass); this._build(); this._update(); }
  }

  _img(n) { return `${this._map.base}${n}${this._map.v}`; }
  _src(n) { return esc(this._img(n)); } // the same, to go into the page's HTML

  /* ------------------------------------------------------------ build */
  _build() {
    const m = this._map, W = +m.image.w, H = +m.image.h;
    const poly = (a) => (a.polys || []).map((p) => `<polygon data-area="${esc(a.id)}" points="${p.map(([x, y]) => `${(x * W).toFixed(1)},${(y * H).toFixed(1)}`).join(" ")}"/>`).join("");
    // mike-keep: ts-html-sink every name, id, icon and picture address from the map goes through esc(); the rest is numbers made with toFixed and this file's own text
    this.shadowRoot.innerHTML = `
<style>
:host{display:block}
ha-card{background:transparent;box-shadow:none;border:none;overflow:hidden;color:var(--primary-text-color)}
.bar{display:flex;gap:6px;padding:6px 8px;align-items:center;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}.bar::-webkit-scrollbar{display:none}.chip{flex:none}
.chip{display:inline-flex;align-items:center;gap:6px;height:34px;padding:0 12px;border-radius:17px;border:1px solid rgba(255,255,255,.18);background:rgba(20,24,28,.7);color:#dfe6ea;font:500 13px/1 system-ui,sans-serif;cursor:pointer;user-select:none}
.chip ha-icon{--mdc-icon-size:18px}
.chip.on{background:#ffb020;border-color:#ffb020;color:#1b1300}
.chip.alert{box-shadow:0 0 0 2px #ff4d5e}
.sp{flex:1}
.stage{position:relative;overflow:hidden;touch-action:none;border-radius:12px;cursor:pointer;aspect-ratio:${W}/${H}}
@media (orientation:portrait) and (max-width:700px){.stage{aspect-ratio:auto;height:min(66vh,150vw)}}
.stage.drag{cursor:grabbing}
.world{position:absolute;left:0;top:0;width:100%;height:100%;transform-origin:0 0;will-change:transform}
.world img{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;user-select:none;-webkit-user-drag:none}
.night{opacity:0;transition:opacity 1.2s}
.op,.cl{transition:opacity .7s ease}
.world.closed .op{opacity:0!important}
.lift{opacity:0;transition:opacity .7s ease}
.lift.on{opacity:1}
.world.hfx .glow,.world.hfx .lift{opacity:0!important}
.lift.lnight.on{opacity:var(--night,0)}
.lift.lglow{mix-blend-mode:screen}
.world:not(.closed) .cl{opacity:0!important}
.cl.cday{opacity:1}
.cl.cnight{opacity:var(--night,0)}
.world.closed .mk.in{display:none!important}
.world.closed [data-inset]{display:none!important}
.night.on{opacity:1}
.glow{mix-blend-mode:screen;opacity:0;transition:opacity .6s}
.glow.on{opacity:1}
.tint{opacity:0;transition:opacity .5s}
.tint.on{opacity:.8;animation:hb 2.4s ease-in-out infinite}
.tint.alarm.on{animation-duration:1.1s}
.room{opacity:0;transition:opacity .3s}
.room.show{opacity:.13}
.room.sel{opacity:.38}
@keyframes hb{0%,100%{opacity:.9}50%{opacity:.35}}
svg{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}
polygon{fill:transparent;stroke:transparent;stroke-width:2.5;vector-effect:non-scaling-stroke}
polygon.show{stroke:rgba(255,255,255,.6);stroke-dasharray:6 5}
polygon.water.show{stroke:#5bb6ff}
polygon.alarm.show{stroke:#ff7a85}
polygon.sel{stroke:#ffb020!important;stroke-dasharray:none!important;stroke-width:3.5;fill:rgba(255,176,32,.16)}
.mk{position:absolute;width:30px;height:30px;margin:-15px 0 0 -15px;border-radius:50%;display:none;align-items:center;justify-content:center;background:rgba(14,18,22,.8);box-shadow:0 0 0 1.5px rgba(255,255,255,.28);color:#c8d3da;cursor:pointer}
.mk ha-icon{--mdc-icon-size:18px;pointer-events:none}
.mk.vis{display:flex}
.mk.on{color:#ffd34d;box-shadow:0 0 0 2px #ffd34d}
.mk.water.on{color:#5bb6ff;box-shadow:0 0 0 2px #5bb6ff}
.mk.bad{color:#ff6b6b;box-shadow:0 0 0 2px #ff6b6b}
.mk.ok{color:#7ee081}
.mk .n{position:absolute;top:-7px;right:-10px;font:700 10px/1 system-ui;background:#1d2226;color:#fff;border-radius:7px;padding:2px 4px;pointer-events:none}
.zoom{position:absolute;right:8px;bottom:8px;display:flex;flex-direction:column;gap:6px;z-index:3}
.zoom button{width:34px;height:34px;border-radius:10px;border:1px solid rgba(255,255,255,.16);background:rgba(14,18,22,.55);backdrop-filter:blur(6px);color:#fff;font-size:20px;cursor:pointer;display:flex;align-items:center;justify-content:center;padding:0}
.zoom ha-icon{--mdc-icon-size:20px}
.zoom button.on{background:#ffb020;border-color:#ffb020;color:#1b1300}
.zoom button[hidden]{display:none}
.hint{position:absolute;left:10px;bottom:10px;max-width:calc(100% - 60px);font:500 12px system-ui;color:#cfd8dc;background:rgba(14,18,22,.7);padding:4px 9px;border-radius:10px;pointer-events:none;transition:opacity .6s}
.sheet{display:none;margin:8px;padding:12px 12px 6px;border-radius:14px;background:var(--ha-card-background,var(--card-background-color,#1c1c1c));border:1px solid rgba(255,255,255,.1)}
.sheet.on{display:block}
.sheet h3{margin:0 0 2px;font:600 17px/1.3 system-ui;display:flex;align-items:center;gap:8px}
.sheet .st{color:var(--secondary-text-color);margin:0 0 10px;font-size:14px}
.sheet .btns{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:10px}
.sheet .part{border-top:1px solid rgba(255,255,255,.08);padding-top:8px;margin-top:4px}
.sheet .part:first-of-type{border-top:0;margin-top:0}
.sheet h4{margin:0 0 2px;font:600 15px/1.3 system-ui;display:flex;align-items:center;gap:6px}
.sheet h4 ha-icon{--mdc-icon-size:18px;color:var(--secondary-text-color)}
.sheet .btns:empty{display:none}
.sheet button{height:38px;padding:0 14px;border-radius:19px;border:1px solid rgba(255,255,255,.18);background:rgba(255,255,255,.06);color:var(--primary-text-color);font:500 14px system-ui;cursor:pointer}
.sheet button.go{background:#2b9bff;border-color:#2b9bff;color:#fff}
.sheet button.stop{background:#e5484d;border-color:#e5484d;color:#fff}
.sheet .x{margin-left:auto;background:none;border:none;height:auto;padding:4px 6px;color:var(--secondary-text-color);font-size:18px}
.sheet .cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,230px),1fr));gap:8px;margin-bottom:8px}
.sheet .cards .wide{grid-column:1/-1}
.sheet .empty{color:var(--secondary-text-color);font-size:14px;margin-bottom:8px}
.solar{opacity:0;transition:opacity .5s}
.solar.on{opacity:1}
.glint{mix-blend-mode:screen;opacity:0;transition:opacity 1.5s}
.hud{position:absolute;left:8px;top:8px;display:flex;flex-wrap:wrap;gap:6px;z-index:3;max-width:calc(100% - 60px)}
.hud>*{backdrop-filter:blur(6px)}
.en{display:inline-flex;align-items:center;gap:7px;height:30px;padding:0 12px;border-radius:17px;background:rgba(20,24,28,.7);border:1px solid rgba(255,255,255,.18);color:#e8eef1;font:600 13px/1 system-ui;cursor:pointer}
.en ha-icon{--mdc-icon-size:17px}
.en[hidden]{display:none}
.fx{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:2}
.wx{display:inline-flex;align-items:center;gap:6px;height:30px;padding:0 12px;border-radius:17px;background:rgba(20,24,28,.7);border:1px solid rgba(255,255,255,.18);color:#e8eef1;font:600 13px/1 system-ui;cursor:pointer}
.wx ha-icon{--mdc-icon-size:18px}
.wx .arrow{display:inline-block;transition:transform 1s}
.wx[hidden]{display:none}
.camwait{display:flex;flex-direction:column;gap:8px;position:relative;overflow:hidden;align-items:center;justify-content:center;aspect-ratio:16/9;border-radius:12px;background:rgba(0,0,0,.4);color:var(--secondary-text-color);font:500 14px system-ui}
.camwait img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.45}
.camwait button,.camwait small{position:relative}
.camwait small{color:#ddd;font-size:12px}
.heat{position:absolute;inset:0;-webkit-mask-size:100% 100%;mask-size:100% 100%;opacity:0;transition:opacity .5s;pointer-events:none}
.heat.on{opacity:.42}
.tl{position:absolute;transform:translate(-50%,-50%);font:700 12px/1 system-ui;color:#fff;background:rgba(14,18,22,.72);padding:3px 7px;border-radius:9px;display:none;pointer-events:none;white-space:nowrap}
.tl.on{display:block}
.hp{position:absolute;transform:translate(-50%,-140%);font:600 11px/1.2 system-ui;color:#1b1300;background:#ffcc33;padding:4px 8px;border-radius:9px;box-shadow:0 2px 8px rgba(0,0,0,.4);display:none;white-space:nowrap;cursor:pointer}
.hp.on{display:block}
.tint.trail{animation:none}
.rp{position:absolute;left:8px;right:52px;bottom:8px;z-index:4;display:none;align-items:center;gap:8px;padding:8px 10px;border-radius:12px;background:rgba(14,18,22,.85);backdrop-filter:blur(6px);color:#fff;font:600 12px system-ui}
.rp.on{display:flex}
.rp input{flex:1;accent-color:#ffb020;min-width:60px}
.rp button{height:32px;min-width:32px;border-radius:8px;border:1px solid rgba(255,255,255,.2);background:rgba(255,255,255,.08);color:#fff;font:600 12px system-ui;cursor:pointer;padding:0 8px}
.stage.replay{box-shadow:inset 0 0 0 3px #ffb020}
.rpb{position:absolute;left:50%;top:8px;transform:translateX(-50%);z-index:4;display:none;background:#ffb020;color:#1b1300;font:700 12px system-ui;padding:5px 12px;border-radius:12px;white-space:nowrap}
.stage.replay .rpb{display:block}
.stage.replay .hud{display:none}
.navwrap{position:sticky;bottom:8px;margin:8px;z-index:5;display:none}
@media (max-width:870px){.navwrap{display:block}.navwrap~*,.drawer.on{padding-bottom:0}ha-card:has(.navwrap) .drawer.on{padding-bottom:96px}}
.drawer{display:none}
.drawer.on{display:block}
.drawer>*{display:block;margin:8px}
@media (max-width:600px){.mk{width:24px;height:24px;margin:-12px 0 0 -12px}.mk ha-icon{--mdc-icon-size:14px}.chip{height:32px;padding:0 9px}.chip span{display:none}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
<ha-card>
 <div class="bar">
  ${GROUPS.filter(([g]) => ({ energy: m.energy, movement: (m.trail || []).length })[g] ?? [...m.areas, ...m.markers].some((x) => x.group === g)).map(([g, n, i]) => `<div class="chip" data-g="${g}" role="button" tabindex="0" title="Show ${n.toLowerCase()}"><ha-icon icon="${i}"></ha-icon><span>${n}</span></div>`).join("")}
  <div class="sp"></div>
  <div class="chip" data-drawer role="button" tabindex="0" title="Show or hide the controls"><ha-icon icon="mdi:view-grid-outline"></ha-icon><span>Controls</span></div>
 </div>
 <div class="stage">
  <div class="world">
   <img class="op" src="${this._src(m.image.day)}" alt="">
   <img class="op night" src="${this._src(m.image.night)}" alt="">
   ${m.closed ? `<img class="cl cday" src="${this._src(m.closed.day)}" alt=""><img class="cl cnight" src="${this._src(m.closed.night)}" alt="">` : ""}
   ${m.glows.map((g, i) => `<img class="op glow" data-glow="${i}" src="${this._src(g.img)}" alt="">${g.closed ? `<img class="cl glow" data-glowc="${i}" src="${this._src(g.closed)}" alt="">` : ""}`).join("")}
   ${(m.storeys || []).map((s) => `<img class="op lift" data-lift="${esc(s.id)}" src="${this._src(s.day)}" alt=""><img class="op lift lnight" data-lift="${esc(s.id)}" src="${this._src(s.night)}" alt="">`
     + s.glows.map((g, i) => `<img class="op lift lglow" data-lglow="${esc(s.id)}:${i}" src="${this._src(g.img)}" alt="">`).join("")).join("")}
   ${m.energy?.images?.panels ? `<img class="op solar" src="${this._src(m.energy.images.panels)}" alt="">` : ""}
   ${m.energy?.images?.glint ? `<img class="glint" src="${this._src(m.energy.images.glint)}" alt="">` : ""}
   ${m.areas.filter((a) => a.mask).map((a) => `<img class="op room" data-room="${esc(a.id)}" src="${this._src(a.mask)}" alt="">${Object.entries(a.under || {}).map(([s, img]) => `<img class="op room" data-room="${esc(a.id)}" data-roomof="${esc(s)}" src="${this._src(img)}" alt="">`).join("")}`).join("")}
   ${(m.heat || []).map((h, i) => `<div class="op heat" data-heat="${i}" style="-webkit-mask-image:url('${this._src(h.mask)}');mask-image:url('${this._src(h.mask)}')"></div>`).join("")}
   ${m.areas.filter((a) => a.tint).map((a) => `<img class="${a.tint_closed ? "op " : ""}tint ${esc(a.group)}" data-tint="${esc(a.id)}" src="${this._src(a.tint)}" alt="">${a.tint_closed ? `<img class="cl tint ${esc(a.group)}" data-tintc="${esc(a.id)}" src="${this._src(a.tint_closed)}" alt="">` : ""}${Object.entries(a.tint_under || {}).map(([s, img]) => `<img class="op tint ${esc(a.group)}" data-tintu="${esc(a.id)}" data-tintof="${esc(s)}" src="${this._src(img)}" alt="">`).join("")}`).join("")}
   <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">${m.areas.map((a) => `<g>${poly(a)}</g>`).join("")}</svg>
   ${m.markers.map((k, i) => `<div class="mk ${esc(k.group)}" data-mk="${i}" style="left:${(k.x * 100).toFixed(2)}%;top:${(k.y * 100).toFixed(2)}%" title="${esc(k.name)}"><ha-icon icon="${esc(k.icon)}"></ha-icon>${k.label ? `<span class="n">${esc(k.label)}</span>` : ""}</div>`).join("")}
   ${(m.heat || []).map((h, i) => `<div class="op tl" data-tl="${i}" style="left:${(h.at[0] * 100).toFixed(2)}%;top:${(h.at[1] * 100).toFixed(2)}%"></div>`).join("")}
   ${(m.hints || []).map((h, i) => `<div class="op hp" data-hp="${i}" style="left:${(h.at[0] * 100).toFixed(2)}%;top:${(h.at[1] * 100).toFixed(2)}%"></div>`).join("")}
  </div>
  <canvas class="fx"></canvas>
  <div class="rpb"></div>
  <div class="rp"><button data-rp="play" aria-label="Play">▶</button><input type="range" min="0" max="1000" value="1000" aria-label="Time"><span class="rpt"></span><button data-rp="speed" aria-label="Speed">×60</button><button data-rp="exit" aria-label="Back to live">Live</button></div>
  <div class="hud"><div class="en" hidden role="button" tabindex="0" title="Solar and battery"></div><div class="wx" hidden role="button" tabindex="0" title="Weather"></div></div>
  <div class="hint">Tap a room or garden · pinch to zoom</div>
  <div class="zoom">${(m.views || []).map((v, i) => `<button data-view="${i}" data-inset-btn aria-label="${esc(v.name)}" title="${esc(v.name)}"><ha-icon icon="${esc(v.icon)}"></ha-icon></button>`).join("")}${(m.storeys || []).map((s) => `<button data-storey="${esc(s.id)}" data-inset-btn aria-label="Lift off the ${esc(s.name)}" title="Lift off the ${esc(s.name)}"><ha-icon icon="${esc(s.icon || "mdi:layers-off-outline")}"></ha-icon></button>`).join("")}${(m.replay || []).length ? `<button data-replay aria-label="Replay the last day" title="Replay the last day"><ha-icon icon="mdi:history"></ha-icon></button>` : ""}${m.closed ? `<button data-roof aria-label="Roof on or off" title="Roof on or off"><ha-icon icon="mdi:home-roof"></ha-icon></button>` : ""}<button data-z="in" aria-label="Zoom in">+</button><button data-z="out" aria-label="Zoom out">−</button><button data-z="reset" aria-label="Whole house"><ha-icon icon="mdi:home-outline"></ha-icon></button></div>
 </div>
 <div class="sheet"></div>
 <div class="drawer"></div>
 ${this._config.nav ? `<div class="navwrap"></div>` : ""}
</ha-card>`;
    const $ = (s) => this.shadowRoot.querySelector(s);
    this._stage = $(".stage"); this._world = $(".world"); this._sheet = $(".sheet");
    this._byId = Object.fromEntries(m.areas.map((a) => [a.id, a]));
    this._built = true;
    this._wire();
    this._chips();
    this._buildDrawer();
    this._buildNav();
    this._buildMasks();
    this._loadHeads();
    this._fxInit();
    setTimeout(() => { const h = $(".hint"); if (h) h.style.opacity = 0; }, 6000);
  }

  async _buildMasks() {
    // read each room mask's alpha once, so a tap can tell which room it is in
    this._grids = {};
    const cv = document.createElement("canvas");
    cv.width = GRID_W; cv.height = GRID_H;
    const ctx = cv.getContext("2d", { willReadFrequently: true });
    for (const [key, file] of this._map.areas.filter((x) => x.mask).flatMap((a) => [[a.id, a.mask], ...Object.entries(a.under || {}).map(([s, img]) => [`${a.id}@${s}`, img])])) {
      try {
        const im = new Image();
        im.src = this._img(file);
        await im.decode();
        ctx.clearRect(0, 0, GRID_W, GRID_H);
        ctx.drawImage(im, 0, 0, GRID_W, GRID_H);
        const d = ctx.getImageData(0, 0, GRID_W, GRID_H).data, g = new Uint8Array(GRID_W * GRID_H);
        for (let i = 0; i < g.length; i++) g[i] = d[i * 4 + 3];
        this._grids[key] = g;
      } catch (e) { console.warn("house-map-card: mask", file, e); }
    }
  }

  async _buildNav() { // the bar linking the dashboards on a phone: custom:nav-bar, from the cleanup work
    const nav = this._config.nav, box = this.shadowRoot.querySelector(".navwrap");
    if (!nav || !box) return;
    try {
      await Promise.race([customElements.whenDefined("nav-bar"), new Promise((_, no) => setTimeout(no, 15000))]);
      const el = document.createElement("nav-bar");
      el.setConfig({ here: nav.here || "/house-3d", items: nav.items || [] });
      box.replaceChildren(el);
    } catch (e) { console.warn("house-map-card: nav-bar not available", e); }
  }

  async _buildDrawer() {
    const d = this.shadowRoot.querySelector(".drawer");
    d.classList.toggle("on", this._drawer);
    const confs = this._config.cards || [];
    if (!confs.length) return;
    const helpers = await window.loadCardHelpers();
    this._cards = confs.map((c) => { const el = helpers.createCardElement(c); el.hass = this._hass; return el; });
    d.replaceChildren(...this._cards);
  }

  /* ------------------------------------------------------------ state */
  _st(e) {
    const rp = this._rp;
    if (rp?.on && rp.data[e]) return this._stAt(e, rp.t);
    return this._hass?.states[e]?.state;
  }
  _stAt(e, t) { // state of e at time t (ms) from the replay history
    const h = this._rp.data[e]; let s = h[0]?.s;
    for (const p of h) { if (p.t > t) break; s = p.s; }
    return s;
  }
  _now() { return this._rp?.on ? this._rp.t : Date.now(); }
  _lastOn(e) { // when e last switched on, up to now (live or replay)
    if (this._rp?.on && this._rp.data[e]) {
      let last = 0; for (const p of this._rp.data[e]) { if (p.t > this._rp.t) break; if (p.s === "on") last = p.t; }
      return last;
    }
    return (this._seen || {})[e] || 0;
  }

  _areaState(a) {
    if (a.kind === "station") {
      if (a.valve) return ["on", "open", "opening"].includes(this._st(a.valve)) ? "watering" : "idle";
      const s = this._st(a.status);
      if (WATERING.has(s)) return "watering";
      if (s === "waiting") return "waiting";
      return this._st(a.running) === "on" ? "watering" : "idle";
    }
    if (a.kind === "zone") return this._st(a.entity) === "on" ? "open" : "quiet";
    return "";
  }

  _markerClass(k) {
    const s = this._st(k.entity);
    if (s === undefined || s === "unavailable") return "bad";
    if (k.group === "wifi") return s === "on" ? "ok" : "bad";
    if (k.group === "water") { const a = this._byId[k.area]; return a && this._areaState(a) !== "idle" ? "on" : ""; }
    if (k.group === "alarm" && k.entity.startsWith("binary_sensor.")) return s === "on" ? "bad" : "";
    if (k.group === "climate") return s !== "off" ? "on" : "";
    if (k.group === "cameras") return k.someone && this._st(k.someone) === "on" ? "bad" : "";
    return ["on", "open", "playing"].includes(s) ? "on" : "";
  }

  _attention(k) {
    const s = this._st(k.entity);
    switch (k.attention) {
      case "on": return s === "on";
      case "off": return s === "off";
      case "not_off": return s !== undefined && s !== "off" && s !== "unavailable";
      case "active": return !!k.area && this._areaState(this._byId[k.area]) !== "idle";
      case "someone": return !!k.someone && this._st(k.someone) === "on";
      default: return false;
    }
  }

  _update() {
    const m = this._map, R = this.shadowRoot;
    const el = this._rp?.on ? (this._st("sun.sun") === "below_horizon" ? -10 : 30) : this._hass.states["sun.sun"]?.attributes?.elevation;
    const night = R.querySelector(".night");
    if (typeof el === "number") { night.classList.add("on"); night.style.opacity = Math.min(1, Math.max(0, (6 - el) / 10)).toFixed(2); }
    else { night.classList.toggle("on", this._st("sun.sun") === "below_horizon"); night.style.opacity = night.classList.contains("on") ? 1 : 0; }
    this._world.style.setProperty("--night", night.style.opacity || 0);
    this._world.classList.toggle("closed", this._isClosed());
    R.querySelectorAll("[data-inset-btn]").forEach((b) => (b.hidden = this._isClosed()));
    R.querySelector("[data-roof]")?.classList.toggle("on", this._isClosed());
    R.querySelectorAll("[data-storey]").forEach((b) => b.classList.toggle("on", b.dataset.storey === this._lift));
    R.querySelectorAll("[data-lift]").forEach((i) => i.classList.toggle("on", i.dataset.lift === this._lift));
    (m.storeys || []).forEach((s) => s.glows.forEach((g, i) => R.querySelector(`[data-lglow="${CSS.escape(s.id)}:${i}"]`)?.classList.toggle("on", s.id === this._lift && this._st(g.entity) === "on")));
    this._weather();
    this._energy();
    this._extras();
    m.glows.forEach((g, i) => { const on = this._st(g.entity) === "on"; R.querySelector(`[data-glow="${i}"]`).classList.toggle("on", on); R.querySelector(`[data-glowc="${i}"]`)?.classList.toggle("on", on); });
    const alerts = {};
    for (const a of m.areas) {
      const st = this._areaState(a), on = st === "watering" || st === "open";
      if (a.tint) R.querySelectorAll(`[data-tint="${CSS.escape(a.id)}"], [data-tintu="${CSS.escape(a.id)}"]`).forEach((i) => i.classList.toggle("on", on && (i.dataset.tintof || null) === this._cover(a.tint_under)));
      if (a.tint_closed) R.querySelector(`[data-tintc="${CSS.escape(a.id)}"]`)?.classList.toggle("on", on);
      if (a.mask) {
        R.querySelectorAll(`[data-room="${CSS.escape(a.id)}"]`).forEach((r) => {
          const here = (r.dataset.roomof || null) === this._cover(a.under) && !(this._lift && a.storey === this._lift);
          r.classList.toggle("show", here && this._shown.has("rooms"));
          r.classList.toggle("sel", here && !!this._sel?.parts.some((x) => x.id === a.id));
        });
      }
      if (on) alerts[a.group] = true;
      R.querySelectorAll(`[data-area="${CSS.escape(a.id)}"]`).forEach((p) =>
        p.setAttribute("class", `${a.group}${this._shown.has(a.group) ? " show" : ""}${this._sel?.parts.some((x) => x.id === a.id) ? " sel" : ""}`));
    }
    m.markers.forEach((k, i) => {
      const el = R.querySelector(`[data-mk="${i}"]`), att = this._attention(k);
      el.className = `mk ${k.group} ${this._markerClass(k)}${this._inView(k) && (this._shown.has(k.group) || att) ? " vis" : ""}${k.inside ? " in" : ""}`;
      const cx = this._isClosed() && k.xc !== undefined, X = cx ? k.xc : k.x, Y = cx ? k.yc : k.y;
      if (el.dataset.at !== `${X},${Y}`) { el.dataset.at = `${X},${Y}`; el.style.left = (X * 100).toFixed(2) + "%"; el.style.top = (Y * 100).toFixed(2) + "%"; }
      if (att) alerts[k.group] = true;
    });
    R.querySelectorAll(".chip[data-g]").forEach((c) => c.classList.toggle("alert", !!alerts[c.dataset.g] && !this._shown.has(c.dataset.g)));
    if (this._sel) this._sheetStatus();
  }

  _cover(under) { return this._lift && under?.[this._lift] ? this._lift : null; } // which of an area's pictures counts: the open house's, or the one with a storey off
  _inView(k) { // a thing in a storey that is lifted off is gone with it; one under a storey shows once that is lifted, or when it wants attention
    if (this._isClosed()) return true;
    if (k.storey) return k.storey !== this._lift;
    return !k.under || k.under === this._lift || this._attention(k);
  }

  _chips() {
    this.shadowRoot.querySelectorAll(".chip[data-g]").forEach((c) => c.classList.toggle("on", this._shown.has(c.dataset.g)));
    this.shadowRoot.querySelector(".chip[data-drawer]").classList.toggle("on", this._drawer);
  }

  /* ------------------------------------------------------------ the sheet */
  _moreInfo(entityId) {
    this.dispatchEvent(new CustomEvent("hass-more-info", { detail: { entityId }, bubbles: true, composed: true }));
  }

  _call(domain, service, data, target) { return this._hass.callService(domain, service, data || {}, target); }

  async _open(item, more = []) {
    // item: an area or a marker that opens a sheet; more: everything else under the same tap.
    // One sheet shows them all: a block for each sprinkler station and alarm zone, then every control.
    const parts = [item, ...more.filter((x) => x.id !== item.id)];
    const id = parts.map((x) => x.id).join("+");
    if (this._sel?.id === id) return this._close();
    const room = parts.find((x) => x.kind === "room");
    const head = room || item;
    this._sel = { id, parts, name: head.name, icon: head.icon };
    this._streams([...new Set(parts.flatMap((x) => x.streams || []))]);
    const icon = head.icon || (head.group === "water" ? "mdi:sprinkler-variant" : head.group === "alarm" ? "mdi:motion-sensor" : "mdi:floor-plan");
    const live = parts.filter((x) => x.kind === "station" || x.kind === "zone");
    const ico = (x) => (x.kind === "station" ? "mdi:sprinkler-variant" : "mdi:motion-sensor");
    // mike-keep: ts-html-sink names, ids and icons go through esc(); nothing else from outside is in it
    this._sheet.innerHTML = `<h3><ha-icon icon="${esc(icon)}"></ha-icon><span>${esc(head.name)}</span><button class="x" data-act="close" aria-label="Close">✕</button></h3>`
      + live.map((x) => `<div class="part" data-part="${esc(x.id)}">${live.length > 1 || x !== head ? `<h4><ha-icon icon="${ico(x)}"></ha-icon>${esc(x.name)}</h4>` : ""}<div class="st"></div><div class="btns"></div></div>`).join("")
      + `<div class="cards"></div>`;
    this._sheet.classList.add("on");
    this._sheetStatus();
    this._update();
    const box = this._sheet.querySelector(".cards");
    const zoneEntities = new Set(live.filter((x) => x.kind === "zone").map((x) => x.entity));
    const confs = parts.flatMap((x) => x.cards || []).filter((c) => !(c.type === "tile" && zoneEntities.has(c.entity)));
    // mike-keep: ts-html-sink one of two fixed texts
    if (!confs.length) { box.innerHTML = !live.length && room ? `<div class="empty">Nothing in Home Assistant is linked to this area yet.</div>` : ""; return; }
    let list = this._sheetCards.get(id);
    if (!list) {
      const helpers = await window.loadCardHelpers();
      const live = new Set(this._live || []);
      list = confs.map((c) => {
        // a camera started on demand only has a stream once it is streaming: wait for that before building its view
        const cam = c.type === "custom:advanced-camera-card" && c.cameras?.[0]?.camera_entity;
        if (cam && c.battery && this._st(cam) !== "streaming") {
          // battery camera: its last picture and a button; nothing streams until asked
          const ph = document.createElement("div");
          ph.className = "wide camwait"; ph.dataset.cam = cam; ph._conf = c; ph._helpers = helpers; ph._battery = true;
          const pic = this._hass.states[cam]?.attributes?.entity_picture;
          // mike-keep: ts-html-sink the picture's address goes through esc(); the rest is fixed text
          ph.innerHTML = `${pic ? `<img src="${esc(pic)}" alt="">` : ""}<button class="go" data-act="livebat">Start live view</button><small>Battery camera: live view stops after a minute</small>`;
          return ph;
        }
        if (cam && live.has(cam) && this._st(cam) !== "streaming") {
          const ph = document.createElement("div");
          ph.className = "wide camwait"; ph.dataset.cam = cam; ph._conf = c; ph._helpers = helpers;
          ph.textContent = "Starting live view…";
          return ph;
        }
        const el = helpers.createCardElement(clean(c)); if (c.type !== "tile") el.classList.add("wide"); if (cam) el._camFor = cam; return el;
      });
      this._sheetCards.set(id, list);
    }
    list.forEach((c) => (c.hass = this._hass));
    if (this._sel?.id === id) box.replaceChildren(...list);
    this._sheet.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  _cam(e) { const c = this._map?.cameras?.[e]; return c && typeof c.start === "string" && c.start.includes(".") ? c : null; } // a camera started on demand

  _camCall(e, svc) { // svc is "domain.service", as house-map.json gives it
    if (typeof svc !== "string" || !svc.includes(".")) return Promise.resolve();
    const i = svc.indexOf(".");
    return this._call(svc.slice(0, i), svc.slice(i + 1), {}, { entity_id: e });
  }

  _streams(want, limits = {}) { // start the on-demand cameras of the open sheet, stop the ones no longer shown
    want = want.filter((e) => this._cam(e)); // a camera with no entry in cameras: Home Assistant streams it itself
    const had = this._live || [];
    this._liveT = this._liveT || {};
    for (const e of had) if (!want.includes(e)) {
      this._camCall(e, this._cam(e)?.stop).catch(() => {});
      // its view had a stream that is gone now: build it again next time
      for (const [k, list] of this._sheetCards) if (list.some((c) => c._conf?.cameras?.[0]?.camera_entity === e || c._camFor === e)) this._sheetCards.delete(k);
    }
    for (const e of Object.keys(this._liveT)) if (!want.includes(e)) { clearTimeout(this._liveT[e]); delete this._liveT[e]; }
    for (const e of want) if (!had.includes(e)) {
      this._camCall(e, this._cam(e).start).catch((err) => console.warn("house-map-card: live view", e, err));
      // never stream for long: stop after the limit even if the sheet stays open
      const s = limits[e] || +this._cam(e).limit || 120;
      this._liveT[e] = setTimeout(() => this._streams((this._live || []).filter((x) => x !== e)), s * 1000);
    }
    this._live = want;
  }

  disconnectedCallback() { this._streams([]); }

  _close() {
    if (this._sel) for (const [k, list] of this._sheetCards) if (list.some((c) => c._conf || c.tagName?.toLowerCase().includes("camera"))) this._sheetCards.delete(k);
    this._streams([]); this._edit = null; this._sel = null; this._sheet.classList.remove("on"); this._sheet.innerHTML = ""; this._update(); }

  _sheetStatus() {
    if (!this._sel) return;
    this._sheet.querySelectorAll(".part").forEach((el) => {
      const a = this._byId[el.dataset.part], st = el.querySelector(".st"), b = el.querySelector(".btns");
      if (!a) return;
      let text = "", btns = "";
      if (a.kind === "station") {
        const s = this._areaState(a), end = this._hass.states[a.running]?.attributes?.end_time;
        text = s === "watering" ? "Watering now" : s === "waiting" ? "Waiting its turn" : "Not watering";
        if (s !== "idle" && end) text += ` · until ${new Date(end).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} on the controller's clock`;
        if (this._edit?.sid === a.id) {
          const hs = this._heads(a), h = hs[this._edit.i];
          text = h ? `Head ${this._edit.i + 1} of ${hs.length}: ${h.arc >= 360 ? "full circle" : h.arc + "°"}${this._edit.aim ? " · tap where it sprays to" : ""}`
            : `Editing ${hs.length} heads · tap a head to change it, tap the grass to add one, drag a head to move it`;
          btns = h ? [[360, "Full"], [270, "¾"], [180, "Half"], [90, "Quarter"]].map(([v, n]) => `<button data-arc="${v}" class="${h.arc === v ? "go" : ""}">${n}</button>`).join("")
            + `<button data-hd="-15" aria-label="Turn left">↺</button><button data-hd="15" aria-label="Turn right">↻</button>`
            + `<button data-act="aim" class="${this._edit.aim ? "go" : ""}">Aim</button>`
            + `<button data-hr="-15" aria-label="Shorter throw">Throw −</button><button data-hr="15" aria-label="Further throw">Throw +</button>`
            + `<button data-act="hdel" class="stop">Delete head</button>` : "";
          btns += (this._ov?.[a.id] ? `<button data-act="hreset">Undo my changes</button>` : "") + `<button data-act="hdone" class="go">Done</button>`;
        } else {
          btns = a.valve ? (s === "idle" ? `<button class="go" data-act="valve">Water now</button>` : `<button class="stop" data-act="valve">Stop watering here</button>`) : s === "idle" ? [5, 10, 15, 30].map((n) => `<button class="go" data-run="${n}">Water ${n} min</button>`).join("")
            : `<button class="stop" data-act="stop">Stop watering here</button>`;
          btns += `<button data-act="info">History</button>`;
          if (a.style !== "drip") btns += `<button data-act="hedit">Edit heads</button>`;
        }
      } else if (a.kind === "zone") {
        const byp = this._st(a.bypass);
        text = (this._areaState(a) === "open" ? "Triggered now" : "Quiet") + (byp === "on" ? " · bypassed" : "");
        if (a.bypass) btns = `<button data-act="bypass">${byp === "on" ? "Stop bypassing" : "Bypass this zone"}</button>`;
        btns += `<button data-act="info">History</button>`;
      }
      if (st.textContent !== text) st.textContent = text;
      // mike-keep: ts-html-sink buttons made from this file's own words and numbers; no state or name is in them
      if (b.dataset.h !== btns) { b.innerHTML = btns; b.dataset.h = btns; }
    });
  }

  _sheetClick(e) {
    const btn = e.target.closest("button");
    if (!btn || !this._sel) return;
    if (btn.dataset.act === "close") return this._close();
    if (btn.dataset.act === "livebat") {
      const ph = btn.closest(".camwait"), cam = ph?.dataset.cam;
      if (!cam) return;
      if (!this._cam(cam)) { // nothing to start: Home Assistant streams it as soon as its player asks
        const el = ph._helpers.createCardElement(clean(ph._conf)); el.classList.add("wide"); el._camFor = cam; el.hass = this._hass;
        for (const list of this._sheetCards.values()) { const i = list.indexOf(ph); if (i >= 0) list[i] = el; }
        ph.replaceWith(el); return;
      }
      ph.querySelector("button").remove(); ph.querySelector("small").textContent = "Starting live view…";
      this._streams([...new Set([...(this._live || []), cam])], { [cam]: Math.min(60, +this._cam(cam).limit || 60) });
      return;
    }
    const a = this._byId[btn.closest(".part")?.dataset.part];
    if (!a) return;
    const ed = this._edit, hs = ed && this._heads(a), h = hs && hs[ed.i];
    if (btn.dataset.arc && h) { h.arc = +btn.dataset.arc; return this._headsChanged(a); }
    if (btn.dataset.hd && h) { h.dir = (h.dir + +btn.dataset.hd + 360) % 360; if (h.arc >= 360) h.arc = 180; return this._headsChanged(a); }
    if (btn.dataset.hr && h) { h.reach = Math.max(20, Math.min(320, h.reach + +btn.dataset.hr)); return this._headsChanged(a); }
    if (btn.dataset.run) return this._call("opensprinkler", "run_station", { run_seconds: +btn.dataset.run * 60 }, { entity_id: a.station });
    switch (btn.dataset.act) {
      case "stop": return this._call("opensprinkler", "stop", {}, { entity_id: a.station });
      case "valve": return this._call("homeassistant", "toggle", {}, { entity_id: a.valve });
      case "bypass": return this._call("switch", "toggle", {}, { entity_id: a.bypass });
      case "info": return this._moreInfo(a.kind === "station" ? a.valve || a.running : a.entity);
      case "close": return this._close();
      case "hedit": this._edit = { sid: a.id, i: -1, aim: false }; this._own(a); this._shown.add("water"); this._chips(); this._update(); return this._kick();
      case "hdone": this._edit = null; this._update(); return this._kick();
      case "aim": if (ed) ed.aim = !ed.aim; this._sheetStatus(); return;
      case "hdel": if (h) { hs.splice(ed.i, 1); ed.i = -1; this._headsChanged(a); } return;
      case "hreset": if (this._ov) { delete this._ov[a.id]; this._edit.i = -1; this._saveHeads(); this._own(a); this._update(); this._kick(); } return;
    }
  }

  /* ------------------------------------------------------------ sprinkler heads, editable in HA */
  // Changes are kept in the user's own HA data; they replace the heads from house-map.json.
  async _loadHeads() {
    try { const r = await this._hass.callWS({ type: "frontend/get_user_data", key: "house-map-heads" }); this._ov = r?.value || {}; }
    catch (e) { this._ov = {}; }
    this._kick();
  }
  _heads(a) { return (this._ov && this._ov[a.id]) || a.heads || []; }
  _own(a) { // start editing from a copy, so the map's own heads stay as they were
    if (!this._ov) this._ov = {};
    if (!this._ov[a.id]) this._ov[a.id] = (a.heads || []).map((h) => ({ ...h }));
  }
  _headsChanged(a) { this._saveHeads(); this._sheetStatus(); this._kick(); }
  _saveHeads() {
    clearTimeout(this._hsT);
    this._hsT = setTimeout(async () => {
      try { await this._hass.callWS({ type: "frontend/set_user_data", key: "house-map-heads", value: this._ov || {} }); }
      catch (e) { console.warn("house-map-card: couldn't save heads", e); }
    }, 400);
  }
  _kick() { if (this._fx) { if (this._reduced) this._draw(performance.now()); else this._loop(); } }
  _headAt(cx, cy) { // index of the edited station's head under a screen point
    const a = this._byId[this._edit?.sid]; if (!a) return -1;
    const r = this._world.getBoundingClientRect(); let best = -1, bd = 22;
    this._heads(a).forEach((h, i) => { const d = Math.hypot(r.left + h.x * r.width - cx, r.top + h.y * r.height - cy); if (d < bd) { bd = d; best = i; } });
    return best;
  }

  /* ------------------------------------------------------------ zoom & taps */
  _size() {
    // the picture keeps its shape: it fills the stage's height when the stage is taller (portrait), else its width
    const r = this._stage.getBoundingClientRect(), W = this._map.image.w, H = this._map.image.h;
    const tall = r.height / r.width > H / W + 0.02;
    const ww = tall ? (r.height * W) / H : r.width, wh = tall ? r.height : (r.width * H) / W;
    if (ww !== this._ww || wh !== this._wh) {
      const first = !this._ww;
      if (!first && this._z !== 1) { // the stage changed size while zoomed in: keep the same spot in the middle of the view
        const u = (r.width / 2 - this._tx) / (this._ww * this._z), v = (r.height / 2 - this._ty) / (this._wh * this._z);
        this._tx = r.width / 2 - u * ww * this._z; this._ty = r.height / 2 - v * wh * this._z;
      }
      this._ww = ww; this._wh = wh;
      this._world.style.width = ww + "px"; this._world.style.height = wh + "px";
      if (first || this._z === 1) this._home();
    }
    return r;
  }

  _isClosed() { return !!this._map?.closed && this._closedOn; }
  _setClosed(on) { this._closedOn = on; this._save("closed", on); this._update(); this._kick?.(); }

  _home() { // whole picture, centred on the main house
    const r = this._stage.getBoundingClientRect(), c = this._map.home || [0.55, 0.5];
    this._z = 1; this._tx = r.width / 2 - c[0] * this._ww; this._ty = r.height / 2 - c[1] * this._wh;
  }

  _show(box) { // zoom to a part of the picture: [u0, v0, u1, v1]
    const r = this._stage.getBoundingClientRect(), [u0, v0, u1, v1] = box;
    const z = Math.min(6, Math.max(1, Math.min(r.width / ((u1 - u0) * this._ww), r.height / ((v1 - v0) * this._wh)) * 0.96));
    this._z = z; this._tx = r.width / 2 - ((u0 + u1) / 2) * this._ww * z; this._ty = r.height / 2 - ((v0 + v1) / 2) * this._wh * z;
    this._meant = true; this._world.style.transition = "transform .45s ease"; this._apply();
    setTimeout(() => (this._world.style.transition = ""), 500);
  }

  _autoLift() { // only with auto_lift: zoomed in twice or more with the middle of the screen over a storey, lift it off
    // by default a storey lifts off and goes back only with its button: nothing appears or vanishes because of where the view is
    if (this._config?.auto_lift !== true) return;
    const S = this._map?.storeys; if (!S?.length || this._isClosed()) return;
    if (this._z < 1.3 && this._liftBy === "off") this._liftBy = null;
    if (this._liftBy === "button" || this._liftBy === "off") return;
    const r = this._stage.getBoundingClientRect(), u = (r.width / 2 - this._tx) / (this._ww * this._z), v = (r.height / 2 - this._ty) / (this._wh * this._z);
    const s = this._z >= 2 ? S.find((q) => u >= q.box[0] && u <= q.box[2] && v >= q.box[1] && v <= q.box[3]) : null, want = s ? s.id : null;
    if (want !== this._lift) { this._lift = want; this._liftBy = null; this._update(); }
  }

  _apply() {
    const r = this._size(), ww = this._ww * this._z, wh = this._wh * this._z;
    this._tx = ww <= r.width ? (r.width - ww) / 2 : Math.min(0, Math.max(r.width - ww, this._tx));
    this._ty = wh <= r.height ? (r.height - wh) / 2 : Math.min(0, Math.max(r.height - wh, this._ty));
    this._world.style.transform = `translate(${this._tx}px,${this._ty}px) scale(${this._z})`;
    this._watchJump(r);
    this._autoLift();
    // every touch is the card's, so the browser never takes the first finger of a pinch for a page scroll;
    // an up/down swipe still scrolls the page while the picture fits top to bottom (see _scrollPage)
    this._stage.style.touchAction = "none";
    const s = `scale(${(1 / Math.pow(this._z, 0.75)).toFixed(3)})`;
    this.shadowRoot.querySelectorAll(".mk").forEach((el) => (el.style.transform = s));
  }

  _zoomAt(z, cx, cy) {
    const nz = Math.min(6, Math.max(1, z));
    this._tx = cx - (cx - this._tx) * (nz / this._z);
    this._ty = cy - (cy - this._ty) * (nz / this._z);
    this._z = nz;
    this._apply();
  }

  /* ------------------------------------------------------------ page scroll for a swipe the card keeps */
  _scroller() { // the element that scrolls the dashboard: the first scrolling ancestor across shadow roots, else the document
    if (this._scrollEl?.isConnected) return this._scrollEl;
    let n = this;
    while (n) {
      n = n.parentNode || n.host;
      if (n instanceof Element) { const o = getComputedStyle(n).overflowY; if ((o === "auto" || o === "scroll") && n.scrollHeight > n.clientHeight) return (this._scrollEl = n); }
    }
    return (this._scrollEl = document.scrollingElement || document.documentElement);
  }

  _scrollPage(start, y) {
    const sc = this._scroller(), now = performance.now();
    start.top0 ??= sc.scrollTop;
    if (start.lastY !== undefined) {
      const d = start.lastY - y; sc.scrollTop += d;
      const dt = Math.max(1, now - start.lastT); start.v = 0.8 * (d / dt) + 0.2 * (start.v || 0); // px a ms, for the fling
    }
    start.lastY = y; start.lastT = now;
  }

  _fling(start) { // let the page run on after the finger lifts, slowing down, as a scroll does
    const sc = this._scroller(); let v = start.v || 0, t0 = performance.now();
    if (Math.abs(v) < 0.05) return;
    const step = (t) => { const dt = t - t0; t0 = t; sc.scrollTop += v * dt; v *= Math.pow(0.995, dt); if (Math.abs(v) > 0.02) requestAnimationFrame(step); };
    requestAnimationFrame(step);
  }

  /* ------------------------------------------------------------ what the phone did, for the Home Assistant log */
  _view() { return { z: +this._z.toFixed(3), tx: Math.round(this._tx), ty: Math.round(this._ty) }; }

  _trace(kind, e, n, extra) { // the last touches, kept for the log
    const t = (this._touches ??= []);
    t.push([Math.round(performance.now()), kind, e.pointerId, Math.round(e.clientX), Math.round(e.clientY), n, +this._z.toFixed(2), Math.round(this._tx), Math.round(this._ty), extra === undefined ? null : +extra.toFixed(3)]);
    if (t.length > 40) t.splice(0, t.length - 40);
  }

  _watchJump(r) { // called on every view change: the middle of the view moving far in one step, with nothing the person did to explain it
    const now = { z: this._z, tx: this._tx, ty: this._ty }, L = this._last, meant = this._meant;
    this._last = now; this._meant = false;
    if (!L || !this._ww || meant) return;
    // the middle of the view as a part of the picture, so a resize alone is no jump
    const mid = (q) => [(r.width / 2 - q.tx) / q.z / this._ww, (r.height / 2 - q.ty) / q.z / this._wh];
    const a = mid(L), b = mid(now), px = Math.hypot((a[0] - b[0]) * this._ww, (a[1] - b[1]) * this._wh) * this._z;
    if (px > Math.max(r.width, r.height) * 0.4 && performance.now() - (this._jumpAt || -1e9) > 2000) {
      this._jumpAt = performance.now();
      this._note("view jump", { from: { z: +L.z.toFixed(3), tx: Math.round(L.tx), ty: Math.round(L.ty) }, to: this._view(), px: Math.round(px), gesture: this._gesture || null });
    }
  }

  _log(kind, data) { // one warning line in Home Assistant's log, a few a page load
    if (logged >= LOG_MAX) return;
    logged++;
    const r = this._stage?.getBoundingClientRect() || {};
    const stack = (new Error().stack || "").split("\n").slice(3, 9).map((l) => l.trim().replace(/https?:\/\/[^ )]*\//g, "")).join(" < ");
    const msg = `house-map-card ${VERSION} ${kind}: ${JSON.stringify({ ...data, stage: [Math.round(r.width || 0), Math.round(r.height || 0)], world: [Math.round(this._ww || 0), Math.round(this._wh || 0)], path: stack, ua: navigator.userAgent.slice(0, 140), touches: (this._touches || []).slice(-16) })}`;
    console.warn(msg);
    try { this._hass?.callService("system_log", "write", { message: msg, level: "warning", logger: "house_map_card" })?.catch?.(() => {}); } catch {}
  }

  _note(kind, data) { this._log(kind, data); } // a view change worth knowing about

  _pinchLog(p) { // a pinch whose last moments moved the view far and were undone: is 70 ms enough?
    const z = this._z, under = p.mid ? [+((p.mid[0] - this._tx) / z - p.u).toFixed(1), +((p.mid[1] - this._ty) / z - p.v).toFixed(1)] : null; // 0,0 = held under the fingers
    if (p.undo && (Math.abs(p.undo.z - 1) > 0.15 || Math.abs(p.undo.dx) + Math.abs(p.undo.dy) > 60)) this._log("pinch", { from: p.from, to: { ...this._view(), mid: p.mid }, moves: p.n, undone: p.undo || null, drift: under });
  }

  _wire() {
    const R = this.shadowRoot, st = this._stage;
    const tog = (el, fn) => { el.addEventListener("click", fn); el.addEventListener("keydown", (e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), fn())); };
    R.querySelectorAll(".chip[data-g]").forEach((c) => tog(c, () => {
      const g = c.dataset.g;
      this._shown.has(g) ? this._shown.delete(g) : this._shown.add(g);
      if (g === "energy" && this._shown.has(g) && this._map.closed && !this._closedOn) this._setClosed(true);
      this._save("groups", [...this._shown]); this._chips(); this._update();
    }));
    tog(R.querySelector(".chip[data-drawer]"), () => {
      this._drawer = !this._drawer; this._save("drawer", this._drawer); this._chips();
      R.querySelector(".drawer").classList.toggle("on", this._drawer);
    });
    R.querySelectorAll(".zoom button").forEach((b) => b.addEventListener("click", (e) => {
      e.stopPropagation();
      const r = st.getBoundingClientRect();
      if (b.dataset.roof !== undefined) return this._setClosed(!this._closedOn);
      if (b.dataset.replay !== undefined) return this._rp?.on ? this._replayStop() : this._replayStart();
      if (b.dataset.storey) { const off = this._lift === b.dataset.storey; this._lift = off ? null : b.dataset.storey; this._liftBy = off ? "off" : "button"; return this._update(); }
      if (b.dataset.view) return this._show(this._map.views[+b.dataset.view].box);
      if (b.dataset.z === "reset") { this._world.style.transition = "transform .45s ease"; this._home(); this._meant = true; this._apply(); setTimeout(() => (this._world.style.transition = ""), 500); }
      else this._zoomAt(this._z * (b.dataset.z === "in" ? 1.6 : 1 / 1.6), r.width / 2, r.height / 2);
    }));
    R.querySelector(".zoom").addEventListener("pointerdown", (e) => e.stopPropagation());
    this._sheet.addEventListener("click", (e) => this._sheetClick(e));
    const rpBar = R.querySelector(".rp");
    ["pointerdown", "wheel"].forEach((ev) => rpBar.addEventListener(ev, (e) => e.stopPropagation()));
    rpBar.addEventListener("click", (e) => {
      const b = e.target.closest("button"), rp = this._rp; if (!b) return;
      if (b.dataset.rp === "exit") return this._replayStop();
      if (!rp) return;
      if (b.dataset.rp === "play") { if (rp.t >= rp.end) rp.t = rp.start; rp.play = !rp.play; }
      if (b.dataset.rp === "speed") rp.speed = rp.speed === 60 ? 600 : rp.speed === 600 ? 3600 : 60;
      this._rpShow();
    });
    rpBar.querySelector("input").addEventListener("input", (e) => {
      const rp = this._rp; if (!rp) return;
      rp.play = false; rp.t = rp.start + ((rp.end - rp.start) * +e.target.value) / 1000; this._rpShow();
    });
    st.addEventListener("wheel", (e) => {
      if (!e.ctrlKey && this._z === 1 && e.deltaY > 0) return; // let the page scroll past
      e.preventDefault();
      const r = st.getBoundingClientRect();
      this._gesture = "wheel";
      this._zoomAt(this._z * Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015)), e.clientX - r.left, e.clientY - r.top);
      this._gesture = null;
    }, { passive: false });

    const pts = new Map();
    let moved = 0, start = null, pinch = null, lastTap = { t: 0, x: 0, y: 0 };
    st.addEventListener("pointerdown", (e) => {
      // the first finger of a new touch: any finger still listed lifted without the card hearing of it (the browser took the gesture,
      // or the finger left the card), and pinching against where it was last seen throws the view into a corner
      if (e.isPrimary && pts.size) { pts.clear(); pinch = null; start = null; }
      this._trace("down", e, pts.size);
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      try { st.setPointerCapture(e.pointerId); } catch {}
      if (pts.size === 1) {
        moved = 0; start = { x: e.clientX, y: e.clientY, tx: this._tx, ty: this._ty, mk: e.target.closest?.(".mk") };
        if (this._edit) { const i = this._headAt(e.clientX, e.clientY); if (i >= 0) { start.head = i; this._edit.i = i; this._sheetStatus(); this._kick(); } }
      }
      if (pts.size === 2) {
        // a first finger that already moved is now half of a pinch, not a scroll: put back what it scrolled
        if (start?.axis === "page" && start.top0 !== undefined) this._scroller().scrollTop = start.top0;
        if (start) start.axis = "pinch";
        const [a, b] = [...pts.values()], r = st.getBoundingClientRect(), mx = (a.x + b.x) / 2 - r.left, my = (a.y + b.y) / 2 - r.top;
        // the spot of the picture between the fingers when they land (in unzoomed picture px) stays between them for the whole pinch
        pinch = { d: Math.hypot(a.x - b.x, a.y - b.y) || 1, z: this._z, u: (mx - this._tx) / this._z, v: (my - this._ty) / this._z, n: 0,
          hist: [{ t: performance.now(), z: this._z, tx: this._tx, ty: this._ty }], from: { ...this._view(), mid: [Math.round(mx), Math.round(my)] } };
        moved = 99;
      }
    });
    st.addEventListener("pointermove", (e) => {
      if (!pts.has(e.pointerId)) return;
      pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
      const r = st.getBoundingClientRect();
      if (pts.size === 2 && pinch) {
        const [a, b] = [...pts.values()];
        this._trace("pinch", e, 2, Math.hypot(a.x - b.x, a.y - b.y) / pinch.d);
        const z = Math.min(6, Math.max(1, pinch.z * Math.hypot(a.x - b.x, a.y - b.y) / pinch.d)), mx = (a.x + b.x) / 2 - r.left, my = (a.y + b.y) / 2 - r.top;
        this._gesture = "pinch"; this._z = z; this._tx = mx - pinch.u * z; this._ty = my - pinch.v * z; this._apply(); this._gesture = null;
        pinch.n++; pinch.mid = [Math.round(mx), Math.round(my)];
        pinch.hist.push({ t: performance.now(), z: this._z, tx: this._tx, ty: this._ty }); if (pinch.hist.length > 30) pinch.hist.shift();
        return;
      }
      if (!start || pts.size > 2) return;
      const dx = e.clientX - start.x, dy = e.clientY - start.y;
      moved = Math.max(moved, Math.hypot(dx, dy));
      if (start.head !== undefined && moved > 4) {
        const a = this._byId[this._edit.sid], h = this._heads(a)[start.head], wr = this._world.getBoundingClientRect();
        h.x = +((e.clientX - wr.left) / wr.width).toFixed(4); h.y = +((e.clientY - wr.top) / wr.height).toFixed(4);
        this._kick(); return;
      }
      const big = this._ww * this._z > r.width + 1 || this._wh * this._z > r.height + 1;
      const fitsTall = this._wh * this._z <= r.height + 1;
      // with the picture fitting top to bottom, a mostly up/down swipe of one finger scrolls the page, as it did when the browser had it
      if (moved > 8 && fitsTall && e.pointerType !== "mouse" && pts.size === 1 && start.axis !== "pinch") {
        start.axis ??= Math.abs(dy) > Math.abs(dx) ? "page" : "map";
        if (start.axis === "page") { this._scrollPage(start, e.clientY); return; }
      }
      if (moved > 8 && big) {
        const was = { tx: this._tx, ty: this._ty };
        st.classList.add("drag"); this._gesture = "drag"; this._tx = start.tx + dx; this._ty = start.ty + dy; this._apply(); this._gesture = null;
        if (Math.abs(this._tx - was.tx) + Math.abs(this._ty - was.ty) > 1) this._trace("drag", e, pts.size);
      }
    });
    const end = (e) => {
      if (!pts.has(e.pointerId)) return;
      this._trace(e.type, e, pts.size);
      pts.delete(e.pointerId);
      if (pts.size < 2 && pinch) {
        // fingers coming off the glass are reported moving, often far, in their last moments: that is not part of the pinch,
        // so the view goes back to where it was just before the fingers began to lift
        const t = performance.now() - 70, h = pinch.hist, keep = [...h].reverse().find((x) => x.t <= t) || h[0];
        if (keep !== h[h.length - 1]) {
          pinch.undo = { z: +(this._z / keep.z).toFixed(2), dx: Math.round(this._tx - keep.tx), dy: Math.round(this._ty - keep.ty) };
          this._z = keep.z; this._tx = keep.tx; this._ty = keep.ty; this._meant = true; this._apply();
        }
        this._pinchLog(pinch); pinch = null;
      }
      if (pts.size === 1 && start) { // a pinch ended with one finger still down: drag on from here, not from where the pinch began
        const [p] = [...pts.values()]; start = { x: p.x, y: p.y, tx: this._tx, ty: this._ty, axis: "pinch" }; moved = 99;
      }
      if (pts.size === 0) {
        st.classList.remove("drag");
        if (start && start.head !== undefined) { if (moved > 4) this._headsChanged(this._byId[this._edit.sid]); start = null; return; }
        if (start && moved <= 8 && e.type === "pointerup") {
          const now = Date.now(), near = Math.hypot(e.clientX - lastTap.x, e.clientY - lastTap.y) < 30;
          if (now - lastTap.t < 320 && near && !start.mk) { const r = st.getBoundingClientRect(); this._meant = true; this._zoomAt(this._z * 2, e.clientX - r.left, e.clientY - r.top); lastTap = { t: 0, x: 0, y: 0 }; }
          else { lastTap = { t: now, x: e.clientX, y: e.clientY }; this._tap(e.clientX, e.clientY, start.mk); }
        }
        if (start?.axis === "page") this._fling(start);
        start = null;
      }
    };
    st.addEventListener("pointerup", end);
    st.addEventListener("pointercancel", end);
    st.addEventListener("lostpointercapture", end);
    new ResizeObserver(() => this._apply()).observe(st);
  }

  /* ------------------------------------------------------------ temperatures, hints, movement trail */
  _extras() {
    const m = this._map, R = this.shadowRoot, now = this._now();
    const hot = this._shown.has("climate") && !this._rp?.on;
    (m.heat || []).forEach((h, i) => {
      const t = parseFloat(this._hass.states[h.entity]?.attributes?.current_temperature);
      const ok = hot && Number.isFinite(t);
      const div = R.querySelector(`[data-heat="${i}"]`), tl = R.querySelector(`[data-tl="${i}"]`);
      if (ok) {
        const stops = [[16, [59, 130, 246]], [20, [34, 197, 94]], [24, [234, 179, 8]], [28, [249, 115, 22]], [32, [239, 68, 68]]];
        let c = stops[0][1];
        for (let k = 1; k < stops.length; k++) if (t >= stops[k - 1][0]) { const [a, ca] = stops[k - 1], [b, cb] = stops[k], q = Math.min(1, (t - a) / (b - a)); c = ca.map((v, j) => Math.round(v + (cb[j] - v) * q)); }
        div.style.background = `rgb(${c.join(",")})`; tl.textContent = `${t.toFixed(1)}°`;
      }
      div.classList.toggle("on", ok); tl.classList.toggle("on", ok);
    });
    (m.hints || []).forEach((h, i) => {
      const el = R.querySelector(`[data-hp="${i}"]`);
      const on = h.devices.filter(([e]) => { const s = this._st(e); return s && !["off", "unavailable", "unknown", "idle", "standby", "paused"].includes(s); });
      // when the room last saw movement; a source that never reported in a day proves nothing
      let last = 0, alive = false;
      for (const e of h.motion) {
        const st = this._hass.states[e]; if (!st) continue;
        if (this._st(e) === "on") { last = now; alive = true; }
        const lc = Math.max(this._lastOn(e), Date.parse(st.last_changed) || 0);
        if (now - lc < 864e5) alive = true;
        last = Math.max(last, lc);
      }
      const quiet = (now - last) / 60000, show = !this._rp?.on && on.length && alive && quiet >= 90;
      if (show) el.textContent = `${on.map((d) => d[1]).join(", ")} on · no movement for ${quiet >= 120 ? Math.round(quiet / 60) + " h" : Math.round(quiet) + " min"}`;
      el.classList.toggle("on", !!show);
      el.onclick = () => this._open(this._byId[h.room]);
    });
    // trail: zones that triggered in the last few minutes fade out
    const trailOn = this._shown.has("movement");
    for (const t of m.trail || []) {
      if (!t.area) continue;
      const img = R.querySelector(`[data-tint="${CSS.escape(t.area)}"]`); if (!img) continue;
      const age = (now - this._lastOn(t.entity)) / 60000, live = this._st(t.entity) === "on";
      if (trailOn && !live && age < TRAIL_MIN) { img.classList.add("trail"); img.style.opacity = (0.75 * (1 - age / TRAIL_MIN)).toFixed(2); }
      else if (img.classList.contains("trail")) { img.classList.remove("trail"); img.style.opacity = ""; }
    }
    if (trailOn && !this._trailT) this._trailT = setInterval(() => this._update(), 5000);
    if (!trailOn && this._trailT) { clearInterval(this._trailT); this._trailT = null; }
  }

  _drawTrail(c, d, dt) { // people seen by cameras: a ring that fades over the trail time
    if (!this._shown.has("movement")) return;
    const now = this._now(), z = this._z, tx = this._tx * d, ty = this._ty * d, WW = this._ww * d, WH = this._wh * d;
    for (const t of this._map.trail || []) {
      if (!t.at) continue;
      const live = this._st(t.entity) === "on", age = live ? 0 : (now - this._lastOn(t.entity)) / 60000;
      if (!live && age >= TRAIL_MIN) continue;
      const a = live ? 0.9 : 0.8 * (1 - age / TRAIL_MIN), x = tx + t.at[0] * WW * z, y = ty + t.at[1] * WH * z;
      const r = (14 + 8 * Math.sin(this._fx.t * 3)) * d;
      c.strokeStyle = `rgba(255,92,92,${a})`; c.lineWidth = 2.5 * d; c.beginPath(); c.ellipse(x, y, r, r * 0.6, 0, 0, 6.29); c.stroke();
    }
  }

  /* ------------------------------------------------------------ replay of the last day */
  async _replayStart() {
    const ents = this._map.replay || [];
    const end = Date.now(), start = end - 864e5;
    this._close();
    const bar = this.shadowRoot.querySelector(".rp"), lbl = bar.querySelector(".rpt");
    bar.classList.add("on"); lbl.textContent = "Loading the last day…";
    try {
      const r = await this._hass.callWS({ type: "history/history_during_period", start_time: new Date(start).toISOString(), end_time: new Date(end).toISOString(),
        entity_ids: ents, minimal_response: true, no_attributes: true, significant_changes_only: false });
      const data = {};
      for (const [e, list] of Object.entries(r || {})) data[e] = list.map((p) => ({ t: (p.lu ?? p.lc ?? Date.parse(p.last_changed) / 1000) * 1000, s: p.s ?? p.state })).sort((a, b) => a.t - b.t);
      this._rp = { on: true, start, end, t: start, data, play: true, speed: 600 };
    } catch (e) { lbl.textContent = "Couldn't load history"; setTimeout(() => this._replayStop(), 2500); return; }
    this._stage.classList.add("replay");
    bar.querySelector("input").value = 0;
    this._rpTick();
  }

  _rpTick() {
    clearInterval(this._rpT);
    this._rpT = setInterval(() => {
      const rp = this._rp; if (!rp?.on) return clearInterval(this._rpT);
      if (rp.play) { rp.t = Math.min(rp.end, rp.t + rp.speed * 100); if (rp.t >= rp.end) rp.play = false; }
      this._rpShow();
    }, 100);
    this._rpShow();
  }

  _rpShow() {
    const rp = this._rp, R = this.shadowRoot, bar = R.querySelector(".rp");
    const when = new Date(rp.t), today = new Date().toDateString() === when.toDateString();
    const label = `${today ? "Today" : "Yesterday"} ${when.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
    bar.querySelector(".rpt").textContent = label;
    R.querySelector(".rpb").textContent = `Replay · ${label} · controls are off`;
    bar.querySelector("input").value = Math.round(((rp.t - rp.start) / (rp.end - rp.start)) * 1000);
    bar.querySelector('[data-rp="play"]').textContent = rp.play ? "❚❚" : "▶";
    bar.querySelector('[data-rp="speed"]').textContent = rp.speed >= 3600 ? "×3600" : rp.speed >= 600 ? "×600" : "×60";
    this._update();
  }

  _replayStop() {
    clearInterval(this._rpT); this._rp = null;
    this._stage.classList.remove("replay");
    this.shadowRoot.querySelector(".rp").classList.remove("on");
    this._update();
  }

  /* ------------------------------------------------------------ solar, battery, grid */
  _num(e) { const v = parseFloat(this._st(e)); return Number.isFinite(v) ? v : 0; }

  _energy() {
    const E = this._map.energy, R = this.shadowRoot;
    if (!E) return;
    const en = E.entities, pv = this._num(en.pv), soc = this._num(en.soc), batt = this._num(en.battery), load = this._num(en.load), grid = this._num(en.grid);
    this._en = { pv, soc, batt, load, grid };
    const show = this._shown.has("energy");
    const sol = R.querySelector(".solar");
    if (sol) { sol.classList.toggle("on", show); sol.style.filter = `brightness(${(1 - 0.55 * (parseFloat(R.querySelector(".night").style.opacity) || 0)).toFixed(2)})`; }
    const gl = R.querySelector(".glint");
    if (gl) gl.style.opacity = show && this._st("sun.sun") !== "below_horizon" ? Math.min(1, pv / (E.peak || 6000)).toFixed(2) : 0;
    const kw = (w) => (Math.abs(w) >= 1000 ? (w / 1000).toFixed(1) + " kW" : Math.round(w) + " W");
    const pill = R.querySelector(".en");
    const html = `<ha-icon icon="mdi:solar-power-variant"></ha-icon><span>${kw(pv)}</span><ha-icon icon="mdi:battery${soc >= 95 ? "" : "-" + Math.max(10, Math.round(soc / 10) * 10)}"></ha-icon><span>${Math.round(soc)}%</span>`;
    // mike-keep: ts-html-sink kw() and Math.round() turn every value into a number first
    if (pill.dataset.h !== html) { pill.innerHTML = html; pill.dataset.h = html; }
    pill.hidden = false;
    pill.onclick = () => this._open(this._byId["energy:system"]);
  }

  _drawEnergy(c, d, Wc, Hc, dt) {
    const E = this._map.energy, f = this._fx;
    if (!E || !this._shown.has("energy") || !this._en) return;
    const z = this._z, tx = this._tx * d, ty = this._ty * d;
    const WW = this._ww * d, WH = this._wh * d;
    const P = ([u, v]) => [tx + u * WW * z, ty + v * WH * z];
    const { pv, batt, load, grid } = this._en;
    const flows = [ // path, watts, colour; a negative watts runs the path backwards
      [E.paths?.pv, pv, "255,196,60"],
      [E.paths?.house, load, "90,160,255"],   // Using: blue, as on every page
      [E.paths?.grid, grid, "200,205,210"],   // Grid: grey
    ];
    f.en = f.en || {};
    flows.forEach(([path, w, col], k) => {
      if (!path || path.length < 2) return;
      const pts = path.map(P), segs = [];
      let L = 0; for (let i = 1; i < pts.length; i++) { const l = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]); segs.push(l); L += l; }
      c.strokeStyle = `rgba(${col},${Math.abs(w) > 20 ? 0.35 : 0.12})`; c.lineWidth = 2 * d; c.setLineDash([4 * d, 5 * d]);
      c.beginPath(); pts.forEach(([x, y], i) => (i ? c.lineTo(x, y) : c.moveTo(x, y))); c.stroke(); c.setLineDash([]);
      if (Math.abs(w) < 20) return;
      const speed = (40 + Math.min(1, Math.abs(w) / 5000) * 160) * d * Math.sign(w), n = 3 + Math.round(Math.min(1, Math.abs(w) / 5000) * 9);
      f.en[k] = ((f.en[k] || 0) + speed * dt + L) % L;
      for (let j = 0; j < n; j++) {
        let at = (f.en[k] + (j * L) / n) % L, i = 0;
        while (i < segs.length - 1 && at > segs[i]) { at -= segs[i]; i++; }
        const q = segs[i] ? at / segs[i] : 0, x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * q, y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * q;
        const g = c.createRadialGradient(x, y, 0, x, y, 6 * d); g.addColorStop(0, `rgba(${col},1)`); g.addColorStop(1, `rgba(${col},0)`);
        c.fillStyle = g; c.beginPath(); c.arc(x, y, 6 * d, 0, 6.29); c.fill();
      }
    });
    // battery ring at the inverter, in the main view and in the garage drawing
    for (const at of this._isClosed() ? [E.inverter] : [E.inverter, E.inverter_inset]) {
      if (!at) continue;
      const [x, y] = P(at), r = 13 * d, soc = this._en.soc / 100;
      c.lineWidth = 4 * d; c.strokeStyle = "rgba(0,0,0,.55)"; c.beginPath(); c.arc(x, y, r, 0, 6.29); c.stroke();
      c.strokeStyle = soc > 0.5 ? "#4cd964" : soc > 0.2 ? "#ffcc33" : "#ff5c5c";
      c.beginPath(); c.arc(x, y, r, -Math.PI / 2, -Math.PI / 2 + soc * 6.283); c.stroke();
      const pulse = Math.abs(batt) > 50 ? 0.5 + 0.5 * Math.sin(f.t * 4) : 0;
      if (pulse) { c.strokeStyle = `rgba(${batt < 0 ? "76,217,100" : "255,140,70"},${0.5 * pulse})`; c.lineWidth = 2 * d; c.beginPath(); c.arc(x, y, r + 5 * d, 0, 6.29); c.stroke(); }
    }
  }

  /* ------------------------------------------------------------ weather & effects */
  _wxEntity() {
    const want = [this._config.weather, "weather.forecast_home", "weather.home"].filter(Boolean);
    for (const e of want) { const s = this._hass.states[e]; if (s && s.state !== "unavailable" && s.state !== "unknown") return s; }
    return null;
  }

  _weather() {
    const pill = this.shadowRoot.querySelector(".wx");
    const demo = (location.hash.match(/wx=([a-z-]+)/) || [])[1];
    const w = this._wxEntity();
    const cond = demo || w?.state || null;
    const at = w?.attributes || {};
    const unit = at.wind_speed_unit || "km/h";
    let wind = Number(at.wind_speed) || 0;
    if (unit === "m/s") wind *= 3.6; else if (unit === "mph") wind *= 1.609; else if (unit === "kn") wind *= 1.852;
    if (demo) wind = /wind|pouring|lightning/.test(demo) ? 38 : 14;
    const bearing = demo ? 300 : Number(at.wind_bearing) || 0; // direction it blows FROM
    const night = this._st("sun.sun") === "below_horizon";
    this._fx.state = { cond, wind, bearing, night };
    if (!cond) { pill.hidden = true; return; }
    const icons = { "clear-night": "mdi:weather-night", cloudy: "mdi:weather-cloudy", fog: "mdi:weather-fog", hail: "mdi:weather-hail",
      lightning: "mdi:weather-lightning", "lightning-rainy": "mdi:weather-lightning-rainy", partlycloudy: night ? "mdi:weather-night-partly-cloudy" : "mdi:weather-partly-cloudy",
      pouring: "mdi:weather-pouring", rainy: "mdi:weather-rainy", snowy: "mdi:weather-snowy", "snowy-rainy": "mdi:weather-snowy-rainy",
      sunny: "mdi:weather-sunny", windy: "mdi:weather-windy", "windy-variant": "mdi:weather-windy-variant", exceptional: "mdi:alert-circle-outline" };
    const t = at.temperature !== undefined ? `${Math.round(at.temperature)}${at.temperature_unit || "°"}` : "";
    const html = `<ha-icon icon="${icons[cond] || "mdi:weather-partly-cloudy"}"></ha-icon><span>${esc(t)}</span>` +
      (wind ? `<span class="arrow" style="transform:rotate(${(bearing + 180 - (this._map.looks ?? 0) + 720) % 360}deg)">↑</span><span>${Math.round(wind)} km/h</span>` : "") +
      (demo ? `<span>(preview)</span>` : "");
    // mike-keep: ts-html-sink the temperature goes through esc(), the wind is rounded to a number, the icon is looked up in the list above
    if (pill.dataset.h !== html) { pill.innerHTML = html; pill.dataset.h = html; }
    pill.hidden = false;
    pill.onclick = () => w && this._moreInfo(w.entity_id);
  }

  _fxInit() {
    const cv = this.shadowRoot.querySelector(".fx");
    this._fx = { cv, ctx: cv.getContext("2d"), drops: [], clouds: [], streaks: [], stars: [], spray: [], flash: 0, t: 0, state: {} };
    this._reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const size = () => { const r = this._stage.getBoundingClientRect(), d = Math.min(2, devicePixelRatio || 1); cv.width = r.width * d; cv.height = r.height * d; this._fx.d = d; };
    new ResizeObserver(size).observe(this._stage); size();
    this._visible = true;
    new IntersectionObserver((en) => { this._visible = en[0].isIntersecting; if (this._visible) this._loop(); }).observe(this._stage);
    document.addEventListener("visibilitychange", () => !document.hidden && this._loop());
    for (let i = 0; i < 70; i++) this._fx.stars.push({ x: Math.random(), y: Math.random() * 0.35, p: Math.random() * 6.28, r: Math.random() * 1.2 + 0.4 });
    this._houseFx();
    this._loop();
  }

  async _houseFx() { // the house under its own sun, clouds, rain and wind: house-fx.js mixes the weather pictures, when the map says there are any
    if (this._reduced || !this._map.fx || this._config.weather_fx === false) return;
    try {
      if (!window.HouseFx) {
        await new Promise((ok, no) => {
          const sc = document.createElement("script");
          sc.src = `${this._map.base}house-fx.js${this._map.v}`; sc.onload = ok; sc.onerror = no;
          document.head.appendChild(sc);
        });
      }
      this._hfx = (await window.HouseFx.init({ base: this._map.base, v: (this._map.v || "").replace(/^\?v=/, ""), world: this._world, stage: this._stage })) === true;
    } catch (e) { console.warn("house-map-card: house-fx unavailable", e); this._hfx = false; }
  }

  _fxState(dt, d) { // what the weather mixer needs to know this frame
    const w = this._wxEntity(), at = w?.attributes || {}, demo = (location.hash.match(/wx=([a-z-]+)/) || [])[1];
    const kmh = (v, unit) => { v = Number(v) || 0; return unit === "m/s" ? v * 3.6 : unit === "mph" ? v * 1.609 : unit === "kn" ? v * 1.852 : v; };
    const unit = at.wind_speed_unit || "km/h", rp = this._rp?.on, sun = this._hass.states["sun.sun"]?.attributes || {}, lamps = {};
    for (const g of [...this._map.glows, ...(this._map.storeys || []).flatMap((s) => s.glows)]) {
      const zone = g.img.split("/").pop().replace(/^light_/, "").replace(/\.webp$/, ""), st = this._hass.states[g.entity], b = st?.attributes?.brightness;
      lamps[zone] = Math.max(lamps[zone] || 0, this._st(g.entity) === "on" ? (rp || b == null ? 1 : b / 255) : 0);
    }
    const reveal = {};
    for (const s of this._map.storeys || []) reveal[s.id] = s.id === this._lift ? 1 : 0;
    return {
      t: this._fx.t, dt, d, view: { tx: this._tx, ty: this._ty, z: this._z, ww: this._ww, wh: this._wh },
      closed: this._isClosed() ? 1 : 0, reveal, night: parseFloat(this.shadowRoot.querySelector(".night")?.style.opacity) || 0, lamps,
      weather: {
        cond: demo || w?.state || "", wind_kmh: demo ? 30 : kmh(at.wind_speed, unit), gust_kmh: kmh(at.wind_gust_speed, unit), bearing_from: Number(at.wind_bearing) || 0,
        cloud_pct: Number(at.cloud_coverage) || undefined, visibility_km: Number(at.visibility) || undefined, humidity: Number(at.humidity) || null, temp: Number(at.temperature) || null,
      },
      ...(rp ? { when: new Date(this._rp.t) } : { sun: { elevation: sun.elevation, azimuth: sun.azimuth } }),
    };
  }

  _loop() {
    if (this._raf) return;
    const step = (now) => {
      this._raf = null;
      if (!this.isConnected || !this._visible || document.hidden) return;
      this._draw(now);
      if (!this._reduced) this._raf = requestAnimationFrame(step);
    };
    this._raf = requestAnimationFrame(step);
  }

  _draw(now) {
    const f = this._fx, c = f.ctx, d = f.d, Wc = f.cv.width, Hc = f.cv.height;
    const dt = Math.min(0.05, (now - (f.last || now)) / 1000); f.last = now; f.t += dt;
    if (!this._ww || !this._wh || !Wc || !Hc) return;
    const { cond = "", wind = 0, bearing = 0, night } = f.state;
    c.clearRect(0, 0, Wc, Hc);
    // the house's own sky, sun, rain and lamps when its weather pictures are there; otherwise the simpler weather below
    let fxOn = false;
    if (this._hfx && window.HouseFx) { try { fxOn = window.HouseFx.frame(null, this._fxState(dt, d)) === true; } catch (e) { console.warn("house-fx", e); this._hfx = false; } }
    if (fxOn !== this._fxOn) { this._fxOn = fxOn; this._world.classList.toggle("hfx", fxOn); }
    // the wind over the screen: up is the way the camera looks, a compass bearing in the map; the wind blows towards bearing + 180
    const rad = ((bearing + 180 - (this._map.looks ?? 0)) * Math.PI) / 180, ws = Math.min(1.5, wind / 30);
    const wx = Math.sin(rad) * ws, wy = -Math.cos(rad) * ws * 0.5;

    if (!fxOn) {
    // stars on clear nights, in the sky above the house
    if (night && /clear|sunny|partly|^$/.test(cond)) {
      for (const s of f.stars) {
        const a = 0.35 + 0.35 * Math.sin(f.t * 1.7 + s.p);
        c.fillStyle = `rgba(255,255,240,${a})`; c.beginPath(); c.arc(s.x * Wc, s.y * Hc, s.r * d, 0, 6.29); c.fill();
      }
    }
    // cloud shadows drifting with the wind
    const nClouds = { partlycloudy: 3, cloudy: 7, rainy: 7, pouring: 9, "lightning-rainy": 9, lightning: 8, fog: 0, snowy: 6, "snowy-rainy": 7, windy: 3, "windy-variant": 5 }[cond] || 0;
    while (f.clouds.length < nClouds) f.clouds.push({ x: Math.random() * 1.4 - 0.2, y: Math.random() * 0.9, r: 0.12 + Math.random() * 0.16, s: 0.6 + Math.random() * 0.8 });
    f.clouds.length = Math.min(f.clouds.length, nClouds);
    for (const k of f.clouds) {
      k.x += (wx || 0.15) * 0.012 * k.s * dt; k.y += wy * 0.012 * k.s * dt;
      if (k.x > 1.35) k.x = -0.35; if (k.x < -0.35) k.x = 1.35; if (k.y > 1.2) k.y = -0.2; if (k.y < -0.2) k.y = 1.2;
      const g = c.createRadialGradient(k.x * Wc, k.y * Hc, 0, k.x * Wc, k.y * Hc, k.r * Wc);
      g.addColorStop(0, `rgba(10,16,24,${cond === "partlycloudy" ? 0.16 : 0.24})`); g.addColorStop(1, "rgba(10,16,24,0)");
      c.fillStyle = g; c.beginPath(); c.ellipse(k.x * Wc, k.y * Hc, k.r * Wc, k.r * Wc * 0.55, 0, 0, 6.29); c.fill();
    }
    // fog
    if (cond === "fog") {
      const g = c.createLinearGradient(0, 0, 0, Hc);
      g.addColorStop(0, "rgba(210,220,228,.42)"); g.addColorStop(1, "rgba(210,220,228,.18)");
      c.fillStyle = g; c.fillRect(0, 0, Wc, Hc);
    }
    // rain and snow
    const nDrops = { rainy: 160, "lightning-rainy": 260, pouring: 420, hail: 200, snowy: 160, "snowy-rainy": 220 }[cond] || 0;
    const snow = /snow/.test(cond);
    while (f.drops.length < nDrops) f.drops.push({ x: Math.random(), y: Math.random(), v: 0.7 + Math.random() * 0.6 });
    f.drops.length = Math.min(f.drops.length, nDrops);
    if (nDrops) {
      c.strokeStyle = snow ? "rgba(255,255,255,.8)" : "rgba(190,215,235,.45)"; c.lineWidth = d * (snow ? 2 : 1); c.beginPath();
      for (const p of f.drops) {
        const vy = snow ? 0.12 : 1.1, vx = wx * (snow ? 0.25 : 0.45);
        p.y += vy * p.v * dt; p.x += vx * p.v * dt + (snow ? Math.sin(f.t + p.v * 9) * 0.0006 : 0);
        if (p.y > 1) { p.y = -0.02; p.x = Math.random() * 1.2 - 0.1; } if (p.x > 1.05) p.x = -0.05; if (p.x < -0.05) p.x = 1.05;
        const X = p.x * Wc, Y = p.y * Hc;
        if (snow) { c.moveTo(X, Y); c.arc(X, Y, d * 1.4, 0, 6.29); }
        else { c.moveTo(X, Y); c.lineTo(X - vx * 0.018 * Wc, Y - vy * 0.018 * Hc); }
      }
      snow ? (c.fillStyle = "rgba(255,255,255,.8)", c.fill()) : c.stroke();
    }
    // lightning flashes
    if (/lightning/.test(cond)) {
      if (f.flash <= 0 && Math.random() < dt * 0.12) f.flash = 0.35;
      if (f.flash > 0) { c.fillStyle = `rgba(235,240,255,${Math.min(0.55, f.flash * 1.6)})`; c.fillRect(0, 0, Wc, Hc); f.flash -= dt; }
    }
    // wind streaks
    const nStreaks = wind > 12 ? Math.min(40, Math.round(wind / 1.5)) : 0;
    while (f.streaks.length < nStreaks) f.streaks.push({ x: Math.random(), y: Math.random(), l: 0.03 + Math.random() * 0.05, a: Math.random() });
    f.streaks.length = Math.min(f.streaks.length, nStreaks);
    if (nStreaks) {
      c.lineWidth = d; c.lineCap = "round";
      for (const s of f.streaks) {
        s.x += wx * 0.35 * dt; s.y += wy * 0.35 * dt; s.a += dt * 0.6;
        if (s.a > 1 || s.x > 1.1 || s.x < -0.1 || s.y > 1.1 || s.y < -0.1) { s.x = Math.random(); s.y = Math.random(); s.a = 0; }
        const alpha = Math.sin(s.a * Math.PI) * 0.35;
        c.strokeStyle = `rgba(255,255,255,${alpha})`; c.beginPath();
        c.moveTo(s.x * Wc, s.y * Hc); c.lineTo((s.x - wx * s.l) * Wc, (s.y - wy * s.l) * Hc); c.stroke();
      }
    }
    }
    this._drawEnergy(c, d, Wc, Hc, dt);
    this._drawTrail(c, d, dt);
    // sprinklers: heads placed by hand (arc, direction, reach); a sweeping jet and falling drops while watering
    const z = this._z, tx = this._tx * d, ty = this._ty * d, W = this._map.image.w;
    const WW = this._ww * d, WH = this._wh * d;
    const sx = (u) => tx + u * WW * z, sy = (v) => ty + v * WH * z, px = WW * z / W; // map px -> canvas px
    const showHeads = this._shown.has("water");
    for (const a of this._map.areas) {
      if (a.kind !== "station") continue;
      const on = this._areaState(a) === "watering";
      const HS = this._heads(a), editing = this._edit?.sid === a.id;
      if (editing) HS.forEach((h, i) => {
        const X = sx(h.x), Y = sy(h.y), rx = h.reach * px, ry = rx * 0.55, me = i === this._edit.i;
        c.fillStyle = me ? "rgba(255,176,32,.28)" : "rgba(91,182,255,.22)"; c.strokeStyle = me ? "#ffb020" : "rgba(140,205,255,.9)"; c.lineWidth = (me ? 2.5 : 1.5) * d;
        c.beginPath();
        if (h.arc >= 360) c.ellipse(X, Y, rx, ry, 0, 0, 6.29);
        else { const a0 = ((h.dir - h.arc / 2) * Math.PI) / 180, a1 = ((h.dir + h.arc / 2) * Math.PI) / 180; c.moveTo(X, Y); c.ellipse(X, Y, rx, ry, 0, a0, a1); c.closePath(); }
        c.fill(); c.stroke();
        c.fillStyle = me ? "#ffb020" : "#fff"; c.strokeStyle = "#000"; c.lineWidth = 1.5 * d;
        c.beginPath(); c.arc(X, Y, (me ? 7 : 5.5) * d, 0, 6.29); c.fill(); c.stroke();
      });
      if (HS.length) {
        HS.forEach((h, i) => {
          const X = sx(h.x), Y = sy(h.y);
          if (!editing && (showHeads || on)) { c.fillStyle = on ? "#bfe3ff" : "rgba(255,255,255,.75)"; c.beginPath(); c.arc(X, Y, 2.2 * d, 0, 6.29); c.fill(); }
          if (!on) return;
          const ph = i * 1.7 + a.id.length;
          const ang = h.arc >= 360 ? ((f.t * 22 + ph * 40) % 360) : h.dir + (h.arc / 2) * Math.sin(f.t * 0.32 + ph);
          const r = (ang * Math.PI) / 180, reach = h.reach * px;
          const ex = X + Math.cos(r) * reach, ey = Y + Math.sin(r) * reach * 0.55;
          const cxp = (X + ex) / 2, cyp = (Y + ey) / 2 - reach * 0.28;
          const g = c.createLinearGradient(X, Y, ex, ey);
          g.addColorStop(0, "rgba(200,232,255,.55)"); g.addColorStop(1, "rgba(200,232,255,0)");
          c.strokeStyle = g; c.lineWidth = 1.1 * d; c.beginPath(); c.moveTo(X, Y); c.quadraticCurveTo(cxp, cyp, ex, ey); c.stroke();
          if (Math.random() < 0.35) {
            const q = Math.random(), bx = (1 - q) * (1 - q) * X + 2 * (1 - q) * q * cxp + q * q * ex, by = (1 - q) * (1 - q) * Y + 2 * (1 - q) * q * cyp + q * q * ey;
            f.spray.push({ x: (bx - tx) / (WW * z), y: (by - ty) / (WH * z), vy: 0, t: 0, life: 0.8 + Math.random() * 0.6 });
          }
        });
      } else if (on && a.spray && a.spray.length && a.style === "drip") {
        // drip lines and little sprinklers: a few drops at a time, each leaving a small ring
        for (let k = 0; k < 2; k++) if (Math.random() < 0.5) {
          const [u, v] = a.spray[Math.floor(Math.random() * a.spray.length)];
          f.spray.push({ x: u + (Math.random() - 0.5) * 0.006, y: v + (Math.random() - 0.5) * 0.004, vy: 0, t: 0, life: 1.4, drip: true });
        }
      } else if (on && a.spray) {
        for (const [u, v] of a.spray) f.spray.push({ x: u + (Math.random() - 0.5) * 0.01, y: v - Math.random() * 0.006, vy: 0, t: 0, life: 0.6 });
      }
    }
    if (f.spray.length > 1400) f.spray.splice(0, f.spray.length - 1400);
    c.fillStyle = "rgba(180,220,255,.8)";
    const keep = [];
    for (const p of f.spray) {
      p.t += dt; if (p.t > p.life) continue; keep.push(p);
      const fade = 1 - p.t / p.life;
      if (p.drip) {
        const q = p.t / p.life, X = sx(p.x), Y = sy(p.y), rr = (1 + q * 5) * d * Math.sqrt(z);
        c.globalAlpha = fade * 0.9; c.strokeStyle = "rgba(170,215,255,.9)"; c.lineWidth = 0.8 * d;
        c.beginPath(); c.ellipse(X, Y, rr, rr * 0.55, 0, 0, 6.29); c.stroke();
        if (q < 0.25) { c.globalAlpha = 1 - q * 4; c.fillRect(X - 0.8 * d, Y - (0.25 - q) * 18 * d - 0.8 * d, 1.6 * d, 1.6 * d); }
        continue;
      }
      p.vy += 0.008 * dt; p.y += p.vy * dt;
      c.globalAlpha = fade; c.fillRect(sx(p.x), sy(p.y), 1.5 * d, 1.5 * d);
    }
    c.globalAlpha = 1; f.spray = keep;
  }

  _hits(u, v) {
    const out = [];
    for (const a of this._map.areas) {
      if (a.polys && a.polys.some((p) => inPoly(u, v, p))) out.push(a);
      else if (a.mask && this._grids?.[a.id]) {
        if (this._lift && a.storey === this._lift) continue;
        const g = (this._lift && this._grids[`${a.id}@${this._lift}`]) || this._grids[a.id], x = Math.floor(u * GRID_W), y = Math.floor(v * GRID_H);
        if (x >= 0 && y >= 0 && x < GRID_W && y < GRID_H && g[y * GRID_W + x] > 40) out.push(a);
      }
    }
    return out;
  }

  _tap(cx, cy, mkEl) {
    if (this._rp?.on) return; // replay: looking only, nothing is switched
    if (this._edit) {
      const a = this._byId[this._edit.sid], hs = this._heads(a), r = this._world.getBoundingClientRect();
      const u = (cx - r.left) / r.width, v = (cy - r.top) / r.height, W = this._map.image.w, H = this._map.image.h;
      const ed = this._edit, h = hs[ed.i];
      if (ed.aim && h) { h.dir = Math.round(((Math.atan2(((v - h.y) * H) / 0.55, (u - h.x) * W) * 180) / Math.PI + 360) % 360) % 360; if (h.arc >= 360) h.arc = 180; ed.aim = false; return this._headsChanged(a); }
      const i = this._headAt(cx, cy);
      if (i >= 0) { ed.i = i; this._sheetStatus(); return this._kick(); }
      if ((a.polys || []).some((p) => inPoly(u, v, p))) {
        hs.push({ x: +u.toFixed(4), y: +v.toFixed(4), arc: 180, dir: 0, reach: 120 }); ed.i = hs.length - 1; ed.aim = true;
        return this._headsChanged(a);
      }
      ed.i = -1; this._sheetStatus(); return this._kick();
    }
    if (mkEl) {
      const k = this._map.markers[+mkEl.dataset.mk];
      if (k.area) return this._open(this._byId[k.area]);
      if (k.tap === "toggle") return this._call("homeassistant", "toggle", {}, { entity_id: k.entity });
      if (k.cards) return this._open({ ...k, id: "mk:" + mkEl.dataset.mk });
      return this._moreInfo(k.entity);
    }
    const r = this._world.getBoundingClientRect();
    const u = (cx - r.left) / r.width, v = (cy - r.top) / r.height;
    const hits = this._hits(u, v);
    if (!hits.length) return this._sel && this._close();
    if (this._isClosed() && hits.some((a) => a.kind === "room" && !a.outside) && !hits.some((a) => a.kind === "station")) this._setClosed(false);
    // a shown group wins; otherwise rooms, then gardens, then alarm zones; then the smallest
    // indoor rooms first, then sprinkler ground, then outdoor areas (patio, lawns' surroundings), then alarm zones
    const rank = (a) => (this._shown.has(a.group) ? 0 : 10) + (a.group === "rooms" ? (a.outside ? 3 : 1) : ({ water: 2, alarm: 4 }[a.group] ?? 5));
    hits.sort((a, b) => rank(a) - rank(b) || (a.size || 1) - (b.size || 1));
    const rooms = hits.filter((a) => a.kind === "room");
    // everything under the finger: the best match, at most one room, and every station and alarm zone there
    this._open(hits[0], [...rooms.slice(0, 1), ...hits.filter((a) => a.kind !== "room")]);
  }
}

customElements.define("house-map-card", HouseMapCard);
window.customCards = window.customCards || [];
window.customCards.push({ type: "house-map-card", name: "House map", description: "Isometric house with live state, tappable areas and zoom" });
console.info(`%c house-map-card ${VERSION} `, "background:#ffb020;color:#1b1300;font-weight:700");
