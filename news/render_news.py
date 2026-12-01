"""Daily world-news recap renderer (1080x1920, 30 fps).
Dark satellite map with camera moves, countries filled with their flag (or red), pins with labels,
flag badges, top phrase captions (active word red), headline card (own wording, source as text)
and an illustration card. Usage:  python3 render_news.py episode.json out.mp4   (FRAMES=1,2,3 for test jpgs)
"""
import json, math, os, subprocess, sys
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageDraw, ImageFilter, ImageFont

torch.set_num_threads(4)
W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
CAM_Y = float(os.environ.get("CAM_Y", "0.31"))   # screen height where the camera target sits (cards live below)
FONTS = os.path.join(HERE, "..", "explainer", "fonts2")
RED = (226, 32, 52)
PINK = (255, 176, 196)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


_fc = {}


def font(name, size, var=None):
    k = (name, size, var)
    if k not in _fc:
        f = ImageFont.truetype(os.path.join(FONTS, name), size)
        if var:
            try:
                f.set_variation_by_name(var)
            except Exception:
                pass
        _fc[k] = f
    return _fc[k]


def fade(im, a):
    if a >= 0.999:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0, a))))
    return im


# ---------------- map ----------------
class Map:
    def __init__(self):
        tex = Image.open(os.path.join(ASSETS, "earth4k.jpg")).convert("RGB")
        a = np.asarray(tex, np.float32) / 255.0
        g = a.mean(2, keepdims=True)
        a = g + (a - g) * 0.85          # slightly desaturated
        a = a ** 1.15 * 0.80            # darker, moodier
        self.tex = torch.from_numpy(a).permute(2, 0, 1)[None].contiguous()
        geo = json.load(open(os.path.join(ASSETS, "countries.geojson")))
        self.polys = {}
        for f in geo["features"]:
            code = f["properties"]["ADM0_A3"]
            gm = f["geometry"]
            rings = gm["coordinates"] if gm["type"] == "Polygon" else [p[0] for p in gm["coordinates"]]
            if gm["type"] == "Polygon":
                rings = [gm["coordinates"][0]]
            self.polys[code] = [np.array(r, np.float32) for r in rings]
        ys = (np.arange(H) - H / 2)
        xs = (np.arange(W) - W / 2)
        self.gx = torch.from_numpy(np.tile(xs[None, :], (H, 1)).astype(np.float32))
        self.gy = torch.from_numpy(np.tile(ys[:, None], (1, W)).astype(np.float32))
        vx = xs[None, :] / (W / 2)
        vy = ys[:, None] / (H / 2)
        vig = 1 - 0.45 * np.clip((vx ** 2 * 0.8 + vy ** 2) / 1.6, 0, 1)
        top = np.clip(1 - (0.24 - (ys[:, None] + H / 2) / H) / 0.24, 0, 1) * 0.75 + 0.25
        self.shade = torch.from_numpy((vig * np.where((ys[:, None] + H / 2) / H < 0.24, top, 1.0)).astype(np.float32))[None, None]
        self.flags = {}

    def flag(self, code):
        if code not in self.flags:
            self.flags[code] = Image.open(os.path.join(ASSETS, "flags", f"{code}.png")).convert("RGBA")
        return self.flags[code]

    @staticmethod
    def scale(cam):
        lon0, lat0, span = cam
        dx = span / W                                   # degrees lon per pixel
        dy = dx * max(0.35, math.cos(math.radians(lat0)))  # degrees lat per pixel
        return dx, dy

    def project(self, cam, lon, lat):
        lon0, lat0, span = cam
        dx, dy = self.scale(cam)
        return W / 2 + (lon - lon0) / dx, CAM_Y * H - (lat - lat0) / dy

    def base(self, cam):
        lon0, lat0, span = cam
        dx, dy = self.scale(cam)
        lon = lon0 + self.gx * dx
        lat = lat0 - (self.gy + (0.5 - CAM_Y) * H) * dy
        u = ((lon + 180) % 360) / 360 * 2 - 1
        v = (90 - lat) / 180 * 2 - 1
        grid = torch.stack([u, v], -1)[None]
        out = F.grid_sample(self.tex, grid, mode="bilinear", padding_mode="border", align_corners=False)
        out = out * self.shade
        # fade the white polar caps / beyond-the-pole area into deep ocean so world views stay clean
        pole = ((lat.abs() - 62) / 14).clamp(0, 1)[None, None]
        ocean = torch.tensor([0.04, 0.09, 0.17]).view(1, 3, 1, 1)
        out = out * (1 - pole) + ocean * pole
        return out[0].permute(1, 2, 0).clamp(0, 1).numpy()

    def overlay(self, frame, cam, countries, k, borders=True):
        """countries: [{iso, style: flag|red|dim, flag}] ; k = 0..1 reveal"""
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        lon0, lat0, span = cam
        if borders:
            for code, rings in self.polys.items():
                for r in rings:
                    px, py = self.project(cam, r[:, 0], r[:, 1])
                    if px.max() < -50 or px.min() > W + 50 or py.max() < -50 or py.min() > H + 50:
                        continue
                    if (px.max() - px.min()) > W * 6:
                        continue
                    d.line(list(zip(px.tolist(), py.tolist())) + [(float(px[0]), float(py[0]))], fill=(255, 255, 255, 46), width=2)
        frame.alpha_composite(lay)
        for c in countries:
            rings = self.polys.get(c["iso"], [])
            mask = Image.new("L", (W, H), 0)
            md = ImageDraw.Draw(mask)
            pts_all = []
            for r in rings:
                px, py = self.project(cam, r[:, 0], r[:, 1])
                if (px.max() - px.min()) > W * 6:
                    continue
                pts = list(zip(px.tolist(), py.tolist()))
                if len(pts) > 2:
                    md.polygon(pts, fill=255)
                    pts_all.append(pts)
            if not pts_all:
                continue
            bb = mask.getbbox()
            if not bb:
                continue
            a = ease(k)
            if c.get("style") == "flag":
                fl = self.flag(c["flag"])
                bw, bh = bb[2] - bb[0], bb[3] - bb[1]
                s = max(bw / fl.width, bh / fl.height)
                fr = fl.resize((max(1, int(fl.width * s)), max(1, int(fl.height * s))), Image.BILINEAR)
                fill = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                fill.paste(fr, (bb[0] + (bw - fr.width) // 2, bb[1] + (bh - fr.height) // 2))
                fill.putalpha(mask.point(lambda v: int(v * 0.88 * a)))
            else:
                col = RED if c.get("style", "red") == "red" else (20, 20, 30)
                fill = Image.new("RGBA", (W, H), col + (0,))
                fill.putalpha(mask.point(lambda v: int(v * (0.55 if col == RED else 0.45) * a)))
            frame.alpha_composite(fill)
            od = ImageDraw.Draw(frame)
            for pts in pts_all:
                od.line(pts + [pts[0]], fill=(255, 255, 255, int(190 * a)), width=3)


# ---------------- UI pieces ----------------
def label_box(text, size=28):
    f = font("Inter.ttf", size, "Bold")
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    tw = sum(d.textlength(ch, font=f) + 2 for ch in text) - 2
    im = Image.new("RGBA", (int(tw + 30), size + 20), (12, 12, 16, 235))
    x = 15
    dd = ImageDraw.Draw(im)
    for ch in text:
        dd.text((x, 7), ch, font=f, fill=(255, 255, 255, 255))
        x += d.textlength(ch, font=f) + 2
    return im


def shadowed(im, r=12, off=(0, 8), alpha=150):
    pad = r * 2
    out = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    sh.paste(Image.new("RGBA", im.size, (0, 0, 0, alpha)), (pad + off[0], pad + off[1]), im.getchannel("A"))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(r)))
    out.alpha_composite(im, (pad, pad))
    return out, pad


