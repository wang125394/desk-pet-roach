# -*- coding: utf-8 -*-
"""把蟑螂贴图拆成「身体 + 若干条腿/触角」，按步态角度逐条旋转，生成走路的腿部相位帧。

思路：
1. 用形态学腐蚀+膨胀把粗大的身体抠出来，剩下的细长部分就是腿和触角；
2. 对每个细长部件做连通域标记，用「贴着身体那一小段」作为旋转支点（关节）；
3. 每个相位给各条腿不同角度（左右交替），合成出 4 个步态帧。
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PAD = 60


def _dilate(mask, size):
    img = Image.fromarray((mask.astype(np.uint8) * 255), "L").filter(ImageFilter.MaxFilter(size))
    return np.array(img) > 128


def _erode(mask, size):
    img = Image.fromarray((mask.astype(np.uint8) * 255), "L").filter(ImageFilter.MinFilter(size))
    return np.array(img) > 128


def label(mask):
    """8 邻域连通域标记，返回 [[(y,x), ...], ...]"""
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    out = []
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys, xs):
        if seen[y0, x0]:
            continue
        stack = [(y0, x0)]
        seen[y0, x0] = True
        pts = []
        while stack:
            y, x = stack.pop()
            pts.append((y, x))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
        out.append(pts)
    return out


class Part(object):
    def __init__(self, pts, body_mask, body_center, img):
        self.pts = pts
        arr = np.array(pts)
        self.cy, self.cx = arr[:, 0].mean(), arr[:, 1].mean()
        self.area = len(pts)
        self.length = float(np.hypot(arr[:, 0].max() - arr[:, 0].min(),
                                    arr[:, 1].max() - arr[:, 1].min()))
        # 关节：贴着身体的那一小撮像素
        touching = None
        for size in (5, 9, 15, 21, 27):
            d = _dilate(body_mask, size)
            sel = [(y, x) for (y, x) in pts if d[y, x]]
            if sel:
                touching = sel
                break
        if touching is None:
            touching = pts
        # 取离身体重心最近的那个触点，避免一条腿挂到别的腿上
        by, bx = body_center
        self.pivot = min(touching, key=lambda p: (p[0] - by) ** 2 + (p[1] - bx) ** 2)
        # 单条独立图层，旋转时只动自己
        layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
        px = np.zeros_like(np.array(img))
        src = np.array(img)
        mask = np.zeros(img.size[::-1], dtype=bool)
        for (y, x) in pts:
            mask[y, x] = True
        px[mask] = src[mask]
        layer = Image.fromarray(px, "RGBA")
        self.layer = layer
        # 触角：细长且在头部上方
        self.is_antenna = self.length > 90 and self.cy < body_center[0]

    def rotated(self, angle):
        return self.layer.rotate(angle, resample=Image.BICUBIC,
                                 center=(self.pivot[1], self.pivot[0]),
                                 fillcolor=(0, 0, 0, 0))


def build_parts(src):
    """src: 带透明通道的原贴图；返回 (body_layer, [Part,...])"""
    img = Image.new("RGBA", (src.width + PAD * 2, src.height + PAD * 2), (0, 0, 0, 0))
    img.paste(src, (PAD, PAD), src)

    alpha = np.array(img)[:, :, 3]
    solid = alpha > 190

    # 身体：腐蚀掉细腿后再膨胀回来
    core = _erode(solid, 25)
    body = _dilate(core, 25) & solid
    ys, xs = np.nonzero(core)
    center = (ys.mean(), xs.mean())

    thin = solid & ~body
    parts_raw = label(thin)
    parts = []
    for pts in parts_raw:
        if len(pts) < 25:
            continue
        parts.append(Part(pts, body, center, img))

    body_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    arr = np.array(img).copy()
    arr[~body] = 0
    body_layer = Image.fromarray(arr, "RGBA")
    return img, body_layer, parts, body, center


def build_phase_frames(src, phases=4, leg_amp=7.0, ant_amp=4.0):
    """返回 [(image, body_mask, parts), ...] 每个相位的整只虫子"""
    base, body_layer, parts, body, center = build_parts(src)
    frames = []
    for ph in range(phases):
        t = ph / float(phases) * 2 * np.pi
        canvas = Image.new("RGBA", base.size, (0, 0, 0, 0))
        for i, part in enumerate(parts):
            amp = ant_amp if part.is_antenna else leg_amp
            # 左右两组相位相反 -> 交替迈步
            phase = t + (0 if part.cx < center[1] else np.pi)
            ang = amp * np.sin(phase)
            canvas.alpha_composite(part.rotated(ang))
        canvas.alpha_composite(body_layer)
        frames.append(canvas)
    return frames


if __name__ == "__main__":
    src = Image.open("pet.png").convert("RGBA")
    frames = build_phase_frames(src, 4)
    w, h = frames[0].size
    sheet = Image.new("RGBA", (w * 4, h), (40, 44, 52, 255))
    for i, f in enumerate(frames):
        sheet.alpha_composite(f, (i * w, 0))
    sheet.save("phase_check.png")
    print("phase_check.png", sheet.size)
