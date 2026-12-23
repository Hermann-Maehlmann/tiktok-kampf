"""Felt figures: Post, Swae (add new ones as subclasses of Person). Pose per frame with .pose(...).
Origin = floor between the feet, figure looks along -y (towards the camera), its right hand is at -x.
"""
import math

import bpy
import numpy as np
from mathutils import Euler

from felt3d import (V, ball, box, curve, empty, felt, front, lin, loft, mesh, noisy, plain, remove, text, tube)

HEAD = V([.60, .55, .62])                                            # head radii


def face_y(x, z, off=.0):
    """front of the head at (x, z) in head space"""
    return -HEAD[1] * math.sqrt(max(.02, 1 - (x / HEAD[0]) ** 2 - (z / HEAD[2]) ** 2)) - off


class Person:
    skin, brow, hip_z, sleeve, cuff, fuzz = "#e8bd9a", "#5a3a26", 1.62, "#888888", None, 2600
    torso = [(1.55, .47, .33), (1.75, .50, .36), (2.2, .52, .37), (2.7, .50, .35), (3.0, .40, .30), (3.16, .24, .22), (3.24, .18, .18)]
    arm_r = [.19, .185, .17, .16]

    def __init__(self, sign=None, legs=None):
        self.root = empty("root")
        self.body = empty("body", (0, 0, self.hip_z), self.root)     # leans around the hips
        self.b = empty("b", (0, 0, -self.hip_z), self.body)          # child space = figure space
        self.neck = empty("neck", (0, 0, 3.22), self.b)
        self.h = empty("head", (0, 0, .60), self.neck)               # head space: centre of the skull
        self.arms, self.mouths, self.eyes = [], {}, []
        tube([(0, .02, 3.0), (0, 0, 3.4)], .17, self.skin, parent=self.b, fuzz=self.fuzz, cap=False)
        self.make_head(); self.make_torso(); self.make_legs(legs)
        if sign:
            self.make_sign(sign)

    # ---- head
    def paint(self, v):
        return np.tile(lin(self.skin), (len(v), 1))

    def shape(self, v):
        """cheeks a little wider than the crown"""
        z = v[:, 2] / HEAD[2]
        v = v.copy(); v[:, 0] *= 1 + .05 * np.exp(-((z + .25) / .4) ** 2)
        return v

    def flen(self, v):
        return np.full(len(v), .03)

    def make_head(self):
        ball(HEAD, None, seg=128, paint=self.paint, shape=self.shape, parent=self.h, fuzz=self.fuzz * 1.4, flen=self.flen, lump=.012)
        for s in (-1, 1):
            ball((.075, .11, .15), self.skin, (s * .62, .02, -.06), parent=self.h, fuzz=self.fuzz, flen=.03, seg=24)
            self.eyes.append(ball(.074, "#000000", (s * .215, face_y(.215, .02, -.03), .02), parent=self.h, mat=plain("eye", "#060607", .07), seg=24))
            self.line([(s * .12, .215), (s * .22, .25), (s * .33, .20)], .030, self.brow, fuzz=5000, flen=.05)
        ball((.082, .09, .085), self.skin, (0, face_y(0, -.09, .015), -.09), parent=self.h, fuzz=self.fuzz * 1.5, flen=.03, seg=24)

    def line(self, pts, r, col, off=.005, **k):
        """stitch / brow on the face"""
        q = curve(pts, 14)
        return tube([(x, face_y(x, z, off), z) for x, z in q], r, col, n=16, seg=8, parent=self.h, **k)

    def patch(self, w, top, bot, z, col, off, **k):
        """thin felt patch on the face between two curves over x in -1..1"""
        nx, nz = 25, 9
        v = []
        for i in range(nx):
            u = -1 + 2 * i / (nx - 1)
            for j in range(nz):
                t = j / (nz - 1)
                x, zz = u * w, z + top(u) * (1 - t) + bot(u) * t
                v.append((x, face_y(x, zz, off - .012 * (abs(2 * t - 1) ** 4)), zz))
        f = [(i * nz + j, i * nz + j + 1, (i + 1) * nz + j + 1, (i + 1) * nz + j) for i in range(nx - 1) for j in range(nz - 1)]
        return mesh(v, f, col, parent=self.h, **k)

    def make_mouth(self, kind):
        """smile (stitched line) | grin (teeth) | open (laughing) | o"""
        z = -.285
        if kind == "smile":
            return [self.line([(-.09, z + .02), (0, z - .012), (.09, z + .02)], .012, "#4a2018", off=.03)]
        if kind == "grin":
            return [self.patch(.155, lambda u: .035 * u * u + .012, lambda u: -.085 * (1 - u * u) + .045 * u * u, z, "#f4efe6", .02, fuzz=2500, flen=.012)]
        w, d = (.17, .17) if kind == "open" else (.075, .11)
        t, b = (lambda u: .045 * u * u + .03), (lambda u: -d * math.sqrt(max(0, 1 - u * u)) + .075 * u * u)
        if kind == "o":
            t, b = (lambda u: .07 * math.sqrt(max(0, 1 - u * u))), (lambda u: -.09 * math.sqrt(max(0, 1 - u * u)))
        o = [self.patch(w, t, b, z, "#2a0a0c", .016)]
        if kind == "open":
            o += [self.patch(w * .86, lambda u: t(u) - .004, lambda u: t(u) - .055 * (1 - u ** 4) - .004, z, "#f6f1e8", .026, fuzz=2000, flen=.01),
                  self.patch(w * .5, lambda u: -.075 * 1 - .02 * u * u + .01, lambda u: b(u * .5) + .012, z, "#c9525a", .024, fuzz=2000, flen=.012)]
        return o

    # ---- body
    def make_torso(self):
        loft(self.torso, self.sleeve, parent=self.b, fuzz=self.fuzz)

    def on(self, x, z, off=.0):
        return (x, front(self.torso, x, z, off=off), z)

    def button(self, x, z, col="#efe6d2", r=.022):
        ball((r, r * .6, r), col, self.on(x, z, .012), parent=self.b, mat=plain("btn" + col, col, .25), seg=12)

    def make_legs(self, legs):
        """legs: optional [(knee, ankle, toe_angle), ...] per side for sitting poses"""
        hz = self.hip_z
        loft([(hz - .36, .03, .10), (hz - .33, .12, .19), (hz - .24, .36, .26), (hz - .10, .44, .30), (hz + .03, .43, .31)], self.jeans, parent=self.root, fuzz=700, flen=.02, kind="denim")
        for i, s in enumerate((-1, 1)):
            if legs:
                knee, ankle, pitch, yaw = legs[i]
                hip = (s * .22, -.02, hz - .02)
            else:
                hip, knee, ankle, pitch, yaw = (s * .23, 0, hz - .05), (s * .245, -.03, .9), (s * .26, 0, .22), 0, s * 9
            tube([hip, knee, ankle], [.235, .205, .195], self.jeans, n=30, seg=28, parent=self.root, fuzz=700, flen=.02, kind="denim", lump=.012, seed=i + 2)
            f = empty("foot", ankle, self.root)
            f.rotation_euler = Euler((math.radians(pitch), 0, math.radians(yaw)))
            self.make_foot(f, s)

    def pose(self, arms=None, head=(0, 0, 0), lean=(0, 0, 0), at=None, turn=0., hop=0., squash=0., mouth=None, blink=False):
        """arms: [(hand xyz, elbow side xyz, palm roll, kind)] left picture side first; angles in degrees (nod, tilt, turn)"""
        if at is not None:
            self.root.location = (at[0], at[1], at[2] + hop)
            self.root.rotation_euler = (0, 0, math.radians(turn))
        self.root.scale = (1 + squash / 2, 1 + squash / 2, 1 - squash)
        self.body.rotation_euler = [math.radians(a) for a in lean]
        self.neck.rotation_euler = [math.radians(a) for a in head]
        for e in self.eyes:                                          # eyes sit at z = .02 in head space
            k = .16 if blink else 1.
            e.scale[2], e.location[2] = k, .02 * (1 - k)
        if mouth:
            if mouth not in self.mouths:
                old = set(bpy.data.objects)
                self.make_mouth(mouth)
                self.mouths[mouth] = [o for o in bpy.data.objects if o not in old]
            for k, obs in self.mouths.items():
                for o in obs:
                    o.hide_render = k != mouth
        if arms:
            remove(self.arms)
            old = set(bpy.data.objects)
            for s, a in zip((-1, 1), arms):
                self.make_arm(s, *a)
            self.arms = [o for o in bpy.data.objects if o not in old]

    def make_arm(self, s, hand, pole=None, kind="fist"):
        sh, ha = V([s * .47, .0, 2.93]), V(hand, float)
        l1, l2 = .78, .72
        d = ha - sh; L = np.linalg.norm(d)
        if L > (l1 + l2) * .995:
            ha = sh + d / L * (l1 + l2) * .995; d = ha - sh; L = np.linalg.norm(d)
        n = d / L
        a = (l1 ** 2 - l2 ** 2 + L ** 2) / (2 * L); h = math.sqrt(max(0, l1 ** 2 - a * a))
        p = V(pole if pole is not None else (s, .3, -.4), float); p = p - n * (p @ n); p /= np.linalg.norm(p)
        el = sh + n * a + p * h
        k = ha - el; k /= np.linalg.norm(k)
        inn = sh + V([-s * .13, 0, .05])
        tube([inn, sh + V([s * .02, 0, -.02]) + .1 * (el - sh), el, ha - k * .10], [.18, .2, .175, .15], self.sleeve, n=34, seg=28, parent=self.b, fuzz=self.fuzz, lump=.014, seed=5 + s)
        self.arm_detail(s, ha, k)
        up = p
        # hand: mitten + thumb, one finger for pointing
        tube([ha - k * .04, ha + k * .09, ha + k * .17], [.085, .115, .095], self.skin, n=12, seg=20, flat=.8, up=np.cross(k, up), parent=self.b, fuzz=self.fuzz, flen=.028)
        side = V([-s, 0, 0]) - k * (V([-s, 0, 0]) @ k)
        side = side / (np.linalg.norm(side) + 1e-6) if np.linalg.norm(side) > .2 else V([0, -1., 0])
        if kind == "point":
            tube([ha + k * .16, ha + k * .30, ha + k * .40], [.045, .042, .036], self.skin, n=10, seg=12, parent=self.b, fuzz=self.fuzz, flen=.025)
        if kind == "open":
            for q in (-1, 0, 1):
                o = side * q * .055
                tube([ha + k * .15 + o, ha + k * .25 + o * 1.5, ha + k * .31 + o * 1.8], [.038, .036, .03], self.skin, n=8, seg=12, parent=self.b, fuzz=self.fuzz, flen=.025)
        tube([ha + k * .05 + side * .07, ha + k * .12 + side * .14, ha + k * (.2 if kind != "point" else .15) + side * (.15 if kind != "point" else .1)], [.042, .04, .033], self.skin, n=8, seg=12, parent=self.b, fuzz=self.fuzz, flen=.025)

    def arm_detail(self, s, ha, k):
        tube([ha - k * .13, ha - k * .02], .155, self.cuff or self.sleeve, n=6, parent=self.b, fuzz=self.fuzz, cap=False)

    def make_sign(self, name):
        o = empty("sign", (0, -.62, 0), self.root)
        card = noisy("card", "#b88d62", "#c49a6e", (3, 3, 9), .9, .08)
        w, hh, d = .44, .42, .15
        for y, dy in ((-d, 1), (d, -1)):
            v = [(-w, y, 0), (w, y, 0), (w, y + dy * d, hh), (-w, y + dy * d, hh)]
            mesh(v, [(0, 1, 2, 3)], "#b98a5c", parent=o, mat=card, solid=.018, smooth=False)
        t = text(name, .36, plain("ink", "#241c18", .8), (0, -d * .5 - .032, hh * .47), (math.pi / 2 - math.atan2(d, hh), 0, 0), o)
        return t


