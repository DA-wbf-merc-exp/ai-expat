"""Draws the AI Expat logo: the Earth as the main gear of a gear train.

    python tools/make_logo.py

Writes logo.svg, logo.png and the favicon / social-card images into
site/static/img/. Everything is drawn from the numbers in this file, so the
logo can be tweaked (colours, tooth counts, which side of the globe faces us)
and regenerated at any size.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent.parent / "site" / "static" / "img"

GOLD_LIGHT = (246, 222, 138)
GOLD = (212, 175, 55)
GOLD_DARK = (168, 124, 34)
OCEAN = (11, 11, 12)

# Which point of the globe faces the viewer.
LON0, LAT0 = 17.0, 14.0

# ---------------------------------------------------------------------------
# Low-detail coastlines (longitude, latitude), drawn by hand.
# ---------------------------------------------------------------------------
AFRICA = [(-5.9, 35.8), (-2.9, 35.3), (-1.0, 35.1), (1.5, 36.5), (5.0, 36.8), (9.8, 37.3), (11.1, 36.9), (10.4, 34.3),
          (11.2, 33.2), (13.5, 32.8), (15.3, 32.3), (17.5, 31.0), (19.9, 30.5), (20.1, 32.3), (22.5, 32.8), (25.2, 31.6),
          (29.0, 30.9), (31.0, 31.5), (32.3, 31.2), (32.6, 30.0), (33.6, 27.9), (35.3, 24.5), (36.9, 22.0), (37.3, 19.0),
          (38.5, 18.0), (39.5, 15.5), (41.2, 14.6), (43.3, 12.3), (43.0, 11.5), (44.6, 10.4), (47.5, 11.2), (51.2, 11.8),
          (50.6, 9.5), (48.5, 5.5), (46.0, 2.5), (42.5, -1.0), (40.3, -2.7), (39.2, -6.5), (39.5, -9.0), (40.5, -11.0),
          (40.7, -15.0), (38.0, -17.5), (35.0, -20.0), (35.5, -23.8), (32.9, -25.8), (32.4, -28.6), (30.5, -30.8),
          (28.0, -33.0), (25.6, -34.0), (22.0, -34.2), (20.0, -34.8), (18.4, -34.0), (17.9, -32.5), (17.0, -29.5),
          (15.2, -26.7), (14.5, -22.5), (12.0, -18.0), (11.8, -15.8), (13.6, -12.4), (13.2, -9.0), (12.3, -6.0),
          (11.0, -3.8), (9.2, -1.0), (9.5, 1.0), (9.8, 3.2), (8.5, 4.6), (6.0, 4.3), (4.5, 6.3), (2.5, 6.3), (1.0, 5.9),
          (-1.8, 4.8), (-4.5, 5.2), (-7.5, 4.4), (-9.3, 6.0), (-11.5, 7.0), (-13.3, 8.5), (-13.7, 9.8), (-15.0, 11.0),
          (-16.7, 12.4), (-17.5, 14.7), (-16.5, 16.2), (-16.3, 19.0), (-17.0, 21.0), (-16.0, 23.7), (-14.5, 26.2),
          (-13.0, 27.8), (-11.3, 28.8), (-9.8, 29.8), (-9.7, 31.5), (-8.5, 33.3), (-6.8, 34.2)]
MADAGASCAR = [(49.3, -12.2), (50.5, -15.5), (48.8, -19.0), (47.2, -24.8), (45.0, -25.5), (43.5, -22.5), (44.3, -19.5),
              (44.3, -16.3), (46.5, -15.5), (48.0, -13.5)]
EURASIA = [(-5.6, 36.0), (-8.9, 37.0), (-9.5, 38.8), (-8.8, 41.2), (-9.3, 43.0), (-7.9, 43.8), (-3.5, 43.5), (-1.5, 43.4),
           (-1.2, 45.9), (-2.8, 47.5), (-4.8, 48.4), (-1.6, 48.7), (-1.9, 49.7), (0.2, 49.6), (1.6, 50.9), (3.5, 51.5),
           (4.7, 53.0), (7.1, 53.7), (8.9, 54.0), (8.2, 56.9), (10.6, 57.7), (10.3, 56.2), (10.9, 54.3), (12.5, 54.4),
           (14.2, 53.9), (18.6, 54.7), (19.8, 54.5), (21.1, 55.9), (21.1, 57.5), (22.5, 57.7), (24.4, 57.3), (24.3, 58.3),
           (23.5, 59.2), (28.0, 59.5), (30.2, 59.9), (28.5, 60.6), (25.0, 60.3), (22.9, 59.9), (21.3, 60.8), (21.5, 62.8),
           (24.6, 64.9), (25.3, 65.5), (22.2, 65.6), (21.3, 64.4), (18.0, 62.6), (17.3, 61.0), (18.9, 60.0), (16.7, 57.9),
           (16.3, 56.2), (14.3, 55.5), (12.9, 55.4), (12.5, 56.3), (11.2, 58.9), (10.5, 59.3), (8.0, 58.1), (5.5, 58.9),
           (5.0, 61.0), (5.3, 62.2), (8.5, 63.5), (11.0, 64.6), (12.5, 66.0), (14.5, 68.0), (18.0, 69.6), (23.0, 70.5),
           (25.7, 71.1), (28.5, 70.9), (31.0, 70.3), (33.0, 69.5), (36.5, 69.1), (41.0, 67.6), (40.0, 66.3), (35.0, 66.5),
           (33.0, 66.6), (34.8, 64.5), (37.5, 64.0), (40.5, 64.6), (40.0, 65.8), (43.5, 66.3), (44.2, 68.3), (46.5, 68.0),
           (53.0, 68.7), (58.5, 68.6), (60.5, 69.7), (66.0, 68.8), (68.5, 68.2), (67.0, 69.5), (67.5, 71.5), (69.0, 73.0),
           (72.5, 72.7), (73.5, 69.0), (75.0, 72.0), (80.5, 73.5), (87.0, 75.2), (98.0, 76.3), (104.3, 77.7), (112.0, 76.3),
           (113.5, 73.7), (118.0, 73.3), (127.0, 72.5), (131.0, 71.0), (140.0, 72.6), (150.0, 71.5), (160.0, 69.8),
           (170.5, 69.9), (178.0, 69.0), (179.5, 65.0), (177.5, 62.5), (170.0, 60.0), (163.5, 59.8), (162.0, 57.5),
           (163.0, 56.0), (161.8, 54.8), (158.5, 53.0), (156.7, 51.0), (155.6, 55.0), (156.5, 57.5), (159.5, 61.5),
           (154.5, 59.5), (148.0, 59.3), (142.0, 59.2), (137.5, 56.0), (135.2, 54.7), (140.5, 53.0), (141.0, 48.5),
           (138.5, 46.5), (135.5, 44.0), (131.5, 42.8), (129.7, 41.5), (127.5, 39.8), (129.4, 37.0), (129.2, 35.2),
           (126.5, 34.4), (126.2, 36.8), (126.5, 37.8), (124.8, 39.8), (121.5, 39.0), (121.7, 40.9), (119.0, 39.2),
           (118.0, 38.3), (120.5, 37.5), (122.5, 37.0), (119.3, 35.0), (121.0, 32.0), (122.0, 30.0), (120.5, 27.0),
           (118.5, 24.6), (116.0, 22.8), (113.5, 22.2), (110.5, 21.2), (108.5, 21.7), (106.7, 20.3), (105.7, 18.8),
           (108.5, 16.0), (109.3, 12.5), (107.0, 10.5), (105.0, 8.7), (104.9, 10.2), (103.0, 11.3), (100.9, 12.8),
           (100.0, 13.4), (99.3, 10.0), (100.5, 7.0), (103.4, 4.5), (104.2, 1.4), (101.3, 2.9), (100.3, 5.8), (98.3, 8.2),
           (98.6, 11.5), (97.7, 16.0), (95.4, 15.8), (94.3, 18.5), (92.3, 21.0), (91.0, 22.3), (89.0, 21.8), (87.0, 21.4),
           (85.0, 19.8), (82.3, 16.6), (80.2, 15.2), (80.2, 12.5), (79.8, 10.3), (77.6, 8.1), (76.3, 9.9), (75.0, 12.5),
           (73.5, 16.0), (72.8, 19.2), (72.7, 21.2), (70.3, 20.9), (69.0, 22.3), (68.5, 23.6), (67.3, 24.6), (64.5, 25.2),
           (61.5, 25.1), (58.0, 25.6), (57.0, 27.0), (54.7, 26.6), (51.6, 27.9), (50.2, 30.0), (48.7, 30.3), (48.2, 29.2),
           (50.2, 26.6), (50.8, 25.0), (51.6, 26.0), (51.6, 24.3), (54.0, 24.2), (56.3, 26.2), (56.6, 24.5), (58.6, 23.6),
           (59.8, 22.4), (58.5, 20.4), (57.7, 18.9), (55.0, 17.3), (52.2, 15.6), (48.7, 14.0), (45.0, 12.8), (43.5, 12.7),
           (42.8, 14.8), (42.6, 16.5), (40.5, 19.5), (39.2, 21.3), (38.0, 24.0), (36.5, 26.0), (35.0, 28.0), (34.9, 29.5),
           (34.3, 27.8), (32.9, 29.9), (32.6, 31.1), (34.2, 31.3), (35.0, 32.8), (35.9, 34.6), (36.1, 36.6), (34.5, 36.7),
           (32.5, 36.1), (30.6, 36.8), (29.0, 36.3), (27.3, 36.9), (26.3, 38.3), (26.8, 39.5), (26.2, 40.0), (26.0, 40.7),
           (24.0, 40.9), (23.3, 40.2), (22.7, 39.3), (24.0, 38.1), (23.0, 36.5), (22.4, 36.6), (21.1, 37.9), (20.0, 39.6),
           (19.4, 41.0), (19.3, 41.9), (17.5, 43.0), (15.2, 44.3), (13.8, 45.6), (12.4, 45.3), (12.6, 44.0), (13.6, 43.5),
           (14.2, 42.3), (16.1, 41.9), (18.5, 40.2), (17.0, 40.5), (16.6, 39.6), (17.1, 39.0), (16.1, 38.0), (15.7, 38.0),
           (16.2, 39.0), (15.6, 40.1), (14.3, 40.7), (12.6, 41.5), (11.1, 42.4), (10.2, 43.9), (8.8, 44.4), (7.5, 43.8),
           (6.0, 43.1), (4.0, 43.5), (3.1, 42.4), (3.2, 41.8), (0.8, 40.8), (-0.3, 39.5), (0.2, 38.8), (-0.7, 37.6),
           (-2.1, 36.7), (-4.4, 36.7)]
GREAT_BRITAIN = [(-5.7, 50.1), (-3.5, 50.3), (0.9, 50.9), (1.6, 52.6), (0.2, 53.5), (-0.5, 54.5), (-1.7, 55.7), (-2.2, 57.6),
                 (-3.5, 58.6), (-5.2, 58.4), (-6.2, 56.6), (-5.0, 55.0), (-3.2, 54.8), (-3.1, 53.3), (-4.6, 53.3),
                 (-4.2, 52.3), (-5.2, 51.8), (-3.2, 51.4), (-4.3, 51.0)]
IRELAND = [(-6.0, 52.2), (-6.1, 53.9), (-5.6, 54.6), (-6.8, 55.2), (-8.5, 54.9), (-10.0, 54.0), (-9.6, 52.9), (-10.3, 51.8),
           (-8.3, 51.6)]
ICELAND = [(-22.5, 63.9), (-18.8, 63.4), (-14.6, 64.5), (-14.0, 65.7), (-16.0, 66.5), (-20.5, 66.0), (-22.5, 66.4),
           (-24.3, 65.5), (-22.2, 65.0), (-24.0, 64.7)]
GREENLAND = [(-44.5, 59.9), (-42.0, 62.0), (-40.0, 64.5), (-34.0, 66.5), (-25.0, 69.0), (-22.0, 70.5), (-21.5, 72.5),
             (-19.0, 75.5), (-20.0, 78.5), (-17.0, 80.5), (-21.0, 82.0), (-32.0, 83.5), (-45.0, 82.5), (-58.0, 82.0),
             (-68.0, 80.5), (-73.0, 78.5), (-68.0, 76.5), (-60.0, 75.8), (-55.0, 72.5), (-54.0, 69.5), (-51.0, 68.0),
             (-53.5, 66.0), (-51.0, 63.0), (-48.5, 61.0)]
SOUTH_AMERICA = [(-35.0, -5.5), (-37.0, -10.0), (-39.0, -14.5), (-39.5, -18.0), (-41.0, -22.0), (-44.5, -23.2),
                 (-48.5, -26.0), (-48.7, -28.5), (-52.5, -33.0), (-54.5, -34.8), (-57.0, -36.5), (-58.5, -38.5),
                 (-62.0, -39.0), (-65.0, -41.5), (-65.5, -45.0), (-67.5, -46.5), (-66.0, -48.5), (-69.0, -52.0),
                 (-68.5, -54.5), (-72.0, -53.5), (-75.5, -50.0), (-74.0, -44.0), (-73.5, -39.0), (-72.0, -33.0),
                 (-71.3, -28.0), (-70.3, -20.0), (-71.5, -17.5), (-76.0, -14.0), (-78.5, -9.0), (-81.2, -5.5),
                 (-80.0, -2.5), (-80.5, 0.5), (-78.0, 2.5), (-77.5, 6.5), (-77.0, 8.5), (-75.5, 10.8), (-72.0, 12.0),
                 (-70.0, 12.0), (-66.0, 10.6), (-62.0, 10.7), (-60.0, 8.5), (-57.0, 6.0), (-52.5, 5.0), (-50.5, 1.5),
                 (-50.0, 0.0), (-48.0, -1.0), (-44.5, -2.5), (-41.0, -2.9), (-37.5, -4.5)]
NORTH_AMERICA = [(-61.0, 45.5), (-66.0, 44.0), (-70.0, 43.5), (-70.5, 41.7), (-74.0, 40.5), (-75.5, 36.0), (-78.5, 34.0),
                 (-81.0, 31.5), (-80.0, 26.0), (-81.5, 25.2), (-83.0, 29.0), (-88.0, 30.3), (-94.0, 29.5), (-97.5, 26.0),
                 (-97.5, 22.0), (-95.0, 18.5), (-91.0, 18.6), (-90.5, 21.0), (-87.0, 21.5), (-88.0, 16.0), (-84.0, 15.8),
                 (-83.3, 11.0), (-80.0, 9.0), (-83.0, 8.5), (-91.5, 14.2), (-105.0, 20.0), (-110.0, 30.0), (-125.0, 45.0),
                 (-135.0, 58.0), (-150.0, 61.0), (-165.0, 65.0), (-160.0, 70.5), (-140.0, 70.0), (-125.0, 70.0),
                 (-110.0, 68.0), (-95.0, 68.5), (-85.0, 70.0), (-80.0, 67.0), (-87.0, 64.0), (-94.0, 60.0), (-92.0, 57.0),
                 (-82.0, 55.0), (-80.0, 51.5), (-79.0, 54.5), (-77.0, 57.5), (-78.0, 62.3), (-74.0, 62.3), (-70.0, 61.0),
                 (-67.0, 58.5), (-64.5, 60.3), (-61.5, 56.5), (-56.5, 53.5), (-56.0, 51.5), (-59.5, 50.2), (-66.5, 50.2),
                 (-64.5, 48.9), (-65.5, 47.5)]
LAND = [AFRICA, MADAGASCAR, EURASIA, GREAT_BRITAIN, IRELAND, ICELAND, GREENLAND, SOUTH_AMERICA, NORTH_AMERICA]
# Inland seas, drawn back over the land in the ocean colour.
BLACK_SEA = [(28.0, 41.2), (29.0, 44.0), (30.5, 46.3), (33.5, 46.0), (33.5, 44.5), (36.5, 45.3), (38.0, 47.0), (39.0, 46.0),
             (37.5, 44.7), (40.0, 43.2), (41.6, 41.6), (39.5, 41.0), (36.5, 41.3), (35.0, 42.0), (32.0, 41.8), (30.0, 41.2)]
CASPIAN = [(49.5, 37.5), (50.5, 40.3), (49.0, 41.8), (47.5, 43.0), (47.0, 44.5), (49.0, 46.5), (51.5, 47.0), (53.0, 46.5),
           (52.5, 45.0), (51.0, 44.5), (52.8, 42.5), (52.5, 41.5), (54.0, 41.0), (53.8, 39.0), (54.0, 37.3), (52.0, 36.6)]
SEAS = [BLACK_SEA, CASPIAN]


# ---------------------------------------------------------------------------
# Geometry
# ---------------------------------------------------------------------------
def gear_points(cx, cy, teeth, pitch_radius, phase):
    """Outline of a spur gear. All gears share one tooth size so they mesh."""
    module = 2 * pitch_radius / teeth
    tip = pitch_radius + module * 0.95
    root = pitch_radius - module * 1.15
    step = 2 * math.pi / teeth
    points = []
    for k in range(teeth):
        a = phase + k * step
        for radius, offset in ((root, -0.50), (root, -0.33), (tip, -0.15), (tip, 0.0), (tip, 0.15), (root, 0.33)):
            angle = a + offset * step
            points.append((cx + radius * math.cos(angle), cy + radius * math.sin(angle)))
    return points, root, tip


def mesh_phase(theta, teeth_main, phase_main, teeth_small):
    """Rotation of a small gear so its teeth sit in the main gear's gaps at angle theta."""
    step_main = 2 * math.pi / teeth_main
    step_small = 2 * math.pi / teeth_small
    fraction = ((theta - phase_main) % step_main) / step_main
    return theta + math.pi + fraction * step_small + step_small / 2


