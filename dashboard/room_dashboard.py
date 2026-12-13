"""The "home3d-rooms" dashboard: the cards shown under the 3D home (one view per room, plus "home").

Usage:  python room_dashboard.py            checks the entities (read only) and writes rooms.json
        python room_dashboard.py --apply    creates or updates this dashboard only (ask first)
        python room_dashboard.py --remove   deletes it
Token: ~/ha_temp_token.txt   URL: HA_WS environment variable
"""
import argparse
import asyncio
import json
import os

import websockets

import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender"))
import devices  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
URL_PATH = "home3d-rooms"


def heading(text, icon):
    return {"type": "heading", "heading": text, "icon": icon}


def tile(entity, name, icon=None, **kw):
    card = {"type": "tile", "entity": entity, "name": name, **kw}
    if icon:
        card["icon"] = icon
    return card


def light(entity, name, icon="mdi:lightbulb"):
    toggle = {"action": "toggle"}
    return tile(entity, name, icon, tap_action=toggle, icon_tap_action=toggle)


def cover(entity, name, icon=None):
    return tile(entity, name, icon, features=[{"type": "cover-open-close"}])


def awning(entity, name):
    # no direct buttons: the control dialog opens, so it cannot be deployed by accident
    return tile(entity, name, "mdi:awning-outline")


def thermostat(number, name):
    return tile(f"climate.thermostat_{number}", name, features=[{"type": "target-temperature"}])


def look(entity, name, icon=None):
    """Read only."""
    return tile(entity, name, icon, tap_action={"action": "none"}, icon_tap_action={"action": "none"})


def script(entity, name, icon, question=None):
    tap = {"action": "perform-action", "perform_action": "script.turn_on", "target": {"entity_id": entity}}
    if question:
        tap["confirmation"] = {"text": question}
    return tile(entity, name, icon, hide_state=True, tap_action=tap, icon_tap_action=tap)


def appliance(a):
    tap = devices.popup_action(a)
    return tile(a["state"], a["name"], a["icon"], tap_action=tap, icon_tap_action=tap)


def socket(entity, name, icon="mdi:power-socket-ch"):
    tap, off = devices.confirm(entity, name), {"action": "none"}
    return tile(entity, name, icon, tap_action=tap, icon_tap_action=tap, hold_action=off, double_tap_action=off, icon_hold_action=off)


def group(g):
    tap = {"action": "fire-dom-event", "browser_mod": devices.group_popup(g)}
    return tile(devices.members(g)[0]["state"], g["name"], g["icon"], tap_action=tap, icon_tap_action=tap)


def view(path, title, *groups):
    return {"title": title, "path": path, "type": "sections", "max_columns": 4,
            "sections": [{"type": "grid", "cards": [heading(h, i), *cards]} for h, i, *cards in groups]}


PREFIX = devices.PREFIX
LIGHTS = [PREFIX + "living_lamp", "light.sofa_light", PREFIX + "kitchen_lamp", PREFIX + "sink_lamp",
          PREFIX + "island_led", "light.living_countertop_led", "light.living_plinth_led", "switch.living_balcony_lamp", "switch.kitchen_balcony_lamp",
          "switch.hall_lamp", "switch.bedroom_lamp", "switch.dressing_lamp", "switch.office_light",
          "light.office_led", "light.office_switch_led"]

ALL_OFF = {"action": "perform-action", "perform_action": "homeassistant.turn_off", "target": {"entity_id": LIGHTS},
           "confirmation": {"text": "Turn off all lights?"}}

# living room blind numbers are the ones the household uses (same names as in the editor)
SALON_BLINDS = [cover("cover.living_blind_3", "Living blind 5"), cover("cover.living_blind_2", "Living blind 4"),
                cover("cover.living_blind_1", "Living blind 3"), cover("cover.all_living_blinds", "All 3 blinds")]

