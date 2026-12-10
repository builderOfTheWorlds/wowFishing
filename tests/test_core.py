import random

import numpy as np
import pytest

from src.debounce import Debounce
from src.fishing_controller import FishingController
from src.humanizer import Humanizer
from src.input_sender import parse_combo
from src.splash_detector import SplashDetector, build_fingerprint
from src.config_loader import load_config

SR = 48000


@pytest.fixture
def cfg():
    return load_config("config.toml")


def test_humanizer_delays_within_bounds_and_varied(cfg):
    h = Humanizer(cfg, random.Random(1))
    vals = [h.reaction() for _ in range(500)]
    assert min(vals) >= cfg["timing"]["reaction"]["min"]
    assert len(set(round(v, 3) for v in vals)) > 100


def test_parse_combo_orders_modifier_first():
    assert parse_combo("ctrl+i") == [0x1D, 0x17]
    with pytest.raises(ValueError):
        parse_combo("ctrl+nope")


def test_parse_combo_supports_punctuation_keys():
    assert parse_combo(";") == [0x27]
    assert parse_combo("shift+/") == [0x2A, 0x35]


def _tone(freqs, seconds, amp=0.2):
    t = np.arange(int(SR * seconds)) / SR
    return (amp * sum(np.sin(2 * np.pi * f * t) for f in freqs)).astype(np.float32)


def test_detector_hits_matching_sound_and_ignores_different(cfg):
    splash = _tone([1500, 3200, 5400], cfg["audio"]["window_s"])
    fp = build_fingerprint(splash, SR, cfg["audio"]["window_s"])
    det = SplashDetector(fp, SR, cfg)
    chunk = int(0.05 * SR)

    def run(sig):
        return any(det.feed(sig[i:i + chunk]) for i in range(0, len(sig) - chunk, chunk))

    assert run(np.concatenate([np.zeros(SR, np.float32), splash, np.zeros(SR, np.float32)]))
    det.reset()
    assert not run(_tone([200, 300, 450], 2.0))  # low music-like tones
    det.reset()
    assert not run(np.random.default_rng(0).normal(0, 0.0001, SR * 2).astype(np.float32))  # near silence


def _transient_detector(cfg, **audio):
    c = {**cfg, "audio": {**cfg["audio"], "min_snr_db": 7.0, "snr_sustain_s": 0.8, "min_rms": 0.005, **audio}}
    splash = _tone([1500, 3200, 5400], c["audio"]["window_s"])
    return SplashDetector(build_fingerprint(splash, SR, c["audio"]["window_s"]), SR, c)


def _hits(det, sig):
    chunk = int(0.05 * SR)
    return [i / SR for i in range(0, len(sig) - chunk, chunk) if det.feed(sig[i:i + chunk])]


def test_transient_gate_ignores_steady_ambient_that_matches_fingerprint(cfg):
    det = _transient_detector(cfg)
    ambient = _tone([1500, 3200, 5400], 8.0, amp=0.05)  # same spectral shape as the splash, no rise
    assert _hits(det, ambient) == []


def test_transient_gate_fires_when_sound_rises_out_of_ambient(cfg):
    det = _transient_detector(cfg)
    sig = np.concatenate([_tone([1500, 3200, 5400], 5.0, amp=0.05),
                          _tone([1500, 3200, 5400], 1.5, amp=0.2),  # +12 dB, sustained
                          _tone([1500, 3200, 5400], 3.0, amp=0.05)])
    hits = _hits(det, sig)
    assert len(hits) == 1 and 5.0 <= hits[0] <= 6.6


def test_transient_gate_rejects_short_blip(cfg):
    det = _transient_detector(cfg)
    sig = np.concatenate([_tone([1500, 3200, 5400], 5.0, amp=0.05),
                          _tone([1500, 3200, 5400], 0.2, amp=0.2),  # loud but only 0.2 s
                          _tone([1500, 3200, 5400], 3.0, amp=0.05)])
    assert _hits(det, sig) == []


def test_transient_gate_survives_reset_so_background_is_not_lost(cfg):
    det = _transient_detector(cfg)
    _hits(det, _tone([1500, 3200, 5400], 5.0, amp=0.05))
    det.reset()  # controller calls this after every cast
    sig = np.concatenate([_tone([1500, 3200, 5400], 0.5, amp=0.05), _tone([1500, 3200, 5400], 1.5, amp=0.2)])
    assert len(_hits(det, sig)) == 1