def circle_points(cx, cy, r, n=96):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def project(lon, lat, cx, cy, radius):
    """Orthographic projection; points on the far side are pushed to the rim."""
    lam = math.radians(lon - LON0)
    phi, phi0 = math.radians(lat), math.radians(LAT0)
    x = math.cos(phi) * math.sin(lam)
    y = math.cos(phi0) * math.sin(phi) - math.sin(phi0) * math.cos(phi) * math.cos(lam)
    front = math.sin(phi0) * math.sin(phi) + math.cos(phi0) * math.cos(phi) * math.cos(lam)
    if front < 0:
        norm = math.hypot(x, y) or 1.0
        x, y = x / norm, y / norm
    return cx + radius * x, cy - radius * y, front


def densify(polygon, max_step=2.0):
    out = []
    count = len(polygon)
    for i in range(count):
        (lon1, lat1), (lon2, lat2) = polygon[i], polygon[(i + 1) % count]
        steps = max(1, int(max(abs(lon2 - lon1), abs(lat2 - lat1)) / max_step))
        for s in range(steps):
            t = s / steps
            out.append((lon1 + (lon2 - lon1) * t, lat1 + (lat2 - lat1) * t))
    return out


def globe_shapes(cx, cy, radius):
    def run(polygons):
        shapes = []
        for polygon in polygons:
            projected = [project(lon, lat, cx, cy, radius) for lon, lat in densify(polygon)]
            if sum(1 for p in projected if p[2] > 0) < 3:
                continue
            shapes.append([(x, y) for x, y, _ in projected])
        return shapes

    lines = []
    for lat in range(-60, 61, 30):
        lines.append([(lon, lat) for lon in range(-180, 181, 4)])
    for lon in range(-180, 180, 30):
        lines.append([(lon, lat) for lat in range(-90, 91, 4)])
    graticule = []
    for line in lines:
        segment = []
        for lon, lat in line:
            x, y, front = project(lon, lat, cx, cy, radius)
            if front > 0.02:
                segment.append((x, y))
            else:
                if len(segment) > 1:
                    graticule.append(segment)
                segment = []
        if len(segment) > 1:
            graticule.append(segment)
    return run(LAND), run(SEAS), graticule


