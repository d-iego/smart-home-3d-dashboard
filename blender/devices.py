"""Home Assistant devices: reading the floor plan editor file (format version 2) and building the control popups.

Used by config3d.py, overlay_buttons.py and room_dashboard.py. The layout file is only read, never written.
Item types: "light", "strip" (LED strip), "socket", "appliance", "blind", "awning", plus walls and furniture.
"""
import json
import math
import os

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "editor", "home-layout.json")
PREFIX = "light.living_"     # common prefix of the kitchen and living room lights


def all_items():
    with open(DATA, encoding="utf-8") as fh:
        return json.load(fh)["items"]


def _ends(m):
    """The two ends of a strip (clockwise rotation on the plan, 0 = horizontal)."""
    r, h = math.radians(m["rotation"]), m["width"] / 2
    dx, dy = round(math.cos(r) * h, 3), round(-math.sin(r) * h, 3)
    return (m["x"] - dx, m["y"] - dy, m["x"] + dx, m["y"] + dy)


def strips():
    """{entity: [(x0, y0, x1, y1, height), ...]}: an L-shaped strip is made of several segments."""
    out = {}
    for m in all_items():
        if m["type"] == "strip":
            out.setdefault(m["entity"], []).append((*_ends(m), m.get("height", 0.1)))
    return out


def light_points(segments, step=0.75):
    """Light sources along the segments. Low strips sit under the furniture, so the light is moved slightly outwards."""
    out = []
    for x0, y0, x1, y1, z in segments:
        n = max(2, round(math.hypot(x1 - x0, y1 - y0) / step) + 1)
        horizontal = abs(x1 - x0) >= abs(y1 - y0)
        ox, oy = (0.0, -0.06) if horizontal else (-0.05, 0.0)
        if z > 0.5:
            ox, oy = 0.0, -0.12 if horizontal else 0.0
        out += [(round(x0 + (x1 - x0) * i / (n - 1) + ox, 3), round(y0 + (y1 - y0) * i / (n - 1) + oy, 3)) for i in range(n)]
    return out


def furniture():
    """Furniture, lights, blinds and awnings. Each LED strip becomes a single "light" (its longest segment);
    sockets and appliances are not furniture: read them with sockets() and appliance_positions()."""
    items = all_items()
    longest = {}
    for m in items:
        if m["type"] == "strip" and m["width"] > longest.get(m["entity"], {}).get("width", 0):
            longest[m["entity"]] = m
    out = [m for m in items if m["type"] not in ("strip", "socket", "appliance")]
    return out + [{**m, "type": "light", "z": m.get("height", 0.1)} for m in longest.values()]


def sockets():
    return [m for m in all_items() if m["type"] == "socket"]


def appliance_positions():
    """{appliance state entity: (x, y, height)} as placed in the editor."""
    return {m["entity"]: (m["x"], m["y"], m.get("height", 1.0)) for m in all_items() if m["type"] == "appliance"}


# ---------------------------------------------------------------- sockets: chained confirmations
# entity -> (warning shown to the user, number of confirmation popups: 2, or 3 in the garage)
SOCKETS = {
    "switch.living_tv_socket": ("The television will be switched off or back on.", 2),
    "switch.balcony_socket": ("This socket should normally stay on.", 2),
    "switch.cellar_socket": ("Power supply of the cellar socket.", 2),
    "switch.dryer_socket": ("Cutting the power interrupts the running cycle.", 2),
    "switch.example_washer": ("Cutting the power interrupts the running cycle.", 2),
    "switch.garage_main_rack": ("GARAGE: rack power supply, the home may lose its network.", 3),
    "switch.garage_audio_rack": ("GARAGE: audio rack power supply.", 3),
}


def confirm(entity, name):
    """tap_action: chained browser_mod popups; the socket only toggles from the button of the last one."""
    warning, steps = SOCKETS[entity]
    action = {"service": "switch.toggle", "data": {"entity_id": entity}}
    for step in range(steps, 0, -1):
        last = step == steps
        title = f"⚠️ Warning: {name}" if step == 1 else f"Confirmation {step}/{steps}: {name}"
        text = f"**{warning}**\n\n" + ("Last confirmation: switch the socket now?" if last
                                        else "Do you want to continue?")
        action = {"service": "browser_mod.popup",
                  "data": {"title": title, "content": text, "right_button": "Yes, switch" if last else "Continue",
                           "right_button_action": action, "left_button": "Cancel"}}
    return {"action": "fire-dom-event", "browser_mod": action}


