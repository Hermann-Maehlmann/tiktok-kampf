"""'Song explained' video (story behind a song, own felt/clay stop-motion pictures). SILENT output:
Hermann adds the song as TikTok sound. Cuts sit on the song's beat grid (half-time beat period "beat").
Usage: python3 render_explained.py episode.json out.mp4     PREVIEW=1 -> also out_preview.mp4 with ref audio
       FRAMES=10,200 -> test jpgs.
episode.json: {"beat": 0.7773, "title": "\u201cGOD'S PLAN\u201d", "subtitle": "explained", "ref_audio": "...", "ref_offset": 2.49,
  "scenes": [{"img": "img/s01.png", "beats": 6, "motion": "in", "focus": [0.5,0.45], "title": true,
              "caps": [[2, "In 2018,"], [4, "*Drake*"]]},              # [beat in scene, text]; *word* = accent colour
             {"polaroid": "img/s01.png", "bg": "img/s17.png", "beats": 6, "text": "Who would you help first?",
              "cta": "FOLLOW FOR THE NEXT SONG"}]}
"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from render_lyrics import Scene, ease, particles, vignette, W, H, FPS  # noqa: E402

F2 = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "explainer", "fonts2")
ACCENT = (255, 200, 61)


def font(name, size, var=None):
    f = ImageFont.truetype(os.path.join(F2, name), size)
    if var:
        try:
            f.set_variation_by_name(var)
        except Exception:
            pass
    return f


CAP = font("Baloo2.ttf", 118, "ExtraBold")
TITLE = font("Anton.ttf", 112)
SUB = font("Caveat.ttf", 118, "Bold")
HAND = font("Caveat.ttf", 92, "Bold")
CTA = font("Anton.ttf", 72)


def shadow_text(layer, xy, text, f, fill, blur=7, off=(3, 7), alpha=0.8, anchor="la"):
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).text((xy[0] + off[0], xy[1] + off[1]), text, font=f, fill=(0, 0, 0, int(255 * alpha)), anchor=anchor)
    layer.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    ImageDraw.Draw(layer).text(xy, text, font=f, fill=fill, anchor=anchor)


def caption(frame, text, age, y=0.56):
    """centered caption, *word* parts in accent colour, quick pop-in"""
    parts, acc = [], False
    for i, seg in enumerate(text.split("*")):
        if seg:
            parts.append((seg, i % 2 == 1))
    d = ImageDraw.Draw(frame)
    widths = [d.textlength(p, font=CAP) for p, _ in parts]
    tot = sum(widths)
    fit = min(1.0, W * 0.9 / (tot + 80))  # shrink captions that would run off-screen
    s = (0.82 + 0.18 * ease(age / 0.13)) * fit
    lay = Image.new("RGBA", (int(tot + 80), 220), (0, 0, 0, 0))
    x = 40
    for (p, a), w in zip(parts, widths):
        shadow_text(lay, (x, 30), p, CAP, (ACCENT if a else (255, 255, 255)) + (255,))
        x += w
    if s < 0.999:
        lay = lay.resize((max(1, int(lay.width * s)), max(1, int(lay.height * s))), Image.BILINEAR)
    al = ease(age / 0.08)
    if al < 1:
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * al)))
    frame.alpha_composite(lay, (int(W / 2 - lay.width / 2), int(H * y - lay.height / 2)))


def title(frame, ep, t_in):
    lay = Image.new("RGBA", (W, 420), (0, 0, 0, 0))
    shadow_text(lay, (W / 2, 70), ep["title"], TITLE, (255, 255, 255, 255), anchor="mt")
    sub = Image.new("RGBA", (W, 200), (0, 0, 0, 0))
    shadow_text(sub, (W / 2 + 170, 40), ep.get("subtitle", "explained"), SUB, ACCENT + (255,), anchor="mt")
    lay.alpha_composite(sub.rotate(4, resample=Image.BICUBIC), (0, 170))
    frame.alpha_composite(lay, (0, int(H * 0.05)))


def polaroid(frame_bg, sc, lt, dur, base, cache):
    if "pol" not in cache:
        bg = Image.open(os.path.join(base, sc["bg"])).convert("RGB").resize((W, H), Image.LANCZOS)
        bg = bg.filter(ImageFilter.GaussianBlur(18))
        bg = Image.fromarray((np.asarray(bg).astype(np.float32) * 0.45).astype(np.uint8))
        ph = Image.open(os.path.join(base, sc["polaroid"])).convert("RGB")
        pw = 760
        crop = ph.crop((0, int(ph.height * 0.2), ph.width, int(ph.height * 0.2) + ph.width))   # square crop
        crop = crop.resize((pw, pw), Image.LANCZOS)
        card = Image.new("RGBA", (pw + 80, pw + 330), (246, 242, 232, 255))
        card.paste(crop, (40, 40))
        cache["pol"] = (bg, card)
    bg, card = cache["pol"]
    img = bg.copy().convert("RGBA")
    c = card.copy()
    txt = sc["text"]
    n = int(len(txt) * min(1.0, max(0.0, (lt - 0.3) / 1.8)))                  # handwriting reveal
    words, line, lines = txt[:n].split(" "), "", []
    d = ImageDraw.Draw(c)
    for w in words:                                                      # wrap
        if d.textlength((line + " " + w).strip(), font=HAND) > c.width - 90:
            lines.append(line); line = w
        else:
            line = (line + " " + w).strip()
    lines.append(line)
    for i, l in enumerate(lines):
        d.text((c.width / 2, c.height - 270 + i * 92), l, font=HAND, fill=(40, 36, 34, 255), anchor="mt")
    k = ease(lt / 0.35)
    ang = -3 + 1.2 * math.sin(lt * 0.8)
    s = 0.9 + 0.1 * k
    c = c.resize((int(c.width * s), int(c.height * s)), Image.BICUBIC)
    sh = Image.new("RGBA", c.size, (0, 0, 0, 150)).filter(ImageFilter.GaussianBlur(4))
    c = c.rotate(ang, resample=Image.BICUBIC, expand=True)
    sh = sh.rotate(ang, expand=True).filter(ImageFilter.GaussianBlur(14))
    x, y = int(W / 2 - c.width / 2), int(H * 0.44 - c.height / 2 + 120 * (1 - k))
    img.alpha_composite(sh, (x + 10, y + 22))
    img.alpha_composite(c, (x, y))
    if lt > sc.get("cta_at", 2.6):
        a = ease((lt - sc.get("cta_at", 2.6)) / 0.25)
        lay = Image.new("RGBA", (W, 160), (0, 0, 0, 0))
        shadow_text(lay, (W / 2, 40), sc.get("cta", "FOLLOW FOR THE NEXT SONG"), CTA, (255, 255, 255, 255), anchor="mt")
        lay.putalpha(lay.getchannel("A").point(lambda v: int(v * a)))
        img.alpha_composite(lay, (0, int(H * 0.80)))
    return img


def voice_caps(ep, base):
    """1-2 word chunks synced to the voiceover. ep["voice"] = {"file", "words", "offset", "replace": [[first_idx, last_idx, "text"]],
    "accent": ["Drake", ...]} -> list of (start, end, text)"""
    v = ep["voice"]
    off = v.get("offset", 0.0)
    words = json.load(open(os.path.join(base, v["words"])))["words"]
    rep = {a: (b, txt) for a, b, txt in v.get("replace", [])}
    acc = set(x.lower() for x in v.get("accent", []))
    toks, i = [], 0
    while i < len(words):
        if i in rep:
            b, txt = rep[i]
            toks.append((words[i]["start"], words[b]["end"], txt, True, True)); i = b + 1; continue
        w = words[i]
        txt = w["text"].replace('"', "").replace("\u201c", "").replace("...", "")
        if not txt.startswith("["):
            core = txt.strip(".,:;!?").lower()
            toks.append((w["start"], w["end"], txt, core in acc, txt[-1:] in ".,:;!?" or w["text"].endswith("...")))
        i += 1
    caps, cur = [], []
    for k, tk in enumerate(toks):
        cur.append(tk)
        nxt = toks[k + 1] if k + 1 < len(toks) else None
        if tk[4] or len(cur) >= 2 or nxt is None or nxt[0] - tk[1] > 0.35 or (nxt[3] and not tk[3]):
            text = " ".join(("*%s*" % c[2]) if c[3] else c[2] for c in cur)
            end = (nxt[0] if nxt else tk[1] + 0.6)
            caps.append((cur[0][0] + off - 0.05, min(end, tk[1] + 0.9) + off, text)); cur = []
    return caps


def main():
    ep_path, out = sys.argv[1], sys.argv[2]
    base = os.path.dirname(os.path.abspath(ep_path))
    ep = json.load(open(ep_path))
    P = ep["beat"]
    t = 0.0
    for i, sc in enumerate(ep["scenes"]):
        if "at" in sc:                                  # voice-driven: start snapped to the beat grid
            t = round(sc["at"] / P) * P if i else 0.0
        sc["start"] = t
        if "beats" in sc:
            t = t + sc["beats"] * P
        if "img" in sc:
            sc["_o"] = Scene(sc, base)
    for i, sc in enumerate(ep["scenes"]):
        if "beats" not in sc:
            sc["end"] = ep["scenes"][i + 1]["start"]
        else:
            sc["end"] = sc["start"] + sc["beats"] * P
        if i + 1 < len(ep["scenes"]) and "at" in ep["scenes"][i + 1]:
            sc["end"] = ep["scenes"][i + 1]["start"]
    dur = ep["scenes"][-1]["end"]
    vcaps = voice_caps(ep, base) if ep.get("voice") else None
    vig = vignette()
    cache = {}
    test = [int(x) for x in os.environ.get("FRAMES", "").split(",") if x]
    ff = None if test else subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", os.environ.get("CRF", "20"), "-pix_fmt", "yuv420p", "-movflags", "+faststart", out],
        stdin=subprocess.PIPE)
    n = int(dur * FPS)
    for fi in (test or range(n)):
        t = fi / FPS
        sc = next(s for s in ep["scenes"] if s["start"] <= t < s["end"] or s is ep["scenes"][-1])
        lt = t - sc["start"]
        since = (t % P)                                                  # beat pulse
        punch = 0.012 * math.exp(-since / 0.12)
        if "polaroid" in sc:
            frame = polaroid(None, sc, lt, sc["end"] - sc["start"], base, cache)
        else:
            img = sc["_o"].render(lt, sc["end"] - sc["start"], None, punch, (0.0, 0.0))
            arr = np.asarray(img).astype(np.float32) / 255 * vig
            cut = 0.18 * math.exp(-lt / 0.06) if sc["start"] > 0 else 0.0      # small white pop on each cut
            arr = arr + (1 - arr) * cut
            frame = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8)).convert("RGBA")
            particles(frame, t, (255, 236, 200))
            caps = sc.get("caps", [])
            cur = [c for c in caps if c[0] * P <= lt + 1e-6]
            if vcaps is not None:
                vc = [c for c in vcaps if c[0] <= t < c[1]]
                if vc:
                    caption(frame, vc[-1][2], t - vc[-1][0], ep.get("cap_y", 0.56))
            elif cur:
                cb = cur[-1]
                caption(frame, cb[1], lt - cb[0] * P, ep.get("cap_y", 0.56))
            if sc.get("title"):
                title(frame, ep, lt)
        frame = frame.convert("RGB")
        if test:
            frame.save(f"{out}.{fi}.jpg", quality=88); continue
        ff.stdin.write(frame.tobytes())
        if fi % 300 == 0:
            print(f"frame {fi}/{n}", flush=True)
    if test:
        return
    ff.stdin.close(); ff.wait()
    if ep.get("voice"):                                     # voiceover baked in; the song comes from TikTok
        v = ep["voice"]
        tmpv = out.replace(".mp4", "_v.mp4")
        os.replace(out, tmpv)
        d = int(v.get("offset", 0) * 1000)
        subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", tmpv, "-i", os.path.join(base, v["file"]), "-filter_complex",
                               f"[1:a]adelay={d}|{d},apad,atrim=0:{dur:.3f},loudnorm=I=-14:TP=-1.5[a]", "-map", "0:v", "-map", "[a]",
                               "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", out])
        os.remove(tmpv)
        if os.environ.get("PREVIEW") and ep.get("ref_audio"):
            pv = out.replace(".mp4", "_preview.mp4")
            g = ep.get("song_gain_db", -16)
            subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", out, "-ss", str(ep.get("ref_offset", 0)), "-i",
                                   os.path.join(base, ep["ref_audio"]), "-filter_complex",
                                   f"[1:a]volume={g}dB,afade=t=out:st=24:d=3[s];[0:a][s]amix=inputs=2:duration=first:normalize=0[a]",
                                   "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", pv])
        print("done", out, round(dur, 2), "s")
        return
    if os.environ.get("PREVIEW") and ep.get("ref_audio"):
        pv = out.replace(".mp4", "_preview.mp4")
        subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-i", out, "-ss", str(ep.get("ref_offset", 0)), "-i",
                               os.path.join(base, ep["ref_audio"]), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", pv])
    print("done", out, round(dur, 2), "s")


if __name__ == "__main__":
    main()
