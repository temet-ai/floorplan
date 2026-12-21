"""Puts the house on a Home Assistant dashboard: ties the pictures to entities, checks them, copies the files and makes the dashboard.

    .venv/bin/python tools/home-assistant/build_map.py HOME.toml               # write house-map.json and dashboard.json beside the pictures, and nothing else
    .venv/bin/python tools/home-assistant/build_map.py HOME.toml find light     # entities whose id or name has this word, to put in home.toml
    .venv/bin/python tools/home-assistant/build_map.py HOME.toml check          # every entity named in home.toml that Home Assistant does not have. Reads only
    .venv/bin/python tools/home-assistant/build_map.py HOME.toml deploy         # check, copy the files, register the card, save the dashboard. What was there before is kept in build/ha-before/
    .venv/bin/python tools/home-assistant/build_map.py HOME.toml heads          # the sprinkler heads placed in the card, read back from Home Assistant into the garden folder's heads.json

The card is house-map-card.js; it knows nothing of the house but what house-map.json says. When the pictures folder has weather/ (cutaway.py ... weather), the card
loads house-fx.js, which mixes the house's own sun, sky, rain and wind; without it the card draws simpler weather of its own. Positions come from points.json, entities from [home_assistant] in home.toml.
"""
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]
import home  # noqa: E402

ICONS = {"light": "mdi:lightbulb", "climate": "mdi:thermostat", "camera": "mdi:cctv", "alarm_control_panel": "mdi:shield-home", "cover": "mdi:gate", "lock": "mdi:lock", "switch": "mdi:power-socket",
         "binary_sensor": "mdi:motion-sensor", "media_player": "mdi:speaker", "vacuum": "mdi:robot-vacuum", "sensor": "mdi:gauge"}
GROUPS = {"light": "lights", "climate": "climate", "camera": "cameras", "alarm_control_panel": "alarm"}
ATTENTION = {"light": "on", "switch": "on", "climate": "not_off", "camera": "someone", "cover": "on", "binary_sensor": "on"}


def card_for(entity):
    """The stock card for an entity, with the controls its kind has."""
    if isinstance(entity, dict):                                      # a card written out in home.toml
        return entity
    kind = entity.split(".")[0]
    if kind == "camera":
        return {"type": "picture-entity", "entity": entity, "camera_view": "live", "show_state": False}
    features = {"climate": [{"type": "target-temperature"}], "alarm_control_panel": [{"type": "alarm-modes", "modes": ["armed_home", "armed_away", "disarmed"]}],
                "cover": [{"type": "cover-open-close"}]}.get(kind)
    return {"type": "tile", "entity": entity, **({"features": features} if features else {})}


def cameras(things):
    """Cameras that stream only on demand, from [home_assistant.things]: {entity: {start, stop, limit}}, and the battery ones among them."""
    found, battery = {}, set()
    for e in things.values():
        if e.get("stream"):
            st = e["stream"]
            found[e["entity"]] = {"start": st["start"], "stop": st["stop"], "limit": st.get("limit", 120)}
            if e.get("battery"):
                battery.add(e["entity"])
    return found, battery


def heads_file(h):
    return h.path(h["home"].get("garden", "garden"), "heads.json")


def saved_heads(h):
    """The heads the owner placed in the card, as `heads` wrote them: {station: [head, ...]}."""
    file = heads_file(h)
    return json.load(open(file)).get("heads", {}) if os.path.exists(file) else {}


def area_of(ring):
    return abs(sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]))) / 2


def inside(u, v, ring):
    return sum((y0 > v) != (y1 > v) and u < (x1 - x0) * (v - y0) / (y1 - y0) + x0 for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1])) % 2 == 1