def rounded(im, rad):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), rad, fill=255)
    im = im.convert("RGBA")
    im.putalpha(Image.composite(im.getchannel("A"), Image.new("L", im.size, 0), m))
    return im


def wrap(d, text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) > width and cur:
            lines.append(cur)
            cur = w
        else:
            cur = t
    lines.append(cur)
    return lines


class HeadlineCard:
    WIDTH = 780

    def __init__(self, c):
        self.c = c
        fh = font("PlayfairDisplay.ttf", 46, "Bold")
        fs = font("Inter.ttf", 30, "Bold")
        fm = font("JetBrainsMono.ttf", 22, "Medium")
        d = ImageDraw.Draw(Image.new("L", (1, 1)))
        lines = wrap(d, c["headline"], fh, self.WIDTH - 60)
        bar = 66
        body = 30 + len(lines) * 58 + 18 + 34
        im = Image.new("RGBA", (self.WIDTH, bar + body), (255, 255, 255, 255))
        dd = ImageDraw.Draw(im)
        dd.rectangle((0, 0, self.WIDTH, bar), fill=(14, 14, 18, 255))
        dd.text((28, 16), c["source"].upper(), font=fs, fill=(255, 255, 255, 255))
        dt = c.get("date", "")
        dd.text((self.WIDTH - 28 - dd.textlength(dt, font=fm), 22), dt, font=fm, fill=(190, 190, 200, 255))
        # remember word boxes for the highlight sweep
        hl = c.get("highlight", "")
        self.hl_boxes = []
        y = bar + 26
        words_hl = set(range(0))
        htoks = hl.split()
        toks = c["headline"].split()
        hidx = set()
        for i in range(len(toks)):
            if htoks and toks[i:i + len(htoks)] == htoks:
                hidx.update(range(i, i + len(htoks)))
        ti = 0
        self.text_layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
        tl = ImageDraw.Draw(self.text_layer)
        for ln in lines:
            lw = dd.textlength(ln, font=fh)
            x = (self.WIDTH - lw) / 2 if c.get("center") else 30
            for w in ln.split():
                ww = dd.textlength(w, font=fh)
                if ti in hidx:
                    self.hl_boxes.append((x - 4, y + 4, x + ww + 4, y + 56))
                tl.text((x, y), w, font=fh, fill=(16, 16, 20, 255))
                x += ww + dd.textlength(" ", font=fh)
                ti += 1
            y += 58
        dd.text((30, y + 14), c.get("footer", "Headline summarised · source: " + c["source"]), font=fm, fill=(130, 130, 140, 255))
        self.base = im
        self.h = im.height

    def render(self, k_hl):
        im = self.base.copy()
        d = ImageDraw.Draw(im)
        if self.hl_boxes:
            x0 = min(b[0] for b in self.hl_boxes)
            tot = sum(b[2] - b[0] for b in self.hl_boxes)
            lim = tot * ease(k_hl)
            acc = 0
            for b in self.hl_boxes:
                wdt = b[2] - b[0]
                if acc >= lim:
                    break
                d.rectangle((b[0], b[1], b[0] + min(wdt, lim - acc), b[3]), fill=PINK + (255,))
                acc += wdt
        im.alpha_composite(self.text_layer)
        return rounded(im, 16)


