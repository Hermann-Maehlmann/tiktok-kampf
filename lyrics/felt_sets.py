"""Miniature sets for the felt figures. Every function builds one stage with its light; coordinates see felt3d.py."""
import math

import bpy
import numpy as np

from felt3d import V, ambient, ball, box, curve, empty, lathe_disc, light, lin, link, lumps, mesh, noisy, plain, tube


def plane(x0, x1, y0, y1, col, z=0., n=60, lump=.03, wall=False, grad=None, fuzz=120, **k):
    """felt sheet: floor, or wall standing at y=z when wall=True; grad = colours from bottom to top"""
    a, b = np.linspace(x0, x1, n), np.linspace(y0, y1, n)
    A, B = np.meshgrid(a, b, indexing="ij")
    v = np.c_[A.ravel(), np.full(n * n, z), B.ravel()] if wall else np.c_[A.ravel(), B.ravel(), np.full(n * n, z)]
    f = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(n - 1) for j in range(n - 1)]
    if grad:
        col = np.tile(curve(V([lin(c) for c in grad]), n).clip(0, 1), (n, 1))
    return mesh(v, f, col, lump=lump, fuzz=fuzz, flen=.07, **k)


# ---------------- studio ----------------
def hex_wall(y, x0, x1, z0, z1, r=.72, col="#3b3c42"):
    rng = np.random.default_rng(2)
    vs, fs, cs, o = [], [], [], 0
    dx, dz = r * math.sqrt(3), r * 1.5
    for j in range(int((z1 - z0) / dz) + 2):
        for i in range(int((x1 - x0) / dx) + 2):
            cx, cz, d = x0 + dx * (i + .5 * (j % 2)), z0 + dz * j, rng.uniform(0, .07)
            for q, yy in ((.985, 0), (.955, .10), (.90, .15), (.5, .16), (.02, .16)):
                for a in range(24):
                    t = a / 24 * 6; k = int(t); u = t - k
                    p = [V([math.cos(math.pi / 3 * m + math.pi / 6), math.sin(math.pi / 3 * m + math.pi / 6)]) for m in (k, k + 1)]
                    x = (p[0] * (1 - u) + p[1] * u) * r * q
                    vs.append((cx + x[0], y - yy - d, cz + x[1])); cs.append(lin(col) * rng.uniform(.9, 1.1))
            for m in range(4):
                fs += [(o + m * 24 + a, o + m * 24 + (a + 1) % 24, o + (m + 1) * 24 + (a + 1) % 24, o + (m + 1) * 24 + a) for a in range(24)]
            o += 120
    mesh(vs, fs, V(cs), fuzz=250, flen=.05, lump=.01)
    plane(x0 - 1, x1 + 1, z0 - 1, z1 + 1, "#0c0c10", z=y + .02, wall=True, n=4, fuzz=0)


def lamp(x, y, z, col, glow, power, top=12):
    e = empty("lamp", (x, y, z))
    prof = curve([(.02, .80), (.20, .77), (.36, .60), (.42, .30), (.43, .0)], 18)
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    v = [(r * math.cos(t), r * math.sin(t), h) for r, h in prof for t in a]
    f = [(i * 40 + j, (i + 1) * 40 + j, (i + 1) * 40 + (j + 1) % 40, i * 40 + (j + 1) % 40) for i in range(17) for j in range(40)]
    mesh(v, f, col, parent=e, solid=.05, fuzz=1500, flen=.05, lump=.02)
    ball(.17, glow, (0, 0, .16), parent=e, mat=plain("bulb" + glow, glow, .4, 0, 9))
    tube([(0, 0, .8), (0, 0, top - z)], .014, "#17131a", n=4, seg=6, parent=e)
    light("POINT", (x, y, z - .12), power, glow, .2)
    return e


def mic(x, y, h=2.75):
    e = empty("mic", (x, y, 0))
    st = plain("steel", "#b9bcc2", .25, .95)
    lathe_disc(.46, .09, "#1b1b1f", parent=e, fuzz=1500, flen=.04)
    tube([(0, 0, .05), (0, 0, h - .55)], .045, "#aaaaaa", n=6, parent=e, mat=st)
    t = np.linspace(0, 1, 400)
    tube(np.c_[.055 * np.cos(t * 2 * np.pi * 26), .055 * np.sin(t * 2 * np.pi * 26), .1 + 1.25 * t], .026, "#c3c3c6", n=500, seg=6, parent=e, fuzz=1500, flen=.03)
    tube([(0, 0, h - .45), (0, 0, h - .12)], [.17, .185], "#26262b", n=8, seg=28, parent=e, mat=plain("micb", "#24252a", .35, .6))
    tube([(0, 0, h - .16), (0, 0, h + .16)], [.185, .19, .16], "#bbbbbb", n=16, seg=32, parent=e, mat=plain("grill", "#9fa3a8", .38, .9))
    for i in range(7):
        z = h - .20 + i * .062; r = .20 if i < 5 else .20 - .03 * (i - 4)
        tube([(r * math.cos(a), r * math.sin(a), z) for a in np.linspace(0, 2 * np.pi, 20)], .012, "#dddddd", n=36, seg=6, parent=e, mat=st)
    for s in (-1, 1):
        tube([(s * .25, 0, h - .55), (s * .27, 0, h - .30), (s * .22, 0, h - .1)], .022, "#dddddd", n=10, seg=8, parent=e, mat=st)
    tube([(-.25, 0, h - .55), (0, 0, h - .62), (.25, 0, h - .55)], .022, "#dddddd", n=10, seg=8, parent=e, mat=st)
    return e


