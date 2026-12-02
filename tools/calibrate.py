"""Trim the splash from a clip, build the fingerprint, and score all clips in clips/.

Edit SPLASH_START/END (seconds into splash_01) and rerun.
"""
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config_loader import load_config  # noqa: E402
from src.splash_detector import SplashDetector, build_fingerprint  # noqa: E402
from tools.build_fingerprint import read_wav  # noqa: E402

SPLASH_CLIP = ROOT / "clips" / "splash_01.wav"
SPLASH_START, SPLASH_END = 12.65, 13.45


def main() -> None:
    cfg = load_config(str(ROOT / "config.toml"))
    s, sr = read_wav(str(SPLASH_CLIP))
    seg = s[int(SPLASH_START * sr):int(SPLASH_END * sr)]
    fp = build_fingerprint(seg, sr, cfg["audio"]["window_s"])
    out = ROOT / cfg["audio"]["fingerprint_path"]
    out.parent.mkdir(parents=True, exist_ok=True)
    np.save(out, fp)
    print(f"fingerprint saved: {out}")

    for clip in sorted((ROOT / "clips").glob("*.wav")):
        samples, rate = read_wav(str(clip))
        det = SplashDetector(fp, rate, cfg)
        hits, best, best_t, peaks, last = [], -1.0, 0.0, [], -9.0
        step = int(0.05 * rate)
        for i in range(0, len(samples) - step, step):
            if det.feed(samples[i:i + step]):
                hits.append(round(i / rate, 2))
            if len(det.buf) >= det.win:
                sim, rms = det.score(det.buf)
                if rms >= det.min_rms and sim > best:
                    best, best_t = sim, i / rate
                if rms >= det.min_rms and sim > 0.8 and i / rate - last > 0.5:
                    peaks.append((round(i / rate, 2), round(sim, 3), round(rms, 3)))
                    last = i / rate
        print(f"{clip.name}: hits={hits} best_sim={best:.3f} at {best_t:.2f}s")
        print(f"  sim>0.8 (t, sim, rms): {peaks}")


if __name__ == "__main__":
    main()
