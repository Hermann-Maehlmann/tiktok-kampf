"""Style 3 ("mix", Dec 2026): soft illustrated look of style 2 + clean motion-graphics layer.
- Chapter: header top-left ("STEP 1 OF 4" + title) with a small progress ring.
- WordLow: one word at a time, wide heavy font, blur-in, lower middle.
- Cards: minimal glass cards with a thin pointer line, and stat cards.
"""
import math, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
HERE = os.path.dirname(os.path.abspath(__file__))
F_WIDE = os.path.join(HERE, "fonts2", "Unbounded.ttf")
F_SANS = os.path.join(HERE, "fonts2", "Inter.ttf")
F_MONO = os.path.join(HERE, "fonts2", "JetBrainsMono.ttf")
ACCENT = (154, 164, 255)
HILITE = (255, 214, 102)


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


_fonts = {}


def font(path, size, var=None):
    key = (path, size, var)
    if key not in _fonts:
        f = ImageFont.truetype(path, size)
        if var:
            try:
                f.set_variation_by_name(var)
            except Exception:
                pass
        _fonts[key] = f
    return _fonts[key]


def spaced(d, xy, txt, f, fill, track, stroke=0, sfill=None):
    x, y = xy
    for ch in txt:
        d.text((x, y), ch, font=f, fill=fill, stroke_width=stroke, stroke_fill=sfill)
        x += d.textlength(ch, font=f) + track
    return x


def spaced_len(d, txt, f, track):
    return sum(d.textlength(c, font=f) + track for c in txt) - track


def soft_shadow(size, draw_fn, blur=14, alpha=170):
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(sh), (6, 4, 18, alpha))
    return sh.filter(ImageFilter.GaussianBlur(blur))


def fade(im, a):
    if a >= 0.999:
        return im
    im = im.copy()
    im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    return im


# ---------- chapter header ----------
class Chapter:
    """chapters: [{start, title}] ; shows 'STEP i OF n' + title top-left, ring fills with progress."""

    def __init__(self, chapters, total, y=0.115, label="PART"):
        self.ch = sorted(chapters, key=lambda c: c["start"])
        self.total, self.y, self.label = total, y, label
        self.cache = {}
        g = Image.new("L", (1, 460))
        for y in range(460):
            g.putpixel((0, y), int(150 * (1 - y / 460) ** 1.6))
        self.grad = Image.merge("RGBA", [Image.new("L", (W, 460), v) for v in (8, 4, 22)] + [g.resize((W, 460))])

    def _layer(self, i):
        if i in self.cache:
            return self.cache[i]
        c = self.ch[i]
        lay = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
        fm, ft = font(F_MONO, 30, "Bold"), font(F_SANS, 56, "SemiBold")
        top = f"{self.label} {i + 1} OF {len(self.ch)}"

        def txt(d, col):
            spaced(d, (170, 46), top, fm, col if col[3] < 255 else (225, 228, 255, 255), 5)
            d.text((168, 84), c["title"], font=ft, fill=col)
        lay.alpha_composite(soft_shadow(lay.size, lambda d, col: txt(d, col), 10, 200))
        txt(ImageDraw.Draw(lay), (255, 255, 255, 255))
        self.cache[i] = lay
        return lay

    def draw(self, frame, t):
        idx = [i for i, c in enumerate(self.ch) if c["start"] <= t]
        if not idx:
            return
        i = idx[-1]
        c = self.ch[i]
        end = self.ch[i + 1]["start"] if i + 1 < len(self.ch) else self.total
        lt = t - c["start"]
        y0 = int(H * self.y) - 100
        frame.alpha_composite(fade(self.grad, ease(lt / 0.4)) if i == 0 else self.grad, (0, 0))
        # ring: progress through this chapter, dot runs around
        d = ImageDraw.Draw(frame)
        cx, cy, r = 102, y0 + 104, 40
        a_in = ease(lt / 0.4)
        d.ellipse((cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3), outline=(10, 6, 24, int(120 * a_in)), width=8)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, int(110 * a_in)), width=3)
        p = min(1.0, lt / max(0.1, end - c["start"]))
        d.arc((cx - r, cy - r, cx + r, cy + r), -90, -90 + 360 * p, fill=ACCENT + (int(255 * a_in),), width=5)
        ang = math.radians(-90 + 360 * p)
        dx, dy = cx + r * math.cos(ang), cy + r * math.sin(ang)
        d.ellipse((dx - 8, dy - 8, dx + 8, dy + 8), fill=(255, 255, 255, int(255 * a_in)))
        f = ImageFont.truetype(F_MONO, 30)
        n = str(i + 1)
        d.text((cx - d.textlength(n, font=f) / 2, cy - 19), n, font=f, fill=(255, 255, 255, int(230 * a_in)))
        lay = self._layer(i)
        k = ease(lt / 0.35)
        if k < 1:
            lay = fade(lay, k)
            frame.alpha_composite(lay, (int(-30 * (1 - k)), y0))
        else:
            frame.alpha_composite(lay, (0, y0))


