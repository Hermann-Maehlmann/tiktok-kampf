"""Needle-felt look in Blender (pip install bpy): every soft surface is a mesh with vertex colours plus real wool fibres on top.
Geometry helpers here, characters in felt_people.py, sets in felt_sets.py. Units: a figure is ~4.7 high, camera looks along +y.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HERE, "..", "explainer", "fonts2")
V = np.array


def lin(c):
    """'#rrggbb' or 0..1 sRGB tuple -> linear"""
    if isinstance(c, str):
        c = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return V([x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c])


# ---------------- materials ----------------
_mats = {}


def _mat(name, build):
    if name not in _mats:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        build(nt, nt.nodes["Principled BSDF"])
        _mats[name] = m
    return _mats[name]


def felt(kind="felt"):
    """felt | denim | wall : colour comes from the 'Col' attribute"""
    def build(nt, p):
        N, L = nt.nodes, nt.links
        at = N.new("ShaderNodeAttribute"); at.attribute_name = "Col"
        tc = N.new("ShaderNodeTexCoord")
        n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 5; n1.inputs["Detail"].default_value = 8; n1.inputs["Roughness"].default_value = .7
        n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 38; n2.inputs["Detail"].default_value = 6; n2.inputs["Distortion"].default_value = 2.5
        for n in (n1, n2):
            L.new(tc.outputs["Object"], n.inputs["Vector"])
        add = N.new("ShaderNodeMath"); add.operation = "ADD"
        L.new(n1.outputs[0], add.inputs[0]); L.new(n2.outputs[0], add.inputs[1])
        mr = N.new("ShaderNodeMapRange")
        for k, v in (("From Min", .7), ("From Max", 1.3), ("To Min", .66), ("To Max", 1.28)):
            mr.inputs[k].default_value = v
        L.new(add.outputs[0], mr.inputs["Value"])
        mul = N.new("ShaderNodeVectorMath"); mul.operation = "SCALE"
        L.new(at.outputs["Color"], mul.inputs[0]); L.new(mr.outputs[0], mul.inputs["Scale"])
        L.new(mul.outputs[0], p.inputs["Base Color"])
        h = n2.outputs[0]
        if kind == "denim":
            w = N.new("ShaderNodeTexWave"); w.inputs["Scale"].default_value = 26; w.inputs["Distortion"].default_value = .6; w.bands_direction = "DIAGONAL"
            L.new(tc.outputs["Object"], w.inputs["Vector"])
            a2 = N.new("ShaderNodeMath"); a2.operation = "ADD"
            L.new(w.outputs[1], a2.inputs[0]); L.new(n2.outputs[0], a2.inputs[1]); h = a2.outputs[0]
        b = N.new("ShaderNodeBump"); b.inputs["Strength"].default_value = .55; b.inputs["Distance"].default_value = .035
        L.new(h, b.inputs["Height"]); L.new(b.outputs[0], p.inputs["Normal"])
        p.inputs["Roughness"].default_value = 1; p.inputs["Specular IOR Level"].default_value = .05
        p.inputs["Sheen Weight"].default_value = .35; p.inputs["Sheen Roughness"].default_value = .5
    return _mat(kind, build)


def fibre():
    def build(nt, p):
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "Col"
        nt.links.new(at.outputs["Color"], p.inputs["Base Color"])
        p.inputs["Roughness"].default_value = .9; p.inputs["Specular IOR Level"].default_value = .1
    return _mat("fibre", build)


def plain(name, col, rough=.4, metal=0., emit=0.):
    def build(nt, p):
        p.inputs["Base Color"].default_value = (*lin(col), 1)
        p.inputs["Roughness"].default_value = rough; p.inputs["Metallic"].default_value = metal
        if emit:
            p.inputs["Emission Color"].default_value = (*lin(col), 1); p.inputs["Emission Strength"].default_value = emit
    return _mat(name, build)


def noisy(name, c1, c2, scale=(8, 8, 8), rough=.7, bump=.3):
    """cardboard / wood: two colours through stretched noise"""
    def build(nt, p):
        N, L = nt.nodes, nt.links
        tc, mp, n, r, b = (N.new("ShaderNode" + k) for k in ("TexCoord", "Mapping", "TexNoise", "ValToRGB", "Bump"))
        mp.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = 9; n.inputs["Scale"].default_value = 1
        r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .32, .68
        r.color_ramp.elements[0].color, r.color_ramp.elements[1].color = (*lin(c1), 1), (*lin(c2), 1)
        L.new(tc.outputs["Object"], mp.inputs[0]); L.new(mp.outputs[0], n.inputs["Vector"]); L.new(n.outputs[0], r.inputs[0])
        L.new(r.outputs[0], p.inputs["Base Color"]); L.new(n.outputs[0], b.inputs["Height"])
        b.inputs["Strength"].default_value = bump; b.inputs["Distance"].default_value = .03; L.new(b.outputs[0], p.inputs["Normal"])
        p.inputs["Roughness"].default_value = rough
    return _mat(name, build)


# ---------------- meshes ----------------
def link(ob, parent=None):
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    return ob


def empty(name, loc=(0, 0, 0), parent=None):
    o = link(bpy.data.objects.new(name, None), parent)
    o.location = loc
    return o


def lumps(v, amp, freq=3.2, seed=0):
    """hand-made unevenness"""
    o = Vector((seed * 7.3, seed * 1.7, 0))
    return v + amp * V([noise.noise_vector(Vector(p) * freq + o) for p in v])


def mesh(v, f, col, parent=None, fuzz=0, flen=.05, kind="felt", mat=None, smooth=True, solid=0, seed=1, lump=0., name="m", bend=1.0):
    """v (n,3); col: one colour or (n,3) linear array; fuzz = fibres per square unit"""
    v = np.asarray(v, float)
    if lump:
        v = lumps(v, lump, seed=seed)
    me = bpy.data.meshes.new(name)
    me.from_pydata(v.tolist(), [], [tuple(int(i) for i in q) for q in f])
    if smooth:
        me.shade_smooth()
    c = np.asarray(col, float) if isinstance(col, np.ndarray) and col.ndim == 2 else np.tile(lin(col), (len(v), 1))
    a = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.c_[c, np.ones(len(v))].ravel().astype(np.float32))
    me.materials.append(mat or felt(kind))
    ob = link(bpy.data.objects.new(name, me), parent)
    if solid:
        s = ob.modifiers.new("s", "SOLIDIFY"); s.thickness = solid; s.offset = 1
    if fuzz:
        wool(v, f, c, parent, fuzz, flen, seed, off=solid, bend=bend)
    return ob


def wool(v, f, c, parent, dens, flen, seed=1, off=0., bend=1.0, rad=.0015):
    """loose fibres standing off the surface; flen may be per vertex"""
    rng = np.random.default_rng(seed)
    t = V([(q[0], q[i], q[i + 1]) for q in f for i in range(1, len(q) - 1)])
    e1, e2 = v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]
    nrm = np.cross(e1, e2); ar = np.linalg.norm(nrm, axis=1) / 2
    vn = np.zeros_like(v)
    for k in range(3):
        np.add.at(vn, t[:, k], nrm)
    vn /= np.linalg.norm(vn, axis=1, keepdims=True) + 1e-9
    n = int(ar.sum() * dens)
    if n < 1:
        return
    i = rng.choice(len(t), n, p=ar / ar.sum())
    r1, r2 = np.sqrt(rng.random(n)), rng.random(n)
    w = np.c_[1 - r1, r1 * (1 - r2), r1 * r2][:, :, None]
    p, nn, cc = ((x[t[i]] * w).sum(1) for x in (v, vn, c))
    ln = (np.asarray(flen)[t[i]] * w[..., 0]).sum(1) if np.ndim(flen) else np.full(n, flen)
    ln = (ln * .5 * np.minimum(rng.lognormal(-.1, .4, n), 2.2))[:, None]
    p = p + nn * off
    d1, d2 = rng.normal(0, .75 * bend, (n, 3)), rng.normal(0, 1.0 * bend, (n, 3))
    a = p + ln * .5 * (nn * .55 + d1); b = a + ln * .5 * (nn * .02 + d1 * .4 + d2)
    pts = np.stack([p - nn * .004, a, b], 1).reshape(-1, 3)
    cv = bpy.data.hair_curves.new("wool")
    cv.add_curves([3] * n)
    cv.position_data.foreach_set("vector", pts.ravel().astype(np.float32))
    ra = cv.attributes.get("radius") or cv.attributes.new("radius", "FLOAT", "POINT")
    ra.data.foreach_set("value", np.tile([rad, rad, rad * .5], n).astype(np.float32))
    ca = cv.attributes.new("Col", "FLOAT_COLOR", "POINT")
    cc = np.repeat(np.clip(cc * rng.uniform(.85, 1.35, (n, 1)) + .008, 0, 1), 3, 0)
    ca.data.foreach_set("color", np.c_[cc, np.ones(3 * n)].ravel().astype(np.float32))
    cv.materials.append(fibre())
    return link(bpy.data.objects.new("wool", cv), parent)


def curve(pts, n):
    """Catmull-Rom through pts, n samples (works for any column count)"""
    p = np.asarray(pts, float)
    if len(p) == 2:
        return p[0] + (p[1] - p[0]) * np.linspace(0, 1, n)[:, None]
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    s = np.linspace(0, len(p) - 1 - 1e-9, n)
    i = s.astype(int); t = (s - i)[:, None]
    a, b, c, d = q[i], q[i + 1], q[i + 2], q[i + 3]
    return .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)


def tube(pts, rad, col, n=24, seg=16, flat=1., cap=True, up=(0, 1, 0), cols=None, **k):
    """swept tube with round ends; rad: number or list along the path; cols: list of colours along the path"""
    P = curve(pts, n)
    r = curve(np.c_[np.atleast_1d(rad) if np.ndim(rad) else [rad, rad]], n)[:, 0]
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
    if cap:                                                        # half-sphere ends
        s = V([0.02, .38, .7, .92])
        P = np.vstack([P[0] - T[0] * r[0] * np.sqrt(1 - s ** 2)[:, None], P, P[-1] + T[-1] * r[-1] * np.sqrt(1 - s[::-1] ** 2)[:, None]])
        T = np.vstack([np.tile(T[0], (4, 1)), T, np.tile(T[-1], (4, 1))])
        r = np.r_[r[0] * s, r, r[-1] * s[::-1]]
    u = np.asarray(up, float); X = []
    for t in T:                                                    # parallel transport
        u = u - t * (u @ t); l = np.linalg.norm(u)
        u = u / l if l > 1e-6 else np.cross(t, [1, 0, 0])
        X.append(u)
    X = V(X); Y = np.cross(T, X)
    a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    v = (P[:, None] + r[:, None, None] * (X[:, None] * flat * np.cos(a)[:, None] + Y[:, None] * np.sin(a)[:, None])).reshape(-1, 3)
    m = len(P)
    f = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(m - 1) for j in range(seg)]
    f += [tuple(range(seg))[::-1], tuple(range((m - 1) * seg, m * seg))]
    if cols is not None:
        c = curve(V([lin(x) for x in cols]), m).clip(0, 1); col = np.repeat(c, seg, 0)
    return mesh(v, f, col, **k)


def loft(rings, col, seg=48, n=40, gap=0., power=2.2, off3=(0, 0, 0), **k):
    """body from (z, rx, ry[, cx, cy]) rings, open at both ends unless a ring is tiny; gap = half opening angle at the front"""
    R = curve([list(r) + [0] * (5 - len(r)) for r in rings], n)
    a = np.linspace(-np.pi / 2 + gap, 1.5 * np.pi - gap, seg, endpoint=gap > 0)
    ca, sa = np.cos(a), np.sin(a)
    e = 2 / power
    x, y = np.sign(ca) * abs(ca) ** e, np.sign(sa) * abs(sa) ** e
    v = np.stack([R[:, 3:4] + R[:, 1:2] * x, R[:, 4:5] + R[:, 2:3] * y, np.repeat(R[:, :1], seg, 1)], -1).reshape(-1, 3)
    w = seg - 1 if gap else seg
    f = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(n - 1) for j in range(w)]
    if rings[0][0] > rings[-1][0]:
        f = [q[::-1] for q in f]
    return mesh(v + V(off3), f, col, **k)


def front(rings, x, z, power=2.2, off=.0):
    """y of the front surface of a loft at (x, z)"""
    r = V(sorted([list(q) + [0] * (5 - len(q)) for q in rings]))
    rx, ry, cx, cy = (np.interp(z, r[:, 0], r[:, i]) for i in (1, 2, 3, 4))
    return cy - ry * max(0, 1 - min(1, abs((x - cx) / rx)) ** power) ** (1 / power) - off


def ball(r, col, loc=(0, 0, 0), seg=32, paint=None, shape=None, **k):
    """ellipsoid; shape(v)->v deforms, paint(v)->(n,3) colours"""
    rx, ry, rz = (r, r, r) if np.ndim(r) == 0 else r
    m = seg // 2
    th = np.linspace(0, np.pi, m + 1)[1:-1]; a = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    v = np.stack([np.outer(np.sin(th), np.cos(a)), np.outer(np.sin(th), np.sin(a)), np.repeat(np.cos(th)[:, None], seg, 1)], -1).reshape(-1, 3)
    v = np.vstack([v, [0, 0, 1], [0, 0, -1]]) * (rx, ry, rz)
    f = [((i + 1) * seg + j, (i + 1) * seg + (j + 1) % seg, i * seg + (j + 1) % seg, i * seg + j) for i in range(m - 2) for j in range(seg)]
    f += [(j, (j + 1) % seg, len(v) - 2) for j in range(seg)] + [((m - 2) * seg + (j + 1) % seg, (m - 2) * seg + j, len(v) - 1) for j in range(seg)]
    if shape:
        v = shape(v)
    if paint:
        col = paint(v)
    if callable(k.get("flen")):
        k["flen"] = k["flen"](v)
    return mesh(v + V(loc), f, col, **k)


def lathe_disc(r, h, col, loc=(0, 0, 0), **k):
    """flat round slab with soft edge"""
    return loft([(0, r * .02, r * .02), (.001, r * .95, r * .95), (h * .3, r, r), (h * .7, r, r), (h, r * .94, r * .94), (h + .001, r * .02, r * .02)],
                col, seg=40, n=31, power=2, off3=loc, **k)


def box(size, col, loc=(0, 0, 0), r=.08, seg=6, **k):
    """box with rounded edges"""
    s = V(size) / 2; r = min(r, *(s - 1e-4))
    m = 4 * seg * 2
    def shape(v):
        d = v / (np.abs(v).max(1, keepdims=True) + 1e-9)             # cube-projected
        inner = s - r
        q = np.clip(d * 1.0, -1, 1) * s
        c = np.clip(q, -inner, inner); o = q - c
        l = np.linalg.norm(o, axis=1, keepdims=True)
        return c + np.where(l > 1e-9, o / (l + 1e-9) * np.minimum(l, r), 0)
    g = np.linspace(-1, 1, m + 1)
    vs, fs, o = [], [], 0
    for ax in range(3):
        for sg in (-1, 1):
            A, B = np.meshgrid(g, g, indexing="ij")
            p = np.zeros((*A.shape, 3)); p[..., ax] = sg; p[..., (ax + 1) % 3] = A; p[..., (ax + 2) % 3] = B
            # sample densely near the edges so the rounding is smooth
            for q in ((ax + 1) % 3, (ax + 2) % 3):
                x = p[..., q]; e = 1 - r / s[q] * 1.0
                p[..., q] = np.sign(x) * np.where(abs(x) < .6, abs(x) / .6 * e, e + (abs(x) - .6) / .4 * (1 - e))
            vs.append(p.reshape(-1, 3)); k0 = len(g)
            for i in range(k0 - 1):
                for j in range(k0 - 1):
                    q = (o + i * k0 + j, o + (i + 1) * k0 + j, o + (i + 1) * k0 + j + 1, o + i * k0 + j + 1)
                    fs.append(q if sg > 0 else q[::-1])
            o += k0 * k0
    v = shape(np.vstack(vs))
    key = np.round(v, 5); _, idx, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    fs = [tuple(dict.fromkeys(int(inv[i]) for i in q)) for q in fs]
    return mesh(v[idx] + V(loc), [q for q in fs if len(q) > 2], col, **k)


def text(s, size, mat, loc, rot=(math.pi / 2, 0, 0), parent=None, font="Caveat.ttf", ext=.004):
    c = bpy.data.curves.new("t", "FONT")
    c.body, c.size, c.align_x, c.align_y, c.extrude = s, size, "CENTER", "CENTER", ext
    c.font = bpy.data.fonts.load(os.path.join(FONTS, font), check_existing=True)
    c.offset = .008 * size
    c.materials.append(mat)
    o = link(bpy.data.objects.new("t", c), parent)
    o.location, o.rotation_euler = loc, rot
    return o


def word(s, size, loc, col="#f7b92c", parent=None, depth=.10, fuzz=900):
    """big felt letters standing in the set"""
    c = bpy.data.curves.new("w", "FONT")
    c.body, c.size, c.align_x, c.align_y = s, size, "CENTER", "CENTER"
    c.extrude, c.bevel_depth, c.bevel_resolution, c.resolution_u = depth, .03, 2, 6
    c.font = bpy.data.fonts.load(os.path.join(FONTS, "Anton.ttf"), check_existing=True)
    o = link(bpy.data.objects.new("w", c))
    bpy.context.view_layer.update()
    me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    v = V([p.co[:] for p in me.vertices]); f = [tuple(p.vertices) for p in me.polygons]
    bpy.data.objects.remove(o)
    e = empty("word", loc, parent)
    v = np.c_[v[:, 0], -v[:, 2], v[:, 1]]
    mesh(v, f, col, parent=e, smooth=False, fuzz=fuzz, flen=.04)
    return e


def remove(obs):
    for o in obs:
        d = o.data
        bpy.data.objects.remove(o)
        if d and d.users == 0:
            {"MESH": bpy.data.meshes}.get(getattr(d, "id_type", ""), bpy.data.hair_curves).remove(d)


# ---------------- stage ----------------
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _mats.clear()
    s = bpy.context.scene
    s.world = bpy.data.worlds.new("w"); s.world.use_nodes = True
    s.render.engine = "CYCLES"
    c = s.cycles
    c.device, c.samples, c.use_adaptive_sampling, c.adaptive_threshold = "CPU", 40, True, .06
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces = 4, 3, 2, 1
    c.sample_clamp_indirect = 3
    s.cycles_curves.shape = "RIBBONS"
    s.render.use_persistent_data = True
    s.view_settings.view_transform, s.view_settings.look = "AgX", "AgX - Medium High Contrast"
    s.render.image_settings.file_format = "PNG"
    return s


def ambient(col, strength):
    b = bpy.context.scene.world.node_tree.nodes["Background"]
    b.inputs[0].default_value, b.inputs[1].default_value = (*lin(col), 1), strength


def light(kind, loc, power, col="#ffffff", size=1., target=None, angle=60):
    l = bpy.data.lights.new("l", kind)
    l.energy, l.color = power, lin(col)
    if kind == "AREA":
        l.size = size
    elif kind != "SUN":
        l.shadow_soft_size = size
    if kind == "SPOT":
        l.spot_size, l.spot_blend = math.radians(angle), .8
    o = link(bpy.data.objects.new("l", l)); o.location = loc
    if target is not None:
        o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def camera(loc, target, lens=55, fstop=2.8, focus=None):
    s = bpy.context.scene
    if not s.camera:
        s.camera = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam")))
    c = s.camera; c.location = loc
    c.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    c.data.lens, c.data.sensor_fit, c.data.sensor_height = lens, "VERTICAL", 36
    c.data.dof.use_dof = fstop > 0
    c.data.dof.aperture_fstop = fstop or 8
    c.data.dof.focus_distance = (Vector(focus if focus is not None else target) - Vector(loc)).length
    return c


def render(path, w=720, h=1280, samples=40):
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = w, h, 100
    s.cycles.samples, s.render.filepath = samples, path
    bpy.ops.render.render(write_still=True)
