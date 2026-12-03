"""把抠图结果整理成桌面宠物用的透明贴图（去白边 + 放大 + 裁边距）"""
import numpy as np
from PIL import Image, ImageFilter

SRC = "raw.png"
OUT = "pet.png"

im = Image.open(SRC).convert("RGBA")
arr = np.asarray(im).astype(np.float32)
rgb = arr[:, :, :3]
a = arr[:, :, 3:4] / 255.0

# 原图是在白色纸面上抠出来的，半透明边缘混了白色 -> 回收颜色
rgb_unmixed = (rgb - (1.0 - a) * 255.0) / np.maximum(a, 0.02)
rgb_unmixed = np.clip(rgb_unmixed, 0, 255)

# 再稍微压一下边缘亮度，避免灰白描边
result = np.concatenate([rgb_unmixed, a * 255.0], axis=2).astype(np.uint8)
im = Image.fromarray(result, "RGBA")

# 裁到主体外框，留 2px 余量
bbox = im.getbbox()
pad = 2
box = (max(bbox[0] - pad, 0), max(bbox[1] - pad, 0),
       min(bbox[2] + pad, im.width), min(bbox[3] + pad, im.height))
im = im.crop(box)

# 放大到 3 倍，方便程序里旋转/缩放采样
im = im.resize((im.width * 3, im.height * 3), Image.LANCZOS)
im = im.filter(ImageFilter.UnsharpMask(radius=1.6, percent=45, threshold=2))
im.save(OUT)
print("out:", OUT, im.size)
