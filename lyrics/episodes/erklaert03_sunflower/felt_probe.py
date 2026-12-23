"""Sample: a few Sunflower shots built completely in 3D (no generated pictures). Times = seconds in the finished Sunflower video.
Usage: python3 felt_probe.py <frames_dir> [shot ...]     writes <shot>_<nnn>.png at 10 fps; STILL=1 -> only one frame per shot
"""
import math
import os
import sys

sys.path.insert(0, "../..")
import felt_people as P  # noqa: E402
import felt_sets as S  # noqa: E402
from felt3d import *  # noqa: E402,F403

FPS = 10
SHOTS = dict(night=(17.26, 18.34), swae=(18.34, 19.10), post=(19.10, 20.44), five=(20.44, 22.18), chill=(22.18, 23.62), more=(23.62, 25.48), field=(56.22, 58.75))
BEAT = 60 / 90.
sin = lambda t, hz=1.0, ph=0.: math.sin(2 * math.pi * hz * t + ph)
SIT = [((-.3, -.95, 1.62), (-.34, -1.12, .80), 0, -8), ((.3, -.95, 1.62), (.34, -1.12, .80), 0, 8)]


def pop(x):
    """0 -> overshoot -> 1"""
    return 0 if x < 0 else min(1, x / .12) * (1 + .25 * math.exp(-x / .1) * (x > .05))


def mix(a, b, k):
    k = min(max(k, 0), 1); k = k * k * (3 - 2 * k)
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def rest(s, t, ph=0.):
    return ((s * (.74 + .03 * sin(t, .75, ph)), -.14 + .06 * sin(t, .75, ph), 1.64), None, "fist")


def studio(shot):
    st = S.studio()
    a, b = P.Swae(sign="SWAE"), P.Post(sign="POST", hat=True)
    w = word("5 SONGS", 2.35, (0, 1.9, 8.15), "#ffae00") if shot == "five" else None
    cam = dict(night=((0, -21, 4.4), (0, 0, 4.0), 75), five=((0, -21, 4.4), (0, 0, 4.0), 75), swae=((-.6, -12, 3.7), (-1.15, 0, 3.35), 75), post=((.6, -12, 3.9), (1.2, 0, 3.45), 75))[shot]
    camera(*cam, .2, (cam[1][0], -.4, 2.5))

    def step(t, n):
        for i, l in enumerate(st["lamps"]):
            l.rotation_euler = (0, math.radians(1.6 * sin(t, .35, i)), 0)
        la, lb = [rest(s, t) for s in (-1, 1)], [rest(s, t, 1.5) for s in (-1, 1)]
        ma, mb, tb = "grin", "smile", 0
        if shot == "swae":                                          # waves hello
            k = (t - 18.34) / .25
            la[1] = (mix((.74, -.14, 1.64), (1.08 + .13 * sin(t, 2.5), -.45, 3.75), k), (1, .1, -.6), "open"); ma = "open"
        if shot == "post":                                          # tips his hat
            k = (t - 19.25) / .3
            lb[0] = (mix((-.74, -.14, 1.64), (-.98, -.42, 4.02), k), (-1, -.1, -.5), "open"); tb = -7 * min(1, max(0, k))
        if shot == "five":                                          # five fingers up, both cheer
            k = (t - 20.44) / .2
            la[0] = (mix((-.74, -.14, 1.64), (-1.05, -.35, 4.05 + .10 * sin(t, 1.5)), k), (-1, .1, -.3), "open")
            lb[1] = (mix((.74, -.14, 1.64), (1.05, -.35, 4.0 + .10 * sin(t, 1.5, 2)), k), (1, .1, -.3), "open")
            ma, mb = "open", "open"
            w.scale = (max(.001, pop(t - 20.46)),) * 3; w.rotation_euler = (0, math.radians(1.2 * sin(t, .8)), 0)
        h = .10 if shot == "five" else .035
        a.pose(la, (3 * sin(t, 1.5), 5 * sin(t, .75), 6 * sin(t, .4)), (0, 2.4 * sin(t, .75), 0), (-1.3, 0, 0), 4, h * abs(sin(t, 1.5)), .02 * sin(t, 3), ma, n == 6)
        b.pose(lb, (3 * sin(t, 1.5, 1) + abs(tb) * .4, 4 * sin(t, .75, 1) + tb, -6 * sin(t, .4)), (0, 2.4 * sin(t, .75, 1.4), 0), (1.3, 0, 0), -4, h * abs(sin(t, 1.5, 1.3)), .02 * sin(t, 3, 1), mb, n == 9)
    return step