def design(size=512.0):
    """All shapes of the logo in a size x size box."""
    main_teeth, main_r = 24, 150.0
    main_phase = math.radians(4)
    gears = [dict(cx=0.0, cy=0.0, teeth=main_teeth, r=main_r, phase=main_phase, main=True)]
    for teeth, degrees in ((10, -43), (8, 37)):
        r = main_r * teeth / main_teeth
        theta = math.radians(degrees)
        gears.append(dict(cx=(main_r + r) * math.cos(theta), cy=(main_r + r) * math.sin(theta), teeth=teeth, r=r,
                          phase=mesh_phase(theta, main_teeth, main_phase, teeth), main=False))
    for gear in gears:
        gear["points"], gear["root"], gear["tip"] = gear_points(gear["cx"], gear["cy"], gear["teeth"], gear["r"], gear["phase"])

    xs = [p[0] for g in gears for p in g["points"]]
    ys = [p[1] for g in gears for p in g["points"]]
    scale = (size * 0.94) / max(max(xs) - min(xs), max(ys) - min(ys))
    dx = size / 2 - scale * (max(xs) + min(xs)) / 2
    dy = size / 2 - scale * (max(ys) + min(ys)) / 2

    def move(points):
        return [(x * scale + dx, y * scale + dy) for x, y in points]

    out = {"size": size, "gears": [], "scale": scale}
    for gear in gears:
        cx, cy = gear["cx"] * scale + dx, gear["cy"] * scale + dy
        item = {"outline": move(gear["points"]), "cx": cx, "cy": cy, "main": gear["main"]}
        root = gear["root"] * scale
        if gear["main"]:
            item["globe_r"] = root - 13 * scale
            item["land"], item["seas"], item["graticule"] = globe_shapes(cx, cy, item["globe_r"])
        else:
            item["hub_r"] = root * 0.30
            item["holes"] = []
            count = 5 if gear["teeth"] >= 10 else 4
            for i in range(count):
                angle = gear["phase"] + 2 * math.pi * (i + 0.5) / count
                item["holes"].append((cx + root * 0.62 * math.cos(angle), cy + root * 0.62 * math.sin(angle), root * 0.17))
        out["gears"].append(item)
    return out


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------
def render_png(size: int, graticule: bool = True, supersample: int = 4) -> Image.Image:
    big = size * supersample
    d = design(float(big))
    gold = Image.new("L", (big, big), 0)
    ocean = Image.new("L", (big, big), 0)
    g, o = ImageDraw.Draw(gold), ImageDraw.Draw(ocean)

    def disc(draw, cx, cy, r, fill):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)

    gap = max(2, round(big / 512 * 5))
    for gear in d["gears"]:
        if not gear["main"]:
            # A thin gap keeps meshing teeth from merging into one gold blob.
            g.line(gear["outline"] + gear["outline"][:2], fill=0, width=gap, joint="curve")
        g.polygon(gear["outline"], fill=255)
    for gear in d["gears"]:
        if gear["main"]:
            r = gear["globe_r"]
            disc(g, gear["cx"], gear["cy"], r, 0)
            disc(o, gear["cx"], gear["cy"], r, 255)
            if graticule:
                width = max(1, round(big / 512 * 1.1))
                for line in gear["graticule"]:
                    g.line(line, fill=62, width=width)
            for shape in gear["land"]:
                g.polygon(shape, fill=255)
            for shape in gear["seas"]:
                g.polygon(shape, fill=0)
        else:
            disc(g, gear["cx"], gear["cy"], gear["hub_r"], 0)
            for hx, hy, hr in gear["holes"]:
                disc(g, hx, hy, hr, 0)

    gradient = Image.new("RGB", (big, big))
    gd = ImageDraw.Draw(gradient)
    for y in range(big):
        t = y / (big - 1)
        if t < 0.5:
            a, b, u = GOLD_LIGHT, GOLD, t / 0.5
        else:
            a, b, u = GOLD, GOLD_DARK, (t - 0.5) / 0.5
        gd.line([(0, y), (big, y)], fill=tuple(round(a[i] + (b[i] - a[i]) * u) for i in range(3)))

    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    image.paste(Image.new("RGB", (big, big), OCEAN), (0, 0), ocean)
    image.paste(gradient, (0, 0), gold)
    return image.resize((size, size), Image.LANCZOS)