CONFIG = {"views": [
    view("home", "Home",
         ("Quick actions", "mdi:gesture-tap",
          script("script.good_morning", "Morning", "mdi:weather-sunset-up", "Run “Morning”?"),
          script("script.good_night", "Good night", "mdi:weather-night", "Run “Good night”?"),
          script("script.open_living_blinds", "Open living room", "mdi:blinds-open", "Open the living room and kitchen blinds?"),
          script("script.close_living_blinds", "Close living room", "mdi:blinds", "Close the living room and kitchen blinds?"),
          script("script.stop_living_blinds", "STOP blinds", "mdi:stop-circle"),
          {"type": "tile", "entity": PREFIX + "living_lamp", "name": "All lights off", "icon": "mdi:power", "hide_state": True,
           "tap_action": ALL_OFF, "icon_tap_action": ALL_OFF}),
         ("Climate", "mdi:thermometer",
          look("sensor.outdoor_temperature", "Outside"), look("sensor.living_room_temperature", "Inside"),
          {"type": "weather-forecast", "entity": "weather.forecast_home", "show_forecast": False}),
         ("Keep an eye on", "mdi:shield-home",
          look("binary_sensor.front_door_contact", "Front door"),
          look("binary_sensor.living_window_contact", "Living room window"),
          look("binary_sensor.kitchen_window_contact", "Kitchen window"),
          look("binary_sensor.smoke_detector", "Smoke"),
          look("binary_sensor.garage_door_1_open_close_contact", "Garage 1"),
          look("binary_sensor.garage_door_2_open_close_contact", "Garage 2"))),
    view("living", "Living room",
         ("Lights", "mdi:lightbulb-group", light(PREFIX + "living_lamp", "Living room lamp", "mdi:ceiling-light"),
          light("light.sofa_light", "Sofa light", "mdi:floor-lamp")),
         ("Sockets", "mdi:power-socket-ch", socket("switch.living_tv_socket", "Living room TV", "mdi:television")),
         ("Blinds", "mdi:blinds", *SALON_BLINDS, awning("cover.living_awning", "Living awning")),
         ("Heating", "mdi:radiator", thermostat(6, "Living room and kitchen"),
          look("sensor.living_room_temperature", "Temperature"), look("sensor.living_room_humidity", "Humidity"),
          look("binary_sensor.living_window_contact", "Window"))),
    view("kitchen", "Kitchen",
         ("Lights", "mdi:lightbulb-group", light(PREFIX + "kitchen_lamp", "Kitchen lamp", "mdi:ceiling-light"),
          light(PREFIX + "sink_lamp", "Sink", "mdi:faucet"), light(PREFIX + "island_led", "Island LED", "mdi:countertop"),
          light("light.living_countertop_led", "Countertop", "mdi:led-strip-variant"),
          light("light.living_plinth_led", "Plinth", "mdi:led-strip")),
         ("Appliances", "mdi:stove", *[group(g) for g in devices.GROUPS],
          *[appliance(a) for a in devices.APPLIANCES if not devices.group_of(a["key"])]),
         ("Blinds", "mdi:blinds", cover("cover.kitchen_window_blind", "Window blind"),
          cover("cover.kitchen_balcony_blind", "Balcony blind"), awning("cover.kitchen_awning", "Kitchen awning")),
         ("Heating", "mdi:radiator", thermostat(6, "Living room and kitchen"),
          look("sensor.living_room_temperature", "Temperature"), look("sensor.living_room_humidity", "Humidity"),
          look("binary_sensor.kitchen_window_contact", "Window"), look("binary_sensor.smoke_detector", "Smoke"))),
    view("hall", "Hall",
         ("Lights", "mdi:lightbulb-group", light("switch.hall_lamp", "Hall lamp", "mdi:ceiling-light")),
         ("Heating", "mdi:radiator", thermostat(4, "Hall")),
         ("Door", "mdi:door", look("binary_sensor.front_door_contact", "Front door"))),
    view("office", "Office",
         ("Lights", "mdi:lightbulb-group", light("switch.office_light", "Neon tube", "mdi:desk-lamp"),
          light("light.office_led", "LED", "mdi:led-strip-variant"), light("light.office_switch_led", "Switch LED", "mdi:led-on")),
         ("Blind", "mdi:blinds", cover("cover.office_blind", "Office blind")),
         ("Climate", "mdi:thermometer", look("sensor.office_temperature", "Temperature"),
          look("sensor.office_humidity", "Humidity"))),
    view("bedroom", "Bedroom",
         ("Light", "mdi:lightbulb-group", light("switch.bedroom_lamp", "Bedroom lamp", "mdi:ceiling-light")),
         ("Blind", "mdi:blinds", cover("cover.bedroom_blind", "Bedroom blind")),
         ("Heating", "mdi:radiator", thermostat(5, "Bedroom"), look("sensor.bedroom_temperature", "Temperature"),
          look("sensor.bedroom_temperature_humidity", "Humidity"))),
    view("dressing", "Dressing room",
         ("Light", "mdi:lightbulb-group", light("switch.dressing_lamp", "Dressing lamp", "mdi:ceiling-light")),
         ("Blind", "mdi:blinds", cover("cover.dressing_blind", "Dressing blind")),
         ("Heating", "mdi:radiator", thermostat(1, "Dressing room"), look("sensor.dressing_temperature", "Temperature"),
          look("sensor.dressing_temperature_humidity", "Humidity"))),
    view("ensuite", "En-suite bathroom",
         ("Blind", "mdi:blinds", cover("cover.ensuite_blind", "Bathroom blind")),
         ("Heating", "mdi:radiator", thermostat(3, "En-suite bathroom"))),
    view("guest_bathroom", "Guest bathroom",
         ("Blind", "mdi:blinds", cover("cover.guest_bathroom_blind", "Bathroom blind")),
         ("Heating", "mdi:radiator", thermostat(2, "Guest bathroom"))),
    view("living_balcony", "Living room balcony",
         ("Light", "mdi:lightbulb-group", light("switch.living_balcony_lamp", "Balcony lamp", "mdi:outdoor-lamp")),
         ("Socket", "mdi:power-socket-ch", socket("switch.balcony_socket", "Balcony socket", "mdi:string-lights")),
         ("Awning", "mdi:awning-outline", awning("cover.living_awning", "Living awning")),
         ("Living room blinds", "mdi:blinds", *SALON_BLINDS),
         ("Outside", "mdi:thermometer", look("sensor.outdoor_temperature", "Temperature"), look("sensor.outdoor_humidity", "Humidity"))),
    view("kitchen_balcony", "Kitchen balcony",
         ("Light", "mdi:lightbulb-group", light("switch.kitchen_balcony_lamp", "Balcony lamp", "mdi:outdoor-lamp")),
         ("Awning", "mdi:awning-outline", awning("cover.kitchen_awning", "Kitchen awning")),
         ("Blind", "mdi:blinds", cover("cover.kitchen_balcony_blind", "Balcony blind")),
         ("Outside", "mdi:thermometer", look("sensor.outdoor_temperature", "Temperature"), look("sensor.outdoor_humidity", "Humidity"))),
]}


