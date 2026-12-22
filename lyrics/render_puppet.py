"""'Song explained' renderer with moving puppets: every still is split into figure layer + filled background,
figures sway / nod / hop on twos (12 fps, stop-motion feel), camera moves with real parallax, big words sit BEHIND figures.
Usage: python3 render_puppet.py episode.json out.mp4      FRAMES=10,200 -> test jpgs only
Needs cut-out masks next to the images (make_masks.py): img/s01.png -> masks/s01.png

episode.json: {"dur", "voice": {"file", "offset", "words": [[text, start, end], ...]}, "caps": "August 2018. | A kid | ...",
  "title": {"text", "sub", "spans": [[t0, t1]]}, "cap_y", "song": {"file", "start", "gain"},
  "scenes": [{"img", "at", "cam": [[zoom, cx, cy], [zoom, cx, cy]],          # start / end framing, 0..1 image coords
     "puppets": [{"x": [x0, x1], "feet": y, "top": y, "head": [x, y, r], "sway", "nod", "hop"}],
     "th": mask threshold, "box": [x0, y0, x1, y1] = only cut out here, "cut": y, "cap_y", "slide": [dx, dy], "big": {"t", "text", "xy", "size"}, "fx": ["lights", "snow", "confetti", "spot", "speed"]},
    {"polaroid": img, "bg": img, "at", "text", "cta", "cta_at"}]}             # ending card; song.outro = [t, gain] lifts the music there
"""
import json, math, os, subprocess, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_explained import polaroid  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
F2 = os.path.join(HERE, "..", "explainer", "fonts2")
cv2.setNumThreads(1)
W, H, FPS, SR = 1080, 1920, 30, 44100
ACCENT, WHITE = (255, 200, 61), (255, 255, 255)


def font(name, size, var=None):
    f = ImageFont.truetype(os.path.join(F2, name), size)
    if var:
        f.set_variation_by_name(var)
    return f


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


