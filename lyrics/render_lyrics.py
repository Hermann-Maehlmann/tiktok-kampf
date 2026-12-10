"""Lyrics story video ("see the lyrics" style, own art): full-screen illustrated scenes + karaoke-style lyric captions.
Output is SILENT by default (Hermann adds the song as TikTok sound, starting at 0:00 of the snippet).
Usage: python3 render_lyrics.py episode.json out.mp4      PREVIEW=1 -> also out_preview.mp4 with the reference audio
       FRAMES=10,200 -> test jpgs.
episode.json: {"words": "words.json", "offset": 3.2 (sec in reference audio where the snippet starts), "duration": 45,
  "ref_audio": "rec.m4a", "scenes": [{"start": 0, "img": "img/s01.png", "motion": "in|out|left|right|up", "focus": [0.5,0.5],
  "accent": "#ffc83d"}], "lines": [[start, end], ...] optional manual line breaks (times in snippet seconds)}
"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
FONT = os.path.join(HERE, "..", "explainer", "fonts2", "Baloo2.ttf")


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def font(size):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_name("ExtraBold")
    except Exception:
        pass
    return f


# ---------------- scenes ----------------
class Scene:
    def __init__(self, sc, base):
        im = Image.open(os.path.join(base, sc["img"])).convert("RGB")
        s = max(W * 1.18 / im.width, H * 1.18 / im.height)          # room for camera moves
        self.img = im.resize((int(im.width * s), int(im.height * s)), Image.LANCZOS)
        self.sc = sc

    def render(self, lt, dur):
        k = ease(lt / max(dur, 0.1)) * 0.7 + 0.3 * (lt / max(dur, 0.1))
        mo = self.sc.get("motion", "in")
        z = {"in": 1.0 + 0.10 * k, "out": 1.10 - 0.10 * k}.get(mo, 1.05)
        fx, fy = self.sc.get("focus", [0.5, 0.5])
        dx = {"left": 0.06 * (0.5 - k), "right": -0.06 * (0.5 - k)}.get(mo, 0) 
        dy = {"up": 0.05 * (0.5 - k)}.get(mo, 0)
        sway = 0.004 * math.sin(lt * 1.3)
        cw, ch = W / z * self.img.width / (W * 1.18) * 1.18, H / z * self.img.height / (H * 1.18) * 1.18
        cw, ch = min(cw, self.img.width), min(ch, self.img.height)
        cx = min(max(self.img.width * (fx + dx + sway), cw / 2), self.img.width - cw / 2)
        cy = min(max(self.img.height * (fy + dy), ch / 2), self.img.height - ch / 2)
        return self.img.resize((W, H), Image.BILINEAR, box=(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2))


# ---------------- lyric captions ----------------
def make_lines(words, manual=None, maxw=5, gap=0.55):
    if manual:
        out = []
        for a, b in manual:
            l = [w for w in words if a - 0.02 <= w["start"] <= b]
            n = max(1, math.ceil(len(l) / maxw))          # balanced chunks of <= maxw words
            k = math.ceil(len(l) / n)
            out += [l[i:i + k] for i in range(0, len(l), k)]
        return [l for l in out if l]
    lines, cur = [], []
    for w in words:
        if cur and (len(cur) >= maxw or w["start"] - cur[-1]["end"] > gap or cur[-1]["text"].rstrip()[-1:] in ".,!?;:"):
            lines.append(cur); cur = []
        cur.append(w)
    if cur:
        lines.append(cur)
    return [l for l in lines if l]


class Lyrics:
    def __init__(self, lines, y=0.12, size=140):
        self.lines, self.y, self.size = lines, y, size
        self.layout = [self._layout(l) for l in lines]

    def _layout(self, line):
        toks = [w["text"].strip().strip('"“”„').upper() for w in line]
        f = font(self.size)
        d = ImageDraw.Draw(Image.new("L", (1, 1)))
        sp = d.textlength(" ", font=f)
        # wrap into max 2 rows of <= W-140 px
        rows, cur, cw = [], [], 0
        for i, t in enumerate(toks):
            tw = d.textlength(t, font=f)
            if cur and cw + sp + tw > W - 140:
                rows.append(cur); cur, cw = [], 0
            cur.append(i); cw += (sp if cw else 0) + tw
        rows.append(cur)
        size = self.size if len(rows) <= 2 else int(self.size * 0.8)
        f = font(size)
        sp = d.textlength(" ", font=f)
        if size != self.size:
            rows, cur, cw = [], [], 0
            for i, t in enumerate(toks):
                tw = d.textlength(t, font=f)
                if cur and cw + sp + tw > W - 140:
                    rows.append(cur); cur, cw = [], 0
                cur.append(i); cw += (sp if cw else 0) + tw
            rows.append(cur)
        pos = [None] * len(toks)
        lh = size * 1.05
        for r, idx in enumerate(rows):
            tot = sum(d.textlength(toks[i], font=f) for i in idx) + sp * (len(idx) - 1)
            x = (W - tot) / 2
            for i in idx:
                pos[i] = (x, r * lh)
                x += d.textlength(toks[i], font=f) + sp
        return dict(toks=toks, pos=pos, font=f, h=len(rows) * lh, size=size)

    def draw(self, frame, t, accent):
        for li, line in enumerate(self.lines):
            a, b = line[0]["start"] - 0.12, line[-1]["end"] + 0.35
            nxt = self.lines[li + 1][0]["start"] - 0.12 if li + 1 < len(self.lines) else b + 0.8
            b = max(b, min(nxt, line[-1]["end"] + 1.6))
            if not (a <= t < min(b, nxt) if li + 1 < len(self.lines) else a <= t < b):
                continue
            L = self.layout[li]
            fin = ease((t - a) / 0.14)
            fout = 1 - ease((t - (min(b, nxt) - 0.12)) / 0.12)
            alpha = fin * fout
            lay = Image.new("RGBA", (W, int(L["h"] + 80)), (0, 0, 0, 0))
            sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
            d, ds = ImageDraw.Draw(lay), ImageDraw.Draw(sh)
            for i, w in enumerate(line):
                x, y = L["pos"][i]; y += 30
                tok = L["toks"][i]
                if t >= w["start"] - 0.03:
                    col = accent if t < w["end"] + 0.08 or i == len(line) - 1 and t < w["end"] + 0.4 else (255, 255, 255)
                    al = 255
                else:
                    col, al = (255, 255, 255), 95
                ds.text((x + 3, y + 7), tok, font=L["font"], fill=(0, 0, 0, int(al * 0.75)))
                d.text((x, y), tok, font=L["font"], fill=col + (al,))
            sh = sh.filter(ImageFilter.GaussianBlur(6))
            sh.alpha_composite(lay)
            if alpha < 1:
                sh.putalpha(sh.getchannel("A").point(lambda v: int(v * alpha)))
            yy = int(H * self.y - 30 + 18 * (1 - fin))
            frame.alpha_composite(sh, (0, yy))
            return


# ---------------- particles / grade ----------------
rng = np.random.default_rng(7)
PART = rng.random((60, 4))


def particles(frame, t, col=(255, 240, 200)):
    d = ImageDraw.Draw(frame)
    for px, py, sp, sz in PART:
        x = (px * W + 25 * math.sin(t * 0.7 + py * 9)) % W
        y = (py * H - t * (20 + 40 * sp)) % H
        r = 1.5 + 3 * sz
        a = int(60 + 120 * (0.5 + 0.5 * math.sin(t * 2 + px * 20)))
        d.ellipse((x - r, y - r, x + r, y + r), fill=col + (a,))


def vignette():
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H * 0.5) / (H * 0.7)) ** 2)
    v = np.clip(1 - 0.55 * np.clip(r - 0.35, 0, 1) ** 1.6, 0, 1)
    top = np.clip(1 - 0.45 * np.clip(1 - yy / (H * 0.32), 0, 1), 0, 1)    # darker top so lyrics read
    return (v * top)[..., None].astype(np.float32)


def main():
    ep_path, out = sys.argv[1], sys.argv[2]
    base = os.path.dirname(os.path.abspath(ep_path))
    ep = json.load(open(ep_path))
    P = lambda p: p if os.path.isabs(p) else os.path.join(base, p)
    off = ep.get("offset", 0.0)
    dur = ep["duration"]
    words = [dict(w, start=w["start"] - off, end=w["end"] - off) for w in json.load(open(P(ep["words"])))["words"]
             if w.get("type", "word") == "word" and off - 0.05 <= w["start"] < off + dur]
    lyr = Lyrics(make_lines(words, ep.get("lines"), ep.get("max_words", 5)), y=ep.get("cap_y", 0.15))
    scenes = ep["scenes"]
    for i, s in enumerate(scenes):
        s["end"] = scenes[i + 1]["start"] if i + 1 < len(scenes) else dur
        s["_o"] = Scene(s, base)
    vig = vignette()
    test = [int(x) for x in os.environ.get("FRAMES", "").split(",") if x]
    tmp = out if not os.environ.get("PREVIEW") else out
    ff = None if test else subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", os.environ.get("CRF", "20"), "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp],
        stdin=subprocess.PIPE)
    n = int(dur * FPS)
    for fi in (test or range(n)):
        t = fi / FPS
        si = max(i for i, s in enumerate(scenes) if s["start"] <= t or i == 0)
        s = scenes[si]
        img = s["_o"].render(t - s["start"], s["end"] - s["start"])
        # quick cross-dissolve into the next cut (0.18 s), with a tiny zoom punch on the new shot
        if si + 1 < len(scenes) and t > scenes[si + 1]["start"] - 0.18:
            nx = scenes[si + 1]
            img = Image.blend(img, nx["_o"].render(0, nx["end"] - nx["start"]), ease((t - nx["start"] + 0.18) / 0.18))
        arr = np.asarray(img).astype(np.float32) / 255 * vig
        frame = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).convert("RGBA")
        particles(frame, t)
        lyr.draw(frame, t, hexrgb(s.get("accent", "#ffc83d")))
        frame = frame.convert("RGB")
        if test:
            frame.save(f"{out}.{fi}.jpg", quality=88); continue
        ff.stdin.write(frame.tobytes())
        if fi % 300 == 0:
            print(f"frame {fi}/{n}", flush=True)
    if test:
        return
    ff.stdin.close(); ff.wait()
    if os.environ.get("PREVIEW") and ep.get("ref_audio"):
        pv = out.replace(".mp4", "_preview.mp4")
        subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", out, "-ss", str(off), "-i", P(ep["ref_audio"]), "-map", "0:v", "-map", "1:a",
                               "-c:v", "copy", "-c:a", "aac", "-shortest", pv])
    print("done", out)


if __name__ == "__main__":
    main()
