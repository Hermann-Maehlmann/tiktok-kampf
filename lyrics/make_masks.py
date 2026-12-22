"""Cut the figures out of every scene picture (ISNet, runs locally, free). Usage: python3 make_masks.py episode_dir [s01 s02 ...]
Model: https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx -> ISNET=path"""
import glob, os, sys
import cv2
import numpy as np
import onnxruntime as ort

s = ort.InferenceSession(os.environ.get("ISNET", "/tmp/rv/m/isnet.onnx"), providers=["CPUExecutionProvider"])
d = sys.argv[1]
os.makedirs(os.path.join(d, "masks"), exist_ok=True)
for n in sys.argv[2:] or [os.path.basename(p)[:-4] for p in sorted(glob.glob(os.path.join(d, "img", "s??.png")))]:
    im = cv2.imread(os.path.join(d, "img", n + ".png"))
    x = cv2.resize(im, (1024, 1024))[:, :, ::-1].astype(np.float32) / 255 - 0.5
    o = s.run(None, {s.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0, 0]
    o = (o - o.min()) / (o.max() - o.min())
    cv2.imwrite(os.path.join(d, "masks", n + ".png"), (cv2.resize(o, im.shape[1::-1]) * 255).astype(np.uint8))