class ImageCard:
    WIDTH = 680

    def __init__(self, c, base):
        img = Image.open(os.path.join(base, c["img"])).convert("RGB")
        iw = self.WIDTH
        ih = int(iw * 9 / 16)
        s = max(iw / img.width, ih / img.height)
        img = img.resize((int(img.width * s) + 1, int(img.height * s) + 1), Image.LANCZOS)
        self.img = img
        self.iw, self.ih = iw, ih
        bar = 56
        hdr = Image.new("RGBA", (iw, bar), (14, 14, 18, 255))
        d = ImageDraw.Draw(hdr)
        d.ellipse((22, 22, 34, 34), fill=RED + (255,))
        d.text((46, 14), c.get("place", "").upper(), font=font("Inter.ttf", 26, "Bold"), fill=(255, 255, 255, 255))
        cr = c.get("credit", "ILLUSTRATION")
        fm = font("JetBrainsMono.ttf", 20, "Medium")
        d.text((iw - 22 - d.textlength(cr, font=fm), 18), cr, font=fm, fill=(170, 170, 180, 255))
        self.hdr = hdr
        self.h = bar + ih

    def render(self, t):
        # slow Ken Burns on the picture
        z = 1.0 + 0.06 * min(t / 6, 1)
        sc = min(self.img.width / self.iw, self.img.height / self.ih)
        crop_w, crop_h = self.iw * sc / z, self.ih * sc / z
        mx = (self.img.width - crop_w) / 2
        cx, cy = self.img.width / 2 + min(mx, 4 * t) - mx * 0.3, self.img.height / 2
        box = (cx - crop_w / 2, cy - crop_h / 2, cx + crop_w / 2, cy + crop_h / 2)
        pic = self.img.resize((self.iw, self.ih), Image.BILINEAR, box=box)
        im = Image.new("RGBA", (self.iw, self.h), (0, 0, 0, 255))
        im.paste(self.hdr, (0, 0))
        im.paste(pic, (0, self.hdr.height))
        return rounded(im, 14)