def studio():
    ambient("#8a86c8", .10)
    plane(-9, 9, -9, 4, "#cdbba6")
    hex_wall(3.4, -6, 6, .3, 11.5)
    box((9, 1.5, .28), "#8a6a50", (0, 2.2, 1.9), fuzz=300)
    for x in (-3.6, 3.6):
        box((.4, 1.2, 1.9), "#8a6a50", (x, 2.3, .9), fuzz=200)
    e = empty("desk", (0, 1.95, 2.18)); e.rotation_euler = (math.radians(24), 0, 0)
    box((3.4, 1.2, .3), "#3c3b41", parent=e, fuzz=400, flen=.04)
    rng = np.random.default_rng(6)
    cols = ["#d8453e", "#3d7fd0", "#efe9dc", "#55a35c", "#efb63a", "#efe9dc"]
    for i in range(13):
        for j in range(4):
            x, y = -1.5 + i * .25, -.42 + j * .26
            tube([(x, y, .14), (x, y, .24)], [.06, .05], cols[rng.integers(6)], n=5, seg=10, parent=e, fuzz=900, flen=.02)
    for s in (-1, 1):
        box((1.15, .9, 1.9), "#2b2b31", (s * 2.55, 2.3, 3.0), fuzz=400, flen=.05)
        for z, r in ((2.62, .36), (3.38, .22)):
            for q, c in ((1, "#a9a7b4"), (.62, "#5b5a66"), (.2, "#a9a7b4")):
                tube([(s * 2.55 + r * q * math.cos(a), 1.83, z + r * q * math.sin(a)) for a in np.linspace(0, 2 * np.pi, 20)], .035, c, n=36, seg=8, fuzz=900, flen=.03)
    lamps = [lamp(-2.35, .9, 5.75, "#8a4d96", "#ffb45e", 60), lamp(-1.45, 1.3, 6.75, "#a98ad0", "#ffc07a", 50), lamp(1.95, .9, 6.05, "#b5712e", "#ffab4d", 75)]
    light("AREA", (-3.5, -8, 8.5), 900, "#ffe9d2", 2.6, (0, 0, 2.4))
    light("AREA", (6, -3, 6), 330, "#b9a2ff", 2.5, (0, 0, 2.4))
    light("AREA", (-6, 1.5, 7), 260, "#8f7bff", 2, (0, 1.5, 3))
    light("SPOT", (0, -1.5, 11), 900, "#ffd9a6", .6, (0, 3.2, 5.5), 70)
    return dict(lamps=lamps, mic=mic(0, -.35))


# ---------------- sofa room ----------------
def sofa(x, y):
    e, g = empty("sofa", (x, y, 0)), "#2f8f56"
    k = dict(parent=e, fuzz=900, flen=.045)
    box((4.6, 1.7, .55), "#297a49", (0, 0, .50), r=.1, **k)
    for s in (-1, 1):
        box((1.95, 1.65, .42), g, (s * .98, -.08, .88), r=.16, **k)
        box((1.95, .55, 1.35), g, (s * .98, .62, 1.70), r=.2, **k)
        box((.55, 1.8, 1.25), "#2a8450", (s * 2.2, -.05, .95), r=.22, **k)
        for yy in (-.6, .6):
            tube([(s * 2.05, yy, .28), (s * 2.1, yy, .0)], [.09, .06], "#5b3a22", n=5, seg=12, parent=e, mat=noisy("leg", "#5b3a22", "#7a5030", (3, 3, 20)))
    for px, c, r in ((-1.55, "#b9a7cf", .3), (1.62, "#d8c3a2", -.35)):
        p = empty("pillow", (px, -.02, 1.62), e); p.rotation_euler = (math.radians(-18), r, 0)
        ball((.56, .20, .52), c, parent=p, shape=lambda v: np.c_[np.sign(v[:, 0]) * .56 * abs(v[:, 0] / .56) ** .55, v[:, 1], np.sign(v[:, 2]) * .52 * abs(v[:, 2] / .52) ** .55], fuzz=1500, flen=.045, lump=.03)
    return e


