"""Entry point: wires components, registers global hotkeys.

Usage: python main.py [--test-mode] [--dry-run] [--config config.toml] [--log-level DEBUG] [--verbose]

--test-mode  listen for the splash and report it, never press a key (first-run check)
--verbose    raw key=value logs on the console instead of plain-English lines
"""
import argparse
import logging
import os
import sys
import threading
from pathlib import Path

import keyboard
import numpy as np

from src.audio_listener import AudioListener
from src.config_loader import load_config
from src.console import say
from src.debounce import Debounce
from src.fishing_controller import FishingController
from src.humanizer import Humanizer
from src.input_sender import BackgroundInputSender, InputSender
from src.listen_test import run_listen_test
from src.logging_setup import log, setup_logging
from src.nudge import Nudger
from src.preflight import controls_lines, preflight_lines
from src.splash_detector import SplashDetector
from src.version import __version__
from src.window_guard import WindowGuard

FROZEN = getattr(sys, "frozen", False)  # True inside the PyInstaller build


def run(args: argparse.Namespace) -> int:
    cfg = load_config(args.config)
    if args.dry_run:
        cfg["limits"]["dry_run"] = True
    test_mode = args.test_mode

    background = cfg["window"].get("mode", "foreground") == "background"
    guard = WindowGuard(cfg["window"]["title_contains"], background=background,
                        window_class=cfg["window"].get("window_class"))
    for line in preflight_lines(cfg, guard.find_wow_hwnd() is not None, test_mode, __version__):
        say(line)
    if cfg["limits"]["dry_run"] and not test_mode:
        say("DRY RUN: keypresses are only logged, nothing is sent to the game.")

    try:
        fingerprint = np.load(cfg["audio"]["fingerprint_path"])
    except OSError as exc:
        log(logging.ERROR, "fingerprint_missing", path=cfg["audio"]["fingerprint_path"], error=str(exc))
        say("Can't find data/splash_fingerprint.npy. Re-download the release zip and unzip it completely.")
        return 1

    listener = AudioListener(device=cfg["audio"].get("device", ""))
    try:
        listener.start()
    except Exception as exc:  # no audio output device, exclusive-mode conflict, etc.
        log(logging.ERROR, "audio_start_failed", error=repr(exc))
        say("Couldn't start listening to your PC's sound output. Make sure speakers or a headset are "
            "plugged in and set as the Windows default output, then try again.")
        return 1

    quit_event = threading.Event()
    detector = SplashDetector(fingerprint, listener.sample_rate, cfg)
    controller = None
    try:
        if test_mode:
            keyboard.add_hotkey(cfg["keys"]["quit_hotkey"], quit_event.set)
            for line in controls_lines(cfg, test_mode):
                say(line)
            summary = run_listen_test(listener, detector, cfg["audio"]["min_rms"], quit_event, say)
            say(f"Test finished. Splashes heard: {summary['splashes']}. "
                f"Closest match to a splash: {summary['best_similarity']:.0%}.")
            if summary["splashes"] == 0:
                say("No splashes were heard. See 'If it does not hear the splash' in README.txt.")
            return 0

        humanizer = Humanizer(cfg)
        dry = cfg["limits"]["dry_run"]
        sender = (BackgroundInputSender(humanizer, guard.find_wow_hwnd, dry_run=dry) if background
                  else InputSender(humanizer, dry_run=dry))
        log(logging.INFO, "input_mode", mode="background" if background else "foreground")
        controller = FishingController(cfg, listener, detector, sender, guard, humanizer,
                                       nudger=Nudger(cfg, sender, guard, humanizer.rng))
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
        for line in controls_lines(cfg, test_mode):
            say(line)
        quit_event.wait()
        return 0
    except KeyboardInterrupt:
        return 0
    finally:
        if controller is not None:
            controller.stop()
        quit_event.set()
        listener.stop()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.toml")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--test-mode", action="store_true", help="listen only; never press keys")
    ap.add_argument("--log-level", default="INFO")
    ap.add_argument("--verbose", action="store_true", help="raw key=value logs on the console")
    args = ap.parse_args()

    if FROZEN:  # config.toml, data/ and logs/ live next to the exe, wherever it was launched from
        os.chdir(Path(sys.executable).parent)
    setup_logging(args.log_level, friendly=not args.verbose)

    code = 1
    try:
        code = run(args)
    except FileNotFoundError as exc:
        log(logging.ERROR, "file_missing", error=str(exc))
        say(f"A required file is missing: {exc.filename or exc}. Unzip the whole release folder and run from there.")
    except Exception as exc:  # last resort: tell a non-technical user where to look
        log(logging.ERROR, "fatal_error", error=repr(exc))
        say(f"Something went wrong: {exc}. Details are in logs/wowfishing.log - send that file to whoever sent you this.")
    if code != 0 and FROZEN and not os.environ.get("WOWFISHING_NO_PAUSE"):  # the .bat launchers pause themselves
        input("Press Enter to close this window...")
    sys.exit(code)


if __name__ == "__main__":
    main()