def flag_badge(fl, w=150):
    h = int(w * fl.height / fl.width)
    im = rounded(fl.resize((w, h), Image.LANCZOS), 8)
    return shadowed(im, 10, (0, 6), 160)


# ---------------- captions ----------------
def chunks(words, n=3):
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= n or w["text"].strip()[-1:] in ".,!?:;":
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


class TopCaption:
    def __init__(self, words, y=0.155):
        self.ch = chunks(words)
        self.y = y
        self.f = font("Inter.ttf", 58, "Bold")

    def draw(self, frame, t):
        for i, c in enumerate(self.ch):
            end = self.ch[i + 1][0]["start"] if i + 1 < len(self.ch) else c[-1]["end"] + 0.5
            if c[0]["start"] - 0.03 <= t < end:
                d = ImageDraw.Draw(frame)
                toks = [w["text"].strip().strip('"') for w in c]
                sp = d.textlength(" ", font=self.f)
                tw = sum(d.textlength(x, font=self.f) for x in toks) + sp * (len(toks) - 1)
                x = (W - tw) / 2
                y = int(H * self.y)
                for w, tx in zip(c, toks):
                    act = t >= w["start"] - 0.03
                    col = RED if act and (t < w["end"] + 0.08 or w is c[-1]) else (255, 255, 255)
                    d.text((x + 2, y + 4), tx, font=self.f, fill=(0, 0, 0, 160))
                    d.text((x, y), tx, font=self.f, fill=col + (255,) if act else (255, 255, 255, 150))
                    x += d.textlength(tx, font=self.f) + sp
                return


# ---------------- main ----------------
def lerp_cam(a, b, k):
    # zoom out a little in the middle of a long move, like a flight
    k2 = ease(k)
    lon = a[0] + (b[0] - a[0]) * k2
    lat = a[1] + (b[1] - a[1]) * k2
    span = math.exp(math.log(a[2]) + (math.log(b[2]) - math.log(a[2])) * k2)
    dist = math.hypot(b[0] - a[0], b[1] - a[1])
    span *= 1 + min(dist / 60, 1.2) * math.sin(math.pi * k2)
    return lon, lat, span