# ---------------------------------------------------------------- appliance popups
def _tile(entity, name, icon=None, **kw):
    card = {"type": "tile", "entity": entity, "name": name, **kw}
    if icon:
        card["icon"] = icon
    return card


def _toggle(entity, name, icon=None, question=None):
    tap = {"action": "toggle"}
    if question:
        tap["confirmation"] = {"text": question}
    return _tile(entity, name, icon, tap_action=tap, icon_tap_action=tap)


def _press(entity, name, icon, question):
    tap = {"action": "perform-action", "perform_action": "button.press", "target": {"entity_id": entity},
           "confirmation": {"text": question}}
    return _tile(entity, name, icon, hide_state=True, tap_action=tap, icon_tap_action=tap)


def _readings(rows, title):
    return {"type": "entities", "title": title,
            "entities": [{"entity": e, "name": n} for e, n in rows]}


def _grid(*cards):
    return {"type": "grid", "columns": 2, "square": False, "cards": list(cards)}


def _oven(prefix, label):
    s = "sensor.living_" + prefix
    b = "binary_sensor.living_" + prefix + "_"
    return [
        _grid(_toggle("light.living_" + prefix + "_light", "Light", "mdi:lightbulb"),
              _toggle("switch.living_" + prefix + "_power", "On / off", "mdi:power",
                      f"Turn on or off: {label}?")),
        _readings([(s, "State"), (s + "_programme", "Programme"), (s + "_programme_phase", "Phase"),
                   (s + "_temperature", "Temperature"), (s + "_target_temperature", "Target temperature"),
                   (s + "_remaining_time", "Time left"), (s + "_elapsed_time", "Time elapsed"),
                   (s + "_finish", "Finishes"), (b + "door", "Door"), (b + "problem", "Problem"),
                   (b + "remote_control", "Remote control")], "Status"),
    ]


_DW = "living_dishwasher"        # dishwasher
_HOOD = "living_hood"
_HOB = "living_hob"

