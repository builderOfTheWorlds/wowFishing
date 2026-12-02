"""Build the splash fingerprint from labelled events and validate with leave-one-out.

EVENTS are (clip name, start seconds) of a splash; the fingerprint window starts there.
Run with no arguments: python tools/calibrate_events.py
Writes the averaged fingerprint (all events) to the configured fingerprint_path.
Supersedes tools/calibrate.py (single-event version).
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config_loader import load_config  # noqa: E402
from src.splash_detector import SplashDetector, band_profile  # noqa: E402
from tools.build_fingerprint import read_wav  # noqa: E402

EVENTS = [
    ("splash_01.wav", 12.70),
    ("multipleSplashes.wav", 7.10),
    ("multipleSplashes.wav", 26.55),
]
MATCH_TOL_S = 1.5  # similarity peak within this of an event start counts as that event


def load_clips() -> dict:
    return {p.name: read_wav(str(p)) for p in sorted((ROOT / "clips").glob("*.wav"))}


def event_profile(clips, name, start, window_s):
    s, sr = clips[name]
    return band_profile(s[int(start * sr):int((start + window_s) * sr)], sr)


def average(profiles):
    m = np.mean(profiles, axis=0)
    return m / np.linalg.norm(m)


def sim_trace(fp, samples, sr, cfg):
    """List of (window start t, sim, rms) for every hop of the clip."""
    det = SplashDetector(fp, sr, cfg)
    step = int(0.05 * sr)
    out = []
    for i in range(0, len(samples) - step, step):
        det.feed(samples[i:i + step])
        if len(det.buf) >= det.win:
            sim, rms = det.score(det.buf)
            out.append(((i + step - det.win) / sr, sim, rms))
    return out


def evaluate(fp, clips, cfg, events_by_clip, label):
    print(f"--- {label}")
    for name, (s, sr) in clips.items():
        trace = [r for r in sim_trace(fp, s, sr, cfg) if r[2] >= cfg["audio"]["min_rms"]]
        evs = events_by_clip.get(name, [])

        def near(t):
            return any(abs(t - e) <= MATCH_TOL_S for e in evs)

        in_ev = [r[1] for r in trace if near(r[0])]
        out_ev = [r[1] for r in trace if not near(r[0])]
        print(f"  {name}: max sim near events={max(in_ev, default=float('nan')):.3f} "
              f"max sim elsewhere={max(out_ev, default=float('nan')):.3f}")


def main() -> None:
    cfg = load_config(str(ROOT / "config.toml"))
    window_s = cfg["audio"]["window_s"]
    clips = load_clips()
    profs = [event_profile(clips, n, t, window_s) for n, t in EVENTS]

    for k, (name, t) in enumerate(EVENTS):
        fp = average([p for j, p in enumerate(profs) if j != k])
        evaluate(fp, clips, cfg, {name: [t]}, f"leave-out {name}@{t} (window {window_s}s)")

    fp = average(profs)
    out = ROOT / cfg["audio"]["fingerprint_path"]
    out.parent.mkdir(parents=True, exist_ok=True)
    np.save(out, fp)
    print(f"fingerprint saved (all {len(EVENTS)} events): {out}")
    evaluate(fp, clips, cfg, {n: [t for nn, t in EVENTS if nn == n] for n in clips}, "final (in-sample)")


if __name__ == "__main__":
    main()