def main():
    ep_path, out = sys.argv[1], sys.argv[2]
    base = os.path.dirname(os.path.abspath(ep_path))
    ep = json.load(open(ep_path))
    P = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
    words = [w for w in json.load(open(P(ep["words"])))["words"] if w.get("type", "word") == "word"]
    voice_dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", P(ep["voice"])]).decode())
    total = voice_dur + ep.get("tail", 1.2)
    nframes = int(total * FPS)
    m = Map()
    stories = ep["stories"]
    for i, s in enumerate(stories):
        s["end"] = stories[i + 1]["start"] if i + 1 < len(stories) else ep.get("outro", total)
        s["_hc"] = HeadlineCard(s["card"]) if s.get("card") else None
        s["_ic"] = ImageCard(s["card"], base) if s.get("card") and s["card"].get("img") else None
        s["_pins"] = [(p, label_box(p["label"])) for p in s.get("pins", [])]
        s["_badges"] = [(b, flag_badge(m.flag(b["flag"]), b.get("w", 140))) for b in s.get("badges", [])]
    world = tuple(ep.get("intro_cam", [20, 30, 160]))
    cap = TopCaption(words)

    def cam_at(t):
        prev = world
        for s in stories:
            c = tuple(s["cam"])
            if t < s["start"]:
                return prev if prev is world else prev
            lt = t - s["start"]
            mv = 1.1
            if lt < mv:
                return lerp_cam(prev, c, lt / mv)
            if t < s["end"]:
                drift = (lt - mv) / max(0.1, s["end"] - s["start"] - mv)
                return (c[0], c[1], c[2] * (1 - 0.06 * drift))
            prev = (c[0], c[1], c[2] * 0.94)
        lt = t - ep.get("outro", total)
        return lerp_cam(prev, world, min(1, lt / 1.4))

    tmp = out + ".video.mp4"
    test = [int(x) for x in os.environ.get("FRAMES", "").split(",") if x]
    ff = None
    if not test:
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-c:v", "libx264", "-preset", "medium", "-crf", os.environ.get("CRF", "22"), "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    intro_end = stories[0]["start"]
    outro = ep.get("outro", total)
    for fi in (test or range(nframes)):
        t = fi / FPS
        cam = cam_at(t)
        arr = m.base(cam)
        arr = arr + np.random.default_rng(fi).normal(0, 0.008, (H // 4, W // 4, 1)).repeat(4, 0).repeat(4, 1)
        frame = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).convert("RGBA")
        cur = [s for s in stories if s["start"] <= t < s["end"]]
        s = cur[0] if cur else None
        if s:
            lt = t - s["start"]
            out_k = 1 - ease((t - (s["end"] - 0.25)) / 0.25)
            m.overlay(frame, cam, s.get("countries", []), (lt - 0.6) / 0.6 * out_k if out_k < 1 else (lt - 0.6) / 0.6)
            d = ImageDraw.Draw(frame)
            for j, (p, lab) in enumerate(s["_pins"]):
                kk = ease((lt - 0.9 - 0.15 * j) / 0.3) * out_k
                if kk <= 0:
                    continue
                x, y = m.project(cam, p["lon"], p["lat"])
                d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=(255, 255, 255, int(255 * kk)), outline=RED + (int(255 * kk),), width=4)
                ly = y - 26 - lab.height
                if p.get("flag"):
                    fb = rounded(m.flag(p["flag"]).resize((64, 48), Image.LANCZOS), 4)
                    d.line((x, y - 10, x, ly - 50), fill=(255, 255, 255, int(220 * kk)), width=3)
                    frame.alpha_composite(fade(fb, kk), (int(x + 2), int(ly - 50)))
                frame.alpha_composite(fade(lab, kk), (int(x - lab.width / 2), int(ly + 8 * (1 - kk))))
            for j, (b, (img, pad)) in enumerate(s["_badges"]):
                kk = ease((lt - 0.5 - 0.12 * j) / 0.3) * out_k
                if kk > 0:
                    bx, by = b["pos"][0] * W - img.width / 2, b["pos"][1] * H - img.height / 2
                    frame.alpha_composite(fade(img, kk), (int(bx), int(by + 20 * (1 - kk))))
            yc = int(H * ep.get("card_y", 0.42))
            if s["_hc"]:
                kk = ease((lt - 0.35) / 0.35) * out_k
                if kk > 0:
                    card, pad = shadowed(s["_hc"].render((lt - 0.9) / 0.9), 16, (0, 10), 170)
                    frame.alpha_composite(fade(card, kk), (int(W * 0.46 - card.width / 2), int(yc - pad + 40 * (1 - kk))))
                    yc += s["_hc"].h + 26
            if s["_ic"]:
                kk = ease((lt - 0.6) / 0.35) * out_k
                if kk > 0:
                    card, pad = shadowed(s["_ic"].render(lt), 16, (0, 10), 170)
                    frame.alpha_composite(fade(card, kk), (int(W * 0.46 - card.width / 2), int(yc - pad + 40 * (1 - kk))))
        if t < intro_end + 0.2:
            k = 1 - ease((t - intro_end + 0.3) / 0.5)
            d = ImageDraw.Draw(frame)
            f1, f2, f3 = font("Inter.ttf", 54, "Bold"), font("Unbounded.ttf", 150, "Black"), font("JetBrainsMono.ttf", 34, "Medium")
            a = int(255 * k * ease(t / 0.3))
            l1, l2, l3 = ep.get("title1", "THE LAST"), ep.get("title2", "24 HOURS"), ep.get("title3", "IN WORLD NEWS")
            y0 = int(H * 0.36)
            d.text(((W - d.textlength(l1, font=f1)) / 2, y0), l1, font=f1, fill=(255, 255, 255, a))
            n, rest = l2.split(" ", 1)
            wn, wr = d.textlength(n + " ", font=f2), d.textlength(rest, font=f2)
            x = (W - wn - wr) / 2
            d.text((x, y0 + 70), n, font=f2, fill=RED + (a,))
            d.text((x + wn, y0 + 70), rest, font=f2, fill=(255, 255, 255, a))
            d.text(((W - d.textlength(l3, font=f1)) / 2, y0 + 260), l3, font=f1, fill=(255, 255, 255, a))
            dt = ep.get("date", "")
            d.text(((W - d.textlength(dt, font=f3)) / 2, y0 + 340), dt, font=f3, fill=(200, 200, 210, a))
        elif t >= outro:
            k = ease((t - outro - 0.4) / 0.5)
            d = ImageDraw.Draw(frame)
            f1, f2 = font("Unbounded.ttf", 92, "Black"), font("Inter.ttf", 46, "Bold")
            a = int(255 * k)
            l1, l2 = ep.get("outro1", "FOLLOW"), ep.get("outro2", "for your daily world update")
            y0 = int(H * 0.42)
            d.text(((W - d.textlength(l1, font=f1)) / 2, y0), l1, font=f1, fill=RED + (a,))
            d.text(((W - d.textlength(l2, font=f2)) / 2, y0 + 130), l2, font=f2, fill=(255, 255, 255, a))
        if t >= intro_end - 0.1 and t < voice_dur + 0.3 and t < outro:
            cap.draw(frame, t)
        frame = frame.convert("RGB")
        if test:
            frame.save(f"{out}.{fi}.jpg", quality=88)
            continue
        ff.stdin.write(frame.tobytes())
        if fi % 300 == 0:
            print(f"frame {fi}/{nframes}", flush=True)
    if test:
        return
    ff.stdin.close()
    ff.wait()
    inputs = ["-i", tmp, "-i", P(ep["voice"])]
    if ep.get("music"):
        inputs += ["-i", P(ep["music"])]
        fc = (f"[1:a]aresample=48000,apad=pad_dur=3[v];[2:a]aresample=48000,volume={ep.get('music_vol', 0.16)},afade=t=in:d=0.5,afade=t=out:st={total-1.5}:d=1.5[m];"
              f"[v][m]amix=inputs=2:duration=first:normalize=0,atrim=0:{total},loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    else:
        fc = f"[1:a]aresample=48000,apad,atrim=0:{total},loudnorm=I=-14:TP=-1.5[a]"
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", *inputs, "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
                           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total}", "-movflags", "+faststart", out])
    os.remove(tmp)
    print("done", out, total)


if __name__ == "__main__":
    main()