# x, y, z = position in metres; w, h = touchable size in the 3D view; state = entity shown on the button.
# "drawing" values are icon names understood by the 3D card.
APPLIANCES = [
    {"key": "oven", "name": "Oven", "icon": "mdi:stove", "drawing": "forno", "x": 5.60, "y": 4.60, "z": 1.06,
     "w": 0.6, "h": 0.55, "state": "sensor.living_oven", "cards": _oven("oven", "Oven")},
    {"key": "steam_oven", "name": "Steam oven + microwave", "icon": "mdi:microwave", "drawing": "forno",
     "x": 5.60, "y": 4.60, "z": 1.60, "w": 0.6, "h": 0.42, "state": "sensor.living_steam_microwave",
     "cards": _oven("steam_microwave", "Steam oven + microwave")},
    {"key": "dishwasher", "name": "Dishwasher", "icon": "mdi:dishwasher", "drawing": "lavastoviglie",
     "x": 7.60, "y": 2.60, "z": 0.60, "w": 0.6, "h": 0.6, "state": f"sensor.{_DW}_operation_state", "cards": [
         _grid(_toggle(f"switch.{_DW}_power", "On / off", "mdi:power", "Turn the dishwasher on or off?"),
               _press(f"button.{_DW}_stop_programme", "Stop", "mdi:stop-circle", "Stop the programme?")),
         _tile(f"select.{_DW}_selected_programme", "Selected programme", "mdi:format-list-bulleted",
               features=[{"type": "select-options"}]),
         _tile(f"select.{_DW}_active_programme", "Start now", "mdi:play-circle",
               features=[{"type": "select-options"}]),
         _grid(_toggle(f"switch.{_DW}_intensive_zone", "Intensive zone"), _toggle(f"switch.{_DW}_vario_speed", "Vario speed +"),
               _toggle(f"switch.{_DW}_half_load", "Half load"), _toggle(f"switch.{_DW}_extra_dry", "Extra dry"),
               _toggle(f"switch.{_DW}_hygiene", "Hygiene +")),
         _tile(f"number.{_DW}_start_in_relative", "Delayed start", "mdi:timer-outline",
               features=[{"type": "numeric-input", "style": "buttons"}]),
         _readings([(f"sensor.{_DW}_operation_state", "State"), (f"sensor.{_DW}_programme_progress", "Progress"),
                    (f"sensor.{_DW}_programme_finish_time", "Finishes"), (f"sensor.{_DW}_door", "Door"),
                    (f"binary_sensor.{_DW}_remote_start", "Remote start")], "Status")]},
    {"key": "hob", "name": "Hob", "icon": "mdi:pot-steam", "drawing": "forno",
     "x": 6.80, "y": 4.65, "z": 0.93, "w": 0.79, "h": 0.12, "state": f"sensor.{_HOB}_operation_state", "cards": [
         _grid(_toggle(f"switch.{_HOB}_power", "On / off", "mdi:power", "Turn the hob on or off?"),
               _toggle(f"switch.{_HOB}_child_lock", "Child lock", "mdi:lock-outline")),
         _tile(f"number.{_HOB}_alarm_clock", "Timer", "mdi:timer-outline",
               features=[{"type": "numeric-input", "style": "buttons"}]),
         _readings([(f"sensor.{_HOB}_operation_state", "State"), (f"binary_sensor.{_HOB}_connectivity", "Connected")], "Status")]},
    {"key": "hood", "name": "Hood", "icon": "mdi:fan", "drawing": "ventola",
     "x": 6.80, "y": 4.55, "z": 1.58, "w": 0.89, "h": 0.46, "state": f"sensor.{_HOOD}_operation_state", "cards": [
         _grid(_toggle(f"light.{_HOOD}_functional_light", "Lighting", "mdi:lightbulb"),
               _toggle(f"light.{_HOOD}_ambient_light", "Ambient light", "mdi:led-strip-variant"),
               _toggle(f"switch.{_HOOD}_power", "On / off", "mdi:power"),
               _press(f"button.{_HOOD}_stop_programme", "Stop", "mdi:stop-circle", "Stop the hood?")),
         _tile(f"select.{_HOOD}_active_programme", "Extraction", "mdi:fan", features=[{"type": "select-options"}]),
         _readings([(f"sensor.{_HOOD}_operation_state", "State"), (f"sensor.{_HOOD}_programme_progress", "Progress")], "Status")]},
]


def popup(a):
    """Data for browser_mod.popup: everything that can be done with the appliance."""
    return {"service": "browser_mod.popup",
            "data": {"title": a["name"], "content": {"type": "vertical-stack", "cards": a["cards"]}}}


def popup_action(a):
    return {"action": "fire-dom-event", "browser_mod": popup(a)}


# same cabinet column = a single button, then you choose inside
GROUPS = [
    {"key": "ovens", "name": "Ovens", "icon": "mdi:stove", "members": ["oven", "steam_oven"]},
    {"key": "cooking", "name": "Hob and hood", "icon": "mdi:pot-steam", "members": ["hob", "hood"]},
]


def members(g):
    return [a for a in APPLIANCES if a["key"] in g["members"]]


def group_of(key):
    return next((g for g in GROUPS if key in g["members"]), None)


def group_popup(g):
    """The two appliances side by side (a tap opens their controls) and their status below."""
    buttons, rows = [], []
    for a in members(g):
        tap = popup_action(a)
        buttons.append(_tile(a["state"], a["name"], a["icon"], tap_action=tap, icon_tap_action=tap, vertical=True))
        rows.append((a["state"], a["name"]))
        if a["key"] in ("oven", "steam_oven"):
            rows += [(a["state"] + "_temperature", f"{a['name']}: temperature"),
                     (a["state"] + "_remaining_time", f"{a['name']}: time left")]
    cards = [_grid(*buttons), _readings(rows, "Status")]
    return {"service": "browser_mod.popup", "data": {"title": g["name"], "content": {"type": "vertical-stack", "cards": cards}}}


def used_entities(node=None):
    """Every entity referenced by the popups (to check that they exist)."""
    node = [a["cards"] for a in APPLIANCES] if node is None else node
    if isinstance(node, dict):
        for k, v in node.items():
            if k in ("entity", "entity_id") and isinstance(v, str):
                yield v
            else:
                yield from used_entities(v)
    elif isinstance(node, list):
        for v in node:
            yield from used_entities(v)