def room():
    ambient("#8a4fa0", .12)
    w = noisy("wood", "#2e1a12", "#5d3826", (.9, 10, 10), .55, .35)
    rng = np.random.default_rng(3)
    y = -9.
    while y < 3.4:
        x = -8 + rng.uniform(-1.5, 0)
        while x < 8:
            l = rng.uniform(1.6, 3)
            o = box((l - .025, .50 - .025, .12), "#5d3826", (0, 0, 0), r=.02, seg=1, mat=w)
            o.data.transform(__import__("mathutils").Matrix.Translation((rng.uniform(0, 40), rng.uniform(0, 40), 0)))   # own grain per plank
            c = V([v.co[:] for v in o.data.vertices]).mean(0)
            o.location = (x + l / 2 - c[0], y - c[1], -.06 + rng.uniform(-.008, .008))
            x += l
        y += .5
    plane(-9, 9, 0, 13, "#65257f", z=3.3, wall=True, fuzz=160)
    box((18, .12, .5), "#3a1650", (0, 3.2, .25), fuzz=100)
    s = sofa(.65, 1.55)
    # side table + lamp
    wd = noisy("tbl", "#6a4128", "#8f5d3a", (4, 4, 4), .5, .2)
    box((1.1, 1.1, .12), "#7a4c30", (-2.55, 1.75, 1.30), r=.04, mat=wd)
    for dx in (-.42, .42):
        for dy in (-.42, .42):
            tube([(-2.55 + dx, 1.75 + dy, 0), (-2.55 + dx, 1.75 + dy, 1.28)], .05, "#7a4c30", n=4, seg=10, mat=wd)
    tube([(-2.6, 1.75, 1.36), (-2.6, 1.75, 2.1)], [.16, .06, .05], "#9a6a44", n=12, seg=18, mat=wd)
    a = np.linspace(0, 2 * np.pi, 48, endpoint=False)
    v = [(-2.6 + r * math.cos(t), 1.75 + r * math.sin(t), h) for r, h in ((.56, 2.05), (.52, 2.35), (.46, 2.65), (.40, 2.95)) for t in a]
    f = [(i * 48 + j, i * 48 + (j + 1) % 48, (i + 1) * 48 + (j + 1) % 48, (i + 1) * 48 + j) for i in range(3) for j in range(48)]
    mesh(v, f, "#ffd9a0", solid=.02, mat=plain("shade", "#ffcf8c", .9, 0, 2.2))
    light("POINT", (-2.6, 1.3, 2.4), 190, "#ffb765", .4)
    light("POINT", (-2.6, 1.9, 3.3), 110, "#ffb765", .3)
    # record player
    box((1.15, .95, .30), "#8b5a3a", (-2.35, -.35, .16), r=.05, mat=wd)
    lathe_disc(.40, .04, "#131316", (-2.40, -.38, .32), mat=plain("vinyl", "#101013", .25))
    lathe_disc(.13, .05, "#d5513f", (-2.40, -.38, .325), fuzz=900, flen=.02)
    tube([(-1.93, -.08, .40), (-1.95, -.42, .42), (-2.12, -.56, .39)], .022, "#cccccc", n=14, seg=8, mat=plain("steel", "#b9bcc2", .25, .95))
    # snacks on the floor
    for x, y, r in ((2.05, -1.0, .5), (2.75, -.3, -.4)):
        p = empty("pizza", (x, y, .05)); p.rotation_euler = (0, 0, r)
        box((.95, .95, .09), "#c79a68", parent=p, r=.02, mat=noisy("card", "#b88d62", "#c49a6e", (3, 3, 9), .9, .08))
        lathe_disc(.40, .05, "#e2a94c", (0, 0, .05), parent=p, fuzz=1500, flen=.03)
        for q in range(6):
            ball((.075, .075, .022), "#b8342b", (.25 * math.cos(q * 1.05 + .4), .25 * math.sin(q * 1.05 + .4), .10), parent=p, fuzz=1500, flen=.02, seg=14)
    light("AREA", (-3.5, -8, 8), 820, "#ffe6cf", 2.4, (0, 0, 2.2))
    light("AREA", (6.5, -3, 6), 420, "#a58bff", 2.4, (0, .5, 2))
    light("SPOT", (1.5, -1, 11), 800, "#c48cff", .8, (.5, 3.2, 4.5), 75)
    return s


