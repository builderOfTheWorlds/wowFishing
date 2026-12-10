"""Score a recorded clip against the saved fingerprint with the rms gate and cooldown disabled.

Usage: python tools/analyze_recording.py clips/newarea_01.wav [sim_floor]
Prints ambient rms percentiles and every cluster of windows with similarity >= sim_floor
(default 0.85) with its peak similarity and rms, so you can see which splashes min_rms would drop.
"""
import copy
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config_loader import load_config  # noqa: E402
from src.splash_detector import SplashDetector  # noqa: E402
from tools.build_fingerprint import read_wav  # noqa: E402


def main() -> None:
    clip = sys.argv[1]
    floor = float(sys.argv[2]) if len(sys.argv) > 2 else 0.85
    cfg = load_config(str(ROOT / "config.toml"))
    fp = np.load(ROOT / cfg["audio"]["fingerprint_path"])
    s, sr = read_wav(clip)

    w = int(0.25 * sr)
    rms = np.array([np.sqrt(np.mean(s[i:i + w] ** 2)) for i in range(0, len(s) - w, w)])
    print("ambient rms percentiles 10/50/90/99:",
          [round(float(np.percentile(rms, p)), 4) for p in (10, 50, 90, 99)])

    raw = copy.deepcopy(cfg)
    raw["audio"]["min_rms"] = 0
    raw["audio"]["cooldown_s"] = 0
    det = SplashDetector(fp, sr, raw)
    step = int(0.05 * sr)
    events, cur = [], None
    for i in range(0, len(s) - step, step):
        det.feed(s[i:i + step])
        if len(det.buf) < det.win:
            continue
        sim, r = det.score(det.buf)
        t = (i + step) / sr
        if sim < floor:
            continue
        if cur is None or t - cur["end"] >= 1.0:
            cur = {"start": t, "end": t, "peak": 0.0, "rms": 0.0}
            events.append(cur)
        cur["end"] = t
        if sim > cur["peak"]:
            cur["peak"], cur["rms"] = sim, r
    gate = cfg["audio"]["min_rms"]
    print(f"{len(events)} events with similarity >= {floor} (min_rms gate = {gate})")
    for e in events:
        flag = "" if e["rms"] >= gate else "  <- DROPPED by min_rms"
        print(f"  t={e['start']:6.1f}s peak_sim={e['peak']:.3f} rms={e['rms']:.4f}{flag}")


if __name__ == "__main__":
    main()