# ---------------- layers ----------------
class Layers:
    def __init__(self, sc, base):
        p = os.path.join(base, sc["img"])
        im = cv2.imread(p)[:, :, ::-1]
        m = cv2.imread(os.path.join(base, "masks", os.path.basename(p)), 0)
        self.h, self.w = im.shape[:2]
        m = (smooth((m.astype(np.float32) - sc.get("th", 110)) / 80) * 255).astype(np.uint8)       # no half-transparent ghosts
        if "box" in sc:                                                  # only this part is a moving figure
            x0, y0, x1, y1 = (int(v * n) for v, n in zip(sc["box"], (self.w, self.h) * 2))
            b = np.zeros_like(m); b[y0:y1, x0:x1] = 255; m = np.minimum(m, b)
        cut = int(sc.get("cut", 1.0) * self.h)                           # below: leave picture untouched (props at the feet)
        m[cut:] = 0
        n, lab, st, _ = cv2.connectedComponentsWithStats((m > 0).astype(np.uint8))
        for i in range(1, n):                                            # drop crumbs
            if st[i, 4] < 1500:
                m[lab == i] = 0
        hole = cv2.dilate((m > 0).astype(np.uint8), np.ones((17, 17), np.uint8))
        hole[cut:] = 0
        q = cv2.resize(im, None, fx=0.25, fy=0.25, interpolation=cv2.INTER_AREA)
        hq = cv2.resize(hole, (q.shape[1], q.shape[0]), interpolation=cv2.INTER_NEAREST)
        fill = cv2.resize(cv2.inpaint(q, hq, 6, cv2.INPAINT_TELEA), (self.w, self.h), interpolation=cv2.INTER_CUBIC)
        a = cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 3)[..., None]
        a[cut:] = 0
        self.bg = np.where(hole[..., None] > 0, fill, (fill * a + im * (1 - a)).astype(np.uint8)).astype(np.uint8)
        al = cv2.GaussianBlur(cv2.erode(m, np.ones((3, 3), np.uint8)), (0, 0), 1.0).astype(np.float32) / 255
        self.fg = np.dstack([(im * al[..., None]).astype(np.uint8), (al * 255).astype(np.uint8)])       # premultiplied
        hsv = cv2.cvtColor(self.bg, cv2.COLOR_RGB2HSV)
        lum = smooth((hsv[..., 2].astype(np.float32) - 170) / 70) * smooth((hsv[..., 1].astype(np.float32) - 60) / 60)
        self.lights = cv2.GaussianBlur(lum, (0, 0), 4)
        self.sc = sc
        self.yy, self.xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        self.key, self.posed = None, None

    def pose(self, step, seed):
        """figure layer for one stop-motion step (12 per second)"""
        if self.key == step:
            return self.posed
        ts = step / 12.0
        dx, dy = np.zeros_like(self.xx), np.zeros_like(self.xx)
        for i, p in enumerate(self.sc.get("puppets", [])):
            ph = i * 2.1 + seed
            rng = np.random.default_rng(1000 * seed + 17 * i + step)
            jit = rng.normal(0, 1, 2)
            x0, x1 = p["x"][0] * self.w, p["x"][1] * self.w
            f = 0.06 * self.w
            bw = smooth((self.xx - x0 + f) / f) * smooth((x1 + f - self.xx) / f)
            feet, top = p["feet"] * self.h, p["top"] * self.h
            up = np.clip((feet - self.yy) / (feet - top), 0, 1.3)
            sw = p.get("sway", 9) * math.sin(2 * math.pi * 1.25 * ts + ph) + 0.8 * jit[0]
            hop = p.get("hop", 7) * abs(math.sin(2 * math.pi * 1.25 * ts + ph)) + 0.5 * jit[1]
            dx += sw * up ** 1.4 * bw
            dy -= hop * up * bw
            if "head" in p:
                hx, hy, r = p["head"][0] * self.w, p["head"][1] * self.h, p["head"][2] * self.w
                a = math.radians(p.get("nod", 4.5)) * math.sin(2 * math.pi * 0.9 * ts + ph + 0.8)
                d = np.hypot(self.xx - hx, self.yy - hy) / r
                w = smooth((1.75 - d) / 0.75)
                dx += -a * (self.yy - (hy + r)) * w
                dy += a * (self.xx - hx) * w
        self.key = step
        self.posed = cv2.remap(self.fg, self.xx - dx, self.yy - dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        return self.posed


def cam_matrix(L, zoom, cx, cy, off=(0.0, 0.0)):
    s = max(W / L.w, H / L.h) * zoom
    hw, hh = W / 2 / s, H / 2 / s
    x = min(max(cx * L.w, hw), L.w - hw)
    y = min(max(cy * L.h, hh), L.h - hh)
    return np.float32([[s, 0, W / 2 - s * x + off[0]], [0, s, H / 2 - s * y + off[1]]])


# ---------------- text ----------------
def text_layer(parts, f, stroke=0, pad=44):
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    ws = [d.textlength(t, font=f) for t, _ in parts]
    asc, desc = f.getmetrics()
    lay = Image.new("RGBA", (int(sum(ws)) + 2 * pad, asc + desc + 2 * pad), (0, 0, 0, 0))
    dr, x = ImageDraw.Draw(lay), pad
    for (t, c), w in zip(parts, ws):
        dr.text((x, pad), t, font=f, fill=c + (255,), stroke_width=stroke, stroke_fill=(18, 14, 22, 255))
        x += w
    a = np.asarray(lay).astype(np.float32)
    sh = cv2.GaussianBlur(np.roll(a[..., 3], (8, 3), (0, 1)), (0, 0), 8) * 0.75
    al = a[..., 3] + sh * (1 - a[..., 3] / 255)
    rgb = a[..., :3] * (a[..., 3:] / 255)
    return np.dstack([rgb, al]).clip(0, 255).astype(np.uint8)            # premultiplied


def put(frame, lay, cx, cy, scale=1.0, alpha=1.0, ang=0.0):
    h, w = lay.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, scale)
    M[:, 2] += (cx - w / 2, cy - h / 2)
    l = cv2.warpAffine(lay, M.astype(np.float32), (W, H), flags=cv2.INTER_LINEAR)
    return over(frame, l, alpha)


def over(frame, l, alpha=1.0):
    ys = np.flatnonzero(l[..., 3].max(1))
    if not len(ys):
        return frame
    a, b = ys[0], ys[-1] + 1
    al = l[a:b, :, 3:].astype(np.float32) * (alpha / 255)
    frame[a:b] = (frame[a:b] * (1 - al) + l[a:b, :, :3].astype(np.float32) * alpha).clip(0, 255).astype(np.uint8)
    return frame