class Swae(Person):
    skin, brow, jeans, sleeve = "#7a4d3a", "#2c1912", "#a9c3d6", "#f0cb62"
    NAVY, CREAM, GOLD = "#1c2b36", "#efe6cf", "#dc9a1c"

    def make_head(self):
        super().make_head()
        rng = np.random.default_rng(4)
        def cap(v):                                                  # dark wool scalp
            m = np.clip((v[:, 2] - .22 + .45 * np.maximum(0, v[:, 1] + .1)) / .06, 0, 1)
            m = np.maximum(m, np.clip((v[:, 1] - .05) / .06, 0, 1) * (v[:, 2] > -.3))
            return m
        ball(HEAD * 1.035, None, seg=64, parent=self.h, shape=lambda v: v * np.where(cap(v)[:, None] > .5, 1, .93), paint=lambda v: np.tile(lin("#17100e"), (len(v), 1)), fuzz=2500, flen=.05)
        n = 0
        for ring, (elev, cnt, ln) in enumerate([(78, 5, .62), (58, 11, .74), (38, 17, .70), (18, 17, .60)]):
            for i in range(cnt):
                a = 2 * math.pi * (i + .5 * (ring % 2)) / cnt + rng.normal(0, .07)
                e = math.radians(elev + rng.normal(0, 3))
                d = V([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
                if elev < 30 and d[1] < -.35:                        # keep the face free
                    continue
                L = ln * rng.uniform(.88, 1.15)
                p0 = d * HEAD * 1.0
                o = V([d[0], d[1], 0]); o /= np.linalg.norm(o) + 1e-6
                if d[1] < -.2 and elev > 30:                         # fringe parts to the sides
                    o = V([math.copysign(1, d[0] + 1e-3), -.75, 0]); o /= np.linalg.norm(o); L *= .52
                p1 = p0 + d * .10 + o * .06 + V([0, 0, .03])
                p2 = p1 + o * (.15 + .08 * rng.random()) + V([0, 0, -.30 * L])
                q = p2 / HEAD; r = np.linalg.norm(q)
                p2 = p2 if r > 1.16 else p2 / r * 1.16
                p3 = p2 + o * .05 + V([rng.normal(0, .03), rng.normal(0, .03), -.62 * L])
                q = p3 / HEAD; r = np.linalg.norm(q)
                p3 = p3 if r > 1.12 else V([*(p3[:2] / max(r, .2) * 1.12), p3[2]])
                blond = "#e3c084" if rng.random() < .8 else "#2a1d16"
                tube([p0, p1, p2, p3], [.066, .070, .064, .054], None, n=22, seg=14, cols=["#17100e", "#1c1310", blond, blond, "#ecd09a"] if ring else ["#17100e", "#17100e", "#241812", blond, "#ecd09a"],
                     parent=self.h, fuzz=2600, flen=.032, lump=.010, seed=n)
                n += 1

    def make_torso(self):
        T = self.torso
        inner = [(1.50, .47, .335)] + [(z, rx * .93, ry * .9) for z, rx, ry in T]
        loft(inner, "#f3eee4", parent=self.b, fuzz=self.fuzz, flen=.03)
        jk = [(z, rx * 1.06, ry * 1.09) for z, rx, ry in T if z < 3.1] + [(3.08, .33, .29)]
        jk = [(1.70, .52, .385)] + [r for r in jk if r[0] > 1.8]
        self.torso_out = jk
        loft(jk, self.GOLD, gap=.42, parent=self.b, fuzz=self.fuzz, solid=.045, lump=.012, seg=72)
        for dz, c in ((0, self.NAVY), (.05, self.CREAM), (.085, self.NAVY), (.12, self.CREAM), (.155, self.NAVY)):   # hem ribbing
            z = 1.60 + dz
            loft([(z - .03, .525, .39), (z + .03, .53, .39)], c, n=4, gap=.42, parent=self.b, fuzz=1500, flen=.02, solid=.05, seg=72)
        for r, z, c in ((.265, 3.13, self.NAVY), (.25, 3.18, self.CREAM), (.245, 3.225, self.NAVY)):                  # collar
            a = np.linspace(-math.pi / 2 + .5, 1.5 * math.pi - .5, 24)
            tube([(r * math.cos(x), r * .95 * math.sin(x) + .02, z - .06 * max(0, -math.sin(x))) for x in a], .032, c, n=60, seg=10, parent=self.b, fuzz=1800, flen=.02)
        def at(x, z, off=.05):
            return (x, front(jk, x, z, off=off), z)
        for s in (-1, 1):
            for i in range(6):
                x, z = s * .275, 1.86 + i * .20
                p = at(x * (1 if z < 2.7 else .86), z, .055)
                ball((.024, .015, .024), "#f3e6c0", p, parent=self.b, mat=plain("snap", "#f0dfb0", .2, .3), seg=12)
            tube([at(s * .43, 2.02), at(s * .36, 2.24)], .026, self.CREAM, n=8, seg=10, parent=self.b, fuzz=2000, flen=.015)
        a = np.linspace(math.pi * 1.12, math.pi * 1.88, 26)
        for x in a:                                                  # chain
            ball(.0165, "#d9a531", (.22 * math.cos(x), .02 + .30 * math.sin(x), 3.10 + .10 * math.sin(x) + .0), parent=self.b, mat=plain("gold", "#e0a52e", .25, .9), seg=10)

    def arm_detail(self, s, ha, k):
        for d, c in ((.135, self.NAVY), (.105, self.CREAM), (.078, self.NAVY), (.050, self.CREAM), (.02, self.NAVY)):
            tube([ha - k * (d + .018), ha - k * (d - .018)], .150, c, n=4, parent=self.b, fuzz=1500, flen=.018, cap=False)

    def make_foot(self, f, s):
        def sh(v):
            v = v.copy(); v[:, 2] = np.maximum(v[:, 2], -.12); v[:, 2] *= np.where(v[:, 1] < -.05, .85, 1.05); return v
        ball((.185, .32, .17), "#f2eee6", (0, -.13, -.09), parent=f, shape=sh, fuzz=2200, flen=.03, seg=36)
        for i in range(3):
            tube([(-.07, -.22 - i * .055, .045 - i * .02), (.07, -.22 - i * .055, .045 - i * .02)], .012, "#cfc8bb", n=6, seg=8, parent=f)


class Post(Person):
    skin, brow, jeans, sleeve = "#ecba92", "#6b4128", "#3f6f9f", "#e08591"
    HAIR, BEARD, WINE = "#7a4b2e", "#8a5534", "#8d2f3e"
    hat = False

    def __init__(self, sign=None, legs=None, hat=False):
        self.hat = hat
        super().__init__(sign, legs)

    def beard(self, v):
        x, y, z = v.T / HEAD[:, None]
        edge = -.32 - .40 * np.clip(.62 - abs(x), 0, .5) + .55 * np.clip(abs(x) - .55, 0, 1)
        m = np.clip((edge - z) / .06 + .5, 0, 1) * (y < .15)
        ms = np.clip(1.2 - ((abs(x) - .14) / .19) ** 2 - ((z + .33 + .30 * abs(x)) / .075) ** 2, 0, .25) * 4          # moustache
        lip = np.clip(1.25 - (x / .19) ** 2 - ((z + .465) / .065) ** 2, 0, .3) / .3
        return np.maximum(m, ms) * (1 - lip * (z < -.38)) * (y < .15)

    def paint(self, v):
        m = self.beard(v)[:, None]
        return lin(self.skin) * (1 - m) + lin(self.BEARD) * m

    def shape(self, v):
        v = super().shape(v)
        return v * (1 + .055 * self.beard(v))[:, None]

    def flen(self, v):
        return .03 + .04 * self.beard(v)

    def make_head(self):
        super().make_head()
        rng = np.random.default_rng(8)
        top = .60
        n = 0
        for s in (-1, 1):                                            # strands from the parting, over the ear, into the braid
            for i, y0 in enumerate(np.linspace(-.36, .50, 15)):
                k = i / 14
                for lay in range(2):
                    z0 = HEAD[2] * math.sqrt(max(0, 1 - (y0 / HEAD[1]) ** 2)) + .03
                    j = rng.normal(0, .015, 3)
                    w = 1.0 + .05 * lay
                    y1 = y0 * .95 - (.03 if k < .25 else 0)
                    side = math.sqrt(max(.1, 1 - (y1 / .62) ** 2))
                    p = [(0.01 * s, y0, z0), (s * .32 * w, y1 + (.05 if k < .3 else 0), .56 * w * max(.8, side)), (s * (.56 * side + .10) * w, y1 + (.20 if k < .3 else .06), .24),
                         (s * (.60 * side + .10) * w + j[0], y0 * .70 + .17, -.15), (s * (.56 + .05 * lay) + j[1], .02 + .32 * k + j[2], -.52), (s * .57, -.10 + .14 * k, -.80)]
                    c = self.HAIR if rng.random() < .55 else ("#8b5a38" if rng.random() < .6 else "#65391f")
                    tube(p, [.05, .072, .075, .07, .065, .05], c, n=30, seg=12, flat=.65, parent=self.h, fuzz=3600, flen=.075, lump=.012, seed=n)
                    n += 1
        ball(HEAD * V([1.07, 1.04, 1.03]), self.HAIR, (0, .09, 0), seg=48, parent=self.h, fuzz=1200, flen=.05,
             shape=lambda v: v * np.where((v[:, 1] < -.05)[:, None], .84, 1))
        for s in (-1, 1):                                            # braids with twine bows
            t = np.linspace(0, 1, 26)
            for q in range(3):
                ph = 2 * math.pi * (2.4 * t + q / 3)
                x, y, z = s * (.56 + .05 * t) + .055 * np.sin(ph), -.16 - .20 * np.minimum(t * 1.6, 1) + .05 * np.cos(2 * ph), -.72 - .42 * t
                tube(np.c_[x, y, z], [.062, .066, .05], self.HAIR if q else "#8b5a38", n=40, seg=12, parent=self.h, fuzz=2600, flen=.04, seed=40 + q)
            c = V([s * .61, -.36, -1.14])
            tube([c, c + (0, 0, -.12), c + (s * .02, .0, -.27)], [.055, .085, .03], self.HAIR, n=14, seg=16, parent=self.h, fuzz=6000, flen=.10)
            tw = "#c9a06a"
            tube([c + (.06 * math.cos(a), .06 * math.sin(a), 0) for a in np.linspace(0, 6.3, 12)], .022, tw, n=24, seg=8, parent=self.h, fuzz=3000, flen=.025)
            for d in (-1, 1):
                b = c + (0, -.07, 0)
                tube([b, b + (d * .13, -.02, .07), b + (d * .20, -.02, .01), b + (d * .10, -.02, -.03), b], .016, tw, n=24, seg=8, parent=self.h, fuzz=3000, flen=.02)
                tube([b, b + (d * .06, -.02, -.07), b + (d * .10, -.01, -.16)], .014, tw, n=10, seg=8, parent=self.h, fuzz=3000, flen=.02)
        ink = "#3a3236"                                              # little face drawings, invented shapes
        for pts in ([(-.33, .33), (-.30, .38), (-.27, .33)], [(-.40, -.02), (-.36, -.07)], [(-.41, -.07), (-.35, -.02)], [(.36, -.04), (.40, -.10)], [(.32, -.09), (.37, -.13)],
                    [(-.30, -.09), (-.27, -.12)], [(.30, .33), (.33, .37)]):
            self.line(pts, .0075, ink, .002)
        if self.hat:
            self.make_hat()

    def make_hat(self):
        o = empty("hat", (0, .05, .33), self.h); o.rotation_euler = (math.radians(-6), 0, 0)
        c = "#cdb596"
        a = np.linspace(0, 2 * np.pi, 72, endpoint=False); v, f = [], []
        for i, r in enumerate(np.linspace(.55, 1.12, 9)):
            for x in a:
                u = (r - .55) / .57
                v.append((r * 1.0 * math.cos(x), r * .88 * math.sin(x), .30 * u ** 2 * abs(math.cos(x)) ** 1.5 - .10 * u ** 2 * abs(math.sin(x))))
        f = [(i * 72 + j, i * 72 + (j + 1) % 72, (i + 1) * 72 + (j + 1) % 72, (i + 1) * 72 + j) for i in range(8) for j in range(72)]
        f = [q[::-1] for q in f]
        mesh(v, f, c, parent=o, solid=.05, fuzz=2600, flen=.03, lump=.01)
        def crown(v):
            v = v.copy(); z = v[:, 2]; t = np.clip(z / .62, 0, 1)
            v[:, 2] = np.where(z < 0, 0, z) - .16 * t ** 2 * np.exp(-(v[:, 0] / .16) ** 2)
            v[:, 0] *= 1 - .10 * t * (v[:, 1] < 0); return v
        ball((.60, .56, .62), c, seg=64, parent=o, shape=lambda v: crown(np.c_[np.sign(v[:, 0]) * .60 * abs(v[:, 0] / .60) ** .8, v[:, 1], np.sign(v[:, 2]) * .62 * abs(v[:, 2] / .62) ** .75]), fuzz=2600, flen=.03, lump=.012)
        loft([(.03, .62, .585), (.11, .625, .585)], "#7a5238", n=5, parent=o, fuzz=1200, flen=.015, solid=.02)

    def make_torso(self):
        super().make_torso()
        T = self.torso
        for s in (-1, 1):                                            # collar flaps
            v = [self.on(s * .02, 3.13, .07), self.on(s * .20, 3.20, .03), self.on(s * .31, 3.02, .05), self.on(s * .13, 2.93, .06)]
            v = [np.array(p) for p in v]; g = 6
            q = [(v[0] * (1 - i / g) + v[1] * i / g) * (1 - j / g) + (v[3] * (1 - i / g) + v[2] * i / g) * j / g for i in range(g + 1) for j in range(g + 1)]
            f = [(i * 7 + j, i * 7 + j + 1, (i + 1) * 7 + j + 1, (i + 1) * 7 + j) for i in range(g) for j in range(g)]
            mesh(q, [x if s < 0 else x[::-1] for x in f], "#e8939d", parent=self.b, solid=.035, fuzz=2600, flen=.03)
            pipe = [(.03, 2.70), (.14, 2.66), (.24, 2.72), (.34, 2.66), (.45, 2.74)]
            q = curve(pipe, 20)
            tube([self.on(s * x, z, .006) for x, z in q], .016, self.WINE, n=30, seg=8, parent=self.b, fuzz=2000, flen=.012)
            q = curve([(.13, 2.50), (.22, 2.46), (.32, 2.50)], 10)
            tube([self.on(s * x, z, .006) for x, z in q], .013, self.WINE, n=16, seg=8, parent=self.b, fuzz=2000, flen=.012)
            for x, z, r in ((.17, 2.83, .062), (.30, 2.87, .052), (.385, 2.80, .040)):
                self.flower(self.on(s * x, z, .02), r)
        for i in range(6):
            self.button(0, 1.86 + i * .19)
        tube([self.on(.045, z, .003) for z in np.linspace(1.75, 2.95, 12)], .007, "#b9626e", n=20, seg=6, parent=self.b)
        loft([(1.60, .505, .37), (1.72, .51, .375)], "#6d4429", n=5, parent=self.b, solid=.025, fuzz=900, flen=.012, seg=72)
        y = front([(1.5, .505, .37), (1.8, .51, .375)], 0, 1.66, off=.05)
        ball((.125, .035, .088), "#c9c9c9", (0, y, 1.66), parent=self.b, mat=plain("silver", "#c7c4bd", .32, .95), seg=28)
        ball((.075, .04, .05), "#aaaaaa", (0, y - .012, 1.66), parent=self.b, mat=plain("silver2", "#8d8a84", .4, .95), seg=20)

    def flower(self, p, r, par=None):
        p = V(p); par = par or self.b
        for i in range(6):
            a = i * math.pi / 3
            ball((r * .42, r * .22, r * .42), "#f2b32c", p + (r * .62 * math.cos(a), 0, r * .62 * math.sin(a)), parent=par, fuzz=4000, flen=.012, seg=12)
        ball((r * .36, r * .3, r * .36), "#6a3a1c", p + (0, -.012, 0), parent=par, fuzz=4000, flen=.012, seg=12)
        for d in (-1, 1):
            ball((r * .45, r * .15, r * .2), "#5d8a4a", p + (d * r * 1.15, .012, -r * .7), parent=par, fuzz=3000, flen=.012, seg=12)

    def arm_detail(self, s, ha, k):
        super().arm_detail(s, ha, k)
        c = ha - k * .15
        tube([c - k * .012, c + k * .012], .163, self.WINE, n=4, parent=self.b, fuzz=1500, flen=.012, cap=False)
        out = V([s * .4, -1, .2]); out = out - k * (out @ k); out /= np.linalg.norm(out)
        self.flower(ha - k * .07 + out * .155, .045)

    def make_foot(self, f, s):
        c = "#eee3cf"
        loft([(-.14, .175, .19), (.1, .19, .20), (.36, .225, .235), (.44, .235, .245)], c, parent=f, solid=.03, fuzz=1800, flen=.022, lump=.01)
        def sh(v):
            v = v.copy(); v[:, 2] = np.maximum(v[:, 2], -.10); v[:, 0] *= 1 - .45 * np.clip((-v[:, 1] - .05) / .3, 0, 1); return v
        ball((.18, .37, .16), c, (0, -.15, -.08), parent=f, shape=sh, fuzz=1800, flen=.022, seg=36)
        ball((.185, .385, .03), "#8a5a3a", (0, -.15, -.19), parent=f, shape=sh, fuzz=600, flen=.012, seg=36)
        q = [(-.1, -.215, .30), (0, -.235, .18), (.1, -.215, .30)]
        tube(q, .011, "#c9b48f", n=14, seg=6, parent=f)
