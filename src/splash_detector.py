"""Detect the bobber splash by comparing band-energy profiles to a recorded fingerprint."""
import logging
from collections import deque

import numpy as np

from src.logging_setup import log, TRACE

N_BANDS = 48
F_MIN, F_MAX = 100.0, 12000.0
FRAME_S = 0.1                  # frame length for the background-relative transient check
TRANSIENT_BAND = (1000.0, 8000.0)
MIN_BG_FRAMES = 10             # need at least 1 s of history before the window to judge a transient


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
        # Background-relative transient gate (0 dB disables). Similarity alone is not selective when
        # ambient noise resembles the fingerprint, so also require a sustained rise over the background.
        self.min_snr_db = float(a.get("min_snr_db", 0.0))
        self.snr_floor_db = float(a.get("snr_floor_db", 3.0))
        self.sustain_frames = max(1, round(float(a.get("snr_sustain_s", 0.6)) / FRAME_S))
        self.frame = int(FRAME_S * sample_rate)
        self.win_frames = max(1, round(a["window_s"] / FRAME_S))
        bg_frames = max(MIN_BG_FRAMES, round(float(a.get("background_s", 3.0)) / FRAME_S))
        freqs = np.fft.rfftfreq(self.frame, 1.0 / sample_rate)
        self._band = (freqs >= TRANSIENT_BAND[0]) & (freqs <= TRANSIENT_BAND[1])
        self._hann = np.hanning(self.frame)
        self._frames: deque = deque(maxlen=self.win_frames + bg_frames)
        self.last_score: tuple[float, float] = (0.0, 0.0)  # (similarity, rms) of the latest evaluated window
        self.reset()

    def reset(self) -> None:
        self.buf = np.zeros(0, dtype=np.float32)
        self._since_eval = 0
        self._cooldown_left = 0
        self._pending = np.zeros(0, dtype=np.float32)
        # self._frames (rolling background history) is kept: ambient does not change when we recast.

    def _push_frames(self, chunk: np.ndarray) -> None:
        """Accumulate 0.1 s band-energy frames (1-8 kHz) used as the rolling background."""
        self._pending = np.concatenate([self._pending, chunk])
        while len(self._pending) >= self.frame:
            seg, self._pending = self._pending[:self.frame], self._pending[self.frame:]
            spec = np.abs(np.fft.rfft(seg * self._hann)) ** 2
            self._frames.append(float(spec[self._band].sum()))

    def transient(self) -> tuple[bool, float, int]:
        """(passes, peak_db, sustained_frames): is the last window a sustained rise over the background?"""
        if self.min_snr_db <= 0:
            return True, 0.0, 0
        frames = np.array(self._frames)
        if len(frames) < self.win_frames + MIN_BG_FRAMES:
            return False, 0.0, 0
        window, bg = frames[-self.win_frames:], np.median(frames[:-self.win_frames])
        ratio_db = 10 * np.log10((window + 1e-12) / (bg + 1e-12))
        peak, sustained = float(ratio_db.max()), int((ratio_db >= self.snr_floor_db).sum())
        return peak >= self.min_snr_db and sustained >= self.sustain_frames, peak, sustained

    def score(self, window: np.ndarray) -> tuple[float, float]:
        rms = float(np.sqrt(np.mean(window ** 2)))
        return float(np.dot(band_profile(window, self.sr), self.fp)), rms

    def feed(self, chunk: np.ndarray) -> bool:
        """Feed a mono chunk; True when a splash is detected."""
        self._push_frames(chunk)
        self.buf = np.concatenate([self.buf, chunk])[-self.win:]
        self._since_eval += len(chunk)
        self._cooldown_left = max(0, self._cooldown_left - len(chunk))
        if len(self.buf) < self.win or self._since_eval < self.hop:
            return False
        self._since_eval = 0
        if self._cooldown_left > 0:
            return False
        sim, rms = self.score(self.buf)
        self.last_score = (sim, rms)
        if rms >= self.min_rms and sim >= self.threshold:
            ok, peak_db, sustained = self.transient()
            if not ok:
                log(TRACE, "splash_rejected_no_transient", similarity=round(sim, 3), rms=round(rms, 4),
                    peak_db=round(peak_db, 1), sustained=sustained)
                return False
            self._cooldown_left = self.cooldown
            log(logging.DEBUG, "splash_detected", similarity=round(sim, 3), rms=round(rms, 4),
                peak_db=round(peak_db, 1), sustained=sustained)
            return True
        return False
