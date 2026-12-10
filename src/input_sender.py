"""Send keys to the focused window via SendInput using hardware scancodes."""
import ctypes
import logging
import time
from ctypes import wintypes

from src.logging_setup import log, TRACE

KEYEVENTF_SCANCODE = 0x0008
KEYEVENTF_KEYUP = 0x0002
INPUT_KEYBOARD = 1

# Set-1 scancodes (US layout). Extend as needed.
SCANCODES = {
    "ctrl": 0x1D, "shift": 0x2A, "alt": 0x38,
    "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "5": 0x06,
    "6": 0x07, "7": 0x08, "8": 0x09, "9": 0x0A, "0": 0x0B,
    "q": 0x10, "w": 0x11, "e": 0x12, "r": 0x13, "t": 0x14, "y": 0x15,
    "u": 0x16, "i": 0x17, "o": 0x18, "p": 0x19,
    "a": 0x1E, "s": 0x1F, "d": 0x20, "f": 0x21, "g": 0x22, "h": 0x23,
    "j": 0x24, "k": 0x25, "l": 0x26,
    "z": 0x2C, "x": 0x2D, "c": 0x2E, "v": 0x2F, "b": 0x30, "n": 0x31, "m": 0x32,
    # punctuation (US layout; '+' is omitted because it is the combo separator)
    ";": 0x27, "'": 0x28, ",": 0x33, ".": 0x34, "/": 0x35, "[": 0x1A, "]": 0x1B,
    "\\": 0x2B, "-": 0x0C, "=": 0x0D, "`": 0x29, "space": 0x39,
}


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


def parse_combo(combo: str) -> list[int]:
    """'ctrl+i' -> [0x1D, 0x17]; modifiers first, main key last."""
    try:
        return [SCANCODES[part.strip().lower()] for part in combo.split("+")]
    except KeyError as exc:
        raise ValueError(f"unsupported key {exc} in combo {combo!r}") from exc


def _send(scancode: int, up: bool) -> None:
    flags = KEYEVENTF_SCANCODE | (KEYEVENTF_KEYUP if up else 0)
    inp = INPUT(type=INPUT_KEYBOARD, u=_INPUTUNION(ki=KEYBDINPUT(0, scancode, flags, 0, None)))
    if ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT)) != 1:
        raise OSError("SendInput failed")


class InputSender:
    """Foreground mode: global SendInput (only reaches the focused window)."""

    injects_global_input = True        # SendInput shows up in GetLastInputInfo, like real user input
    last_send_tick: int | None = None  # GetTickCount() after our last keypress; lets the guard tell it from user input

    def __init__(self, humanizer, dry_run: bool = False, sleep=time.sleep):
        self.humanizer = humanizer
        self.dry_run = dry_run
        self.sleep = sleep

    def _key(self, code: int, up: bool) -> None:
        _send(code, up)

    def tap(self, combo: str) -> None:
        """Press combo: modifiers down (staggered), main key held a random time, release in reverse."""
        self._press(combo, self.humanizer.key_hold_s())

    def hold(self, combo: str, seconds: float) -> None:
        """Like tap, but the main key is held for an explicit duration (e.g. a short strafe)."""
        self._press(combo, seconds)

    def _press(self, combo: str, hold_s: float) -> None:
        codes = parse_combo(combo)
        log(TRACE, "press_enter", combo=combo, hold_s=hold_s, dry_run=self.dry_run)
        if self.dry_run:
            log(logging.INFO, "dry_run_press", combo=combo, hold_s=round(hold_s, 3))
            return
        pressed = []
        try:
            for code in codes:
                self._key(code, up=False)
                pressed.append(code)
                self.sleep(self.humanizer.rng.uniform(0.01, 0.04))
            self.sleep(hold_s)
        finally:
            for code in reversed(pressed):  # never leave a key stuck down
                self._key(code, up=True)
                self.sleep(self.humanizer.rng.uniform(0.005, 0.03))
            if self.injects_global_input:
                self.last_send_tick = ctypes.windll.kernel32.GetTickCount()
        log(TRACE, "press_exit", combo=combo)


WM_KEYDOWN, WM_KEYUP = 0x0100, 0x0101


class BackgroundInputSender(InputSender):
    """Background mode: PostMessage key events straight to the WoW window (works unfocused).

    Caveat: posted messages do not update the global modifier state, so combos like ctrl+i
    may not register in-game; prefer plain-key bindings in this mode.
    """

    injects_global_input = False  # PostMessage does not touch the system idle timer

    def __init__(self, humanizer, find_hwnd, dry_run: bool = False, sleep=time.sleep):
        super().__init__(humanizer, dry_run, sleep)
        self.find_hwnd = find_hwnd

    def _key(self, code: int, up: bool) -> None:
        hwnd = self.find_hwnd()
        if not hwnd:
            raise OSError("WoW window not found")
        user32 = ctypes.windll.user32
        vk = user32.MapVirtualKeyW(code, 1)  # MAPVK_VSC_TO_VK
        lparam = 1 | (code << 16)
        if up:
            lparam |= (1 << 30) | (1 << 31)
        if not user32.PostMessageW(hwnd, WM_KEYUP if up else WM_KEYDOWN, vk, lparam):
            raise OSError("PostMessage failed")
