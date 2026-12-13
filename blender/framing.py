"""Camera framing of the home, shared by the render and by the overlay buttons (overlay_buttons.py).

For each format the camera is computed so that the home fills the picture: no cropping.
"""
import math

LENS, SENSOR = 62, 36

# outermost points of the home in metres (x, y): perimeter, balconies, protruding parts
OUTLINE = [(-2.5, 9.33), (-2.5, 13.01), (9.64, 13.01), (11.64, 4.40), (11.64, 0.0), (9.64, -0.28), (7.66, -2.30),
           (2.0, -2.30), (-0.28, 0.42), (-0.28, 6.28), (0.0, 9.33)]
POINTS = [(x, y, z) for x, y in OUTLINE for z in (-0.2, 1.18)] + [(5.46, 4.46, 1.92), (9.36, 4.46, 1.92)]

# az/el in degrees; w x h = render size
LAYOUTS = {
    "wide": {"az": -170, "el": 49, "w": 1600, "h": 972},   # tablet, iPad, PC
}


def _basis(az, el):
    a, e = math.radians(az), math.radians(el)
    off = (math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))
    fwd = tuple(-v for v in off)
    n = math.hypot(fwd[0], fwd[1])
    right = (fwd[1] / n, -fwd[0] / n, 0.0)
    up = (right[1] * fwd[2] - right[2] * fwd[1], right[2] * fwd[0] - right[0] * fwd[2], right[0] * fwd[1] - right[1] * fwd[0])
    return off, fwd, right, up


def _dot(a, b):
    return sum(i * j for i, j in zip(a, b))


def _project(point, pos, fwd, right, up, w, h):
    """Pixel (from left, from top). Sensor on the long side, like Blender's camera in AUTO mode."""
    v = tuple(p - c for p, c in zip(point, pos))
    f = LENS / SENSOR * max(w, h)
    return w / 2 + f * _dot(v, right) / _dot(v, fwd), h / 2 - f * _dot(v, up) / _dot(v, fwd)


def camera(az, el, w, h, margin=0.015):
    """Camera position and target that make the home fill the whole picture."""
    off, fwd, right, up = _basis(az, el)
    target, dist = [4.4, 5.5, 0.0], 45.0
    f = LENS / SENSOR * max(w, h)
    for _ in range(40):
        pos = [t + dist * o for t, o in zip(target, off)]
        px = [_project(p, pos, fwd, right, up, w, h) for p in POINTS]
        xs, ys = [p[0] for p in px], [p[1] for p in px]
        du = ((min(xs) + max(xs)) / 2 - w / 2) * dist / f
        dv = ((min(ys) + max(ys)) / 2 - h / 2) * dist / f
        target = [t + du * r - dv * u for t, r, u in zip(target, right, up)]
        dist *= max((max(xs) - min(xs)) / (w * (1 - 2 * margin)), (max(ys) - min(ys)) / (h * (1 - 2 * margin)))
    pos = [t + dist * o for t, o in zip(target, off)]
    return tuple(pos), tuple(target), dist


def layout_camera(name):
    c = LAYOUTS[name]
    return camera(c["az"], c["el"], c["w"], c["h"])


def percent(name, x, y, z):
    """(x, y, z) in metres -> (% from left, % from top) on the picture of that format."""
    c = LAYOUTS[name]
    off, fwd, right, up = _basis(c["az"], c["el"])
    pos, _, _ = layout_camera(name)
    u, v = _project((x, y, z), pos, fwd, right, up, c["w"], c["h"])
    return u / c["w"] * 100, v / c["h"] * 100
