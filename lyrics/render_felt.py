"""Joins 3D felt frames (felt_*.py, 10 fps) with camera push, captions, sound effects, voice and song.
Usage: python3 render_felt.py episode.json <frames_dir> out.mp4
episode.json as in render_puppet.py, but scenes are {"shot": name, "at": t, "push": [zoom0, zoom1, cx, cy], "cap_y", "big": {"t"}};
frames: <frames_dir>/<shot>_000.png ...
"""
import glob
import json
import math
import os
import subprocess
import sys

import cv2
import numpy as np

from render_puppet import FPS, H, W, Captions, ease, grain_vignette, mix

RATE = 10


def grade(im):
    """a little more light and colour, like the photographed look"""
    x = im.astype(np.float32) / 255
    x = x ** .86
    l = x.mean(2, keepdims=True)
    x = l + (x - l) * 1.22
    x = np.clip(x, 0, 1); x = x + .10 * (x * x * (3 - 2 * x) - x)
    return (x.clip(0, 1) * 255).astype(np.uint8)


def main():
    path, frames, out = sys.argv[1:4]
    base = os.path.dirname(os.path.abspath(path))
    ep = json.load(open(path))
    scs, caps, vig = ep["scenes"], Captions(ep), (grain_vignette() * .5 + .5)
    test = [int(x) for x in os.environ.get("FRAMES", "").split(",") if x]
    ff = None if test else subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                             "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", out + ".v.mp4"], stdin=subprocess.PIPE)
    cache = (None, None)
    for fi in test or range(round(ep["dur"] * FPS)):
        t = fi / FPS
        si = max(i for i, s in enumerate(scs) if s["at"] <= t + 1e-6)
        sc = scs[si]; lt = t - sc["at"]
        end = scs[si + 1]["at"] if si + 1 < len(scs) else ep["dur"]
        fs = sorted(glob.glob(f"{frames}/{sc['shot']}_*.png"))
        k = min(int(lt * RATE + 1e-6), len(fs) - 1)
        if cache[0] != (si, k):
            cache = ((si, k), grade(cv2.imread(fs[k])[:, :, ::-1]))
        im = cache[1]
        z0, z1, cx, cy = sc.get("push", [1.02, 1.08, .5, .55])
        whip = math.exp(-lt / .055) if si else 0
        z = (z0 + (z1 - z0) * lt / (end - sc["at"])) * (1 + .18 * whip)
        bt = t - sc["big"]["t"] if "big" in sc else -1
        sh = 12 * math.exp(-bt / .09) if bt >= 0 else 0
        s = W / im.shape[1] * z
        M = np.float32([[s, 0, cx * W * (1 - z) + sh * math.sin(t * 95)], [0, s, cy * H * (1 - z) + sh * math.cos(t * 83)]])
        fr = cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        b = cv2.GaussianBlur(fr, (0, 0), 1.6)                         # crisp fibres after upscaling
        fr = cv2.addWeighted(fr, 1.45, b, -.45, 0)
        fr = (fr * vig + (255 - fr) * .14 * whip).clip(0, 255).astype(np.uint8)
        fr = caps.draw(fr, t, sc.get("cap_y", .70))
        if test:
            cv2.imwrite(f"{out}.{fi}.jpg", fr[:, :, ::-1])
        else:
            ff.stdin.write(fr.tobytes())
    if not test:
        ff.stdin.close(); assert ff.wait() == 0
        mix(ep, base, out + ".v.mp4", out)
        os.remove(out + ".v.mp4")


if __name__ == "__main__":
    main()
