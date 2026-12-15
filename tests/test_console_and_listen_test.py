"""Tests for the plain-English console, test mode and startup checklist."""
import logging
import threading

import numpy as np
import pytest

from src.console import FriendlyHandler
from src.listen_test import level_label, run_listen_test
from src.preflight import controls_lines, preflight_lines

CFG = {
    "keys": {"cast": ";", "interact": "i", "toggle_hotkey": "ctrl+alt+f", "quit_hotkey": "ctrl+alt+q"},
    "window": {"mode": "background"},
}


class FakeStream:
    def __init__(self):
        self.lines = []

    def write(self, text):
        self.lines.append(text)

    def flush(self):
        pass


def _handler():
    stream = FakeStream()
    return FriendlyHandler(stream=stream, clock=lambda: (2026, 1, 1, 12, 0, 0, 0, 1, 0)), stream


@pytest.mark.parametrize("event,fields,expected", [
    ("splash_detected", {}, "Splash heard!"),
    ("cast_sent", {}, "Cast the line."),
    ("bite_timeout", {"consecutive": 2}, "No bite heard this time (2 in a row)."),
    ("say", {"text": "hello"}, "hello"),
])
def test_friendly_handler_translates_known_events(event, fields, expected):
    handler, _ = _handler()
    assert handler.translate(event, fields, logging.INFO) == expected


def test_friendly_handler_counts_catches_and_resets_per_session():
    handler, _ = _handler()
    assert handler.translate("interact_sent", {}, logging.DEBUG) == "Reeled in (catch #1)."
    assert handler.translate("interact_sent", {}, logging.DEBUG) == "Reeled in (catch #2)."
    handler.translate("session_start", {}, logging.INFO)
    assert handler.translate("interact_sent", {}, logging.DEBUG) == "Reeled in (catch #1)."


def test_friendly_handler_hides_noise_but_shows_unmapped_warnings():
    handler, _ = _handler()
    assert handler.translate("config_loaded", {"path": "x"}, logging.INFO) is None
    assert handler.translate("modifiers_released", {}, logging.DEBUG) is None
    shown = handler.translate("something_odd", {"a": 1}, logging.WARNING)
    assert shown is not None and "something_odd" in shown


def test_friendly_handler_emit_writes_timestamped_line():
    handler, stream = _handler()
    record = logging.LogRecord("wowfishing", logging.INFO, "", 0, "event=say", None, None)
    record.event, record.fields = "say", {"text": "hi"}
    handler.emit(record)
    assert stream.lines == ["[12:00:00] hi\n"]


def test_friendly_handler_ignores_records_without_event():
    handler, stream = _handler()
    handler.emit(logging.LogRecord("x", logging.INFO, "", 0, "plain", None, None))
    assert stream.lines == []


def test_preflight_reports_missing_wow_and_keys():
    lines = preflight_lines(CFG, wow_found=False, test_mode=False, version="9.9.9")
    text = "\n".join(lines)
    assert "9.9.9" in text and "NOT found" in text and "cast = ';'" in text


def test_preflight_test_mode_says_no_keys_and_hides_key_info():
    lines = preflight_lines(CFG, wow_found=True, test_mode=True, version="1.0.0")
    text = "\n".join(lines)
    assert "no keys will be pressed" in text and "cast =" not in text and "[ok]" in text


def test_controls_lines_mention_hotkeys():
    assert "CTRL+ALT+F" in controls_lines(CFG, test_mode=False)[0]
    assert "CTRL+ALT+Q" in controls_lines(CFG, test_mode=True)[0]


@pytest.mark.parametrize("peak,label", [(0.0, "silent"), (0.005, "quiet (below the detection minimum)"),
                                        (0.05, "good")])
def test_level_label(peak, label):
    assert level_label(peak, min_rms=0.01) == label


class FakeListener:
    def __init__(self, chunks, stop, clock):
        self.chunks, self.stop, self.clock = list(chunks), stop, clock

    def read(self, timeout=0.2):
        self.clock.t += 5.0  # each read advances fake time
        if not self.chunks:
            self.stop.set()
            return None
        return self.chunks.pop(0)


class FakeDetector:
    def __init__(self, hits_on):
        self.hits_on, self.calls, self.last_score = hits_on, 0, (0.0, 0.0)

    def feed(self, chunk):
        self.calls += 1
        self.last_score = (0.9 if self.calls in self.hits_on else 0.2, float(np.sqrt(np.mean(chunk ** 2))))
        return self.calls in self.hits_on


class Clock:
    t = 0.0

    def __call__(self):
        return self.t


def _run(chunks, hits_on, min_rms=0.01):
    stop, clock, said = threading.Event(), Clock(), []
    result = run_listen_test(FakeListener(chunks, stop, clock), FakeDetector(hits_on), min_rms, stop,
                             said.append, clock=clock, report_every_s=10.0)
    return result, said


def test_listen_test_counts_splashes_and_reports_best_match():
    loud = np.full(100, 0.05, dtype=np.float32)
    result, said = _run([loud, loud, loud], hits_on={2})
    assert result["splashes"] == 1
    assert result["best_similarity"] == pytest.approx(0.9)
    assert any("Splash heard" in s for s in said)


def test_listen_test_warns_once_when_game_is_silent_for_long_enough():
    silent = np.zeros(100, dtype=np.float32)
    result, said = _run([silent] * 8, hits_on=set())
    assert result["splashes"] == 0 and result["peak_rms"] == 0.0
    assert sum("can't hear any sound" in s for s in said) == 1


def test_listen_test_ignores_similarity_of_quiet_windows():
    quiet = np.full(100, 0.001, dtype=np.float32)
    result, _ = _run([quiet] * 3, hits_on={1, 2, 3}, min_rms=0.01)
    assert result["best_similarity"] == 0.0
