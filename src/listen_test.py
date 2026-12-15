"""Test mode: listen for the bobber splash without sending any keys.

Lets a new user confirm the program hears their game before trusting it with the keyboard.
"""
import threading
import time
from typing import Callable

import numpy as np

SILENT_RMS = 1e-4  # below this the loopback is delivering digital silence (wrong device / muted game)
SILENCE_WARN_AFTER_S = 20.0  # a quiet moment in game is normal; only warn after this long with no sound at all


def level_label(peak_rms: float, min_rms: float) -> str:
    if peak_rms < SILENT_RMS:
        return "silent"
    if peak_rms < min_rms:
        return "quiet (below the detection minimum)"
    return "good"


def run_listen_test(listener, detector, min_rms: float, stop_event: threading.Event,
                    say: Callable[[str], None], clock=time.monotonic,
                    report_every_s: float = 10.0) -> dict:
    """Feed live audio to the detector until stop_event; report hits and periodic status.

    Returns {"splashes", "peak_rms", "best_similarity"} for the summary.
    """
    hits, overall_peak, best_sim = 0, 0.0, 0.0
    interval_peak, last_seen = 0.0, None
    started = clock()
    next_report = started + report_every_s
    warned_silent = False
    while not stop_event.is_set():
        chunk = listener.read(timeout=0.2)
        if chunk is not None and len(chunk):
            rms = float(np.sqrt(np.mean(np.square(chunk))))
            interval_peak = max(interval_peak, rms)
            overall_peak = max(overall_peak, rms)
            if detector.feed(chunk):
                hits += 1
                sim, _ = detector.last_score
                say(f"Splash heard! (match {sim:.0%}) - #{hits}")
            score = detector.last_score
            if score is not last_seen:
                last_seen = score
                if score[1] >= min_rms:
                    best_sim = max(best_sim, score[0])
        if clock() >= next_report:
            next_report = clock() + report_every_s
            label = level_label(interval_peak, min_rms)
            say(f"Listening... game sound level: {label}. Closest match to a splash so far: {best_sim:.0%}.")
            if overall_peak < SILENT_RMS and not warned_silent and clock() - started >= SILENCE_WARN_AFTER_S:
                warned_silent = True
                say("I can't hear any sound. Check that WoW is playing sound, 'Sound in Background' is on, "
                    "and the right speakers/headset are selected (see README, 'No sound heard').")
            interval_peak = 0.0
    return {"splashes": hits, "peak_rms": overall_peak, "best_similarity": best_sim}
