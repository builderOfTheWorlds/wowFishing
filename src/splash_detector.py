"""Detect the bobber splash by comparing band-energy profiles to a recorded fingerprint."""
import logging

import numpy as np

from src.logging_setup import log

N_BANDS = 48
F_MIN, F_MAX = 100.0, 12000.0


def band_profile(samples: np.ndarray, sample_rate: int) -> np.ndarray:
    """Log-spaced band energy profile, mean-removed and unit-norm (loudness-invariant)."""
    windowed = samples * np.hanning(len(samples))
    spec = np.abs(np.fft.rfft(windowed)) ** 2
    freqs = np.fft.rfftfreq(len(samples), 1.0 / sample_rate)
    edges = np.geomspace(F_MIN, min(F_MAX, sample_rate / 2 - 1), N_BANDS + 1)
    idx = np.digitize(freqs, edges) - 1
    energy = np.array([spec[idx == b].sum() if np.any(idx == b) else 0.0 for b in range(N_BANDS)])
    logE = np.log10(energy + 1e-12)
    logE -= logE.mean()
    norm = np.linalg.norm(logE)
    return logE / norm if norm > 0 else logE


def build_fingerprint(samples: np.ndarray, sample_rate: int, window_s: float) -> np.ndarray:
    """Take the loudest window_s slice of a clip as the splash fingerprint."""
    win = int(window_s * sample_rate)
    if len(samples) < win:
        raise ValueError("clip shorter than detector window")
    hop = max(win // 8, 1)
    best, best_rms = 0, -1.0
    for start in range(0, len(samples) - win + 1, hop):
        rms = float(np.sqrt(np.mean(samples[start:start + win] ** 2)))
        if rms > best_rms:
            best, best_rms = start, rms
    return band_profile(samples[best:best + win], sample_rate)


class SplashDetector:
    def __init__(self, fingerprint: np.ndarray, sample_rate: int, cfg: dict):
        a = cfg["audio"]
        self.fp = fingerprint
        self.sr = sample_rate
        self.win = int(a["window_s"] * sample_rate)
        self.hop = int(a["hop_s"] * sample_rate)
        self.threshold = a["similarity_threshold"]
        self.min_rms = a["min_rms"]
        self.cooldown = int(a["cooldown_s"] * sample_rate)
        self.reset()

    def reset(self) -> None:
        self.buf = np.zeros(0, dtype=np.float32)
        self._since_eval = 0
        self._cooldown_left = 0

    def score(self, window: np.ndarray) -> tuple[float, float]:
        rms = float(np.sqrt(np.mean(window ** 2)))
        return float(np.dot(band_profile(window, self.sr), self.fp)), rms

    def feed(self, chunk: np.ndarray) -> bool:
        """Feed a mono chunk; True when a splash is detected."""
        self.buf = np.concatenate([self.buf, chunk])[-self.win:]
        self._since_eval += len(chunk)
        self._cooldown_left = max(0, self._cooldown_left - len(chunk))
        if len(self.buf) < self.win or self._since_eval < self.hop:
            return False
        self._since_eval = 0
        if self._cooldown_left > 0:
            return False
        sim, rms = self.score(self.buf)
        if rms >= self.min_rms and sim >= self.threshold:
            self._cooldown_left = self.cooldown
            log(logging.DEBUG, "splash_detected", similarity=round(sim, 3), rms=round(rms, 4))
            return True
        return False
