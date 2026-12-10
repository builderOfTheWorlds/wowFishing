"""Entry point: wires components, registers global hotkeys.

Usage: python main.py [--dry-run] [--config config.toml] [--log-level DEBUG]
"""
import argparse
import logging
import threading

import keyboard
import numpy as np

from src.audio_listener import AudioListener
from src.config_loader import load_config
from src.debounce import Debounce
from src.fishing_controller import FishingController
from src.humanizer import Humanizer
from src.input_sender import BackgroundInputSender, InputSender
from src.logging_setup import log, setup_logging
from src.nudge import Nudger
from src.splash_detector import SplashDetector
from src.window_guard import WindowGuard


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.toml")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--log-level", default="INFO")
    args = ap.parse_args()

    setup_logging(args.log_level)
    cfg = load_config(args.config)
    if args.dry_run:
        cfg["limits"]["dry_run"] = True

    try:
        fingerprint = np.load(cfg["audio"]["fingerprint_path"])
    except OSError as exc:
        log(logging.ERROR, "fingerprint_missing", path=cfg["audio"]["fingerprint_path"], error=str(exc),
            hint="run tools/record_splash.py then tools/build_fingerprint.py")
        return

    listener = AudioListener(device=cfg["audio"].get("device", ""))
    listener.start()
    humanizer = Humanizer(cfg)
    background = cfg["window"].get("mode", "foreground") == "background"
    guard = WindowGuard(cfg["window"]["title_contains"], background=background,
                        window_class=cfg["window"].get("window_class"))
    dry = cfg["limits"]["dry_run"]
    sender = (BackgroundInputSender(humanizer, guard.find_wow_hwnd, dry_run=dry) if background
              else InputSender(humanizer, dry_run=dry))
    log(logging.INFO, "input_mode", mode="background" if background else "foreground")
    controller = FishingController(
        cfg, listener, SplashDetector(fingerprint, listener.sample_rate, cfg),
        sender, guard, humanizer, nudger=Nudger(cfg, sender, guard, humanizer.rng))

    quit_event = threading.Event()

    toggle_debounce = Debounce(1.0)

    def toggle():
        # keyboard can invoke the hotkey callback twice at once; two callbacks would start two fishing loops
        if not toggle_debounce.allow():
            log(logging.DEBUG, "toggle_ignored_duplicate")
            return
        if controller.running:
            controller.stop()
            log(logging.INFO, "toggle_off")
        else:
            log(logging.INFO, "toggle_on")
            controller.start()

    def quit_():
        controller.stop()
        quit_event.set()

    def on_manual_cast():
        # Only a cast made in the game counts; the same key typed in another window must not reset the timer.
        if guard.is_wow_foreground():
            controller.notify_manual_cast()

    keyboard.add_hotkey(cfg["keys"]["toggle_hotkey"], toggle)
    if cfg["keys"].get("detect_manual_cast", True):
        try:
            keyboard.add_hotkey(cfg["keys"]["cast"], on_manual_cast)
        except ValueError as exc:
            log(logging.WARNING, "manual_cast_detection_unavailable", key=cfg["keys"]["cast"], error=str(exc))
    keyboard.add_hotkey(cfg["keys"]["quit_hotkey"], quit_)
    log(logging.INFO, "ready", toggle=cfg["keys"]["toggle_hotkey"], quit=cfg["keys"]["quit_hotkey"],
        dry_run=cfg["limits"]["dry_run"])
    try:
        quit_event.wait()
    except KeyboardInterrupt:
        controller.stop()
    finally:
        listener.stop()


if __name__ == "__main__":
    main()