# ---------------- sunflower field ----------------
def sunflower(col, kind=0, seed=0, stem=1.6, k=1.0):
    """returns an instanceable collection; head centre at the origin, looking along -y"""
    rng = np.random.default_rng(seed)
    c = bpy.data.collections.new(f"sf{seed}")
    old = set(bpy.data.objects)
    e = empty("sf")
    for ring, (n, r0, r1, w, y) in enumerate(((15, .22, .56, .105, .03), (15, .20, .48, .10, -.02))):
        for i in range(n):
            a = 2 * math.pi * (i + .5 * ring) / n + rng.normal(0, .04)
            d = V([math.cos(a), 0, math.sin(a)]); m = r1 * rng.uniform(.94, 1.06)
            tube([d * r0 + (0, y, 0), d * (r0 + (m - r0) * .55) + (0, y - .05, 0), d * m + (0, y - .02, 0)], [w * .7, w * 1.05, w * .28], col, n=12, seg=12, flat=.42, up=(0, 1, 0), parent=e, fuzz=1100 * k, flen=.032, lump=.008, seed=i)
    ball((.25, .13, .25), "#5a3218", (0, -.03, 0), parent=e, fuzz=3500 * k, flen=.045, lump=.02, seg=24)
    t = np.linspace(0, 1, 90)
    tube(np.c_[.21 * t * np.cos(t * 30), -.155 + .05 * t ** 2, .21 * t * np.sin(t * 30)], .022, "#7d4a24", n=110, seg=6, parent=e, fuzz=1500 * k, flen=.02)
    g = "#6f8f45"
    tube([(0, .06, -.1), (.03, .16, -stem * .5), (0, .16, -stem)], .055, g, n=16, seg=12, parent=e, fuzz=1200 * k, flen=.03)
    if stem > 1:
        for s, z in ((-1, -.85), (1, -1.1)):
            tube([(0, .15, z), (s * .22, .06, z + .13), (s * .52, -.04, z + .02)], [.03, .17, .02], g, n=14, seg=14, flat=.22, up=(0, .3, 1), parent=e, fuzz=1200 * k, flen=.03, lump=.012)
    for o in [o for o in bpy.data.objects if o not in old]:
        c.objects.link(o); bpy.context.scene.collection.objects.unlink(o)
    return c


def put(coll, loc, scale=1., rot=(0, 0, 0), parent=None):
    o = link(bpy.data.objects.new("inst", None), parent)
    o.instance_type, o.instance_collection = "COLLECTION", coll
    o.location, o.scale, o.rotation_euler = loc, (scale,) * 3, rot
    return o


def field():
    ambient("#ffdca6", .75)
    plane(-15, 15, 0, 19, None, z=12, wall=True, n=90, lump=.10, grad=["#f3a04a", "#fbc04f", "#fdd066", "#fbc85c", "#f7b455"], fuzz=110)
    plane(-14, 14, -9, 9, "#7a5235", n=90, lump=.09, fuzz=220)
    rng = np.random.default_rng(12)
    for cx, cz, sc in ((-3.4, 9.6, 1.15), (3.6, 12.0, 1.1), (3.0, 8.2, .95), (-3.2, 6.7, .7), (.4, 13.8, .8)):      # wool clouds
        for i in range(17):
            u = rng.uniform(-1, 1); r = sc * (.62 - .38 * abs(u)) * rng.uniform(.7, 1.1)
            ball((r * 1.25, r * .5, r), ["#f3a58a", "#f6b795", "#ee9484"][i % 3], (cx + u * 2.1 * sc, 8.4 + rng.uniform(-.2, .2), cz + sc * (.5 * (1 - abs(u)) * rng.uniform(0, 1.2) - .1)),
                 fuzz=260, flen=.13, lump=.10, seed=i, seg=28).visible_shadow = False
    kinds = [sunflower("#f2a00c", seed=1), sunflower("#f7b012", seed=2), sunflower("#e89408", seed=3)]
    flowers = []
    for row, y in enumerate((-2.6, -1.7, .9, 1.7, 2.5, 3.4, 4.4, 5.5, 6.7)):
        x = -7.5 + .55 * (row % 2)
        while x < 7.5:
            px, py = x + rng.normal(0, .15), y + rng.normal(0, .2)
            clear = 1.75 if py < 0 else .0
            if abs(px) > clear or py > .6:
                h = rng.uniform(1.15, 1.6) if py < 0 else rng.uniform(1.75, 2.5)
                flowers.append((put(kinds[rng.integers(3)], (px, py, h), h / 1.62 if py < 0 else rng.uniform(1.0, 1.35), (rng.normal(-.05, .1), rng.normal(0, .08), rng.normal(0, .22))), rng.uniform(0, 6)))
            x += rng.uniform(.95, 1.3)
    light("SUN", (0, 0, 10), 3.6, "#ffe6bd", .25, None).rotation_euler = (math.radians(48), 0, math.radians(-32))
    light("AREA", (4, 5, 7), 450, "#ffb060", 3, (0, 0, 2.5))
    light("AREA", (-4, -8, 6), 420, "#fff0d8", 3, (0, 0, 2.4))
    return dict(flowers=flowers, hand=sunflower("#f6a80a", seed=9, stem=.95))
