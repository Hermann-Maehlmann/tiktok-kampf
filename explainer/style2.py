"""Style 2 ("soft story" look, Dec 2026): auto shot-splitting, mascot overlay, one-word captions in the upper third."""
import math, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
CAP_FONT = os.path.join(HERE, "fonts2", "Baloo2.ttf")
MASCOT_DIR = os.path.join(HERE, "mascot")


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def back(x):
    x = min(max(x, 0.0), 1.0)
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


# ---------- shots ----------
FRAMINGS = [
    dict(zoom=1.0, focus=None),            # wide
    dict(zoom=1.34, focus="close"),        # close on subject
    dict(zoom=1.14, focus=[0.5, 0.56]),    # medium
]
MOTIONS = ["in", "right", "out", "left", "up"]


def split_shots(scenes, shot_len=2.8):
    """Each scene -> several shots with different framing, so cuts come every ~2-3.5 s.
    Scene keys used: close [x,y] (focus for close-up), char (mascot dict), char_on ("wide"|"all"|"none"), noshots."""
    out = []
    mi = 0
    for sc in scenes:
        d = sc["end"] - sc["start"]
        n = 1 if sc.get("video") or sc.get("noshots") else max(1, round(d / shot_len))
        for k in range(n):
            s = dict(sc)
            s["start"] = sc["start"] + d * k / n
            s["end"] = sc["start"] + d * (k + 1) / n
            fr = FRAMINGS[k % len(FRAMINGS)] if n > 1 else FRAMINGS[0]
            fx = dict(sc.get("fx", {}))
            fx["zoom"] = fr["zoom"] * fx.get("zoom", 1.0)
            s["fx"] = fx
            if fr["focus"] == "close":
                s["focus"] = sc.get("close", [0.5, 0.42])
            elif fr["focus"]:
                s["focus"] = fr["focus"]
            s["motion"] = MOTIONS[mi % len(MOTIONS)] if n > 1 else sc.get("motion", "in"); mi += 1
            mode = sc.get("char_on", "wide")
            if sc.get("char") and (mode == "all" or (mode == "wide" and k % len(FRAMINGS) != 1)):
                s["char"] = sc["char"]
            else:
                s["char"] = None
            s["shot_idx"] = k
            out.append(s)
    return out


# ---------- mascot ----------
class Mascot:
    def __init__(self):
        self.cache = {}

    def _pose(self, name, h):
        key = (name, h)
        if key not in self.cache:
            im = Image.open(os.path.join(MASCOT_DIR, f"{name}.png")).convert("RGBA")
            s = h / im.height
            self.cache[key] = im.resize((max(1, int(im.width * s)), int(h)), Image.LANCZOS)
        return self.cache[key]

    def draw(self, frame, ch, t_local, t):
        """ch: {pose, x (centre 0-1), y (feet 0-1), h (height as fraction of H), flip}"""
        h = int(ch.get("h", 0.42) * H)
        im = self._pose(ch["pose"], h)
        if ch.get("flip"):
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        k = t_local / 0.28
        pop = 0.82 + 0.18 * back(k) if k < 1 else 1.0
        sq = 1 + 0.018 * math.sin(t * 3.1)            # breathing squash/stretch
        sw, sh = int(im.width * pop / sq ** 0.5), int(im.height * pop * sq)
        im2 = im.resize((sw, sh), Image.BILINEAR)
        bob = 7 * math.sin(t * 2.2)
        fx, fy = ch.get("x", 0.5) * W, ch.get("y", 0.9) * H
        # soft ground shadow (not for busts that are cut off below the frame)
        sh_w = int(sw * 0.7)
        if ch["pose"].endswith("_bust"):
            sh_w = 0
        if sh_w:
            shadow = Image.new("RGBA", (sh_w + 40, 70), (0, 0, 0, 0))
            ImageDraw.Draw(shadow).ellipse((20, 20, sh_w + 20, 50), fill=(10, 0, 30, 110))
            shadow = shadow.filter(ImageFilter.GaussianBlur(9))
            frame.alpha_composite(shadow, (int(fx - shadow.width / 2), int(fy - 35)))
        if k < 1:
            a = im2.getchannel("A").point(lambda v: int(v * ease(k * 2)))
            im2.putalpha(a)
        frame.alpha_composite(im2, (int(fx - sw / 2), int(fy - sh + bob)))


# ---------- captions: one word, upper third ----------
class WordTop:
    def __init__(self, words, y=0.30, size=150, color="#e6f8c9"):
        self.words = words
        self.y, self.size = y, size
        self.color = tuple(int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        self.cache = {}

    def _layer(self, txt):
        if txt in self.cache:
            return self.cache[txt]
        font = ImageFont.truetype(CAP_FONT, self.size)
        try:
            font.set_variation_by_name("ExtraBold")
        except Exception:
            pass
        d = ImageDraw.Draw(Image.new("L", (1, 1)))
        tw = d.textlength(txt, font=font)
        if tw > W - 110:
            font = ImageFont.truetype(CAP_FONT, int(self.size * (W - 110) / tw))
            try:
                font.set_variation_by_name("ExtraBold")
            except Exception:
                pass
            tw = d.textlength(txt, font=font)
        lay = Image.new("RGBA", (W, 360), (0, 0, 0, 0))
        x, y = (W - tw) / 2, 70
        glow = Image.new("RGBA", lay.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow).text((x, y), txt, font=font, fill=self.color + (150,))
        glow = glow.filter(ImageFilter.GaussianBlur(22))
        shadow = Image.new("RGBA", lay.size, (0, 0, 0, 0))
        ImageDraw.Draw(shadow).text((x + 4, y + 10), txt, font=font, fill=(20, 6, 40, 200))
        shadow = shadow.filter(ImageFilter.GaussianBlur(5))
        lay.alpha_composite(glow)
        lay.alpha_composite(shadow)
        ImageDraw.Draw(lay).text((x, y), txt, font=font, fill=self.color + (255,), stroke_width=3, stroke_fill=(60, 40, 80, 255))
        if len(self.cache) > 300:
            self.cache.clear()
        self.cache[txt] = lay
        return lay

    def draw(self, frame, t):
        for i, w in enumerate(self.words):
            nxt = self.words[i + 1]["start"] if i + 1 < len(self.words) else w["end"] + 0.6
            if w["start"] - 0.03 <= t < max(nxt, w["start"] + 0.15):
                txt = w["text"].strip(".,!?;:\"“”").strip().upper()
                if not txt:
                    return
                lay = self._layer(txt)
                age = t - w["start"]
                k = age / 0.12
                s = 1.10 - 0.10 * ease(k)
                dim = 1.0 - 0.22 * ease((age - 0.35) / 0.4)   # word fades slightly as it ages
                l2 = lay.resize((int(W * s), int(lay.height * s)), Image.BILINEAR) if s != 1 else lay.copy()
                a = l2.getchannel("A").point(lambda v: int(v * dim * min(1, ease(k * 1.6))))
                l2.putalpha(a)
                frame.alpha_composite(l2, ((W - l2.width) // 2, int(H * self.y) - l2.height // 2))
                return
