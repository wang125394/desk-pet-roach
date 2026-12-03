# -*- coding: utf-8 -*-
"""小强桌面宠物 —— Windows 分层窗口 + 逐像素透明，纯 ctypes 实现，无第三方依赖。

整屏自由爬行，会爬到文件夹窗口、图标、各种窗口上面。
透明的地方鼠标可以直接点穿，不挡操作。
"""
import ctypes
import json
import math
import os
import random
import sys
import time
import zlib
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

APP_NAME = "小强桌面宠物"
MUTEX_NAME = "Global\\DoubaoDeskPetRoach_v2"
CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "DeskPetRoach")
CONFIG_PATH = os.path.join(CONFIG_DIR, "settings.json")

WM_PAINT, WM_TIMER, WM_DESTROY, WM_NCHITTEST = 0x000F, 0x0113, 0x0002, 0x0084
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP, WM_RBUTTONUP = 0x0200, 0x0201, 0x0202, 0x0205
WM_NULL = 0x0000
WS_POPUP = 0x80000000
WS_EX_TOPMOST, WS_EX_LAYERED, WS_EX_TOOLWINDOW = 0x00000008, 0x00080000, 0x00000080
ULW_ALPHA = 0x00000002
SWP_NOSIZE, SWP_NOACTIVATE = 0x0001, 0x0010
HWND_TOPMOST, HWND_NOTOPMOST = -1, -2
TPM_RETURNCMD, TPM_RIGHTBUTTON = 0x0100, 0x0002
MF_STRING, MF_SEPARATOR, MF_POPUP = 0x0000, 0x0800, 0x0010
DIB_RGB_COLORS = 0
HTCLIENT, HTTRANSPARENT = 1, -1

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSEX(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("style", ctypes.c_uint), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR),
                ("hIconSm", wintypes.HICON)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", ctypes.c_long), ("biYPelsPerMeter", ctypes.c_long),
                ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("rcMonitor", RECT),
                ("rcWork", RECT), ("dwFlags", ctypes.c_ulong)]


class MSG(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT), ("wParam", wintypes.WPARAM),
                ("lParam", wintypes.LPARAM), ("time", wintypes.DWORD), ("pt", wintypes.POINT)]


user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
user32.CreateWindowExW.restype = wintypes.HWND
user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEX)]
user32.RegisterClassExW.restype = ctypes.c_uint
user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, ctypes.c_uint, wintypes.LPVOID]
user32.SetTimer.restype = ctypes.c_size_t
user32.UpdateLayeredWindow.argtypes = [wintypes.HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT),
                                       ctypes.POINTER(wintypes.SIZE), wintypes.HDC,
                                       ctypes.POINTER(wintypes.POINT), wintypes.DWORD,
                                       ctypes.POINTER(BLENDFUNCTION), wintypes.DWORD]
user32.UpdateLayeredWindow.restype = wintypes.BOOL
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, ctypes.c_uint]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.SetCapture.argtypes = [wintypes.HWND]
user32.ReleaseCapture.argtypes = []
user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = ctypes.c_int
user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
user32.DispatchMessageW.restype = LRESULT
user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, wintypes.HWND, wintypes.LPVOID]
user32.TrackPopupMenu.restype = ctypes.c_int
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
user32.MonitorFromPoint.restype = wintypes.HMONITOR
user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.POINTER(MONITORINFO)]
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
user32.LoadCursorW.restype = wintypes.HANDLE
user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendMessageW.restype = LRESULT
user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                              ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.LoadImageW.restype = wintypes.HANDLE

gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.POINTER(BITMAPINFO), wintypes.UINT,
                                   ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
gdi32.CreateDIBSection.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wintypes.HDC]

kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE


def enable_dpi_awareness():
    try:
        ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def resource_path(*parts):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def virtual_screen():
    return (user32.GetSystemMetrics(76), user32.GetSystemMetrics(77),
            user32.GetSystemMetrics(78), user32.GetSystemMetrics(79))


def work_area_for(x, y):
    hmon = user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)  # MONITOR_DEFAULTTONEAREST
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    if not user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
        return None
    r = mi.rcWork
    return r.left, r.top, r.right, r.bottom


def cursor_pos():
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