# ---------- one word, lower middle, blur-in ----------
class WordLow:
    def __init__(self, words, y=0.62, size=92, color="#ffffff"):
        self.words, self.y, self.size = words, y, size
        self.color = hex2rgb(color)
        self.cache = {}

    def _layer(self, txt, hl):
        key = (txt, hl)
        if key in self.cache:
            return self.cache[key]
        f = font(F_WIDE, self.size, "Bold")
        d = ImageDraw.Draw(Image.new("L", (1, 1)))
        tr = 4
        tw = spaced_len(d, txt, f, tr)
        if tw > W - 120:
            f = font(F_WIDE, int(self.size * (W - 120) / tw), "Bold")
            tw = spaced_len(d, txt, f, tr)
        lay = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
        x, y = (W - tw) / 2, 70
        lay.alpha_composite(soft_shadow(lay.size, lambda dd, col: spaced(dd, (x + 3, y + 8), txt, f, col, tr), 16, 210))
        col = HILITE if hl else self.color
        spaced(ImageDraw.Draw(lay), (x, y), txt, f, col + (255,), tr, 4, (24, 12, 48, 255))
        if len(self.cache) > 300:
            self.cache.clear()
        self.cache[key] = lay
        return lay

    def draw(self, frame, t, highlight=()):
        for i, w in enumerate(self.words):
            nxt = self.words[i + 1]["start"] if i + 1 < len(self.words) else w["end"] + 0.6
            if w["start"] - 0.03 <= t < max(nxt, w["start"] + 0.15):
                txt = w["text"].strip(".,!?;:\"“”").strip().upper()
                if not txt:
                    return
                lay = self._layer(txt, txt.strip("'S") in highlight or txt in highlight)
                age = t - w["start"]
                k = ease(age / 0.14)
                dim = 1.0 - 0.25 * ease((age - 0.4) / 0.4)
                if k < 1:
                    s = 1.06 - 0.06 * k
                    l2 = lay.resize((int(W * s), int(lay.height * s)), Image.BILINEAR)
                    l2 = l2.filter(ImageFilter.GaussianBlur(9 * (1 - k)))
                else:
                    l2 = lay
                l2 = fade(l2, dim * min(1.0, k * 1.4 + 0.15))
                frame.alpha_composite(l2, ((W - l2.width) // 2, int(H * self.y) - l2.height // 2))
                return


# ---------- minimal cards ----------
def _card(tag, title, sub, accent):
    ftag, ftit, fsub = font(F_MONO, 26, "Medium"), font(F_SANS, 50, "SemiBold"), font(F_SANS, 34, "Regular")
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    tw = max(spaced_len(d, tag, ftag, 4) if tag else 0, d.textlength(title, font=ftit), d.textlength(sub, font=fsub) if sub else 0)
    bw = int(tw + 64)
    bh = 34 + (40 if tag else 0) + 60 + (48 if sub else 0) + 24
    pad = 30
    im = Image.new("RGBA", (bw + 2 * pad, bh + 2 * pad), (0, 0, 0, 0))
    box = (pad, pad, pad + bw, pad + bh)
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((pad, pad + 10, pad + bw, pad + bh + 10), 26, fill=(4, 2, 14, 150))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    di = ImageDraw.Draw(im)
    di.rounded_rectangle(box, 26, fill=(16, 12, 34, 218), outline=(255, 255, 255, 58), width=2)
    y = pad + 30
    if tag:
        spaced(di, (pad + 32, y), tag, ftag, accent + (255,), 4)
        y += 40
    di.text((pad + 32, y), title, font=ftit, fill=(255, 255, 255, 255))
    y += 60
    if sub:
        di.text((pad + 32, y), sub, font=fsub, fill=(205, 205, 225, 255))
    return im, pad


def _stat(big, sub, accent):
    fb, fs = font(F_WIDE, 128, "Bold"), font(F_MONO, 32, "Medium")
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    bw = d.textlength(big, font=fb)
    sw = spaced_len(d, sub, fs, 4) if sub else 0
    im = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
    cw = max(bw, sw) + 120
    ImageDraw.Draw(im).rounded_rectangle(((W - cw) / 2, 18, (W + cw) / 2, 268), 32, fill=(16, 12, 34, 200), outline=(255, 255, 255, 58), width=2)
    def txt(dd, col, off=(0, 0)):
        dd.text(((W - bw) / 2 + off[0], 26 + off[1]), big, font=fb, fill=col if col[3] < 255 else accent + (255,))
        if sub:
            spaced(dd, ((W - sw) / 2 + off[0], 196 + off[1]), sub, fs, col if col[3] < 255 else (225, 228, 255, 255), 4)
    im.alpha_composite(soft_shadow(im.size, lambda dd, col: txt(dd, col, (3, 8)), 18, 220))
    txt(ImageDraw.Draw(im), (255, 255, 255, 255))
    return im


class Cards:
    """items: {at, dur, type: label|stat, tag, text, sub, pos:[x,y] (card centre), target:[x,y]}"""

    def __init__(self, items):
        self.items = items
        for it in items:
            acc = hex2rgb(it["color"]) if it.get("color") else ACCENT
            it["_acc"] = acc
            if it["type"] == "label":
                it["_img"], it["_pad"] = _card(it.get("tag", ""), it["text"], it.get("sub", ""), acc)
            else:
                it["_img"] = _stat(it["text"], it.get("sub", ""), acc)

    def draw(self, frame, t):
        for it in self.items:
            lt = t - it["at"]
            if lt < 0 or lt > it["dur"]:
                continue
            out = 1 - ease((lt - (it["dur"] - 0.3)) / 0.3)
            img, acc = it["_img"], it["_acc"]
            if it["type"] == "label":
                cx, cy = it["pos"][0] * W, it["pos"][1] * H
                hw = img.width / 2 - it["_pad"] + 40
                cx = min(max(cx, hw), W - 120 - hw)
                d = ImageDraw.Draw(frame)
                if it.get("target"):
                    tx, ty = it["target"][0] * W, it["target"][1] * H
                    ra = int(255 * out * ease(lt / 0.2))
                    r = 14 + 3 * math.sin(lt * 5)
                    d.ellipse((tx - 7, ty - 7, tx + 7, ty + 7), fill=(255, 255, 255, ra))
                    d.ellipse((tx - r - 8, ty - r - 8, tx + r + 8, ty + r + 8), outline=acc + (int(ra * 0.8),), width=3)
                    k = ease((lt - 0.1) / 0.3)
                    if k > 0:
                        # elbow line: vertical from target, then to card edge
                        ey = cy + (img.height / 2 - it["_pad"]) * (1 if ty > cy else -1)
                        mx, my = tx, ey
                        if k < 0.5:
                            d.line((tx, ty, tx, ty + (my - ty) * k * 2), fill=(255, 255, 255, int(ra * 0.85)), width=3)
                        else:
                            kk = (k - 0.5) * 2
                            d.line((tx, ty, mx, my), fill=(255, 255, 255, int(ra * 0.85)), width=3)
                            d.line((mx, my, mx + (cx - mx) * kk, my), fill=(255, 255, 255, int(ra * 0.85)), width=3)
                k = ease((lt - 0.25) / 0.3)
                if k <= 0:
                    continue
                im2 = fade(img, k * out)
                frame.alpha_composite(im2, (int(cx - img.width / 2), int(cy - img.height / 2 + 26 * (1 - k))))
            else:
                k = ease(lt / 0.3)
                im2 = fade(img, k * out)
                if k < 1:
                    im2 = im2.filter(ImageFilter.GaussianBlur(8 * (1 - k)))
                cy = it.get("pos", [0.5, 0.25])[1] * H
                frame.alpha_composite(im2, (0, int(cy - img.height / 2 + 20 * (1 - k))))
