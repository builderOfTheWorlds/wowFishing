"""Send one key combo to the focused window after a countdown, to test SendInput against WoW.

Usage: python tools/send_test.py [combo] [delay_s]    (defaults: 4, 5)
Click into WoW during the countdown. Also reports whether WoW is elevated (admin) vs this process.
"""
import ctypes
import sys
import time
from pathlib import Path

import win32gui
import win32process

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.humanizer import Humanizer  # noqa: E402
from src.input_sender import InputSender  # noqa: E402
from src.config_loader import load_config  # noqa: E402


def is_elevated(pid: int):
    import win32api
    import win32con
    import win32security
    try:
        h = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        tok = win32security.OpenProcessToken(h, win32con.TOKEN_QUERY)
        return bool(win32security.GetTokenInformation(tok, win32security.TokenElevation))
    except Exception as exc:  # access denied usually means the target is elevated and we are not
        return f"unknown ({exc.args[-1] if exc.args else exc})"


combo = sys.argv[1] if len(sys.argv) > 1 else "4"
delay = float(sys.argv[2]) if len(sys.argv) > 2 else 5
bg = len(sys.argv) > 3 and sys.argv[3] == "bg"
cfg = load_config("config.toml")
hum = Humanizer(cfg)
if bg:
    from src.input_sender import BackgroundInputSender
    from src.window_guard import WindowGuard
    guard = WindowGuard(cfg["window"]["title_contains"], background=True,
                        window_class=cfg["window"].get("window_class"))
    print(f"BACKGROUND mode: sending {combo!r} in {delay}s - switch to another window now (WoW stays unfocused)")
    time.sleep(delay)
    print(f"wow hwnd={guard.find_wow_hwnd()} foreground={guard.foreground_title()!r}")
    BackgroundInputSender(hum, guard.find_wow_hwnd).tap(combo)
    print("posted")
    sys.exit(0)
print(f"Sending {combo!r} in {delay}s - click into WoW now")
time.sleep(delay)
hwnd = win32gui.GetForegroundWindow()
_, pid = win32process.GetWindowThreadProcessId(hwnd)
print(f"foreground: {win32gui.GetWindowText(hwnd)!r} pid={pid} elevated={is_elevated(pid)}")
print(f"this process elevated: {bool(ctypes.windll.shell32.IsUserAnAdmin())}")
InputSender(hum).tap(combo)
print("sent")