class Frames(object):
    """frames.bin：预乘 alpha 的 BGRA 帧，按「朝向 × 步态相位」排列；每个尺寸单独压一块。"""

    def __init__(self, path):
        with open(path, "rb") as f:
            self.raw = f.read()
        if self.raw[:5] != b"PETR2":
            raise RuntimeError("frames.bin 损坏")
        n = int.from_bytes(self.raw[5:9], "little")
        self.index = json.loads(self.raw[9:9 + n].decode("utf-8"))
        self.data_start = 9 + n
        self.dirs = self.index["dirs"]
        self.phases = self.index["phases"]

    def size_entry(self, height):
        best = self.index["sizes"][0]
        for e in self.index["sizes"]:
            if abs(e["h"] - height) < abs(best["h"] - height):
                best = e
        return best

    def load_block(self, entry):
        start = self.data_start + entry["off"]
        blob = bytearray(zlib.decompress(self.raw[start:start + entry["n"]]))
        addr = ctypes.addressof(ctypes.c_char.from_buffer(blob))
        return blob, addr


class Pet(object):
    def __init__(self, frames):
        self.frames = frames
        self.cfg = self.load_cfg()
        self.size_h = int(self.cfg.get("size", 136))
        self.follow = bool(self.cfg.get("follow", False))
        self.topmost = bool(self.cfg.get("topmost", True))
        self.frozen = bool(self.cfg.get("frozen", False))

        self.vx, self.vy, self.vw, self.vh = virtual_screen()
        self.hwnd = None
        self._wndproc = WNDPROC(self.wnd_proc)
        self.rx, self.ry = 0, 0
        self.cur_off = 0

        self.hdc_screen = user32.GetDC(None)
        self.hdc_mem = gdi32.CreateCompatibleDC(None)
        self.hbitmap = None
        self.bits = None

        self.apply_size(self.size_h)

        self.x = float(self.cfg.get("x", self.vx + self.vw * 0.62))
        self.y = float(self.cfg.get("y", self.vy + self.vh * 0.55))
        self.x = self.clamp_x(self.x)
        self.y = self.clamp_y(self.y)

        self.state = "idle"
        self.heading = random.uniform(0, 360)
        self.dir_i = 0
        self.target = (self.x, self.y)
        self.speed = 0
        self.timer = random.uniform(0.4, 1.2)
        self.dragging = False
        self.press_cursor = (0, 0)
        self.press_win = (0, 0)
        self.drag_dist = 0
        self.phase = 0.0
        self.phase_i = 0
        self.phase_t = 0.0
        self.cursor_prev = cursor_pos()
        self.cursor_t = time.perf_counter()
        self.last = time.perf_counter()

        self.create_window()
        self.update_dir()
        self.render()
        user32.ShowWindow(self.hwnd, 4)  # SW_SHOWNOACTIVATE
        user32.SetTimer(self.hwnd, 1, 30, None)
        self.tick()

    # ---------------- 配置 ----------------
    def load_cfg(self):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def save_cfg(self):
        try:
            os.makedirs(CONFIG_DIR, exist_ok=True)
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump({"size": self.size_h, "follow": self.follow, "topmost": self.topmost,
                           "frozen": self.frozen, "x": int(self.x), "y": int(self.y)}, f)
        except Exception:
            pass

    # ---------------- 资源 ----------------
    def apply_size(self, h):
        entry = self.frames.size_entry(h)
        self.size_h = entry["h"]
        self.w, self.h = entry["w"], entry["ch"]
        self.frames_index = entry["frames"]
        self.block, self.block_addr = self.frames.load_block(entry)

        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = self.w
        bmi.bmiHeader.biHeight = -self.h  # 自上而下
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0
        bits = ctypes.c_void_p()
        hbmp = gdi32.CreateDIBSection(self.hdc_mem, ctypes.byref(bmi), DIB_RGB_COLORS,
                                      ctypes.byref(bits), None, 0)
        if self.hbitmap:
            gdi32.DeleteObject(self.hbitmap)
        self.hbitmap = hbmp
        self.bits = bits
        gdi32.SelectObject(self.hdc_mem, hbmp)

    # ---------------- 窗口 ----------------
    def create_window(self):
        wc = WNDCLASSEX()
        wc.cbSize = ctypes.sizeof(WNDCLASSEX)
        wc.style = 0
        wc.lpfnWndProc = self._wndproc
        wc.hInstance = kernel32.GetModuleHandleW(None)
        wc.hCursor = user32.LoadCursorW(None, ctypes.c_void_p(32507))  # IDC_HAND，指上去像“可拎起”
        wc.hbrBackground = None
        wc.lpszClassName = "DoubaoDeskPetRoach"
        user32.RegisterClassExW(ctypes.byref(wc))

        ex = WS_EX_LAYERED | WS_EX_TOOLWINDOW | (WS_EX_TOPMOST if self.topmost else 0)
        self.hwnd = user32.CreateWindowExW(ex, "DoubaoDeskPetRoach", APP_NAME, WS_POPUP,
                                           int(self.x), int(self.y), self.w, self.h,
                                           None, None, kernel32.GetModuleHandleW(None), None)
        if not self.hwnd:
            raise RuntimeError("创建窗口失败 err=%s" % ctypes.get_last_error())

        ico_path = resource_path("pet.ico")
        if os.path.exists(ico_path):
            try:
                hicon = user32.LoadImageW(None, ico_path, 1, 0, 0, 0x10)
                if hicon:
                    user32.SendMessageW(self.hwnd, 0x0080, 1, hicon)
                    user32.SendMessageW(self.hwnd, 0x0080, 0, hicon)
            except Exception:
                pass

    def render(self):
        idx = self.dir_i * self.frames.phases + self.phase_i
        if idx >= len(self.frames_index):
            idx = 0
        off, ln = self.frames_index[idx]
        ctypes.memmove(self.bits, self.block_addr + off, ln)
        self.cur_off = off

        bob = int(round(1.6 * math.sin(self.phase))) if self.state != "drag" else 0
        self.rx = int(self.x - self.w * 0.5)
        self.ry = int(self.y - self.h * 0.5 + bob)

        pt_dst = wintypes.POINT(self.rx, self.ry)
        pt_src = wintypes.POINT(0, 0)
        size = wintypes.SIZE(self.w, self.h)
        bf = BLENDFUNCTION(0, 0, 255, 1)  # AC_SRC_OVER / AC_SRC_ALPHA
        user32.UpdateLayeredWindow(self.hwnd, self.hdc_screen, ctypes.byref(pt_dst),
                                   ctypes.byref(size), self.hdc_mem, ctypes.byref(pt_src),
                                   0, ctypes.byref(bf), ULW_ALPHA)

    # ---------------- 位置 ----------------
    def clamp_x(self, x):
        return max(self.vx + 20, min(x, self.vx + self.vw - 20))

    def clamp_y(self, y):
        return max(self.vy + 20, min(y, self.vy + self.vh - 20))

    def current_area(self):
        area = work_area_for(self.x, self.y)
        if area:
            return area
        return self.vx, self.vy, self.vx + self.vw, self.vy + self.vh

    # ---------------- 行为 ----------------
    def update_dir(self):
        self.dir_i = int(round((self.heading % 360.0) / (360.0 / self.frames.dirs))) % self.frames.dirs

    def go_to(self, tx, ty, dash=False):
        self.target = (self.clamp_x(tx), self.clamp_y(ty))
        dx, dy = self.target[0] - self.x, self.target[1] - self.y
        if abs(dx) > 0.5 or abs(dy) > 0.5:
            self.heading = math.degrees(math.atan2(dx, -dy)) % 360.0
        self.state = "dash" if dash else "walk"
        self.speed = random.uniform(340, 520) if dash else random.uniform(42, 82)

    def pick_target(self):
        area = self.current_area()
        left, top, right, bottom = area
        for _ in range(8):
            tx = random.uniform(left + 30, right - 30)
            ty = random.uniform(top + 30, bottom - 30)
            if math.hypot(tx - self.x, ty - self.y) > 120:
                break
        self.go_to(tx, ty, dash=random.random() < 0.3)

    def scare(self):
        # 朝鼠标的反方向窜
        cx, cy = cursor_pos()
        dx, dy = self.x - cx, self.y - cy
        if abs(dx) < 1 and abs(dy) < 1:
            dx, dy = 0, -1
        self.go_to(self.x + dx * 2.2, self.y + dy * 2.2, dash=True)

    def tick(self):
        now = time.perf_counter()
        dt = min(max(now - self.last, 0.001), 0.12)
        self.last = now
        self.phase += dt * 7.0

        # 鼠标动了才算“跟随”，长时间不动就自己到处爬
        cur = cursor_pos()
        if cur != self.cursor_prev:
            self.cursor_prev = cur
            self.cursor_t = now
        follow_now = self.follow and (now - self.cursor_t) < 4.0

        if self.state == "drag":
            pass
        elif self.state == "dash":
            self.advance(dt, self.speed)
            self.speed = max(90, self.speed - 700 * dt)
            if self.reached() or self.speed <= 95:
                self.state = "idle"
                self.timer = random.uniform(0.3, 0.9)
        elif self.state == "walk":
            if follow_now:
                cx, cy = cursor_pos()
                self.target = (self.clamp_x(cx + 24), self.clamp_y(cy + 10))
                dx, dy = self.target[0] - self.x, self.target[1] - self.y
                if abs(dx) > 0.5 or abs(dy) > 0.5:
                    self.heading = math.degrees(math.atan2(dx, -dy)) % 360.0
                if math.hypot(dx, dy) < 6:
                    self.speed = 0
                else:
                    self.speed = min(150, 60 + math.hypot(dx, dy) * 0.25)
            # 爬的时候一顿一顿的，像真虫子
            v = self.speed * (0.72 + 0.28 * abs(math.sin(self.phase * 0.55)))
            moved = self.advance(dt, v)
            if self.reached() or moved < 0.4:
                self.state = "idle"
                self.timer = 1e9 if self.frozen else random.uniform(0.5, 2.2)
        else:  # idle
            self.timer -= dt
            if self.timer <= 0 and not self.frozen:
                if follow_now:
                    self.state = "walk"
                    self.speed = 60
                else:
                    self.pick_target()

        self.update_dir()
        self.advance_phase(dt)
        self.render()
        return 0

    def advance_phase(self, dt):
        """腿部迈步节奏：走得快迈得急，站着不动偶尔动一下"""
        if self.state == "dash":
            rate = 0.032
        elif self.state == "walk":
            rate = max(0.042, min(0.085, 0.10 - self.speed / 1400.0))
        elif self.state == "idle":
            rate = 0.22
        else:
            rate = 0.25
        self.phase_t += dt
        while self.phase_t >= rate:
            self.phase_t -= rate
            self.phase_i = (self.phase_i + 1) % self.frames.phases

    def advance(self, dt, speed):
        dx, dy = self.target[0] - self.x, self.target[1] - self.y
        dist = math.hypot(dx, dy)
        if dist < 0.5:
            return 0.0
        step = speed * dt
        if step >= dist:
            self.x, self.y = self.target
            return dist
        ux, uy = dx / dist, dy / dist
        self.heading = math.degrees(math.atan2(ux, -uy)) % 360.0
        self.x = self.clamp_x(self.x + ux * step)
        self.y = self.clamp_y(self.y + uy * step)
        return step

    def reached(self):
        return math.hypot(self.target[0] - self.x, self.target[1] - self.y) < 3.0

    # ---------------- 鼠标 ----------------
    def alpha_at(self, cx, cy):
        if 0 <= cx < self.w and 0 <= cy < self.h:
            return self.block[self.cur_off + (cy * self.w + cx) * 4 + 3]
        return 0

    def on_down(self):
        self.dragging = True
        self.press_cursor = cursor_pos()
        self.press_win = (self.x, self.y)
        self.drag_dist = 0
        self.state = "drag"
        user32.SetCapture(self.hwnd)

    def on_move(self):
        if not self.dragging:
            return
        cx, cy = cursor_pos()
        dx, dy = cx - self.press_cursor[0], cy - self.press_cursor[1]
        self.drag_dist = max(self.drag_dist, abs(dx) + abs(dy))
        self.x = self.clamp_x(self.press_win[0] + dx)
        self.y = self.clamp_y(self.press_win[1] + dy)
        if math.hypot(dx, dy) > 6:
            self.heading = math.degrees(math.atan2(dx, -dy)) % 360.0
            self.update_dir()
        self.render()

    def on_up(self):
        if not self.dragging:
            return
        self.dragging = False
        user32.ReleaseCapture()
        if self.drag_dist <= 3:
            self.scare()
        else:
            self.state = "idle"
            self.timer = random.uniform(0.3, 0.8)

    def on_menu(self):
        cx, cy = cursor_pos()
        m = user32.CreatePopupMenu()
        user32.AppendMenuW(m, MF_STRING, 1, "叫它过来")
        user32.AppendMenuW(m, MF_STRING, 2, ("√ " if not self.follow and not self.frozen else "") + "自己到处爬")
        user32.AppendMenuW(m, MF_STRING, 3, ("√ " if self.frozen else "") + "待着别动")
        user32.AppendMenuW(m, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(m, MF_STRING, 4, ("√ " if self.follow else "") + "跟着鼠标")
        user32.AppendMenuW(m, MF_STRING, 5, ("√ " if self.topmost else "") + "总在最前面")
        sub = user32.CreatePopupMenu()
        for i, (name, h) in enumerate(((u"小", 92), (u"中", 136), (u"大", 196))):
            user32.AppendMenuW(sub, MF_STRING, 11 + i, ("√ " if self.size_h == h else "") + name)
        user32.AppendMenuW(m, MF_POPUP, ctypes.c_size_t(sub).value, "大小")
        user32.AppendMenuW(m, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(m, MF_STRING, 9, "退出")

        user32.SetForegroundWindow(self.hwnd)
        cmd = user32.TrackPopupMenu(m, TPM_RETURNCMD | TPM_RIGHTBUTTON, cx, cy, 0, self.hwnd, None)
        user32.DestroyMenu(m)
        user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)

        if cmd == 1:
            mx, my = cursor_pos()
            self.go_to(mx + 30, my + 30, dash=True)
        elif cmd == 2:
            # 自己到处爬：关掉跟随、解除停住，重新选目标
            self.follow = False
            self.frozen = False
            self.pick_target()
        elif cmd == 3:
            self.frozen = True
            self.state = "idle"
            self.timer = 1e9
        elif cmd == 4:
            self.follow = not self.follow
            if self.follow:
                self.state = "walk"
                self.speed = 60
            else:
                self.state = "idle"
                self.timer = random.uniform(0.5, 1.5)
        elif cmd == 5:
            self.topmost = not self.topmost
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST if self.topmost else HWND_NOTOPMOST,
                                0, 0, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)
        elif cmd in (11, 12, 13):
            self.apply_size((92, 136, 196)[cmd - 11])
        elif cmd == 9:
            self.save_cfg()
            user32.DestroyWindow(self.hwnd)
            return
        if cmd:
            self.save_cfg()

    # ---------------- 消息 ----------------
    def wnd_proc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_TIMER:
                return self.tick()
            if msg == WM_NCHITTEST:
                # 透明像素处返回 HTTRANSPARENT，鼠标点得穿过去
                cx, cy = cursor_pos()
                if self.alpha_at(cx - self.rx, cy - self.ry) >= 40:
                    return HTCLIENT
                return HTTRANSPARENT
            if msg == WM_LBUTTONDOWN:
                self.on_down()
                return 0
            if msg == WM_MOUSEMOVE:
                self.on_move()
                return 0
            if msg == WM_LBUTTONUP:
                self.on_up()
                return 0
            if msg == WM_RBUTTONUP:
                self.on_menu()
                return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
        except Exception:
            try:
                import traceback
                with open(os.path.join(os.environ.get("TEMP", "."), "deskpet_runtime.log"), "a",
                          encoding="utf-8") as f:
                    f.write(traceback.format_exc() + "\n")
            except Exception:
                pass
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def main():
    enable_dpi_awareness()
    mutex = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        user32.MessageBoxW(None, "小强已经在桌面上了 :)", APP_NAME, 0x40)
        return

    frames = Frames(resource_path("frames.bin"))
    pet = Pet(frames)
    msg = MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0):
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))

    try:
        gdi32.DeleteObject(pet.hbitmap)
        gdi32.DeleteDC(pet.hdc_mem)
        user32.ReleaseDC(None, pet.hdc_screen)
    except Exception:
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        try:
            with open(os.path.join(os.environ.get("TEMP", "."), "deskpet_error.log"), "w",
                      encoding="utf-8") as f:
                f.write(traceback.format_exc())
        except Exception:
            pass
        raise
