"""Buttons for lights, blinds and awnings over the rendered 3D picture (the image-based dashboard view).

Positions come from ../editor/home-layout.json and are projected with the same cameras used for the render
(../blender/framing.py). One format per kind of screen.
Usage:  python overlay_buttons.py --preview folder          (draws previews, does not touch Home Assistant)
        python overlay_buttons.py --apply [--backup f.json] (writes the view to Home Assistant; ask first)
        python overlay_buttons.py --remove                  (puts back the plain picture)
Token: ~/ha_temp_token.txt   URL: HA_WS environment variable
"""
import argparse
import asyncio
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "blender"))
import devices  # noqa: E402
import framing  # noqa: E402

BASE = "/local/home3d/"
VERSION = 10
DASHBOARD, VIEW = "home3d-demo", "home"
BACKGROUND = "linear-gradient(180deg, #1e2840 0%, #090c16 100%)"

# (format, button diameter in px, reference image width in px): a single picture for every screen
SCREENS = [("wide", 40, 1224)]

# button height in metres by item type; some lights set their own
Z = {"light": 1.0, "blind": 0.9, "awning": 0.5}
Z_MAX = 1.2      # walls are cut at 1.15 m: any higher and the button seems to be in the next room
COLOR = {"light": "#ffd23f", "blind": "#58a6ff", "awning": "#ff9f43", "appliance": "#4ad295", "group": "#4ad295", "socket": "#c792ff"}
SOCKET_ICONS = {"switch.living_tv_socket": "mdi:television", "switch.balcony_socket": "mdi:string-lights"}


def items():
    """Buttons on the picture, where they were placed in the editor. Ovens and hob+hood get one button per pair."""
    found = [m for m in devices.furniture() if m["type"] in Z and m.get("entity")]
    found += [m for m in devices.sockets()]
    dove = devices.appliance_positions()
    for g in devices.GROUPS:
        pos = [dove[a["state"]] for a in devices.members(g) if a["state"] in dove]
        if pos:
            x, y, z = (sum(v) / len(pos) for v in zip(*pos))
            found.append({"type": "group", "name": g["name"], "x": x, "y": y, "z": z, "group": g,
                          "entity": devices.members(g)[0]["state"]})
    for a in devices.APPLIANCES:
        if not devices.group_of(a["key"]) and a["state"] in dove:
            x, y, z = dove[a["state"]]
            found.append({"type": "appliance", "name": a["name"], "x": x, "y": y, "z": z, "app": a, "entity": a["state"]})
    return found


def lights_all():
    return [m["entity"] for m in devices.furniture() if m["type"] == "light" and m.get("entity")]


def height_of(m):
    return min(m.get("z") or m.get("height") or Z.get(m["type"], 0.9), Z_MAX)


def positions(layout, size, width):
    """Positions in %, pushing overlapping buttons just far enough apart."""
    fmt = framing.LAYOUTS[layout]
    height = width * fmt["h"] / fmt["w"]
    found = items()
    pts = []
    for m in found:
        left, top = framing.percent(layout, m["x"], m["y"], height_of(m))
        pts.append([left / 100 * width, top / 100 * height])
    need = size + 3
    for _ in range(200):
        moved = False
        for a in range(len(pts)):
            for b in range(a + 1, len(pts)):
                dx, dy = pts[b][0] - pts[a][0], pts[b][1] - pts[a][1]
                d = math.hypot(dx, dy)
                if d < need - 0.5:
                    ux, uy = (dx / d, dy / d) if d else (1.0, 0.0)
                    push_by = (need - d) / 2
                    pts[a][0] -= ux * push_by
                    pts[a][1] -= uy * push_by
                    pts[b][0] += ux * push_by
                    pts[b][1] += uy * push_by
                    moved = True
        for p in pts:
            p[0] = min(max(p[0], size / 2), width - size / 2)
            p[1] = min(max(p[1], size / 2), height - size / 2)
        if not moved:
            break
    return [(m, round(p[0] / width * 100, 2), round(p[1] / height * 100, 2)) for m, p in zip(found, pts)]


def element(m, left, top, size):
    ent, kind = m["entity"], m["type"]
    el = {
        "type": "state-icon", "entity": ent, "title": m["name"], "state_color": True,
        # lights: a tap toggles; blinds and awnings: a tap opens the controls (no accidental movement)
        "tap_action": {"action": "toggle" if kind == "light" else "more-info"},
        "hold_action": {"action": "more-info"},
        # the base circle is 40 px: other sizes scale the whole button
        "style": {"left": f"{left}%", "top": f"{top}%", "transform": f"translate(-50%,-50%) scale(calc({size / 40:.2f} / var(--zoom, 1)))",
                  "--mdc-icon-size": "24px", "width": "40px", "height": "40px",
                  "display": "flex", "align-items": "center", "justify-content": "center", "border-radius": "50%",
                  "background": "rgba(13,18,32,0.78)", "border": f"2px solid {COLOR[kind]}"},
    }
    if kind == "light":
        el["icon"] = "mdi:lightbulb"
    if kind == "group":                        # two appliances in the same column: one button
        el["icon"] = m["group"]["icon"]
        el["tap_action"] = el["hold_action"] = {"action": "fire-dom-event", "browser_mod": devices.group_popup(m["group"])}
    if kind == "appliance":
        el["icon"] = m["app"]["icon"]
        el["tap_action"] = el["hold_action"] = devices.popup_action(m["app"])
    if kind == "socket":                          # never a direct tap: warning and confirmations
        el["icon"] = SOCKET_ICONS.get(ent, "mdi:power-socket-ch")
        el["tap_action"] = el["hold_action"] = devices.confirm(ent, m["name"])
    return el


