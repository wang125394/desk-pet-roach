# -*- coding: utf-8 -*-
"""烘焙「朝向 × 腿部步态」贴图 -> frames.bin

方向 16 个（22.5° 一档），每条腿 6 个步态相位；
每个尺寸单独压缩成一块，运行期只解压正在用的那一档。
"""
import json
import os
import zlib

import numpy as np
from PIL import Image, ImageFilter

import articulate as A

HEIGHTS = [92, 136, 196]
DIRS = 16
PHASES = 6
LEG_AMP = 15.0
ANT_AMP = 7.0
BODY_BIAS = 26.0   # 原图身体主轴相对竖直的倾角，先掰正，让 0° 就是头朝上


def premultiplied_bgra(im):
    arr = np.asarray(im.convert("RGBA")).astype(np.float32)
    a = arr[:, :, 3:4] / 255.0
    arr[:, :, :3] *= a
    bgra = np.concatenate([arr[:, :, 2:3], arr[:, :, 1:2], arr[:, :, 0:1], arr[:, :, 3:4]], axis=2)
    return np.clip(np.rint(bgra), 0, 255).astype(np.uint8).tobytes()


def main():
    src = Image.open("pet.png").convert("RGBA")
    phases = A.build_phase_frames(src, PHASES, leg_amp=LEG_AMP, ant_amp=ANT_AMP)

    # 以身体重心为锚点
    ref = phases[0]
    a = np.asarray(ref)[:, :, 3]
    ys, xs = np.nonzero(a > 240)
    wgt = a[ys, xs]
    cx = (xs * wgt).sum() / wgt.sum()
    cy = (ys * wgt).sum() / wgt.sum()

    ratio = ref.width / float(ref.height)
    index = {"dirs": DIRS, "phases": PHASES, "sizes": []}
    blocks = []

    for target_h in HEIGHTS:
        body_w = max(1, int(round(target_h * ratio)))
        pad = max(10, int(target_h * 0.12))
        W0, H0 = body_w + pad * 2, target_h + pad * 2

        scaled = []
        for ph in phases:
            b = ph.resize((body_w, target_h), Image.LANCZOS)
            b = b.filter(ImageFilter.UnsharpMask(radius=1.2, percent=30, threshold=2))
            canvas = Image.new("RGBA", (W0, H0), (0, 0, 0, 0))
            canvas.alpha_composite(b, (int(round(W0 / 2 - cx * body_w / ref.width)),
                                       int(round(H0 / 2 - cy * target_h / ref.height))))
            scaled.append(canvas)

        rotated = {}
        max_w = max_h = 0
        for d in range(DIRS):
            for ph in range(PHASES):
                ang = BODY_BIAS - 360.0 * d / DIRS
                r = scaled[ph].rotate(ang, resample=Image.BICUBIC, expand=True)
                rotated[(d, ph)] = r
                max_w = max(max_w, r.width)
                max_h = max(max_h, r.height)
        W, H = max_w + 2, max_h + 2

        data = bytearray()
        frames = []
        for d in range(DIRS):
            for ph in range(PHASES):
                r = rotated[(d, ph)]
                frame = Image.new("RGBA", (W, H), (0, 0, 0, 0))
                frame.alpha_composite(r, ((W - r.width) // 2, (H - r.height) // 2))
                buf = premultiplied_bgra(frame)
                frames.append([len(data), len(buf)])
                data.extend(buf)
        blocks.append(zlib.compress(bytes(data), 9))
        index["sizes"].append({"h": target_h, "w": W, "ch": H, "frames": frames})

    # 数据区起点 = 头长度；每块相对数据区的偏移记进 json
    payload = json.dumps(index, separators=(",", ":")).encode("utf-8")
    off = 0
    for i, b in enumerate(blocks):
        index["sizes"][i]["off"] = off
        index["sizes"][i]["n"] = len(b)
        off += len(b)
    payload = json.dumps(index, separators=(",", ":")).encode("utf-8")
    out = bytearray(b"PETR2" + len(payload).to_bytes(4, "little") + payload)
    for b in blocks:
        out.extend(b)
    with open("frames.bin", "wb") as f:
        f.write(bytes(out))
    print("frames.bin %.2f MB" % (os.path.getsize("frames.bin") / 1048576.0))

    icon = Image.open("pet.png").convert("RGBA")
    canvas = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
    scale = 236.0 / max(icon.size)
    im = icon.resize((int(icon.width * scale), int(icon.height * scale)), Image.LANCZOS)
    canvas.alpha_composite(im, ((256 - im.width) // 2, (256 - im.height) // 2))
    canvas.save("pet.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print("pet.ico ok")


if __name__ == "__main__":
    main()
