"""Puts the rendered images on the blue background (black for the single-light layers).

Usage: python compose.py <png_folder> <jpg_folder>
File names come from the render: "light_" marks a single-light layer, "_night" the night image.
"""
import os
import sys
from PIL import Image
src, dst = sys.argv[1], sys.argv[2]
names = sorted(f[:-4] for f in os.listdir(src) if f.endswith(".png"))
for n in names:
    im = Image.open(f"{src}/{n}.png").convert("RGBA")
    w, h = im.size
    # single-light layers go on black: with the "screen" blend mode black changes nothing
    top, bot = ((0, 0, 0), (0, 0, 0)) if "light_" in n else ((30, 40, 64), (9, 12, 22))
    col = Image.new("RGBA", (1, h))
    for y in range(h):
        col.putpixel((0, y), tuple(int(a + (b - a) * y / (h - 1)) for a, b in zip(top, bot)) + (255,))
    bg = col.resize((w, h))
    bg.alpha_composite(im)
    if "light_" in n:                             # pure black: background noise would add up across lights
        bg = bg.convert("RGB").point(lambda v: max(0, round((v - 7) * 255 / 248)))
    if n.endswith("_night"):                     # with all lights off the home must stay readable
        bg = bg.convert("RGB").point(lambda v: round(255 * (v / 255) ** 0.68))
    bg.convert("RGB").save(f"{dst}/{n}.jpg", quality=90)