def room(shot):
    S.room()
    if shot == "chill":
        a, b = P.Swae(legs=SIT), P.Post(legs=SIT)
        camera((.65, -14, 4.6), (.65, 0, 3.1), 75, .2, (.65, .3, 2.5))

        def step(t, n):                                             # hands behind the head / tapping along
            a.pose([((-.62, -.72, 1.95), (-1, .2, -.2), "fist"), ((.55, -.78 + .02 * sin(t, 1.5), 1.92 + .07 * abs(sin(t, 1.5))), (1, .2, -.2), "open")],
                   (6 + 5 * sin(t, 1.5), 7 * sin(t, .75), -8), (-9, 0, 0), (-.40, 1.05, -.42), 5, 0, .01 * sin(t, 1.5), "grin", 4 < n < 9)
            b.pose([((-.52, .42, 3.72), (-1, -.15, .35), "fist"), ((.52, .42, 3.72), (1, -.15, .35), "fist")],
                   (-6 + 2 * sin(t, .75), -8 + 3 * sin(t, .75), 6), (-15 + 1.2 * sin(t, .75), 3, 0), (1.72, 1.10, -.42), -6, 0, 0, "smile", n > 2)
        return step
    a, b = P.Swae(), P.Post(legs=SIT)
    w = word("1 MORE", 2.5, (0, 2.6, 8.1), "#ffae00")
    camera((0, -21, 4.4), (0, 0, 3.95), 75, .2, (-1, -1.9, 2.5))

    def step(t, n):
        k = (t - 24.18) / .22                                       # "ONE more": finger shoots up
        up = k > 0
        a.pose([rest(-1, t), (mix((.74, -.14, 1.64), (1.0, -.15, 4.42 + .05 * sin(t, 3)), k), (1, 0, -.2), "point")],
               (-4 * up + 3 * sin(t, 1.5), 5 * sin(t, .75), 5), (0, 3 * sin(t, .75) - 2 * up, 0), (-1.0, -1.6, 0), 5, (.22 if up else .04) * abs(sin(t - 24.18, 1.5)), .025 * sin(t, 3),
               "open" if up or n % 3 else "grin", n == 3)
        j = (t - 24.45) / .2                                        # Post jumps in his seat
        b.pose([(mix((-.60, -.75, 1.95), (-1.05, -.6, 2.95 + .08 * sin(t, 2.5)), j), (-1, 0, -1), "open"), (mix((.60, -.75, 1.95), (1.05, -.6, 2.85 + .08 * sin(t, 2.5, 1)), j), (1, 0, -1), "open")],
               (4, 6 + 3 * sin(t, 1), -12), (-12 + 4 * (j > 0), 6, 0), (1.35, 1.1, -.42), 0, .14 * max(0, sin(min(max(j, 0), 1) * .5)), 0, "o" if j > 0 else "smile", n == 5)
        w.scale = (max(.001, pop(t - 24.38)),) * 3; w.rotation_euler = (0, math.radians(1.2 * sin(t, .8)), 0)
    return step


def field(shot):
    f = S.field()
    a, b = P.Post(), P.Swae()
    fa, fb = S.put(f["hand"], (.2, -.80, 2.75), .72, (-.05, 0, 0), a.b), S.put(f["hand"], (-.04, -.80, 2.75), .72, (-.05, 0, 0), b.b)
    camera((0, -17, 3.4), (0, 0, 3.75), 75, .2, (0, -.7, 2.5))
    base = [(o, tuple(o.rotation_euler)) for o, _ in f["flowers"]]

    def step(t, n):
        for (o, r), (_, ph) in zip(base, f["flowers"]):
            o.rotation_euler = (r[0], r[1] + .06 * sin(t, .5, ph), r[2] + .05 * sin(t, .35, ph))
        s = .05 * sin(t, .75)
        a.pose([rest(-1, t), ((.24 + s, -.62, 2.12), (1, .2, -.8), "fist")], (2 * sin(t, 1.5), -4 + 4 * sin(t, .75), 8), (0, 2.5 * sin(t, .75), 0), (-1.0, -.3, 0), 5, .03 * abs(sin(t, .75)), 0, "smile", n in (7, 18))
        point = (t - 57.0) / .25                                    # "what did YOU": points at the viewer
        b.pose([((0 + s, -.62, 2.12), (-1, .2, -.8), "fist"), (mix((.74, -.14, 1.64), (.98, -.75, 3.35), point), (1, .1, -.5), "point")],
               (3 * sin(t, 1.5, 1), 4 * sin(t, .75, 1), -6 + 6 * (point > 0)), (0, 2.5 * sin(t, .75), 0), (1.0, -.3, 0), -5, .03 * abs(sin(t, .75, 1)), 0, "open" if 57.0 < t < 58.4 and n % 3 else "grin", n == 12)
        fa.location[0], fb.location[0] = .2 + s, -.04 + s
        fa.rotation_euler[1] = fb.rotation_euler[1] = .10 * sin(t, .75)
    return step


if __name__ == "__main__":
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    for shot in sys.argv[2:] or SHOTS:
        sc = reset()
        sc.cycles.adaptive_threshold, sc.cycles.max_bounces, sc.cycles.diffuse_bounces = .2, 2, 1
        t0, t1 = SHOTS[shot]
        step = (room if shot in ("chill", "more") else field if shot == "field" else studio)(shot)
        n = math.ceil((t1 - t0) * FPS)
        for i in ([int(n * .7)] if os.environ.get("STILL") else range(n)):
            p = f"{out}/{shot}_{i:03d}.png"
            if not os.path.exists(p):
                step(t0 + i / FPS, i)
                render(p, *((540, 960) if os.environ.get("STILL") else (648, 1152)), 12)
        print("shot done", shot, flush=True)
