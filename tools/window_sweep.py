"""Sweep detector window length: leave-one-out margin and detection latency (hit time - splash start)."""
import copy
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config_loader import load_config  # noqa: E402
from src.splash_detector import SplashDetector  # noqa: E402
from tools.calibrate_events import EVENTS, average, event_profile, load_clips  # noqa: E402

cfg0 = load_config(str(ROOT / "config.toml"))
clips = load_clips()
for w in (0.25, 0.3, 0.4, 0.5, 0.7, 1.0):
    cfg = copy.deepcopy(cfg0)
    cfg["audio"]["window_s"] = w
    cfg["audio"]["similarity_threshold"] = 0.0  # we inspect raw sims instead
    profs = [event_profile(clips, n, t, w) for n, t in EVENTS]
    held, noise, lat = [], [], []
    for k, (name, t) in enumerate(EVENTS):
        fp = average([p for j, p in enumerate(profs) if j != k])
        for cname, (s, sr) in clips.items():
            det = SplashDetector(fp, sr, cfg)
            step = int(0.05 * sr)
            trace = []
            for i in range(0, len(s) - step, step):
                det.feed(s[i:i + step])
                if len(det.buf) >= det.win:
                    sim, rms = det.score(det.buf)
                    if rms >= cfg["audio"]["min_rms"]:
                        trace.append(((i + step) / sr, sim))  # time the window ENDS (= detection time)
            others = [e for n2, e in EVENTS if n2 == cname]
            if cname == name:
                near = [(te, sm) for te, sm in trace if t <= te <= t + 2.0]
                held.append(max(sm for _, sm in near))
                for thr in (0.85,):
                    first = next((te for te, sm in near if sm >= thr), None)
                    lat.append(None if first is None else round(first - t, 2))
            # noise = anything not within [event-0.5, event+2.5] of ANY labelled event in that clip
            noise += [sm for te, sm in trace if not any(e - 0.5 <= te <= e + 2.5 for e in others)]
    print(f"window={w:4.2f}s held-out min={min(held):.3f} noise max={max(noise):.3f} "
          f"latency@0.85={lat}")