def image(name):
    return f"{BASE}{name}.jpg?v={VERSION}"


def layer(entity, state, name, blend=None):
    """Full-size image layer, visible only while the entity is in that state."""
    style = {"left": "50%", "top": "50%", "width": "100%", "pointer-events": "none"}
    if blend:
        style["mix-blend-mode"] = blend
    return {"type": "conditional", "conditions": [{"entity": entity, "state": state}],
            "elements": [{"type": "image", "image": image(name), "style": style,
                          "tap_action": {"action": "none"}, "hold_action": {"action": "none"}}]}


def picture(layout, size, width, buttons=True):
    elements = []
    if buttons:
        lights = dict.fromkeys(lights_all())
        elements.append(layer("sun.sun", "below_horizon", f"{layout}_night"))
        elements += [layer(e, "on", f"{layout}_light_" + e.replace(".", "_"), "screen") for e in lights]
        elements += [element(m, left, top, size) for m, left, top in positions(layout, size, width)]
    return {"type": "picture-elements", "image": image(f"{layout}_day"), "elements": elements}


def cards(buttons=True):
    # the map can be pinched and dragged (home-zoom.js, a resource loaded in Home Assistant)
    return [{"type": "custom:home-zoom-card", "max": 4, "card": picture(*SCREENS[0], buttons)}]


def preview(out):
    """How it will look on several screens (usable area, without the title bar)."""
    from PIL import Image, ImageDraw
    os.makedirs(out, exist_ok=True)
    for name, sw, sh in [("tablet", 1224, 743), ("ipad_pro", 1310, 968)]:
        layout, size, _ = SCREENS[0]
        fmt = framing.LAYOUTS[layout]
        w = sw
        h = round(w * fmt["h"] / fmt["w"])
        base = Image.open(os.path.join(HERE, "..", "render", f"{layout}_day.jpg")).convert("RGB").resize((w, h))
        screen = Image.new("RGB", (sw, max(sh, h) if h <= sh else h), (12, 16, 30))
        screen.paste(base, (0, 0))
        d = ImageDraw.Draw(screen)
        for m, left, top in positions(layout, size, w):
            x, y = left / 100 * w, top / 100 * h
            d.ellipse((x - size / 2, y - size / 2, x + size / 2, y + size / 2), fill=(13, 18, 32),
                      outline=COLOR[m["type"]], width=2)
        if h > sh:
            d.line((0, sh, sw, sh), fill=(255, 0, 0), width=2)
        screen.save(os.path.join(out, name + ".jpg"), quality=85)
        print(name, f"picture {w}x{h} on screen {sw}x{sh}")


async def push(buttons, backup):
    import websockets
    token = open(os.path.expanduser("~/ha_temp_token.txt"), encoding="utf-8-sig").read().strip()
    async with websockets.connect(os.environ["HA_WS"], max_size=None) as ws:
        await ws.recv()
        await ws.send(json.dumps({"type": "auth", "access_token": token}))
        assert json.loads(await ws.recv())["type"] == "auth_ok"
        n = 0

        async def call(**msg):
            nonlocal n
            n += 1
            await ws.send(json.dumps({"id": n, **msg}))
            r = json.loads(await ws.recv())
            assert r.get("success"), r
            return r["result"]

        cfg = await call(type="lovelace/config", url_path=DASHBOARD, force=True)
        if backup:
            with open(backup, "w", encoding="utf-8") as fh:
                json.dump(cfg, fh, indent=1, ensure_ascii=False)
        view = next(v for v in cfg["views"] if v.get("path") == VIEW)
        view["cards"] = cards(buttons)
        view["background"] = BACKGROUND
        view["type"] = "panel"
        await call(type="lovelace/config/save", url_path=DASHBOARD, config=cfg)
        els = view["cards"][0]["card"]["elements"]
        print(sum(e["type"] == "state-icon" for e in els), "buttons,", sum(e["type"] == "conditional" for e in els), "layers")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--remove", action="store_true")
    ap.add_argument("--backup")
    a = ap.parse_args()
    if a.preview:
        preview(a.preview)
    elif a.apply or a.remove:
        asyncio.run(push(a.apply, a.backup))
    else:
        print(json.dumps(cards(), indent=1, ensure_ascii=False))
