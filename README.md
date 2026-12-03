# 小强桌面宠物 🪳

把一张蟑螂照片做成 Windows 桌面宠物：透明悬浮、六条腿真实迈步、能自己爬满整个屏幕（桌面图标、文件夹窗口、浏览器、游戏窗口上面都能爬），鼠标点透明区域会直接穿透。

![走路演示](assets/走路演示.gif)

![实机效果](assets/效果预览.png)

## 直接使用

下载根目录下的 `小强桌面宠物.exe`，双击即可。单文件、免安装、不需要 Python，约 10 MB。
首次启动要解压到临时目录，大概 1~2 秒出现。

## 互动

| 操作 | 效果 |
| --- | --- |
| 左键按住拖动 | 拎起来放到任意位置，松手原地继续爬 |
| 左键单击 | 吓它一跳，朝鼠标反方向急窜一段 |
| 右键 · 叫它过来 | 从当前位置快速爬到鼠标附近 |
| 右键 · 自己到处爬 | 回到自主漫游（会顺手关掉"跟着鼠标"和"待着别动"） |
| 右键 · 待着别动 | 原地停住，腿还会小幅晃动 |
| 右键 · 跟着鼠标 | 追着鼠标爬；鼠标 4 秒不动它自己接着乱跑 |
| 右键 · 总在最前面 | 取消勾选即沉到其他窗口后面 |
| 右键 · 大小 | 小 92 / 中 136 / 大 196 |
| 右键 · 退出 | 关掉它 |

大小、是否置顶、上次停留位置会记在 `%APPDATA%\DeskPetRoach\settings.json`，下次打开沿用。
同一时间只允许一个实例，重复双击会提示"小强已经在桌面上了 :)"。

## 怎么做到"腿真的在动"

不用 GIF，也不做整图平移，全部是逐帧烘焙 + 预乘 alpha 位图直接贴屏：

1. **抠图去白边** —— 白纸背景照片先做背景移除，再对半透明像素按 `c=(c-(1-a)·255)/a` 反解白色混合，按 alpha 重心裁边、3 倍 LANCZOS 放大后锐化。
2. **拆肢体** —— `src/articulate.py` 用形态学腐蚀把粗大的身体从轮廓里剥离出来（腿和触角是细长残留），8 邻域连通域标记拆成独立部件，每个部件取"贴着身体那一小段中离身体重心最近的点"当关节支点。
3. **步态旋转** —— 左右两组腿按反相正弦分别绕支点旋转 15°，两根触角摆动 7°，腿先合成、身体最后盖上以遮住关节缝，生成 6 个步态相位。
4. **朝向 × 相位矩阵** —— 16 个朝向（22.5° 一档）× 6 个相位共 96 帧，按 3 种尺寸分别打包，`frames.bin` 里每块单独 zlib 压缩，运行期只解压当前尺寸。
5. **贴屏** —— 运行时用 `UpdateLayeredWindow` + 逐像素 alpha 的分层窗口，帧数据是预乘 BGRA，每帧只做一次 memmove，没有重绘、没有缩放。
6. **点得穿** —— `WM_NCHITTEST` 对透明像素返回 `HTTRANSPARENT`，窗口比虫体大一圈也不会挡住你点图标、点按钮。

整个运行时**只用 ctypes 调 Win32 API**，不依赖 tkinter / Pillow / numpy，所以 exe 只有 10 MB
（最初试过 tkinter，本机 tcl/tk 数据缺失建不出窗口，索性全部手写 Win32）。

## 自己改

```bash
# 依赖：Python 3 + pillow + numpy（只在烘焙阶段用）
python src/prep.py          # 抠图后去白边、放大 → pet.png
python src/prep_frames.py   # 生成 16 朝向 × 6 相位的 frames.bin
python -m PyInstaller --onefile --windowed --name 小强桌面宠物 \
    --add-data "src/frames.bin;." --add-data "src/pet.ico;." --icon src/pet.ico \
    --exclude-module PIL --exclude-module numpy --exclude-module tkinter src/deskpet.py
```

可调参数都在 `prep_frames.py` 顶部：`HEIGHTS`（三档尺寸）、`LEG_AMP`（腿摆幅度）、`ANT_AMP`（触角幅度）、`BODY_BIAS`（身体主轴偏角）。
节奏与运动参数在 `deskpet.py` 里：走速 42~82 px/s、急窜 340~520 px/s、步频 0.03~0.09 s/相位。

## 只支持 Windows

分层窗口、`UpdateLayeredWindow`、`WM_NCHITTEST` 透传都是 Win32 的东西，macOS / Linux 需要换一套窗口方案。

## License

MIT
