"""Build the splash fingerprint from a short clip that contains (mostly) just the splash.

Usage: python tools/build_fingerprint.py clips/splash_trim.wav
Then run with --check on other clips: python tools/build_fingerprint.py --check clips/splash_01.wav clips/noise_01.wav
"""
import argparse
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config_loader import load_config  # noqa: E402
from src.splash_detector import SplashDetector, build_fingerprint  # noqa: E402


def read_wav(path):
    with wave.open(path, "rb") as w:
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
        return data.reshape(-1, w.getnchannels()).mean(axis=1), w.getframerate()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--check", action="store_true", help="score clips against saved fingerprint")
    ap.add_argument("--config", default="config.toml")
    args = ap.parse_args()
    cfg = load_config(args.config)
    fp_path = Path(cfg["audio"]["fingerprint_path"])

    if not args.check:
        samples, sr = read_wav(args.clips[0])
        fp = build_fingerprint(samples, sr, cfg["audio"]["window_s"])
        fp_path.parent.mkdir(parents=True, exist_ok=True)
        np.save(fp_path, fp)
        print(f"Saved fingerprint to {fp_path}")
        return

    fp = np.load(fp_path)
    for clip in args.clips:
        samples, sr = read_wav(clip)
        det = SplashDetector(fp, sr, cfg)
        hits, best = [], 0.0
        step = int(0.05 * sr)
        for i in range(0, len(samples) - step, step):
            if det.feed(samples[i:i + step]):
                hits.append(round(i / sr, 1))
            if len(det.buf) >= det.win:
                best = max(best, det.score(det.buf)[0])
        print(f"{clip}: hits at {hits}s, best similarity {best:.3f}")


if __name__ == "__main__":
    main()
