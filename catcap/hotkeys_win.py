"""Global hotkeys on Windows: RegisterHotKey, with WM_HOTKEY read by a Qt native event filter.

They work while CatCap runs (in the tray). A key another program already holds can't be taken;
on Windows 11, Print Screen opens the Snipping Tool unless "Use the Print screen key to open screen
capture" is turned off under Settings > Accessibility > Keyboard.
"""

from __future__ import annotations

import ctypes

from PyQt6.QtCore import QAbstractNativeEventFilter, QCoreApplication

WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000
_MODS = {"alt": MOD_ALT, "ctrl": MOD_CONTROL, "shift": MOD_SHIFT, "super": MOD_WIN}
_KEYS = {
    "print": 0x2C, "sysreq": 0x2C, "pause": 0x13, "scroll_lock": 0x91, "scrolllock": 0x91,
    "insert": 0x2D, "ins": 0x2D, "delete": 0x2E, "del": 0x2E, "home": 0x24, "end": 0x23,
    "page_up": 0x21, "prior": 0x21, "pgup": 0x21, "page_down": 0x22, "next": 0x22, "pgdown": 0x22,
    "space": 0x20, "escape": 0x1B, "esc": 0x1B, "tab": 0x09, "return": 0x0D, "enter": 0x0D,
    "backspace": 0x08, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
}


def virtual_key(key: str) -> int | None:
    """Windows virtual-key code for a key name as stored in the settings ('print', 'f5', 's')."""
    key = key.lower()
    if key in _KEYS:
        return _KEYS[key]
    if len(key) == 1 and (key.isascii() and key.isalnum()):
        return ord(key.upper())
    if key.startswith("f") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        return 0x70 + int(key[1:]) - 1
    return None


def modifiers(mods) -> int:
    value = MOD_NOREPEAT
    for m in mods:
        value |= _MODS.get(m, 0)
    return value


class _Filter(QAbstractNativeEventFilter):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def nativeEventFilter(self, event_type, message):
        if bytes(event_type) in (b"windows_generic_MSG", b"windows_dispatcher_MSG") and message:
            from ctypes import wintypes

            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam in self.owner.ids:
                self.owner.fire(msg.wParam)
                return True, 0
        return False, 0


class WindowsHotkeys:
    """Registers (normalised key, modifiers) bindings and calls on_trigger(action) when pressed."""

    def __init__(self, on_trigger):
        self.on_trigger = on_trigger
        self.ids: dict[int, str] = {}
        self._filter = _Filter(self)
        QCoreApplication.instance().installNativeEventFilter(self._filter)
        self._user32 = ctypes.WinDLL("user32")

    def fire(self, hotkey_id: int) -> None:
        action = self.ids.get(hotkey_id)
        if action and self.on_trigger:
            self.on_trigger(action)

    def set(self, bindings) -> list[str]:
        """bindings: [(action, label, (key, mods))]. Returns warnings for keys that couldn't be taken."""
        self.clear()
        warnings = []
        for index, (action, label, (key, mods)) in enumerate(bindings, start=1):
            vk = virtual_key(key)
            if vk is None:
                warnings.append(f"{label}: this key can't be used as a global hotkey on Windows.")
                continue
            if self._user32.RegisterHotKey(None, index, modifiers(mods), vk):
                self.ids[index] = action
            else:
                warnings.append(f"{label}: the shortcut is already taken by Windows or another program.")
        return warnings

    def clear(self) -> None:
        for hotkey_id in list(self.ids):
            self._user32.UnregisterHotKey(None, hotkey_id)
        self.ids.clear()
