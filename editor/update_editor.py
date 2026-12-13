"""Writes editor-data.js: the device catalogue and the layout shown by floorplan-editor.html.

Usage:  python update_editor.py          (reads Home Assistant, read only, token in ~/ha_temp_token.txt)
        python update_editor.py --no-ha
To add a new device: one line in CATALOGUE and run again. The script warns when an entity does not exist
in Home Assistant, or when Home Assistant has a Zigbee or Shelly light/socket that is missing here.
"""
import argparse
import json
import os
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
HA = os.environ.get("HA_URL", "http://192.0.2.10:8123")


def d(ent, name, kind, room, height, pos=None, off_plan=False):
    """pos = (x, y), or (x, y, length, rotation) for LED strips; None = not placed yet."""
    return {"ent": ent, "name": name, "type": kind, "room": room, "height": height, "pos": pos, "offPlan": off_plan}


PREFIX = "light.living_"
CATALOGUE = [
    d("light.sofa_light", "Sofa light", "light", "Living room", 1.0),
    d(PREFIX + "living_lamp", "Living room lamp", "light", "Living room", 1.0),
    d(PREFIX + "kitchen_lamp", "Kitchen lamp", "light", "Kitchen", 1.0),
    d(PREFIX + "sink_lamp", "Sink lamp", "light", "Kitchen", 1.0),
    d(PREFIX + "countertop_led", "Countertop LED", "strip", "Kitchen", 1.3),
    d(PREFIX + "plinth_led", "Plinth LED", "strip", "Kitchen", 0.1),
    d(PREFIX + "island_led", "Island LED", "strip", "Kitchen", 0.85),
    d("switch.living_balcony_lamp", "Living balcony lamp", "light", "Balconies", 1.0),
    d("switch.kitchen_balcony_lamp", "Kitchen balcony lamp", "light", "Balconies", 1.0),
    d("switch.hall_lamp", "Hall lamp", "light", "Hall", 1.0),
    d("switch.bedroom_lamp", "Bedroom lamp", "light", "Bedroom", 1.0),
    d("switch.dressing_lamp", "Dressing lamp", "light", "Dressing room", 1.0),
    d("switch.office_light", "Office neon", "light", "Office", 1.0),

    d("switch.living_tv_socket", "Living room TV socket", "socket", "Living room", 0.3),
    d("switch.balcony_socket", "Switched balcony socket", "socket", "Balconies", 0.3),
    d("switch.dryer_socket", "Tumble dryer", "socket", "Laundry", 0.9),
    d("switch.example_washer", "Washing machine", "socket", "Laundry", 0.9),
    d("switch.cellar_socket", "Cellar socket", "socket", "Cellar", 0.3, off_plan=True),
    d("switch.garage_main_rack", "Garage rack", "socket", "Garage", 0.3, off_plan=True),
    d("switch.garage_audio_rack", "Audio rack", "socket", "Garage", 0.3, off_plan=True),

    d("sensor.living_oven", "Oven", "appliance", "Kitchen", 1.06),
    d("sensor.living_steam_microwave", "Steam oven + microwave", "appliance", "Kitchen", 1.6),
    d("sensor.living_dishwasher_operation_state", "Dishwasher", "appliance", "Kitchen", 0.6),
    d("sensor.living_hob_operation_state", "Hob", "appliance", "Kitchen", 0.93),
    d("sensor.living_hood_operation_state", "Hood", "appliance", "Kitchen", 1.58),

    d("cover.living_blind_3", "Living blind 3", "blind", "Living room", 0.9),
    d("cover.living_blind_2", "Living blind 2", "blind", "Living room", 0.9),
    d("cover.living_blind_1", "Living blind 1", "blind", "Living room", 0.9),
    d("cover.kitchen_balcony_blind", "Kitchen balcony blind", "blind", "Kitchen", 0.9),
    d("cover.kitchen_window_blind", "Kitchen window blind", "blind", "Kitchen", 0.9),
    d("cover.office_blind", "Office blind", "blind", "Office", 0.9),
    d("cover.ensuite_blind", "En-suite blind", "blind", "En-suite bathroom", 0.9),
    d("cover.bedroom_blind", "Bedroom blind", "blind", "Bedroom", 0.9),
    d("cover.guest_bathroom_blind", "Guest bathroom blind", "blind", "Guest bathroom", 0.9),
    d("cover.dressing_blind", "Dressing blind", "blind", "Dressing room", 0.9),
    d("cover.living_awning", "Living awning", "awning", "Balconies", 0.5),
    d("cover.kitchen_awning", "Kitchen awning", "awning", "Balconies", 0.5),
]

# entity names used by files saved with the previous editor version
RENAMES = {
    "light.old_island_relay": PREFIX + "island_led",
}
# Zigbee/Shelly entities deliberately left out of the editor (garage relays, irrigation, service switches)
IGNORED = ("garage_door", "irrigation", "silence", "permit_join", "find_switch", "child_lock", "led_enable",
           "indicator", "turbo", "power_on_state", "calibration", "motor_reversal", "go_echarger")


def check():
    token = open(os.path.expanduser("~/ha_temp_token.txt"), encoding="utf-8-sig").read().strip()
    head = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    with urllib.request.urlopen(urllib.request.Request(HA + "/api/states", headers=head), timeout=30) as r:
        states = {s["entity_id"] for s in json.load(r)}
    known = {c["ent"] for c in CATALOGUE}
    print("catalogue:", len(known), "| not found in HA:", sorted(known - states) or "none")
    q = {"template": "{{ (integration_entities('mqtt') + integration_entities('shelly'))|join(',') }}"}
    with urllib.request.urlopen(urllib.request.Request(HA + "/api/template", json.dumps(q).encode(), head), timeout=30) as r:
        found = r.read().decode().split(",")
    new = [e for e in found if e.split(".")[0] in ("light", "switch") and e in states and e not in known
             and not any(x in e for x in IGNORED)]
    print("in HA but not in the editor:", sorted(new) or "none")


def main(no_ha):
    with open(os.path.join(HERE, "home-layout.json"), encoding="utf-8") as fh:
        base = json.load(fh)
    if not no_ha:
        check()
    data = {"catalogue": CATALOGUE, "renames": RENAMES, "base": base}
    with open(os.path.join(HERE, "editor-data.js"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("// Generated by update_editor.py: do not edit by hand.\nwindow.CASA = "
                 + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print("editor-data.js written")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-ha", action="store_true")
    main(ap.parse_args().no_ha)