class Captions:
    """script-exact chunks ("|" separated); the spoken word lights up"""
    def __init__(self, ep):
        words, off, i = ep["voice"]["words"], ep["voice"].get("offset", 0), 0
        self.f, self.chunks, self.cache = font("Baloo2.ttf", 124, "ExtraBold"), [], {}
        for ch in ep["caps"].split("|"):
            ts = ch.split()
            ws = words[i:i + len(ts)]
            assert [w[0] for w in ws] == ts, (ts, ws)
            self.chunks.append((ws[0][1] + off - 0.04, [(w[0].replace("...", ""), w[1] + off) for w in ws], ws[-1][2] + off)); i += len(ts)
        assert i == len(words)

    def draw(self, frame, t, y):
        k = next((j for j in range(len(self.chunks) - 1, -1, -1) if self.chunks[j][0] <= t), None)
        if k is None or t > self.chunks[k][2] + 0.45:
            return frame
        st, ws, _ = self.chunks[k]
        on = max([j for j, w in enumerate(ws) if w[1] - 0.04 <= t], default=0)
        if (k, on) not in self.cache:
            self.cache[k, on] = text_layer([(w[0] + (" " if j < len(ws) - 1 else ""), ACCENT if j == on else WHITE) for j, w in enumerate(ws)], self.f, 7)
        l = self.cache[k, on]
        fit = min(1.0, W * 0.92 / (l.shape[1] - 88))
        a = t - st
        s = 1 + 0.16 * math.exp(-a / 0.05) - 0.10 * math.exp(-a / 0.02)
        return put(frame, l, W / 2, H * y, s * fit, ease(a / 0.05))


# ---------------- light + particles ----------------
def grain_vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    v = 1 - 0.30 * smooth((np.hypot((xx - W / 2) / W, (yy - H / 2) / H) - 0.38) / 0.42)
    return v[..., None]


def flakes(frame, t, kind, n=46):
    rng = np.random.default_rng(5)
    cols = [(236, 88, 86), (82, 170, 120), (90, 140, 230), (250, 200, 80), (240, 130, 180)]
    for i in range(n):
        x, y, v, r, p = rng.random(5)
        ts = math.floor(t * 12) / 12
        px = int((x * W + 40 * math.sin(ts * 2 + p * 6)) % W)
        py = int((y * H + ts * (220 + 260 * v)) % H)
        if kind == "snow":
            cv2.circle(frame, (px, py), int(3 + 6 * r), (240, 244, 255), -1, cv2.LINE_AA)
        else:
            box = cv2.boxPoints(((px, py), (12 + 14 * r, 26), (p * 360 + ts * 240) % 360)).astype(np.int32)
            cv2.fillConvexPoly(frame, box, cols[i % 5], cv2.LINE_AA)
    return frame


def speed_lines(frame, t):
    rng = np.random.default_rng(int(t * 12))
    lay = np.zeros((H, W, 3), np.uint8)
    for _ in range(16):
        x, y, l = rng.random() * W * 1.3, rng.random() * H, 160 + rng.random() * 340
        cv2.line(lay, (int(x), int(y)), (int(x - l * 0.62), int(y + l * 0.78)), (150, 190, 255), int(2 + rng.random() * 4), cv2.LINE_AA)
    return cv2.addWeighted(frame, 1, cv2.GaussianBlur(lay, (0, 0), 2), 0.45, 0)


# ---------------- sound ----------------
def band(x, lo, hi):
    return sosfilt(butter(2, [lo, hi], "band", fs=SR, output="sos"), x)


def sfx_track(ep):
    n = int(ep["dur"] * SR)
    out, rng = np.zeros(n + SR), np.random.default_rng(3)
    def add(at, s, g):
        i = max(0, int(at * SR)); out[i:i + len(s)] += s * g
    tt = np.arange(int(0.32 * SR)) / SR
    env = np.sin(np.pi * np.clip(tt / 0.32, 0, 1)) ** 2
    noise = rng.normal(0, 1, len(tt))
    whoosh = (band(noise, 300, 1400) * (1 - tt / 0.32) + band(noise, 1400, 6000) * tt / 0.32) * env
    tb = np.arange(int(0.6 * SR)) / SR
    boom = np.sin(2 * np.pi * (48 * tb + 5.5 * (1 - np.exp(-tb / 0.05)))) * np.exp(-tb / 0.16)
    tp = np.arange(int(0.07 * SR)) / SR
    pop = np.sin(2 * np.pi * (420 * tp + 2600 * tp ** 2)) * np.exp(-tp / 0.018)
    for i, sc in enumerate(ep["scenes"]):
        if i and not sc.get("soft"):
            add(sc["at"] - 0.17, whoosh / np.abs(whoosh).max(), 0.13)
        if "big" in sc:
            add(sc["big"]["t"], boom, 0.42); add(sc["big"]["t"], pop, 0.16)
    return out[:n]


