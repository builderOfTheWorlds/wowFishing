"""List loud/short events (per 0.25s window) in a clip in clips/. Usage: python tools/events.py <name-substring>"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.build_fingerprint import read_wav  # noqa: E402

key = sys.argv[1] if len(sys.argv) > 1 else ""
thresh = float(sys.argv[2]) if len(sys.argv) > 2 else 0.015
for clip in sorted((ROOT / "clips").glob("*.wav")):
    if key not in clip.name:
        continue
    s, sr = read_wav(str(clip))
    w = int(0.25 * sr)
    print(clip.name)
    for i in range(0, len(s) - w, w):
        seg = s[i:i + w]
        rms = np.sqrt(np.mean(seg ** 2))
        if rms > thresh:
            sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2
            fr = np.fft.rfftfreq(len(seg), 1 / sr)
            print(f"  t={i / sr:5.2f} rms={rms:.3f} centroid={(fr * sp).sum() / sp.sum():6.0f}Hz")