def path(points, close=True) -> str:
    text = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    return text + (" Z" if close else "")


def circle_path(cx, cy, r) -> str:
    return (f"M{cx - r:.1f} {cy:.1f} a{r:.1f} {r:.1f} 0 1 0 {2 * r:.1f} 0 "
            f"a{r:.1f} {r:.1f} 0 1 0 {-2 * r:.1f} 0 Z")


def render_svg() -> str:
    d = design(512.0)
    rgb = lambda c: "#%02x%02x%02x" % c
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512" role="img" aria-label="AI Expat">',
             '<defs><linearGradient id="gold" x1="0" y1="0" x2="0" y2="1">'
             f'<stop offset="0" stop-color="{rgb(GOLD_LIGHT)}"/><stop offset=".5" stop-color="{rgb(GOLD)}"/>'
             f'<stop offset="1" stop-color="{rgb(GOLD_DARK)}"/></linearGradient></defs>']
    for gear in d["gears"]:
        if gear["main"]:
            ring = path(gear["outline"]) + " " + circle_path(gear["cx"], gear["cy"], gear["globe_r"])
            parts.append(f'<path fill="url(#gold)" fill-rule="evenodd" d="{ring}"/>')
            parts.append(f'<circle cx="{gear["cx"]:.1f}" cy="{gear["cy"]:.1f}" r="{gear["globe_r"]:.1f}" fill="{rgb(OCEAN)}"/>')
            lines = " ".join(path(line, close=False) for line in gear["graticule"])
            parts.append(f'<path d="{lines}" fill="none" stroke="{rgb(GOLD)}" stroke-width="1.1" opacity=".24"/>')
            land = " ".join(path(shape) for shape in gear["land"])
            parts.append(f'<path fill="url(#gold)" d="{land}"/>')
            seas = " ".join(path(shape) for shape in gear["seas"])
            parts.append(f'<path fill="{rgb(OCEAN)}" d="{seas}"/>')
        else:
            holes = " ".join(circle_path(x, y, r) for x, y, r in gear["holes"])
            body = path(gear["outline"]) + " " + circle_path(gear["cx"], gear["cy"], gear["hub_r"]) + " " + holes
            parts.append(f'<path d="{path(gear["outline"])}" fill="none" stroke="{rgb(OCEAN)}" stroke-width="5" stroke-linejoin="round"/>')
            parts.append(f'<path fill="url(#gold)" fill-rule="evenodd" d="{body}"/>')
    parts.append("</svg>")
    return "\n".join(parts)


