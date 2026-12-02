"""Run the real SplashDetector (config.toml settings) over every clip in clips/ and print hit times."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.config_loader import load_config  # noqa: E402
from src.splash_detector import SplashDetector  # noqa: E402
from tools.build_fingerprint import read_wav  # noqa: E402

cfg = load_config(str(ROOT / "config.toml"))
fp = np.load(ROOT / cfg["audio"]["fingerprint_path"])
print(f"threshold={cfg['audio']['similarity_threshold']} window={cfg['audio']['window_s']}s")
for clip in sorted((ROOT / "clips").glob("*.wav")):
    s, sr = read_wav(str(clip))
    det = SplashDetector(fp, sr, cfg)
    step = int(0.05 * sr)
    hits = [round((i + step) / sr, 2) for i in range(0, len(s) - step, step) if det.feed(s[i:i + step])]
    print(f"{clip.name}: hits at {hits}")
