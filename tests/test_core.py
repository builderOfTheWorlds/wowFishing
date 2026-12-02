import random

import numpy as np
import pytest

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
