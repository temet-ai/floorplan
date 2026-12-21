/* The house under its own sun, clouds, rain and wind, for the house map card (house-map-card.js).

   window.HouseFx = { init({ base, v, world, stage }), frame(ctx, s), sunPath(date) }

   base      where the pictures lie, such as "/local/house/"; this script reads <base>weather/manifest.json, written by tools/pictures/weather.py
   v         a version, put behind every file name so a new set is not read from an old store
   world     the element with the pictures in it: the canvas goes in after the base pictures, under everything else
   s         { t, dt, d, view: {tx, ty, z, ww, wh}, closed: 0..1, reveal: {storey: 0..1}, night,
               weather: {cond, wind_kmh, gust_kmh, bearing_from, precip_mm_h, cloud_pct, visibility_km, humidity, temp},
               sun: {elevation, azimuth}, lamps: {zone: 0..1}, when: Date to draw another moment than now }
   The lamps are in the light this script mixes, so hide the glow pictures while frame returns true.

   frame     returns true when it drew the weather; false until it has loaded, and always without WebGL2 or when less motion is asked for

   The sky and the sun were drawn apart, so clouds take away only the sun, and the shadows lie where they lie at this hour and time of year. The camera, the size of the
   pictures, north and the storeys that lift off all come from the manifest. A picture that is missing counts as dark. */
