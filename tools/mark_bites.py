"""Record loopback audio while you fish BY HAND, and log a timestamp each time you press the mark hotkey.

Usage:
    .venv/Scripts/python.exe tools/mark_bites.py --seconds 240 --out clips/marked_01
Then fish manually (cast, click the bobber yourself). The moment you SEE or HEAR a fish bite the bobber
(the splash), press ctrl+alt+b. Do not press it for anything else. Outputs:
    clips/marked_01.wav         audio the detector would hear
    clips/marked_01.marks.txt   one number per line = seconds from the start of the wav when you pressed the key
The bot must be stopped first (it would press the cast/interact keys itself).
"""
import argparse
import sys
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import keyboard  # noqa: E402
from src.audio_listener import AudioListener  # noqa: E402

MARK_HOTKEY = "ctrl+alt+b"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=240)
    ap.add_argument("--out", required=True, help="path without extension, e.g. clips/marked_01")
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    listener = AudioListener()
    listener.start()
    marks: list[float] = []
    start = time.monotonic()

    def mark() -> None:
        marks.append(time.monotonic() - start)
        print(f"  mark {len(marks)} at {marks[-1]:.1f}s", flush=True)

    keyboard.add_hotkey(MARK_HOTKEY, mark)
    print(f"Recording {args.seconds:.0f}s. Fish by hand; press {MARK_HOTKEY} at each bobber splash.", flush=True)
    chunks = []
    try:
        while time.monotonic() - start < args.seconds:
            c = listener.read(0.2)
            if c is not None:
                chunks.append(c)
    finally:
        listener.stop()
        keyboard.unhook_all()
    data = np.concatenate(chunks)
    with wave.open(str(out.with_suffix(".wav")), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(listener.sample_rate)
        w.writeframes((np.clip(data, -1, 1) * 32767).astype(np.int16).tobytes())
    out.with_suffix(".marks.txt").write_text("\n".join(f"{m:.2f}" for m in marks) + "\n")
    print(f"Saved {out.with_suffix('.wav')} ({len(data) / listener.sample_rate:.1f}s) and {len(marks)} marks")


if __name__ == "__main__":
    main()