def mix(ep, base, silent, out):
    tmp = out + ".sfx.wav"
    wavfile.write(tmp, SR, (np.clip(sfx_track(ep), -1, 1) * 32767).astype(np.int16))
    v, s, dur = ep["voice"], ep["song"], ep["dur"]
    d = int(v.get("offset", 0) * 1000)
    gain = str(s["gain"])
    if "outro" in s:
        gain = f"{gain}+({s['outro'][1]}-{gain})*clip((t-{s['outro'][0]})/0.8,0,1)"
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", silent, "-i", os.path.join(base, v["file"]), "-ss", str(s["start"]), "-t", str(dur),
        "-i", s["file"], "-i", tmp, "-filter_complex",
        f"[1:a]aresample={SR},adelay={d}|{d},apad,atrim=0:{dur},loudnorm=I=-14:TP=-1.5,aresample={SR},aformat=channel_layouts=stereo[v];"
        f"[2:a]aresample={SR},aformat=channel_layouts=stereo,volume='{gain}':eval=frame,afade=t=in:d=0.2,afade=t=out:st={dur - 0.7}:d=0.7[m];"
        f"[3:a]aformat=channel_layouts=stereo[x];[v][m][x]amix=inputs=3:normalize=0:duration=first,alimiter=limit=0.89:level=false[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", str(dur), "-movflags", "+faststart", out])
    os.remove(tmp)