(() => {
  "use strict";
  const DEG = Math.PI / 180;
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
  const mix = (a, b, t) => a + (b - a) * t, mix3 = (a, b, t) => a.map((v, i) => mix(v, b[i], t)), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

  const VERT = `#version 300 es
in vec2 p; void main(){ gl_Position = vec4(p, 0., 1.); }`;

  // The picture's size and the camera are written into the shader: W and H the picture's points, METRES how wide it is, RG and UG how far the ground moves under a metre to the
  // right and a metre up the picture, GOES how far up the picture a mirrored line of sight climbs for each metre along it
  const FRAG = ({ W, H, METRES, RG, UG, GOES }) => `#version 300 es
precision highp float; precision highp sampler3D;
uniform sampler2D sky, glow, sunA, sunB, maps, ground, mirror_, lampsA, lampsB, detail;
uniform sampler3D tone;
uniform vec4 view;                 // where the picture's left top corner lies on the canvas and how large it is, in canvas points
uniform vec2 canvas_;
uniform float white_[4];           // sky, glow, sunA, sunB
uniform vec3 skyLight, sunLight, fogLight;
uniform vec4 fineBox; uniform float fine;   // the part of the picture that there is a finer drawing of, and how much of it to use
uniform vec2 shows;                // how much of this look shows
uniform float patch_, between, lampTurn, deep, glowLight, exposure, time, cover, cloudy, flash, rain, wet, fog, wind, gust, stars, zoom, calm;
uniform vec2 windOver, windWay, drift;   // the wind over the picture (right, up), over the ground (model x, y), how far the clouds have gone
out vec4 colour;

float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 hash2(vec2 p){ return vec2(hash(p), hash(p + 71.7)); }
float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
float billow(vec2 p){ return noise(p) * .55 + noise(p * 2.1 + 9.2) * .28 + noise(p * 4.3 + 3.7) * .17; }
vec3 light(sampler2D t, vec2 uv, float w){ return pow(texture(t, uv).rgb, vec3(2.2)) * w; }
vec3 lamp_(vec2 uv){ return (lampTurn < 1. ? mix(texture(lampsA, uv).rgb, texture(lampsB, uv).rgb, lampTurn) : texture(lampsB, uv).rgb) * deep; }
vec3 shown(vec3 c){ c = (log2(max(c, 0.) * exp2(exposure) + exp2(-12.)) + 12.) / 18.; return texture(tone, clamp(c, 0., 1.) * (32. / 33.) + .5 / 33.).rgb; }

// rain on the ground: a ring that opens and fades, and the splash at its start
vec2 rings(vec2 P, float cell, float much, float seed){
  vec2 g = P / cell, id = floor(g); float h = hash(id + seed), turn = time * 1.25 + h * 9., n = floor(turn), t = turn - n;
  vec2 k = hash2(id + n * 17.3 + seed); float on = step(hash(id + n * 5.1 + seed * 3.), much);
  float r = length(fract(g) - .5 - (k - .5) * .5);
  return on * vec2(smoothstep(.055, .0, abs(r - .05 - t * .30)) * (1. - t) * (1. - t), smoothstep(.085, .0, r) * smoothstep(.16, .0, t));
}

void main(){
  vec2 at = vec2(gl_FragCoord.x, canvas_.y - gl_FragCoord.y);
  vec2 uv = (at - view.xy) / view.zw;
  float sharp = view.z / ${W}.;                                  // canvas points to a point of the picture
  bool inside_ = all(greaterThan(uv, vec2(0.))) && all(lessThan(uv, vec2(1.)));
  // the ground under this point, in metres
  vec2 so = vec2(uv.x - .5, (.5 - uv.y) * ${(H / W).toFixed(6)}) * ${METRES.toFixed(4)};
  vec2 P = so.x * vec2(${RG[0].toFixed(6)}, ${RG[1].toFixed(6)}) + so.y * vec2(${UG[0].toFixed(6)}, ${UG[1].toFixed(6)});

  vec3 m = inside_ ? texture(maps, uv).rgb : vec3(0.);
  // what the wind does: a gust runs over the garden, things lean with it and swing back, leaves tremble
  float blow = 0.; vec2 to = uv;
  if (wind > .01) {
    blow = smoothstep(.25, .80, billow((P - windWay * time * (1.5 + wind * 7.)) * .13)) * gust + (1. - gust) * .5;
    if (m.r > .004) {
      float own = noise(P * .55) * 6.28;
      float swing = sin(time * (1.5 + wind * 1.4) + own - dot(P, windWay) * .5);
      vec2 move = windOver * m.r * wind * (4.5 * blow + 4.0 * swing * (.35 + blow)) + vec2(-windOver.y, windOver.x) * m.r * wind * 1.6 * sin(time * 2.3 + own * 2.);
      move += vec2(sin(time * 9. + P.x * 9. + own), cos(time * 8. + P.y * 11.)) * .55 * wind * smoothstep(.05, .30, m.r) * (.4 + blow);
      to = uv - vec2(move.x, -move.y) / vec2(${W}., ${H}.);
    }
  }
  vec3 g = inside_ ? texture(ground, to).rgb : vec3(0.);
  float there = g.g;

  // the shadows of the clouds go over the ground with the wind
  float shade = 1.;
  if (cloudy > .01) { float c = billow((P - drift) * .035); float edge = mix(.78, .24, cover); shade = 1. - cloudy * smoothstep(edge - .10, edge + .10, c); }
  vec3 direct = mix(light(sunA, to, white_[2]), light(sunB, to, white_[3]), between) * (sunLight * shade + vec3(.75, .85, 1.) * flash * 5.);
  vec3 all_ = skyLight + vec3(.7, .8, 1.) * flash * 1.6;
  vec3 lit = light(sky, to, white_[0]) * all_ + direct + light(glow, to, white_[1]) * glowLight + lamp_(to);

  if (fine > .01) {
    vec2 q = (to - fineBox.xy) / (fineBox.zw - fineBox.xy);
    if (all(greaterThan(q, vec2(0.))) && all(lessThan(q, vec2(1.)))) { vec3 k = texture(detail, q).rgb * 2.; lit *= mix(vec3(1.), k * k, fine); }
  }

  // a gust over the grass: the blades turn and the lawn runs lighter and darker
  if (wind > .05 && g.r > .02) lit *= 1. + g.r * wind * .34 * (billow((P - windWay * time * (2. + wind * 6.)) * vec2(.55)) * 2. - 1.) ;

  if (wet > .004) {
    float soaked = m.b * wet;
    lit *= mix(vec3(1.), vec3(.50, .53, .57), soaked);
    vec2 rim = vec2(0.);
    if (rain > .01) { rim = rings(P, .62, rain, 1.) + rings(P.yx * 1.07 + 3.1, .43, rain * .8, 7.); rim *= vec2(g.b, m.g); }                     // rings only where water lies level, splashes wherever rain lands
    float pool = g.b * smoothstep(.53, .62, billow(P * .80 + 4.)) * smoothstep(.15, .9, wet);
    lit *= 1. - .28 * pool;
    float mirror = (m.g * .030 + pool * .065) * wet;                // how much of what lies behind is seen in it
    if (mirror > .003) {
      vec2 k = texture(mirror_, uv).rg;
      float ripple = (rim.x * .012 + (noise(P * 5. + time * 1.5) - .5) * .0022 * (rain + wind * .4));
      vec2 up = vec2(uv.x + ripple * .5, uv.y - k.r * 8. * ${GOES.toFixed(6)} / ${METRES.toFixed(4)} * ${(W / H).toFixed(4)} + ripple);
      vec3 seen = light(sky, up, white_[0]) * all_ + mix(light(sunA, up, white_[2]), light(sunB, up, white_[3]), between) * sunLight * shade;
      vec3 lamp = lamp_(up) + lamp_(up + vec2(0., .004)) * .5;
      lit += (mix(all_ * .5, seen, k.g) + lamp * k.g * 1.1) * mirror * 1.6;
    }
    lit += (rim.x * .16 + rim.y * .55) * (all_ * .8 + sunLight * shade * .12);
  }

  if (fog > .002) {
    float low = smoothstep(.22, .85, billow((P - drift * .6) * .075 + time * .01)) * .75 + .22 * smoothstep(.10, .95, uv.y);
    float open_ = max(g.r, smoothstep(.02, .25, m.r));                // lawns, beds and trees take the fog; the house, the drive and the gate stay clear
    lit = mix(lit, fogLight, clamp(fog * low * mix(.30, 1., open_), 0., .70));
  }

  vec3 c = shown(lit); float a = there;                          // the rain in the air is drawn after this, as drops (DROP_VERT)
  if (stars > .01 && a < .5) {
    vec2 q = at / (3.2 * calm), id = floor(q); float h = hash(id + 11.);
    float s = step(.9965, h) * smoothstep(.5, .1, length(fract(q) - .5)) * stars * (.55 + .45 * sin(time * (1. + h * 2.) + h * 99.));
    c = mix(c, vec3(.95, .96, 1.), s * (1. - a)); a = max(a, s);
  }
  float much = shows.y;
  if (patch_ > .5) much = shows.x * (inside_ ? texture(mirror_, uv).b : 0.);    // a storey lifted off: only where its patch lies
  colour = vec4(c * a, a) * much;
}`;

  /* Rain as drops in the air, in the model's metres, seen through the same camera as the picture.
     Every drop belongs to a square of the ground and lands at its own point in it; the squares stay where they are when the picture is panned or zoomed.
     A drop falls at its own speed and leans with the wind and its gusts; where the rain map says rain is not seen to land (under a roof) it stops at
     the roof's height, elsewhere it lands with a small splash. Heavier and lighter bands of rain go over the garden with the wind.
     R, U, B the camera's right, up and back, CAM where it stands, GROUND the height of the ground, ROOF how high a drop stops over a roof. */
  const DROP_VERT = ({ W, H, METRES, R, U, B, CAM, GROUND, ROOF }) => `#version 300 es
precision highp float;
uniform vec4 view; uniform vec2 canvas_;
uniform float time, kf, cell, high, expo, px, gust;
uniform vec4 cells;                 // the first square (x, y), how many squares across, how many drops a square has room for
uniform vec2 wind, windWay;         // the wind over the ground in m/s, and its way
uniform sampler2D maps;
out vec2 q; out float alpha, splash;
const vec3 R = vec3(${R.map((x) => x.toFixed(6)).join(", ")}), U = vec3(${U.map((x) => x.toFixed(6)).join(", ")}), CAM = vec3(${CAM.map((x) => x.toFixed(5)).join(", ")});
float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
vec2 uvOf(vec3 p){ p -= CAM; return vec2(dot(p, R) / ${METRES.toFixed(4)} + .5, .5 - dot(p, U) / ${(METRES * H / W).toFixed(4)}); }
vec2 onCanvas(vec3 p){ vec2 a = view.xy + uvOf(p) * view.zw; return vec2(a.x / canvas_.x * 2. - 1., 1. - a.y / canvas_.y * 2.); }
void hide(){ gl_Position = vec4(2., 2., 2., 1.); alpha = 0.; q = vec2(0.); splash = 0.; }
void main(){
  int K = int(cells.w), id = gl_InstanceID, k = id % K, c = id / K;
  vec2 sq = cells.xy + vec2(float(c % int(cells.z)), float(c / int(cells.z)));
  vec2 seed = sq * 1.37 + float(k) * 17.17;
  float h1 = hash(seed), h2 = hash(seed + 3.3), h3 = hash(seed + 7.7), h4 = hash(seed + 11.1);
  vec2 g = (sq + vec2(hash(seed + 21.), hash(seed + 29.))) * cell;            // where it lands
  // heavier and lighter rain goes over the garden with the wind
  float band = noise(g * .045 - windWay * time * (.6 + length(wind)) * .045);
  if (float(k) + h1 >= kf * (.35 + 1.3 * band)) { hide(); return; }
  vec2 gw = wind * (1. + gust * (noise(g * .03 - windWay * time * .35 + 5.) - .5) * 1.6);
  float vz = mix(5.5, 8.8, h2), splashFor = .14;
  vec2 land = uvOf(vec3(g, ${GROUND.toFixed(3)}));
  bool onPicture = all(greaterThan(land, vec2(0.))) && all(lessThan(land, vec2(1.)));
  float lands = onPicture ? texture(maps, land).g : 0.;
  float stop = lands > .35 ? 0. : (onPicture ? ${(ROOF - GROUND).toFixed(3)} : 0.);   // under a roof it ends at the roof
  float fallFor = (high - stop) / vz, T = high / vz + splashFor;
  float t = mod(time + h3 * 97., T);
  vec2 corner = vec2(gl_VertexID & 1, gl_VertexID >> 1);                     // 0..1 over the quad
  if (t < fallFor) {
    float z = high - vz * t;                                                  // metres above the ground
    vec3 head = vec3(g - gw * (z / vz), z + ${GROUND.toFixed(3)}), v = vec3(gw, -vz), tail = head - v * expo;
    vec2 a = onCanvas(head), b = onCanvas(tail);
    vec2 along = (a - b) * canvas_, side = normalize(vec2(-along.y, along.x) + 1e-6) * px * mix(.9, 1.5, h4);
    vec2 at = mix(b, a, corner.y) + (corner.x * 2. - 1.) * side * 2. / canvas_;
    gl_Position = vec4(at, 0., 1.);
    q = vec2(corner.x * 2. - 1., corner.y); splash = 0.;
    alpha = mix(.45, 1., h4) * smoothstep(high, high - 2., z) * (stop > 0. ? smoothstep(stop, stop + .6, z) : 1.) * (onPicture ? 1. : smoothstep(0., 3., z));
  } else if (lands > .35) {
    float s = (t - fallFor) / splashFor, r = (.04 + .16 * s) * view.z / ${METRES.toFixed(4)};
    vec2 o = onCanvas(vec3(g, ${GROUND.toFixed(3)})), d = (corner * 2. - 1.) * vec2(r, r * ${Math.abs(B[2]).toFixed(3)}) / canvas_ * 2. * vec2(1., -1.);
    gl_Position = vec4(o + d, 0., 1.);
    q = corner * 2. - 1.; splash = 1.; alpha = (1. - s) * mix(.5, 1., h4) * lands;
  } else hide();
}`;
  const DROP_FRAG = `#version 300 es
precision highp float; precision highp sampler3D;
uniform sampler3D tone; uniform float exposure, much; uniform vec3 skyLight, sunLight;
in vec2 q; in float alpha, splash; out vec4 colour;
vec3 shown(vec3 c){ c = (log2(max(c, 0.) * exp2(exposure) + exp2(-12.)) + 12.) / 18.; return texture(tone, clamp(c, 0., 1.) * (32. / 33.) + .5 / 33.).rgb; }
void main(){
  float a;
  if (splash > .5) { float r = length(q); a = smoothstep(.3, .0, abs(r - .75)) * .8 + smoothstep(.35, .0, r) * .5; }
  else a = smoothstep(1., .15, abs(q.x)) * smoothstep(0., .45, q.y) * smoothstep(1., .82, q.y);
  a *= alpha * much;
  if (a < .003) discard;
  vec3 c = shown(skyLight * .9 + sunLight * .12 + .006);
  colour = vec4(c * a, a);
}`;

  /* ---------------------------------------------------------------- the sky over the house */
  function days(date) { return date.getTime() / 864e5 - 10957.5; }                       // since noon of 1 January 2000
  function compass(ra, dec, date, lat, lon) {                                              // where a star's place in the sky is seen from the house
    const gmst = (280.46062 + 360.985647 * days(date)) % 360, hour = (((gmst + lon - ra / DEG) % 360) + 540) % 360 - 180;
    const up = Math.sin(lat * DEG) * Math.sin(dec) + Math.cos(lat * DEG) * Math.cos(dec) * Math.cos(hour * DEG);
    return { declination: dec / DEG, hour, elevation: Math.asin(up) / DEG };
  }
  function sunIn(date, lat, lon) {
    const n = days(date), g = (357.528 + 0.9856003 * n) * DEG, l = (280.46 + 0.9856474 * n + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * DEG, e = 23.439 * DEG;
    return { ...compass(Math.atan2(Math.cos(e) * Math.sin(l), Math.cos(l)), Math.asin(Math.sin(e) * Math.sin(l)), date, lat, lon), longitude: l };
  }
  function moonIn(date, lat, lon) {
    const n = days(date), l = (218.316 + 13.176396 * n) * DEG, m = (134.963 + 13.064993 * n) * DEG, f = (93.272 + 13.22935 * n) * DEG, e = 23.439 * DEG;
    const long = l + 6.289 * DEG * Math.sin(m), la = 5.128 * DEG * Math.sin(f);
    const ra = Math.atan2(Math.sin(long) * Math.cos(e) - Math.tan(la) * Math.sin(e), Math.cos(long)), dec = Math.asin(Math.sin(la) * Math.cos(e) + Math.cos(la) * Math.sin(e) * Math.sin(long));
    const apart = Math.acos(clamp(Math.cos(la) * Math.cos(long - sunIn(date, lat, lon).longitude), -1, 1));
    return { ...compass(ra, dec, date, lat, lon), full: (1 - Math.cos(apart)) / 2 };
  }
  // the sun reddens and fades through more air
  function sunshine(el) {
    const e = Math.max(el, 0), air = 1 / (Math.sin(e * DEG) + 0.15 * (e + 3.885) ** -1.253), rgb = [0.085, 0.145, 0.27].map((k) => Math.exp(-air * k) / Math.exp(-k));
    return rgb.map((v) => v * clamp((el + 0.6) / 1.4));
  }
  const fromCompass = (bearing, north) => { const a = bearing * DEG, t = north * DEG, n = Math.cos(a), e = Math.sin(a); return [-n * Math.sin(t) + e * Math.cos(t), n * Math.cos(t) + e * Math.sin(t)]; };

  const CLOUDS = { sunny: 5, "clear-night": 5, partlycloudy: 45, cloudy: 92, fog: 70, windy: 25, "windy-variant": 60, rainy: 95, pouring: 100, lightning: 90, "lightning-rainy": 98, hail: 95 };
  const RAIN = { rainy: 2, pouring: 12, "lightning-rainy": 8, hail: 8 };

  /* ---------------------------------------------------------------- the canvas */
  class Fx {
    async init({ base, v, world, stage }) {
      this.base = base.replace(/\/?$/, "/") + "weather/"; this.v = v; this.world = world; this.stage = stage || world.parentElement;
      this.ready = this.failed = false; this.held = {}; this.looks = {}; this.wet = 0; this.driftAt = [0, 0]; this.next = 0; this.flashAt = -9; this.drawn = "";
      if (matchMedia("(prefers-reduced-motion: reduce)").matches) return false;
      const cv = (this.cv = document.createElement("canvas"));
      cv.className = "house-fx";
      cv.style.cssText = "position:absolute;left:0;top:0;pointer-events:none;transform-origin:0 0;opacity:0;transition:opacity .8s";
      const gl = (this.gl = cv.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false, depth: false, powerPreference: "low-power" }));
      if (!gl) { this.failed = true; return false; }
      cv.addEventListener("webglcontextlost", (e) => { e.preventDefault(); this.failed = true; cv.remove(); });
      try {
        this.about = await (await this._get("manifest.json")).json();
        this._camera();
        this._program();
        await this._tone();
        this._blank();
        const last = [...world.querySelectorAll("img.night,img.cnight")].pop();      // over the two base pictures of each view, under the rest
        last ? last.after(cv) : world.prepend(cv);
        const kept = JSON.parse(localStorage.getItem("house-fx-wet") || "null");
        if (kept) this.wet = kept.wet * Math.exp(-(Date.now() - kept.at) / 24e5);
        this.ready = true;
      } catch (e) { console.warn("house-fx:", e); this.failed = true; cv.remove(); }
      return this.ready;
    }

    /* the camera, from the manifest: its right, up and back in the model's axes, where it stands and how many metres the picture is wide */
    _camera() {
      const a = this.about, c = a.camera;
      [this.W, this.H] = a.size; this.R = c.right; this.U = c.up; this.CAM = c.where; this.METRES = a.metres;
      const D = c.back.map((v) => -v), k = c.up[2] / D[2];
      this.shape = { W: this.W, H: this.H, METRES: a.metres, RG: [c.right[0], c.right[1]], UG: [c.up[0] - D[0] * k, c.up[1] - D[1] * k], GOES: D[0] * c.up[0] + D[1] * c.up[1] - D[2] * c.up[2] };
      // for the drops: the ground's height, and where rain does not land how high it stops (the manifest's `roof`, else a little over the height the walls are cut at)
      this.GROUND = Number.isFinite(a.ground) ? a.ground : 0;
      this.drop = { W: this.W, H: this.H, METRES: a.metres, R: c.right, U: c.up, B: c.back, CAM: c.where, GROUND: this.GROUND, ROOF: Number.isFinite(a.roof) ? a.roof : (a.middle?.[2] ?? 2.2) + 0.9 };
    }

    /* a point of the canvas, z metres up, back to the ground's x and y: the camera's ray through it, met at that height */
    _groundOf(x, y, z, vx, vy, vw, vh) {
      const a = ((x - vx) / vw - 0.5) * this.METRES, b = (0.5 - (y - vy) / vh) * (this.H / this.W) * this.METRES, R = this.R, U = this.U, B = this.about.camera.back;
      const p = [0, 1, 2].map((i) => this.CAM[i] + R[i] * a + U[i] * b), t = (z - p[2]) / (B[2] || 1e-6);
      return [p[0] + B[0] * t, p[1] + B[1] * t];
    }

    _inPicture(p) { const q = p.map((v, i) => v - this.CAM[i]); return [0.5 + dot(q, this.R) / this.METRES, 0.5 - (dot(q, this.U) / this.METRES) * (this.W / this.H)]; }

    async _get(name) { const r = await fetch(this.base + name + (this.v ? `?v=${this.v}` : "")); if (!r.ok) throw new Error(name + " " + r.status); return r; }

    _program() {
      const gl = this.gl, p = (this.program = gl.createProgram());
      for (const [kind, text] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG(this.shape)]]) {
        const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s);
        if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
        gl.attachShader(p, s);
      }
      gl.linkProgram(p);
      if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
      gl.useProgram(p);
      gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
      const at = gl.getAttribLocation(p, "p"); gl.enableVertexAttribArray(at); gl.vertexAttribPointer(at, 2, gl.FLOAT, false, 0, 0);
      this.u = (name) => (this._at ??= {})[name] ?? (this._at[name] = gl.getUniformLocation(p, name));
      this.slots = ["sky", "glow", "sunA", "sunB", "maps", "ground", "mirror_", "lampsA", "lampsB", "detail"];
      this.slots.forEach((n, i) => gl.uniform1i(this.u(n), i));
      gl.uniform1i(this.u("tone"), this.slots.length);
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      // the drops of rain, one small quad each
      const dp = (this.drops = gl.createProgram());
      for (const [kind, text] of [[gl.VERTEX_SHADER, DROP_VERT(this.drop)], [gl.FRAGMENT_SHADER, DROP_FRAG]]) {
        const sh = gl.createShader(kind); gl.shaderSource(sh, text); gl.compileShader(sh);
        if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(sh));
        gl.attachShader(dp, sh);
      }
      gl.linkProgram(dp);
      if (!gl.getProgramParameter(dp, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(dp));
      this.du = (name) => (this._dat ??= {})[name] ?? (this._dat[name] = gl.getUniformLocation(dp, name));
      gl.useProgram(dp); gl.uniform1i(this.du("maps"), this.slots.indexOf("maps")); gl.uniform1i(this.du("tone"), this.slots.length); gl.useProgram(p);
      // a second small program adds the lamps up, as light, into one picture
      const add = (this.add = gl.createProgram());
      for (const [kind, text] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, `#version 300 es
precision highp float; uniform sampler2D one; uniform float much; uniform vec2 size; uniform bool deep; out vec4 c;
void main(){ vec2 uv = gl_FragCoord.xy / size; c = vec4(pow(texture(one, uv).rgb, vec3(2.2)) * much, 1.); }`]]) {
        const s = gl.createShader(kind); gl.shaderSource(s, text); gl.compileShader(s); gl.attachShader(add, s);
      }
      gl.bindAttribLocation(add, at, "p"); gl.linkProgram(add);
      if (!gl.getProgramParameter(add, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(add));
      this.half = !!(gl.getExtension("EXT_color_buffer_float") || gl.getExtension("EXT_color_buffer_half_float"));
      this.deep = this.half ? 1 : 4;                                // without half floats the lamps are kept in 8 bits, a quarter as bright so they do not run over
    }

    async _tone() {
      const gl = this.gl, a = new Uint8Array(await (await this._get("tone.bin")).arrayBuffer());
      gl.activeTexture(gl.TEXTURE0 + this.slots.length); gl.bindTexture(gl.TEXTURE_3D, gl.createTexture());
      gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
      gl.texImage3D(gl.TEXTURE_3D, 0, gl.RGB8, 33, 33, 33, 0, gl.RGB, gl.UNSIGNED_BYTE, a);
      for (const k of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T, gl.TEXTURE_WRAP_R]) gl.texParameteri(gl.TEXTURE_3D, k, gl.CLAMP_TO_EDGE);
      for (const k of [gl.TEXTURE_MIN_FILTER, gl.TEXTURE_MAG_FILTER]) gl.texParameteri(gl.TEXTURE_3D, k, gl.LINEAR);
    }

    _texture(image, small) {
      const gl = this.gl, t = gl.createTexture();
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, t);
      gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1); gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
      image ? gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, gl.RGB, gl.UNSIGNED_BYTE, image) : gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB8, 1, 1, 0, gl.RGB, gl.UNSIGNED_BYTE, new Uint8Array(3));
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, image && !small ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
      if (image && !small) gl.generateMipmap(gl.TEXTURE_2D);
      return t;
    }

    _blank() { this.black = this._texture(null); }

    async _load(view, name) {
      const key = `${view}/${name}`;
      if (!this.held[key]) this.held[key] = (async () => {
        const image = await createImageBitmap(await (await this._get(key + ".webp")).blob(), { premultiplyAlpha: "none", colorSpaceConversion: "none" });
        const t = this._texture(image, image.width < 1000); image.close();
        return t;
      })();
      return this.held[key];
    }

    /* which pictures one look needs at this moment. They are put in together once all are there, so the house never shows half a set */
    _choose(view, light) {
      const look = (this.looks[view] ??= { amount: 0, lampTurn: 1 }), names = ["sky", "glow", ...(light.pair || [null, null]), "maps", "ground", "mirror"], want = names.join(), white = this.about.views[view].white;
      look.used = performance.now();
      if (want === look.want) return look;
      look.want = want;
      Promise.all(names.map((n) => {
        if (!(n && white[n] !== undefined) && !/maps|ground|mirror/.test(n)) return this.black;
        return this._load(view, n).catch(() => { delete this.held[`${view}/${n}`]; return this.black; });     // a picture not there yet counts as dark: a half-made set never stops the rest
      })).then((t) => {
        if (look.want !== want) return;
        look.set = t; look.names = names; look.have = want;
        const keep = new Set(names.map((n) => `${view}/${n}`));
        for (const k of Object.keys(this.held)) if (k.startsWith(view + "/") && !keep.has(k)) { this.held[k].then((x) => this.gl.deleteTexture(x)); delete this.held[k]; }
      }).catch((e) => { console.warn("house-fx:", e); this.failed = true; this.cv.remove(); });
      return look;
    }

    /* the finer drawing of the house, fetched only once the picture is zoomed in further than the pictures themselves go */
    _finer(view, look, s) {
      if (look.asked || !this.about.detail || !this.about.views[view].quality?.detail || (s.view.ww * s.view.z * Math.min(s.d || 1, 2)) < this.W * 1.1) return;
      look.asked = true; look.fine = 0;
      (async () => {
        const image = await createImageBitmap(await (await this._get(`${view}/detail.webp`)).blob(), { premultiplyAlpha: "none", colorSpaceConversion: "none" });
        look.detail = this._texture(image); image.close();
      })().catch((e) => console.warn("house-fx detail:", e));
    }

    /* a look that has not been shown for a while gives its memory back */
    _tidy() {
      for (const [view, look] of Object.entries(this.looks)) if (look.amount === 0 && look.set && performance.now() - look.used > 60000) {
        for (const k of Object.keys(this.held)) if (k.startsWith(view + "/")) { this.held[k].then((x) => this.gl.deleteTexture(x)); delete this.held[k]; }
        for (const x of [look.lampsA, look.lampsB, look.detail]) if (x) this.gl.deleteTexture(x);
        delete this.looks[view];
      }
    }

    /* the two pictures of the sun (or the moon) on each side of where it stands */
    _pair(body) {
      const rows = this.about.rows, row = rows.reduce((b, r, i) => (Math.abs(r.declination - body.declination) < Math.abs(rows[b].declination - body.declination) ? i : b), 0);
      const hs = rows[row].hours, at = clamp((body.hour - hs[0]) / 7.5, 0, hs.length - 1.001), n = Math.floor(at);
      return { pair: [`sun_${row}_${n}`, `sun_${row}_${n + 1}`], between: at - n };
    }

    /* the lamps that are on, added up as light into one picture per look; a change fades over */
    _lamps(view, look, lamps) {
      const white = this.about.views[view].white, on = Object.entries(lamps || {}).filter(([z, v]) => v > 0.01 && white["lamp_" + z]), key = on.map(([z, v]) => z + (+v).toFixed(1)).join() || "none";
      if (key === look.lampKey) return;
      look.lampKey = key;
      Promise.all(on.map(async ([z, v]) => [await createImageBitmap(await (await this._get(`${view}/lamp_${z}.webp`)).blob(), { premultiplyAlpha: "none", colorSpaceConversion: "none" }), v * white["lamp_" + z]])).then((found) => {
        if (key !== look.lampKey) { found.forEach(([im]) => im.close()); return; }
        const gl = this.gl, w = found[0]?.[0].width || 1, h = found[0]?.[0].height || 1, t = gl.createTexture(), f = gl.createFramebuffer();
        gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, t);
        this.half ? gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16F, w, h, 0, gl.RGBA, gl.HALF_FLOAT, null) : gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
        for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
        gl.bindFramebuffer(gl.FRAMEBUFFER, f); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
        gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT);
        gl.useProgram(this.add); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE);
        gl.uniform2f(gl.getUniformLocation(this.add, "size"), w, h); gl.uniform1i(gl.getUniformLocation(this.add, "one"), 0);
        for (const [im, v] of found) {
          const one = this._texture(im, true); im.close();
          gl.uniform1f(gl.getUniformLocation(this.add, "much"), v / this.deep); gl.drawArrays(gl.TRIANGLES, 0, 3); gl.deleteTexture(one);
        }
        gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.deleteFramebuffer(f);
        gl.useProgram(this.program); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.viewport(0, 0, this.cv.width, this.cv.height);
        if (look.lampsA) gl.deleteTexture(look.lampsA);
        look.lampsA = look.lampsB; look.lampsB = t; look.lampTurn = look.lampsA ? 0 : 1;
      }).catch((e) => console.warn("house-fx lamps:", e));
    }

    /* what the weather, the hour and the season make of the light */
    _light(s) {
      const when = s.when || new Date(), { latitude: lat, longitude: lon } = this.about, sun = sunIn(when, lat, lon), moon = moonIn(when, lat, lon), w = s.weather || {};
      if (!s.when && s.sun && Number.isFinite(s.sun.elevation)) sun.elevation = s.sun.elevation;
      const el = sun.elevation, cond = w.cond || "", cloud = clamp((w.cloud_pct ?? CLOUDS[cond] ?? 20) / 100), rainy = cond in RAIN, mm = rainy ? Math.max(w.precip_mm_h || 0, RAIN[cond] * (w.precip_mm_h ? 0.4 : 1)) : 0;
      const day = smooth(-7, 14, el), dull = rainy ? Math.max(0.9, cloud) : cloud, over = smooth(0.80, 0.97, dull);
      const clear = cond === "fog" ? [0.92, 0.98, 1.05] : [0.50, 0.60, 0.74], grey = rainy ? [0.74, 0.84, 0.97] : [1.00, 1.07, 1.16], night = [0.196, 0.262, 0.420];                                    // as light as base_night: every room can be found with all lamps off
      let sky = mix3(night, mix3(clear, grey, over), day);
      const low = smooth(-7, 0, el) * smooth(13, 3, el) * (1 - 0.8 * over);                // the glow of a low sun in the sky
      sky = sky.map((v, i) => v + [0.20, 0.08, 0.03][i] * low);
      let body = null, strength = [0, 0, 0];
      if (el > 0.2) { body = sun; strength = sunshine(el).map((v) => v * 4.9 * (1 - over) * (cond === "fog" ? 0.3 : 1)); }
      else if (moon.elevation > 4 && moon.full > 0.05) { body = moon; strength = [0.62, 0.75, 1.0].map((v) => v * 0.95 * moon.full * smooth(4, 25, moon.elevation) * smooth(1, -6, el) * (1 - over)); }
      const exposure = mix(1.5, 0.42, smooth(-8, 12, el)) + (rainy ? 0.12 : 0.28) * over * day + 0.22 * low + 0.05 * (1 - over) * day;
      const seen = w.visibility_km ?? (cond === "fog" ? 0.4 : 20), fog = cond === "fog" ? mix(0.85, 0.55, smooth(0.1, 1.5, seen)) : smooth(6, 1, seen) * 0.5 + (rainy ? smooth(4, 20, mm) * 0.18 : 0);
      return { sun, moon, el, cloud: dull, cond, mm, sky, strength, body, exposure, fog, day, over, stars: smooth(-5, -12, el) * (1 - over), ...(body ? this._pair(body) : {}) };
    }

    frame(ctx, s) {
      if (!this.ready || this.failed) { if (this.cv) this.cv.style.opacity = 0; return false; }
      const gl = this.gl, cv = this.cv, w = s.weather || {}, bare = s.reveal || {};
      if (/snow/.test(w.cond || "")) { cv.style.opacity = 0; return false; }
      const L = this._light(s);
      // the looks that are wanted, each fading in once its pictures are there: the house open, a storey lifted off it, and the house with its roof on
      const closed = +s.closed > 0.5, storeys = this.about.storeys || [], goes = (from, to) => from + clamp(to - from, -s.dt / 0.6, s.dt / 0.6);
      const main = closed ? "closed" : "open", lifted = storeys.filter((k) => !closed && (bare[k] || 0) > 0.01 && this.about.views[k]?.white?.sky);
      if (!this.about.views[main]?.white?.sky) { cv.style.opacity = 0; return false; }
      for (const v of [main, ...lifted]) { const look = this._choose(v, L); this._lamps(v, look, s.lamps); this._finer(v, look, s); }
      const roof = this.looks.closed, open = this.looks.open;
      const onto = closed ? (roof?.set ? 1 : open?.set ? 0 : 1) : open?.set ? 0 : roof?.set ? 1 : 0;
      if (this.roof === undefined) this.roof = onto;
      this.roof = goes(this.roof, onto);
      this.bare ??= {};
      for (const k of storeys) this.bare[k] = goes(this.bare[k] || 0, this.looks[k]?.set && !closed ? bare[k] || 0 : 0);
      const drawn = [];
      if (this.roof < 1 && open?.set) drawn.push(["open", open, [1, 1]]);
      for (const k of storeys) if (this.roof < 1 && this.looks[k]?.set && this.bare[k] > 0) drawn.push([k, this.looks[k], [this.bare[k], this.bare[k]]]);
      if (this.roof > 0 && roof?.set) drawn.push(["closed", roof, [this.roof, this.roof]]);
      if (!drawn.length) { cv.style.opacity = 0; return false; }
      for (const [v, look] of Object.entries(this.looks)) { look.amount = drawn.some((x) => x[0] === v) ? 1 : 0; if (look.lampTurn < 1) look.lampTurn = Math.min(1, look.lampTurn + s.dt / 0.6); if (look.detail && look.fine < 1) look.fine = Math.min(1, look.fine + s.dt / 0.4); }
      if (s.t > (this.tidied || 0) + 10) { this.tidied = s.t; this._tidy(); }
      const kmh = clamp(Number(w.wind_kmh) || 0, 0, 90), gusts = Math.max(kmh, Number(w.gust_kmh) || kmh * 1.3);

      const rain = L.mm ? clamp(0.25 + Math.log2(1 + L.mm) * 0.2) : 0;
      if (s.when && s.wet !== undefined) this.wet = s.wet;
      else this.wet = rain ? Math.min(1, this.wet + (s.dt * (0.2 + rain)) / 45) : this.wet * Math.exp((-s.dt * (0.4 + 1.2 * L.day * (1 - L.over)) * (0.6 + kmh / 25)) / 1500);
      if (s.t > (this.kept || 0) + 20 && !s.when) { this.kept = s.t; localStorage.setItem("house-fx-wet", JSON.stringify({ wet: +this.wet.toFixed(3), at: Date.now() })); }

      // the wind, over the ground and over the picture
      const way = fromCompass((Number(w.bearing_from) || 0) + 180, this.about.north), over = [dot([...way, 0], this.R), dot([...way, 0], this.U)], ms = kmh / 3.6;
      const pace = Math.max(ms, 0.6) * 1.3;
      this.driftAt[0] = (this.driftAt[0] + way[0] * pace * s.dt) % 4e3; this.driftAt[1] = (this.driftAt[1] + way[1] * pace * s.dt) % 4e3;
      const storm = /lightning/.test(L.cond);
      if (storm && s.t > this.next) { if (this.next) this.flashAt = s.t; this.next = s.t + 5 + Math.random() * 14; }
      const since = s.t - this.flashAt, flash = since < 1.2 ? Math.max(Math.exp(-since * 16), since > 0.16 ? 0.7 * Math.exp(-(since - 0.16) * 9) : 0) : 0;

      // draw only when something moves, and 30 times a second at most: an old tablet on the wall has to keep up
      const moves = rain || kmh > 2 || L.fog > 0.05 || (L.cloud > 0.08 && L.over < 1) || flash > 0.004 || (L.stars > 0.05 && L.day < 0.1);
      const v = s.view, still = [v.tx, v.ty, v.z, v.ww, v.wh, cv.width, L.el.toFixed(1), L.cloud, L.cond, this.wet.toFixed(2), ...drawn.map(([n, k, m]) => n + m + k.have + k.lampKey + k.lampTurn + !!k.lampsB + !!k.detail + k.fine)].join();
      const due = still !== this.drawn || (moves && s.t - (this.drewAt || -1) > (flash ? 0 : 0.030));
      this._place(s);
      if (!due) return true;
      this.drawn = still; this.drewAt = s.t;

      const u = this.u, one = (n, x) => gl.uniform1f(u(n), x);
      const d = this.scale;
      gl.uniform4f(u("view"), v.tx * d, v.ty * d, v.ww * v.z * d, v.wh * v.z * d);
      gl.uniform2f(u("canvas_"), cv.width, cv.height);
      gl.uniform3fv(u("skyLight"), L.sky); gl.uniform3fv(u("sunLight"), L.body && L.pair ? L.strength : [0, 0, 0]);
      gl.uniform3fv(u("fogLight"), L.sky.map((x, i) => x * 0.34 + L.strength[i] * 0.03));
      one("between", L.between || 0); one("deep", this.deep); one("glowLight", 1); one("exposure", L.exposure); one("time", s.t % 3600);
      one("cover", L.cloud); one("cloudy", L.strength[2] > 0 ? smooth(0.06, 0.30, L.cloud) * 0.88 : 0); one("flash", flash); one("rain", rain); one("wet", this.wet); one("fog", L.fog);
      one("wind", clamp(kmh / 45, 0, 1.25) ** 0.85); one("gust", clamp((gusts - kmh) / Math.max(kmh, 4), 0.35, 1)); one("stars", L.stars); one("zoom", v.z); one("calm", Math.max(1, d));
      gl.uniform2fv(u("windOver"), over); gl.uniform2fv(u("windWay"), way); gl.uniform2fv(u("drift"), this.driftAt);
      gl.uniform4f(u("fineBox"), ...(this.about.detail || [0, 0, 0, 0]));
      gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); gl.enable(gl.BLEND);
      for (const [name, look, shows] of drawn) {
        const white = this.about.views[name].white, held = [...look.set, look.lampsA || this.black, look.lampsB || this.black, look.detail || this.black];
        held.forEach((t, i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t || this.black); });
        gl.uniform1fv(u("white_"), look.names.slice(0, 4).map((n) => white[n] || 0));
        gl.uniform2fv(u("shows"), shows); one("patch_", storeys.includes(name) ? 1 : 0); one("lampTurn", look.lampTurn); one("fine", look.detail ? look.fine : 0);
        gl.drawArrays(gl.TRIANGLES, 0, 3);
      }
      if (rain) this._rain(s, L, rain, kmh, gusts, way, d);
      cv.style.opacity = 1;
      return true;
    }

    /* the drops over what is on the screen now: the squares of ground whose rain can be seen, with room for the wind to carry it in */
    _rain(s, L, rain, kmh, gusts, way, d) {
      const gl = this.gl, v = s.view, du = this.du, cw = this.cv.width, ch = this.cv.height, M = this.METRES;
      const vx = v.tx * d, vy = v.ty * d, vw = v.ww * v.z * d, vh = v.wh * v.z * d, high = 14, ms = kmh / 3.6, G = this.GROUND;
      const drift = ms * (1 + 0.8 * clamp((gusts - kmh) / Math.max(kmh, 4))) * (high / 5.5) + 2;
      const pts = [[0, 0], [cw, 0], [0, ch], [cw, ch]].flatMap(([x, y]) => [this._groundOf(x, y, G, vx, vy, vw, vh), this._groundOf(x, y, G + high, vx, vy, vw, vh)]);
      const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
      const cell = 2, x0 = Math.floor((Math.min(...xs) - drift) / cell), y0 = Math.floor((Math.min(...ys) - drift) / cell);
      const nx = Math.ceil((Math.max(...xs) + drift) / cell) - x0, ny = Math.ceil((Math.max(...ys) + drift) / cell) - y0;
      // as many drops on the screen as rain this heavy shows; zoomed in, fewer and larger, as through a lens
      const screenM2 = ((cw / vw) * M) * ((ch / vh) * M * this.H / this.W) / Math.max(this.U[2], 0.2);
      const wanted = mix(260, 2400, rain) / Math.pow(Math.max(v.z, 1), 0.55) * Math.min(1, (cw * ch) / (d * d) / 3.2e5 + 0.35);
      let kf = (wanted / Math.max(screenM2, 1)) * cell * cell, K = Math.max(1, Math.ceil(kf * 1.65));
      while (nx * ny * K > 60000 && K > 1) K--;
      if (nx * ny > 60000) return;                                          // zoomed out so far that a drop would be smaller than a point
      kf = Math.min(kf, K / 1.65);
      gl.useProgram(this.drops);
      gl.uniform4f(du("view"), vx, vy, vw, vh); gl.uniform2f(du("canvas_"), cw, ch);
      gl.uniform1f(du("time"), s.t % 3600); gl.uniform1f(du("kf"), kf); gl.uniform1f(du("cell"), cell); gl.uniform1f(du("high"), high);
      gl.uniform1f(du("expo"), 0.085 / Math.pow(Math.max(v.z, 1), 0.6)); gl.uniform1f(du("px"), 0.55 * d * Math.pow(Math.max(v.z, 1), 0.35));
      gl.uniform1f(du("gust"), clamp((gusts - kmh) / Math.max(kmh, 4), 0.25, 1));
      gl.uniform4f(du("cells"), x0, y0, nx, K); gl.uniform2f(du("wind"), way[0] * ms, way[1] * ms); gl.uniform2fv(du("windWay"), way);
      gl.uniform1f(du("exposure"), L.exposure); gl.uniform1f(du("much"), mix(0.30, 0.55, rain));
      gl.uniform3fv(du("skyLight"), L.sky); gl.uniform3fv(du("sunLight"), L.body && L.pair ? L.strength : [0, 0, 0]);
      gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
      gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 4, nx * ny * K);
      gl.useProgram(this.program);
    }

    /* the canvas covers the stage whatever the zoom, so it is always drawn at the screen's own fineness */
    _place(s) {
      const cv = this.cv, w = this.stage.clientWidth, h = this.stage.clientHeight, d = Math.min(s.d || 1, 2, 2600 / Math.max(w, 1));
      this.scale = d;
      if (cv.width !== Math.round(w * d) || cv.height !== Math.round(h * d)) { cv.width = Math.round(w * d); cv.height = Math.round(h * d); cv.style.width = w + "px"; cv.style.height = h + "px"; this.gl.viewport(0, 0, cv.width, cv.height); }
      const t = getComputedStyle(this.world).transform, m = t && t !== "none" ? new DOMMatrixReadOnly(t) : new DOMMatrixReadOnly(), to = `translate(${-m.e / m.a}px,${-m.f / m.d}px) scale(${1 / m.a},${1 / m.d})`;
      if (to !== this.to) cv.style.transform = this.to = to;
    }

    /* today's way of the sun over the house as points of the picture (0 to 1), with the sun's height, for a thin arc over it */
    sunPath(date = new Date(), metres = 30) {
      const a = this.about, from = new Date(date); from.setHours(0, 0, 0, 0);
      if (!a) return [];
      const out = [];
      for (let m = 0; m < 1440; m += 10) {
        const at = new Date(from.getTime() + m * 6e4), b = sunIn(at, a.latitude, a.longitude);
        if (b.elevation < -0.6) continue;
        const la = a.latitude * DEG, de = b.declination * DEG, h = b.hour * DEG, t = a.north * DEG, up = Math.sin(b.elevation * DEG);
        const n = Math.cos(la) * Math.sin(de) - Math.sin(la) * Math.cos(de) * Math.cos(h), e = -Math.cos(de) * Math.sin(h);
        const c = a.middle, [x, y] = this._inPicture([c[0] + metres * (-n * Math.sin(t) + e * Math.cos(t)), c[1] + metres * (n * Math.cos(t) + e * Math.sin(t)), c[2] + metres * up]);
        out.push({ x, y, at, elevation: b.elevation });
      }
      return out;
    }
  }

  window.HouseFx = new Fx();
})();