def entities(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key in ("entity", "entity_id"):
                yield from ([value] if isinstance(value, str) else value)
            else:
                yield from entities(value)
    elif isinstance(node, list):
        for value in node:
            yield from entities(value)


async def main(args):
    token = open(os.path.expanduser("~/ha_temp_token.txt"), encoding="utf-8-sig").read().strip()
    async with websockets.connect(os.environ["HA_WS"], max_size=None) as ws:
        await ws.recv()
        await ws.send(json.dumps({"type": "auth", "access_token": token}))
        assert json.loads(await ws.recv())["type"] == "auth_ok"
        n = 0

        async def call(kind, **kw):
            nonlocal n
            n += 1
            await ws.send(json.dumps({"id": n, "type": kind, **kw}))
            r = json.loads(await ws.recv())
            assert r.get("success"), r
            return r["result"]

        existing = {d["url_path"]: d for d in await call("lovelace/dashboards/list")}
        if args.remove:
            if URL_PATH in existing:
                await call("lovelace/dashboards/delete", dashboard_id=existing[URL_PATH]["id"])
            print("removed")
            return
        states = {s["entity_id"]: s["state"] for s in await call("get_states")}
        used = sorted(set(entities(CONFIG)))
        missing = [e for e in used if e not in states]
        print(len(CONFIG["views"]), "views,", len(used), "entities; missing:", missing or "none")
        print("unavailable right now:", [e for e in used if states.get(e) in ("unavailable", "unknown")] or "none")
        with open(os.path.join(HERE, "rooms.json"), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(CONFIG, fh, indent=1, ensure_ascii=False)
        if not args.apply:
            print("check only: nothing written to Home Assistant")
            return
        assert not missing
        if URL_PATH not in existing:
            await call("lovelace/dashboards/create", url_path=URL_PATH, title="3D rooms", icon="mdi:floor-plan",
                       show_in_sidebar=False, require_admin=False)
        await call("lovelace/config/save", url_path=URL_PATH, config=CONFIG)
        back = await call("lovelace/config", url_path=URL_PATH, force=True)
        print("written; identical:", back == CONFIG)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--remove", action="store_true")
    asyncio.run(main(ap.parse_args()))
