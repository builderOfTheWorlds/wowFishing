"""Check that the WoW window is in the foreground before sending keys."""
import ctypes

import win32gui

VK_SHIFT, VK_CONTROL, VK_MENU = 0x10, 0x11, 0x12


class WindowGuard:
    def __init__(self, title_contains: str, background: bool = False, window_class: str | None = None):
        # Exact (case-insensitive) title match: a substring match also hits browser tabs such as
        # "... Classic World of Warcraft - Firefox", which would let keys go to the wrong window.
        self.title_contains = title_contains.lower()
        self.window_class = window_class
        self.background = background

    def _is_wow(self, hwnd: int) -> bool:
        if win32gui.GetWindowText(hwnd).strip().lower() != self.title_contains:
            return False
        return self.window_class is None or win32gui.GetClassName(hwnd) == self.window_class

    def find_wow_hwnd(self) -> int | None:
        """Visible top-level WoW window (exact title, optional class)."""
        found = []

        def cb(hwnd, _):
            if win32gui.IsWindowVisible(hwnd) and self._is_wow(hwnd):
                found.append(hwnd)

        win32gui.EnumWindows(cb, None)
        return found[0] if found else None

    def can_send(self) -> bool:
        """Foreground mode: WoW must be focused. Background mode: WoW window must exist."""
        return self.find_wow_hwnd() is not None if self.background else self.is_wow_foreground()

    def foreground_title(self) -> str:
        return win32gui.GetWindowText(win32gui.GetForegroundWindow())

    def is_wow_foreground(self) -> bool:
        return self._is_wow(win32gui.GetForegroundWindow())

    @staticmethod
    def modifiers_down() -> bool:
        """True while shift/ctrl/alt are physically held (e.g. still releasing the toggle hotkey)."""
        get = ctypes.windll.user32.GetAsyncKeyState
        return any(get(vk) & 0x8000 for vk in (VK_SHIFT, VK_CONTROL, VK_MENU))