def test_controller_start_is_atomic_under_concurrent_calls(cfg):
    import threading
    ctl = FishingController(cfg, None, None, None, None, None)
    runs = []
    release = threading.Event()
    ctl._run = lambda: (runs.append(1), release.wait(5))
    gate = threading.Barrier(8)

    def go():
        gate.wait()
        ctl.start()

    threads = [threading.Thread(target=go) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    release.set()
    ctl._thread.join(2)
    assert len(runs) == 1


def test_debounce_allows_one_of_a_burst_then_again_after_interval():
    now = [100.0]
    d = Debounce(1.0, clock=lambda: now[0])
    assert d.allow() is True
    assert d.allow() is False          # same instant (duplicate hotkey callback)
    now[0] += 0.5
    assert d.allow() is False
    now[0] += 0.6
    assert d.allow() is True


def test_transient_gate_separates_ambient_loop_from_real_bite(cfg):
    """Calibrated on hand-marked clips: ambient loop rises 8-13 dB, real bites 13-28 dB over background."""
    tones = [1500, 3200, 5400]

    def run(burst_amp):
        det = _transient_detector(cfg, min_snr_db=12.0, snr_sustain_s=0.5, min_rms=0.0)
        sig = np.concatenate([_tone(tones, 5.0, amp=0.02), _tone(tones, 1.5, amp=burst_amp), _tone(tones, 3.0, amp=0.02)])
        return _hits(det, sig)

    assert run(0.06) == []          # ~+9.5 dB: like the looping ambient sound
    assert len(run(0.20)) == 1      # ~+20 dB: like a real splash


# --- manual recast --------------------------------------------------------------------------
class _FakeHumanizer:
    class rng:
        @staticmethod
        def uniform(a, b):
            return 0.0

    def __init__(self, recast=0.05):
        self.recast = recast

    def schedule_next_break(self, now): pass
    def post_cast_ignore(self): return 0.05
    def recast_delay(self): return self.recast
    def reaction(self): return 0.0
    def should_skip_bite(self): return False
    def distraction_pause(self): return 0.0
    def break_due(self, now): return 0.0


class _FakeListener:
    def drain(self): pass
    def read(self, timeout=0.2):
        import time
        time.sleep(0.02)
        return object()


class _FakeDetector:
    def __init__(self, hits=0):
        self.hits = hits

    def reset(self): pass

    def feed(self, chunk):
        if self.hits > 0:
            self.hits -= 1
            return True
        return False


class _FakeSender:
    def __init__(self):
        self.taps = []

    def tap(self, combo): self.taps.append(combo)


class _FakeGuard:
    def modifiers_down(self): return False
    def can_send(self): return True
    def foreground_title(self): return "World of Warcraft"


def _manual_ctl(cfg, monkeypatch, bite_timeout, hits=0, recast=0.05):
    import copy
    import src.fishing_controller as fc
    monkeypatch.setattr(fc, "_OWN_CAST_ECHO_S", 0.0)
    monkeypatch.setattr(fc, "_MANUAL_DEBOUNCE_S", 0.0)
    c = copy.deepcopy(cfg)
    c["timing"]["bite_timeout_s"] = bite_timeout
    c["limits"]["max_consecutive_timeouts"] = 1  # first timeout ends the session
    sender = _FakeSender()
    ctl = FishingController(c, _FakeListener(), _FakeDetector(hits), sender, _FakeGuard(), _FakeHumanizer(recast))
    return ctl, sender


def _wait_until(pred, timeout=3.0):
    import time
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(0.01)
    return False


def test_manual_cast_while_waiting_restarts_bite_timer(cfg, monkeypatch):
    import time
    ctl, sender = _manual_ctl(cfg, monkeypatch, bite_timeout=0.6)
    ctl.start()
    assert _wait_until(lambda: sender.taps)
    cast_at = time.monotonic()
    time.sleep(0.3)
    assert ctl.notify_manual_cast() is True
    ctl._thread.join(5)
    elapsed = time.monotonic() - cast_at
    # without the reset the timeout lands ~0.65 s after the cast; with it, 0.3 + 0.05 + 0.6
    assert elapsed >= 0.85
    assert sender.taps == [cfg["keys"]["cast"]]  # we never cast over the user's cast
    assert ctl.stats["manual_casts"] == 1 and ctl.stats["timeouts"] == 1


def test_manual_cast_during_recast_delay_skips_our_cast(cfg, monkeypatch):
    ctl, sender = _manual_ctl(cfg, monkeypatch, bite_timeout=0.4, hits=1, recast=1.5)
    ctl.start()
    assert _wait_until(lambda: cfg["keys"]["interact"] in sender.taps)
    assert ctl.notify_manual_cast() is True
    ctl._thread.join(5)
    assert not ctl.running
    assert sender.taps == [cfg["keys"]["cast"], cfg["keys"]["interact"]]  # no second automatic cast
    assert ctl.stats["manual_casts"] == 1


def test_notify_manual_cast_ignored_when_not_running(cfg):
    ctl = FishingController(cfg, None, None, None, None, None)
    assert ctl.notify_manual_cast() is False
    assert not ctl._manual.is_set()


def test_notify_manual_cast_ignores_own_cast_echo_and_duplicates(cfg):
    import threading
    now = [100.0]
    ctl = FishingController(cfg, None, None, None, None, None, clock=lambda: now[0])
    release = threading.Event()
    ctl._thread = threading.Thread(target=release.wait, args=(5,), daemon=True)
    ctl._thread.start()
    try:
        ctl._own_cast_until = 100.4
        assert ctl.notify_manual_cast() is False  # echo of our own cast
        now[0] = 101.0
        assert ctl.notify_manual_cast() is True
        now[0] = 101.3
        assert ctl.notify_manual_cast() is False  # key auto-repeat
        now[0] = 102.5
        assert ctl.notify_manual_cast() is True
    finally:
        release.set()


# --- audio device selection -------------------------------------------------
def test_pick_loopback_matches_name_substring_case_insensitive():
    from src.audio_listener import pick_loopback
    spk, dig = {"name": "Speakers (Realtek USB Audio) [Loopback]"}, {"name": "Realtek Digital Output (Realtek USB Audio) [Loopback]"}
    assert pick_loopback([dig, spk], dig, "speakers (realtek") is spk


def test_pick_loopback_blank_or_missing_falls_back_to_default():
    from src.audio_listener import pick_loopback
    spk, dig = {"name": "Speakers (Realtek USB Audio) [Loopback]"}, {"name": "Realtek Digital Output (Realtek USB Audio) [Loopback]"}
    assert pick_loopback([spk, dig], dig, "") is dig
    assert pick_loopback([spk, dig], dig, "no such device") is dig
