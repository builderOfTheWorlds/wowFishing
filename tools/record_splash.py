"""Record N seconds of default-output audio to a WAV, for building/calibrating the fingerprint.

Usage: python tools/record_splash.py --seconds 40 --out clips/splash_01.wav
Cast in WoW while it records; keep other audio quiet for splash clips.
"""
import argparse
import sys
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.audio_listener import AudioListener  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    listener = AudioListener()
    listener.start()
    chunks = []
    end = time.monotonic() + args.seconds
    print(f"Recording {args.seconds}s from default output...")
    try:
        while time.monotonic() < end:
            c = listener.read(0.2)
            if c is not None:
                chunks.append(c)
    finally:
        listener.stop()
    data = np.concatenate(chunks)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(args.out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(listener.sample_rate)
        w.writeframes((np.clip(data, -1, 1) * 32767).astype(np.int16).tobytes())
    print(f"Saved {args.out} ({len(data) / listener.sample_rate:.1f}s, peak={np.abs(data).max():.3f})")


if __name__ == "__main__":
    main()