def find_font(names, size):
    folders = [Path("C:/Windows/Fonts"), Path("/usr/share/fonts"), Path("/Library/Fonts"), Path("/System/Library/Fonts")]
    for name in names:
        for folder in folders:
            for candidate in ([folder / name] if folder.name == "Fonts" else list(folder.rglob(name))):
                if candidate.exists():
                    return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def social_card() -> Image.Image:
    """1200x630 preview image shown when the site is shared."""
    card = Image.new("RGB", (1200, 630), (8, 8, 9))
    draw = ImageDraw.Draw(card)
    logo = render_png(430)
    card.paste(logo, (70, 100), logo)
    title = find_font(["georgiab.ttf", "Georgia Bold.ttf", "DejaVuSerif-Bold.ttf"], 112)
    body = find_font(["georgia.ttf", "Georgia.ttf", "DejaVuSerif.ttf"], 36)
    small = find_font(["segoeui.ttf", "Arial.ttf", "DejaVuSans.ttf"], 26)
    draw.text((560, 150), "AI Expat", font=title, fill=GOLD_LIGHT)
    draw.line([(564, 300), (700, 300)], fill=GOLD, width=3)
    y = 330
    for line in ("Get paid for sharing", "the knowledge AI needs", "to advance."):
        draw.text((560, y), line, font=body, fill=(240, 232, 214))
        y += 50
    draw.text((560, 520), "AI TRAINING JOBS  ·  UPDATED DAILY", font=small, fill=GOLD)
    return card


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "logo.svg").write_text(render_svg(), encoding="utf-8")
    render_png(512).save(OUT / "logo.png")
    render_png(192).save(OUT / "logo-192.png")
    render_png(180).save(OUT / "apple-touch-icon.png")
    icon = render_png(64, graticule=False)
    icon.save(OUT / "favicon.png")
    icon.save(OUT / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    social_card().save(OUT / "og.png")
    print("Logo files written to", OUT)


if __name__ == "__main__":
    main()