def spray(rings, each):
    """A few evenly spread places inside an outline, where drops are drawn."""
    out = []
    for r in rings:
        us, vs = [p[0] for p in r], [p[1] for p in r]
        spots = [(min(us) + (max(us) - min(us)) * (i + .5) / 12, min(vs) + (max(vs) - min(vs)) * (j + .5) / 12) for i in range(12) for j in range(12)]
        spots = [s for s in spots if inside(*s, r)]
        n = max(1, round(each * min(1.0, area_of(r) / .004)))
        out += [[round(u, 4), round(v, 4)] for u, v in spots[::max(1, len(spots) // n)][:n]]
    return out


def build(h):
    """The map for the card, as a dict."""
    folder, ha = h.pictures, h["home_assistant"]
    P = json.load(open(os.path.join(folder, "points.json")))
    have = {os.path.relpath(f, folder) for f in glob.glob(os.path.join(folder, "**", "*.webp"), recursive=True)}
    pic = lambda name: name + ".webp" if name + ".webp" in have else None
    under = lambda name: {s: f"{s}/{name}.webp" for s in P["patches"] if f"{s}/{name}.webp" in have}
    rooms, stations, alarm, lamps, things = (ha.get(k, {}) for k in ("rooms", "stations", "alarm", "lamps", "things"))
    cams, battery = cameras(things)
    placed = saved_heads(h)

    def card(e):                                                      # a battery camera's card says so, and the card never wakes it
        c = card_for(e)
        return {**c, "battery": True} if battery & entities(c) else c

    def streams(named):
        on = sorted(e for e in cams if e in entities(named))
        return {"streams": on} if on else {}
    for what, named, known in (("rooms", rooms, P["rooms"]), ("stations", stations, P["stations"]), ("alarm", alarm, P["alarm"]), ("lamps", lamps, P["lamps"]), ("things", things, P["things"])):
        if set(named) - set(known):
            raise SystemExit(f"home.toml has [home_assistant.{what}] for {sorted(set(named) - set(known))}, which points.json does not know. It knows {sorted(known)}")

    def at(p, **more):
        c = p["closed"]
        return {"x": p["x"], "y": p["y"], "xc": c["x"], "yc": c["y"], "inside": c["inside"], **{k: p[k] for k in ("under", "storey") if k in p}, **more}
    areas, markers = [], []
    for key, r in P["rooms"].items():
        a = {"id": f"room:{key}", "kind": "room", "group": "rooms", "name": r["name"], "outside": bool(h["rooms"][key].get("outside")), "mask": pic(f"zone_{key}"), "under": under(f"zone_{key}"), "size": 1,
             "cards": [card(e) for e in rooms.get(key, [])], **streams(rooms.get(key, [])), **({"storey": r["storey"]} if "storey" in r else {})}
        areas.append(a)
    for key, s in P["stations"].items():
        e = stations.get(key)
        if not e:
            continue
        drip = s.get("drip", False)
        areas.append({"id": key, "kind": "station", "group": "water", "name": s["name"], "polys": s["shapes"], "size": round(sum(map(area_of, s["shapes"])), 5), "tint": pic(f"zone_{key}_tint"),
                      "tint_closed": pic(f"zone_{key}_closed_tint"), "tint_under": under(f"zone_{key}_tint"), "style": "drip" if drip else "lawn", "spray": spray(s["shapes"], 30 if drip else 6),
                      "heads": placed.get(key) or e.get("heads", []), **{k: e[k] for k in ("valve", "running", "status", "station") if k in e}})
        markers.append(at(s, group="water", icon="mdi:sprinkler-variant", name=s["name"], entity=e.get("valve") or e["running"], area=key, label=key.upper().lstrip("S"), attention="active"))
    for key, z in P["alarm"].items():
        e = alarm.get(key)
        if not e:
            continue
        areas.append({"id": key, "kind": "zone", "group": "alarm", "name": z["name"], "polys": z["shapes"], "size": round(sum(map(area_of, z["shapes"])), 5), "tint": pic(f"zone_{key}_tint"),
                      "tint_closed": pic(f"zone_{key}_closed_tint"), "tint_under": under(f"zone_{key}_tint"), "entity": e["entity"], **({"bypass": e["bypass"]} if "bypass" in e else {})})
        markers.append(at(z, group="alarm", icon="mdi:motion-sensor", name=z["name"], entity=e["entity"], area=key, attention="on"))
    glows = []
    for key, entity in lamps.items():
        glows.append({"entity": entity, "img": pic(f"light_{key}"), "closed": pic(f"light_{key}_closed")})
        markers.append(at(P["lamps"][key], group="lights", icon="mdi:lightbulb", name=P["lamps"][key]["name"], entity=entity, tap="toggle", attention="on"))
    for key, e in things.items():
        kind, p = e["entity"].split(".")[0], P["things"][key]
        more = {"cards": [card(c) for c in e.get("cards", [e["entity"]])], **streams(e["entity"] if e["entity"] in cams else [])}
        if kind in ("light", "switch") and "cards" not in e:
            more = {"tap": "toggle"}
        if "someone" in e:
            more["someone"] = e["someone"]
        markers.append(at(p, group=e.get("group", GROUPS.get(kind, "climate" if kind == "sensor" else "wifi")), icon=e.get("icon", ICONS.get(kind, "mdi:home")), name=p["name"], entity=e["entity"],
                          attention=e.get("attention", ATTENTION.get(kind, "")), **more))
    icon = "mdi:layers-off-outline"
    storeys = [{"id": s, "name": q["name"], "icon": icon, "box": q["box"], "day": f"{s}/day.webp", "night": f"{s}/night.webp",
                "glows": [{"entity": lamps[k], "img": f"{s}/light_{k}.webp"} for k in lamps if f"{s}/light_{k}.webp" in have]} for s, q in P["patches"].items()]
    spot = lambda r: [P["rooms"][r]["x"], P["rooms"][r]["y"]]
    trail = [{"entity": e["entity"], "area": k} for k, e in alarm.items()] + [{"entity": e["someone"], "at": [P["things"][k]["x"], P["things"][k]["y"]]} for k, e in things.items() if "someone" in e]
    heat = [{"room": f"room:{r}", "entity": e, "mask": pic(f"zone_{r}"), "at": spot(r)} for r, e in ha.get("temperature", {}).items()]
    hints = [{"room": f"room:{t['room']}", "at": spot(t["room"]), "motion": t["motion"], "devices": t["devices"]} for t in ha.get("hint", [])]
    replay = sorted({t["entity"] for t in trail} | {g["entity"] for g in glows} | {a.get("valve") or a["running"] for a in areas if a["kind"] == "station"} | {"sun.sun"})
    v = h["view"]
    looks = round((v.get("turn", 135) * -1 + h.get("place", {}).get("north", 0)) % 360, 1)
    shipped = [os.path.join(folder, f) for f in sorted(have) if not f.startswith(("small/", "work/"))] + [os.path.join(HERE, "house-fx.js")] + glob.glob(os.path.join(folder, "weather", "manifest.json"))
    stamp = hashlib.sha1(b"".join(open(f, "rb").read() for f in shipped)).hexdigest()[:8]          # a changed picture or mixer gets a new address, or phones keep the old one
    fx = os.path.exists(os.path.join(folder, "weather", "manifest.json")) and os.path.exists(os.path.join(folder, "weather", "tone.bin"))
    return {"base": ha.get("base", "/local/house/"), "v": f"?v={stamp}", "fx": fx, "looks": looks, "image": {"w": P["size"][0], "h": P["size"][1], "day": "base_day.webp", "night": "base_night.webp"},
            "closed": {"day": "base_day_closed.webp", "night": "base_night_closed.webp"} if "base_day_closed.webp" in have else None,
            "glows": glows, "areas": areas, "markers": markers, "storeys": storeys, "trail": trail, "heat": heat, "hints": hints, "replay": replay, "home": P["home"], "views": [],
            **({"cameras": cams} if cams else {})}


def dashboard(h):
    ha = h["home_assistant"]
    card = {"type": "custom:house-map-card", "map": ha.get("base", "/local/house/") + "house-map.json", **({"weather": ha["weather"]} if "weather" in ha else {}),
            **({"cards": [{"type": "grid", "columns": 2, "square": False, "cards": [card_for(e) for e in ha["drawer"]]}]} if ha.get("drawer") else {})}
    return {"title": ha.get("title", "House"), "views": [{"title": ha.get("title", "House"), "path": "house", "icon": ha.get("icon", "mdi:home-modern"), "type": "panel",
                                                          "background": "radial-gradient(ellipse at 50% 30%, #26303a 0%, #12161a 70%)", "cards": [card]}]}


def entities(thing):
    """Every entity named anywhere in the map or the dashboard."""
    if isinstance(thing, dict):
        return set().union(set(), *(entities(v) for v in thing.values()))
    if isinstance(thing, list):
        return set().union(set(), *(entities(v) for v in thing))
    if isinstance(thing, str) and "." in thing and "/" not in thing and " " not in thing and not thing.endswith((".webp", ".json")):
        return {thing}
    return set()


def check(h, m, d):
    import ha
    there = ha.states(h)
    named = entities([m["areas"], m["markers"], m["glows"], m["trail"], m["heat"], m["hints"], d])
    missing = sorted(named - set(there))
    gone = sorted(e for e in named & set(there) if there[e]["state"] == "unavailable")
    for e in missing:
        word = e.split(".")[1].split("_")[0]
        near = [k for k in there if k.split(".")[0] == e.split(".")[0] and word in k][:4]
        print(f"MISSING {e}" + (f"   did you mean {', '.join(near)}?" if near else ""))
    for e in gone:
        print(f"unavailable now: {e}")
    plain = lambda s: "".join(ch for ch in s.lower() if ch.isalnum())
    for a in (a for a in m["areas"] if a["kind"] == "station"):          # controllers renumber stations: the map would water the wrong lawn
        for e in (a[k] for k in ("station", "valve") if k in a and a[k] in there):
            said = there[e]["attributes"].get("friendly_name")
            if said and a.get("name") and plain(a["name"]) not in plain(said):
                print(f"warning: {a['id']} is \"{a['name']}\" on the garden map, but {e} is called \"{said}\" in Home Assistant: was the station renumbered?")
    print(f"{len(named)} entities named, {len(missing)} missing, {len(gone)} unavailable")
    return not missing


def copy(h, files):
    """Put the files in Home Assistant's www folder: over ssh when [home_assistant] has a host, else as a folder on this machine."""
    cfg = h["home_assistant"]
    www, host = cfg["www"], cfg.get("host")
    tmp = os.path.join(h.pictures, ".www")
    shutil.rmtree(tmp, ignore_errors=True)
    for src, name in files:
        os.makedirs(os.path.dirname(os.path.join(tmp, name)), exist_ok=True)
        shutil.copy2(src, os.path.join(tmp, name))
    if host:
        subprocess.run(["ssh", host, "mkdir", "-p", www], check=True)
        tar = subprocess.Popen(["tar", "-C", tmp, "-cf", "-", "."], stdout=subprocess.PIPE)       # one stream over one ssh connection
        subprocess.run(["ssh", host, "tar", "-C", www, "-xf", "-"], stdin=tar.stdout, check=True)
    else:
        shutil.copytree(tmp, h.path(www), dirs_exist_ok=True)
    shutil.rmtree(tmp)


def deploy(h, m, d):
    import ha
    if not check(h, m, d):
        raise SystemExit("nothing was changed: put the missing entities right first")
    cfg, url = h["home_assistant"], h["home_assistant"]["url_path"]
    card = os.path.join(HERE, "house-map-card.js")
    files = [(f, os.path.relpath(f, h.pictures)) for f in glob.glob(os.path.join(h.pictures, "**", "*.webp"), recursive=True) if not os.path.relpath(f, h.pictures).startswith(("small", "work"))]
    weather = [(os.path.join(h.pictures, "weather", n), f"weather/{n}") for n in ("manifest.json", "tone.bin") if m["fx"]]
    copy(h, [*files, *weather, (os.path.join(h.pictures, "house-map.json"), "house-map.json"), (card, "house-map-card.js"), (os.path.join(HERE, "house-fx.js"), "house-fx.js")])
    print(f"copied {len(files)} pictures, the map and the card to {cfg.get('host', 'this machine')}:{cfg['www']}")
    with ha.Socket(h) as s:
        boards = {b["url_path"]: b for b in s.ask("lovelace/dashboards/list")}
        if url in boards:                                            # the way back
            before = s.ask("lovelace/config", fail=False, url_path=url)
            keep = h.path("build", "ha-before", f"{url}-{time.strftime('%Y-%m-%d_%H%M%S')}.json")
            os.makedirs(os.path.dirname(keep), exist_ok=True)
            json.dump(before, open(keep, "w"), indent=1)
            print("what was there is in", keep)
        else:
            s.ask("lovelace/dashboards/create", url_path=url, title=cfg.get("title", "House"), icon=cfg.get("icon", "mdi:home-modern"), show_in_sidebar=True, require_admin=False)
        script = cfg.get("base", "/local/house/") + "house-map-card.js"
        stamp = hashlib.sha1(open(card, "rb").read()).hexdigest()[:8]      # a new address for a new card, or phones keep the old one
        resources = s.ask("lovelace/resources")
        keep = h.path("build", "ha-before", f"resources-{time.strftime('%Y-%m-%d_%H%M%S')}.json")
        os.makedirs(os.path.dirname(keep), exist_ok=True)
        json.dump(resources, open(keep, "w"), indent=1)
        print("the resources as they were are in", keep)
        mine = [r for r in resources if r["url"].split("?")[0] == script]
        if not mine:
            s.ask("lovelace/resources/create", res_type="module", url=f"{script}?v={stamp}")
        elif not mine[0]["url"].endswith(stamp):
            s.ask("lovelace/resources/update", resource_id=mine[0]["id"], res_type="module", url=f"{script}?v={stamp}")
        s.ask("lovelace/config/save", url_path=url, config=d)
    print(f"the dashboard is at {ha.settings(h)[0]}/{url}")


def main():
    h, rest = home.from_args(sys.argv[1:])
    what = rest[0] if rest else "build"
    if what == "find":
        import ha
        word = " ".join(rest[1:]).lower()
        for e, s in sorted(ha.states(h).items()):
            name = s["attributes"].get("friendly_name", "")
            if word in e or word in name.lower():
                print(f"{e:60s} {s['state'][:20]:20s} {name}")
        return
    if what == "heads":
        import ha
        with ha.Socket(h) as s:
            who = (s.ask("auth/current_user", fail=False) or {}).get("name", "the token's user")
            got = (s.ask("frontend/get_user_data", key="house-map-heads") or {}).get("value") or {}
        file = heads_file(h)
        os.makedirs(os.path.dirname(file), exist_ok=True)
        json.dump({"from": who, "says": "Sprinkler heads placed in the house map card. Home Assistant keeps them per user: these are the ones this token's user placed. "
                   "The map starts every user from these.", "heads": got}, open(file, "w"), indent=1)
        print(f"{sum(map(len, got.values()))} heads on {len(got)} stations, placed by {who} (Home Assistant keeps them per user; another login has its own), written to {file}")
        return
    m, d = build(h), dashboard(h)
    for name, data in (("house-map.json", m), ("dashboard.json", d)):
        with open(os.path.join(h.pictures, name), "w") as f:
            json.dump(data, f, separators=(",", ":"), ensure_ascii=False)
    print(f"{len(m['areas'])} areas, {len(m['markers'])} icons, {len(m['glows'])} lamps, {len(m['storeys'])} storeys that lift off; the camera looks towards {m['looks']:g} degrees on the compass")
    if what == "check":
        sys.exit(0 if check(h, m, d) else 1)
    if what == "deploy":
        deploy(h, m, d)


if __name__ == "__main__":
    main()
