"""Writes the 3D card configuration (scheda_ha/casa.config.js) from ../editor/home-layout.json.

Usage: python config3d.py, then rebuild the card with the kit's build script.
Names such as "ceiling_living" or "tapparella_" are object names in the 3D model, and the Italian and
French keys of the returned dictionary are the configuration format of the card.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(HERE, "..", "blender"))
import devices  # noqa: E402

SLUG = {"cover.living_blind_3": "living3", "cover.living_blind_2": "living2", "cover.living_blind_1": "living1",
        "cover.kitchen_balcony_blind": "kitchen_balcony", "cover.kitchen_window_blind": "kitchen_window",
        "cover.office_blind": "office", "cover.ensuite_blind": "ensuite", "cover.bedroom_blind": "bedroom",
        "cover.guest_bathroom_blind": "guest_bathroom", "cover.dressing_blind": "dressing",
        "cover.living_awning": "living_awning", "cover.kitchen_awning": "kitchen_awning"}
PREFIX = devices.PREFIX
LIGHT_OBJECTS = {PREFIX + "living_lamp": "ceiling_living", "light.sofa_light": "floor_lamp_sofa",
        PREFIX + "kitchen_lamp": "ceiling_kitchen", PREFIX + "sink_lamp": "spot_sink",
        PREFIX + "countertop_led": "strip_countertop", PREFIX + "plinth_led": "strip_plinth",
        PREFIX + "island_led": "strip_island", "switch.living_balcony_lamp": "lamp_balcony",
        "switch.kitchen_balcony_lamp": "lamp_balcony_kitchen", "switch.hall_lamp": "ceiling_hall",
        "switch.bedroom_lamp": "ceiling_bedroom", "switch.dressing_lamp": "ceiling_dressing",
        "switch.office_light": "bar_office"}
ROOMS = {"living": "Living room", "kitchen": "Kitchen", "hall": "Hall", "office": "Office", "bedroom": "Bedroom",
          "dressing": "Dressing room", "ensuite": "En-suite bathroom", "guest_bathroom": "Guest bathroom",
          "living_balcony": "Living room balcony", "kitchen_balcony": "Kitchen balcony"}


def _decal(kind, x, y, z, w, h, rx=0.0):
    """Sharp appliance front: x, y as in the model, z height; rx = tilt in degrees (-90 = lying flat)."""
    return {"tipo": kind, "pos": [round(x, 4), round(z, 4), round(-y, 4)], "w": w, "h": h, "rx": rx}


# the real kitchen appliances (sizes from the manufacturers' data sheets)
DECALS = [
    _decal("induzione_siemens", 6.80, 4.656, 0.9225, 0.792, 0.512, -90),
    _decal("forno_miele", 5.60, 4.66 - 0.0235, 1.063, 0.596, 0.596),
    _decal("vaporiera_miele", 5.60, 4.66 - 0.0235, 1.5975, 0.596, 0.455),
    _decal("cappa_siemens", 6.80, 4.6101 - 0.003, 1.55, 0.890, 0.457, -23.2),
]


def build():
    items = devices.furniture()
    entities, labels, icons = {}, {}, {}
    for m in items:
        ent = m.get("entity")
        if ent in LIGHT_OBJECTS:
            entities[LIGHT_OBJECTS[ent]], labels[LIGHT_OBJECTS[ent]] = ent, m["name"]
        elif ent in SLUG:
            slug = SLUG[ent]
            if m["type"] == "awning":                       # awning
                key = slug
            else:
                key = "tapparella_" + slug
                entities["telo:telo_" + slug] = ent        # the panel that moves up and down
            entities[key], labels[key], icons[key] = ent, m["name"], "tenda"
    # appliances: touchable objects without baked light; a tap opens the control popup
    extra, popups, duplicates = {}, {}, []
    for a in devices.APPLIANCES:
        key = "elettrodomestico:" + a["state"]
        x, y, z, w, h = a["x"], a["y"], a["z"], a["w"] / 2, a["h"] / 2
        extra[key] = {"stanza": "kitchen", "sopra": False,
                      "box": [round(v, 3) for v in (x - w, z - h, -y - 0.05, x + w, z + h, -y + 0.05)]}
        g = devices.group_of(a["key"])
        popups[key] = devices.group_popup(g) if g else devices.popup(a)
        labels[key], icons[key] = a["name"], a["drawing"]
        if g:                                      # one button per group, as in the image-based view
            first = g["members"][0] == a["key"]
            if first:
                labels[key] = g["name"]
                if g["key"] == "cooking":
                    icons[key] = "fuoco"
            else:
                duplicates.append(key)
    # sockets: one touchable object each; a tap opens the confirmations, never a direct toggle
    for m in devices.sockets():
        ent = m["entity"]
        key = "presa:" + ent
        x, y, z = m["x"], m["y"], m.get("height", 0.3)
        room = "living_balcony" if y < -0.2 else "kitchen" if x > 5.39 else "living"
        n = 2
        while key in extra:                        # same socket in two places (back to back): two buttons
            key, n = f"presa:{ent}#{n}", n + 1
        extra[key] = {"stanza": room, "sopra": False,
                      "box": [round(v, 3) for v in (x - 0.08, z - 0.08, -y - 0.08, x + 0.08, z + 0.08, -y + 0.08)]}
        popups[key], labels[key], icons[key] = devices.confirm(ent, m["name"])["browser_mod"], m["name"], "presa"
    return {"finestre": popups, "entita": entities, "sorgenti_tv": {}, "segnali": [], "soglia_sete": {}, "porte": {}, "viste": {k: k for k in ROOMS},
            "nomi_stanze": ROOMS, "nomi_brevi": labels, "oggetti_extra": extra,
            "pannello": {"sotto_a": [], "mai": [], "profili": []},
            "motore": {"piani": ["terra"], "vuoto_scala": None, "esterni": ["living_balcony", "kitchen_balcony"],
                       "angolo_casa": 0.45, "inclinazione_casa": 0.72, "zoom_casa": 0.73, "limite_rotazione": None, "angoli": {},
                       "stanze_unite": [["living", "kitchen", "hall"]], "stanze_aperte": ["hall"],
                       "tende_sole": [], "tv": {}, "icone": icons, "adesivi": DECALS,
                       # the kitchen shows "Ovens", "Hob and hood" and the dishwasher; living room and hall show none
                       "nascondi_in": {"kitchen": duplicates, **{k: [f for f in popups if f.startswith("elettrodomestico:")] for k in ("living", "hall")}}},
            "nomi_piani": {"terra": {"nome": "Home", "arrivo": "at home", "panoramica": "Whole home"}}}


if __name__ == "__main__":
    text = ("// Generated by dashboard/config3d.py: do not edit by hand.\n"
            "export default " + json.dumps(build(), indent=2, ensure_ascii=False) + ";\n")
    with open(os.path.join(ROOT, "scheda_ha", "casa.config.js"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    cfg = build()
    print(len(cfg["entita"]), "links;", len(set(cfg["entita"].values())), "devices")
