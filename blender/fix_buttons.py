"""Moves the 3D buttons back onto their lamps after light baking (edits the model metadata JSON).

A button sits at the centre of the object's bounding box: for an L-shaped strip that centre falls in the middle of
the floor. Here the box becomes the longest segment drawn in the editor (as in the image-based view); for the living
room balcony lamp it goes back to the box of that lamp only. Usage: python fix_buttons.py <model_metadata.json>
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import devices  # noqa: E402

path = sys.argv[1]
with open(path, encoding="utf-8") as fh:
    meta = json.load(fh)
ent, cs = meta["ent"], devices.PREFIX
places = {m["entity"]: (m["x"], m["y"]) for m in devices.all_items() if m["type"] == "light"}
strips = devices.strips()


def set_box(key, x0, y0, x1, y1):
    b = ent[key]["box"]                             # web page coordinates: x, height, -y
    b[0], b[3], b[2], b[5] = round(x0, 3), round(x1, 3), round(-y1, 3), round(-y0, 3)


# "lamp_balcony" and "strip_plinth" are object names in the 3D model (balcony lamp, plinth strip)
x, y = places["switch.living_balcony_lamp"]
set_box("lamp_balcony", x - 0.17, y - 0.17, x + 0.17, y + 0.17)
x0, y0, x1, y1, _ = max(strips[cs + "plinth_led"], key=lambda t: abs(t[2] - t[0]) + abs(t[3] - t[1]))
set_box("strip_plinth", min(x0, x1), min(y0, y1) - 0.02, max(x0, x1), max(y0, y1) + 0.02)
with open(path, "w", encoding="utf-8", newline="\n") as fh:
    json.dump(meta, fh, separators=(",", ":"), ensure_ascii=False)
for k in ("lamp_balcony", "strip_plinth"):
    b = ent[k]["box"]
    print(k, "centre x=%.2f y=%.2f" % ((b[0] + b[3]) / 2, -(b[2] + b[5]) / 2))
