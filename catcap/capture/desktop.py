"""Capture on Windows and macOS.

Both read the screen the same way as on X11 (one image per monitor, composed into one snapshot).

Windows: Qt screen grab; the window list (for hover selection and the active window) comes from
the Win32 API through ctypes, so no extra packages are needed.

macOS: the built-in `screencapture` tool, falling back to Qt's grab. macOS shows other apps'
windows only after the user allows CatCap under Privacy & Security > Screen Recording; until then
captures would contain just the wallpaper, so CatCap asks for the permission and stops. There is
no window list on macOS: window captures use region selection.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QPoint
from PyQt6.QtGui import QCursor, QGuiApplication, QImage

from . import Snapshot, WindowInfo
from .x11 import X11Backend, compose_screens


class WindowsBackend(X11Backend):
    name = "windows"
    window_hover = True
    silent_active_window = True

    @staticmethod
    def list_windows():
        try:
            return win32_windows()
        except Exception:   # never fail a capture because the window list couldn't be read
            return [], None

    @staticmethod
    def composite_cursor(image, offset):
        pass   # the pointer is not drawn into Windows captures yet


class MacBackend(X11Backend):
    name = "macos"
    window_hover = False
    silent_active_window = False

    @staticmethod
    def list_windows():
        return [], None

    @staticmethod
    def composite_cursor(image, offset):
        pass

    def snapshot_sync(self, include_cursor: bool = False) -> Snapshot:
        if not mac_screen_access():
            raise RuntimeError("CatCap needs permission to record the screen. Open System Settings > "
                               "Privacy & Security > Screen Recording (Screen & System Audio Recording), "
                               "turn on CatCap, then quit and reopen CatCap.")
        screens = QGuiApplication.screens()
        virtual = QGuiApplication.primaryScreen().virtualGeometry()
        scale = max(s.devicePixelRatio() for s in screens) if screens else 1.0
        shots = mac_screencapture(len(screens), include_cursor)
        if shots is None:
            return super().snapshot_sync(include_cursor)
        grabs = [(s.name() or s.model() or "Monitor", s.geometry(), img) for s, img in zip(screens, shots, strict=True)]
        image, monitors = compose_screens(grabs, virtual, scale)
        pos: QPoint = QCursor.pos()
        pointer = (round((pos.x() - virtual.x()) * scale), round((pos.y() - virtual.y()) * scale))
        return Snapshot(image=image, scale=scale, origin=(virtual.x(), virtual.y()), monitors=monitors,
                        pointer=pointer, backend=self.name)


# ---------------------------------------------------------------- macOS helpers
def mac_screen_access() -> bool:
    """True when CatCap may record the screen; otherwise asks macOS to prompt the user once."""
    try:
        cg = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreGraphics")
                                     or "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
        cg.CGPreflightScreenCaptureAccess.restype = ctypes.c_bool
        cg.CGRequestScreenCaptureAccess.restype = ctypes.c_bool
    except (OSError, AttributeError):
        return True   # older macOS without the check: just try
    if cg.CGPreflightScreenCaptureAccess():
        return True
    cg.CGRequestScreenCaptureAccess()
    return False


def mac_screencapture(count: int, include_cursor: bool) -> list[QImage] | None:
    """One image per display from /usr/sbin/screencapture, or None when it can't be used."""
    tool = "/usr/sbin/screencapture"
    if count < 1 or not os.path.exists(tool):
        return None
    with tempfile.TemporaryDirectory(prefix="catcap-") as tmp:
        files = [str(Path(tmp) / f"screen{i}.png") for i in range(count)]
        args = [tool, "-x", "-t", "png"] + (["-C"] if include_cursor else []) + files
        try:
            subprocess.run(args, check=True, timeout=15, capture_output=True)
        except (OSError, subprocess.SubprocessError):
            return None
        images = [QImage(f) for f in files]
    if any(img.isNull() for img in images):
        return None
    return images


def raise_above_menu_bar(widget) -> None:
    """Put a window above the macOS menu bar and Dock (NSStatusWindowLevel), so the selection
    overlay covers the whole screen. Does nothing elsewhere or when it fails."""
    if sys.platform != "darwin":
        return
    try:
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc") or "/usr/lib/libobjc.dylib")
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]
        address = ctypes.cast(objc.objc_msgSend, ctypes.c_void_p).value
        # objc_msgSend must be called through a prototype that matches each method (arm64).
        get_ptr = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(address)
        set_long = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long)(address)
        view = int(widget.winId())
        window = get_ptr(view, objc.sel_registerName(b"window"))
        if window:
            set_long(window, objc.sel_registerName(b"setLevel:"), 25)
    except Exception:
        pass


# ---------------------------------------------------------------- Windows window list
def win32_windows() -> tuple[list[WindowInfo], WindowInfo | None]:
    """Visible top-level windows, topmost first, in physical screen pixels, plus the active one."""
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")
    dwmapi = ctypes.WinDLL("dwmapi")
    kernel32 = ctypes.WinDLL("kernel32")
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [enum_proc, wintypes.LPARAM]
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = ctypes.c_long
    user32.GetForegroundWindow.restype = wintypes.HWND
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]

    GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW = -20, 0x80, 0x40000
    DWMWA_EXTENDED_FRAME_BOUNDS, DWMWA_CLOAKED = 9, 14
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    skip_classes = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}
    own_pid = os.getpid()
    active_hwnd = user32.GetForegroundWindow()
    found: list[tuple[int, WindowInfo]] = []

    def text(hwnd) -> str:
        n = user32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        return buf.value

    def class_name(hwnd) -> str:
        buf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, buf, 256)
        return buf.value

    def app_name(pid: int) -> str:
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                return Path(buf.value).stem.lower()
            return ""
        finally:
            kernel32.CloseHandle(handle)

    def visit(hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
                return True
            ex = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if ex & WS_EX_TOOLWINDOW and not ex & WS_EX_APPWINDOW:
                return True
            cloaked = wintypes.DWORD(0)
            dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            if cloaked.value:
                return True   # on another virtual desktop, or a hidden UWP shell window
            title = text(hwnd)
            if not title or class_name(hwnd) in skip_classes:
                return True
            pid = wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == own_pid:
                return True
            frame = wintypes.RECT()
            if dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(frame),
                                            ctypes.sizeof(frame)) != 0:
                user32.GetWindowRect(hwnd, ctypes.byref(frame))
            client = wintypes.RECT()
            user32.GetClientRect(hwnd, ctypes.byref(client))
            origin = wintypes.POINT(0, 0)
            user32.ClientToScreen(hwnd, ctypes.byref(origin))
            fw, fh = frame.right - frame.left, frame.bottom - frame.top
            if fw < 2 or fh < 2:
                return True
            info = WindowInfo(frame.left, frame.top, fw, fh,
                              client=(origin.x, origin.y, client.right - client.left, client.bottom - client.top),
                              app=app_name(pid.value), title=title)
            found.append((hwnd or 0, info))
        except Exception:
            pass
        return True

    user32.EnumWindows(enum_proc(visit), 0)   # z-order: topmost first
    active = next((info for hwnd, info in found if hwnd == (active_hwnd or 0)), None)
    return [info for _h, info in found], active