# ---------------- frames ----------------
def main():
    ep_path, out = sys.argv[1], sys.argv[2]
    base = os.path.dirname(os.path.abspath(ep_path))
    ep = json.load(open(ep_path))
    scs = ep["scenes"]
    cache = {}
    if not os.environ.get("FRAMES") and "RANGE" not in os.environ:       # full render: one process per core, then join + sound
        n, j = round(ep["dur"] * FPS), os.cpu_count() or 1
        cuts = [n * i // j for i in range(j + 1)]
        parts = [f"{out}.p{i}.mp4" for i in range(j)]
        ps = [subprocess.Popen([sys.executable, os.path.abspath(__file__), ep_path, q], env={**os.environ, "RANGE": f"{cuts[i]},{cuts[i + 1]}"})
              for i, q in enumerate(parts)]
        assert all([q.wait() == 0 for q in ps])
        with open(out + ".txt", "w") as f:
            f.writelines(f"file '{os.path.abspath(q)}'\n" for q in parts)
        subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", out + ".txt", "-c", "copy", out + ".v.mp4"])
        mix(ep, base, out + ".v.mp4", out)
        for q in parts + [out + ".txt", out + ".v.mp4"]:
            os.remove(q)
        print("done", out)
        return
    for i, sc in enumerate(scs):
        sc["end"] = scs[i + 1]["at"] if i + 1 < len(scs) else ep["dur"]
    pol = {}
    caps, vig = Captions(ep), grain_vignette()
    ti = ep.get("title")
    if ti:
        t_main, t_sub = text_layer([(ti["text"], WHITE)], font("Anton.ttf", 118)), text_layer([(ti["sub"], ACCENT)], font("Caveat.ttf", 122, "Bold"))
    test = [int(x) for x in os.environ.get("FRAMES", "").split(",") if x]
    a, b = (int(x) for x in os.environ.get("RANGE", "0,0").split(","))
    ff = None if test else subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
        "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", out], stdin=subprocess.PIPE)
    for fi in (test or range(a, b)):
        t = fi / FPS
        si = max(i for i, s in enumerate(scs) if s["at"] <= t + 1e-6)
        sc = scs[si]
        lt, dur = t - sc["at"], sc["end"] - sc["at"]
        if "polaroid" in sc:
            frame = np.asarray(polaroid(None, sc, lt, dur, base, pol).convert("RGB")).copy()
            if test:
                cv2.imwrite(f"{out}.{fi}.jpg", frame[:, :, ::-1])
            else:
                ff.stdin.write(frame.tobytes())
            continue
        if si not in cache:
            cache = {si: Layers(sc, base)}
        L = cache[si]
        k = 0.35 * (lt / dur) + 0.65 * ease(lt / dur)
        c0, c1 = sc["cam"]
        z, cx, cy = (c0[j] + (c1[j] - c0[j]) * k for j in range(3))
        whip = math.exp(-lt / 0.055) if si else 0.0                        # each cut lands with a fast settle
        if sc.get("soft"):
            whip = 0.0
        z *= 1 + 0.22 * whip
        bigt = lt + sc["at"] - sc["big"]["t"] if "big" in sc else -1
        shake = 14 * math.exp(-bigt / 0.09) if bigt >= 0 else 0.0
        hx, hy = 3 * math.sin(t * 1.7) + shake * math.sin(t * 95), 3 * math.sin(t * 1.3 + 1) + shake * math.cos(t * 83)
        sl = sc.get("slide", [0, 0])
        bg = L.bg
        if "lights" in sc.get("fx", []):                                 # bulbs twinkle in steps
            st = math.floor(t * 8)
            g = 0.5 + 0.5 * np.sin(L.xx * 0.045 + L.yy * 0.03 + st * 1.9)
            bg = (bg * (1 + L.lights * (0.55 * g - 0.40))[..., None]).clip(0, 255).astype(np.uint8)
        frame = cv2.warpAffine(bg, cam_matrix(L, z, cx, cy, (hx, hy)), (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        if bigt >= 0:
            bt = sc["big"]
            if "_l" not in bt:
                bt["_l"] = text_layer([(bt["text"], ACCENT)], font("Anton.ttf", bt["size"]))
            s = 1 + 0.9 * math.exp(-bigt / 0.05) + 0.03 * bigt
            frame = put(frame, bt["_l"], bt["xy"][0] * W + hx, bt["xy"][1] * H + hy, s, ease(bigt / 0.07), bt.get("ang", 0))
        fz = z * (1.02 + 0.05 * k)                                       # nearer layer grows faster = parallax
        M = cam_matrix(L, z, cx, cy, (hx * 1.6, hy * 1.6))
        px, py = sc.get("pivot", [0.5, 0.85])
        X, Y = M[0, 0] * px * L.w + M[0, 2], M[1, 1] * py * L.h + M[1, 2]
        M2 = np.float32([[M[0, 0] * fz / z, 0, X - M[0, 0] * fz / z * px * L.w + sl[0] * (k - 0.5) * W],
                         [0, M[1, 1] * fz / z, Y - M[1, 1] * fz / z * py * L.h + sl[1] * (k - 0.5) * H]])
        frame = over(frame, cv2.warpAffine(L.pose(math.floor(t * 12), si + 1), M2, (W, H), flags=cv2.INTER_CUBIC))
        fx = sc.get("fx", [])
        if "snow" in fx or "confetti" in fx:
            frame = flakes(frame, t, "snow" if "snow" in fx else "confetti")
        if "speed" in fx:
            frame = speed_lines(frame, t)
        g = 1.0
        if "spot" in fx:                                                 # spotlight clicks on
            g = 0.12 if lt < 0.10 else 0.8 if lt < 0.16 else 0.3 if lt < 0.22 else 1.0
        fr = frame.astype(np.float32) * vig * g
        if whip > 0.05:
            fr += (255 - fr) * 0.16 * whip
        frame = fr.clip(0, 255).astype(np.uint8)
        if whip > 0.25:                                                  # zoom blur on the first frames of a cut
            q, acc = frame, frame.astype(np.float32)
            for j in (1, 2, 3):
                acc += cv2.warpAffine(q, cv2.getRotationMatrix2D((W / 2, H / 2), 0, 1 + 0.03 * j * whip), (W, H))
            frame = (acc / 4).astype(np.uint8)
        for t0, t1 in (ti["spans"] if ti else []):
            if t0 <= t < t1:
                e = ease((t - t0) / 0.2) if t0 > 0 else 1.0
                frame = put(frame, t_main, W / 2, H * 0.105, 0.8 + 0.2 * e, e)
                frame = put(frame, t_sub, W / 2 + 190, H * 0.168, 0.8 + 0.2 * e, e, 4)
        frame = caps.draw(frame, t, sc.get("cap_y", ep.get("cap_y", 0.70)))
        if test:
            cv2.imwrite(f"{out}.{fi}.jpg", frame[:, :, ::-1]); continue
        ff.stdin.write(frame.tobytes())
    if test:
        return
    ff.stdin.close()
    assert ff.wait() == 0


if __name__ == "__main__":
    main()
