"""Build the Windows release zip: PyInstaller exe + config + fingerprint + friend-facing README.

Usage (from the project root, using the project .venv):
    .venv\\Scripts\\python.exe tools/build_release.py [--skip-tests] [--keep-build]

Output: dist/wowFishing-v<version>-windows.zip and a .sha256 file next to it.
"""
import argparse
import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.version import __version__  # noqa: E402

BUILD, DIST, RELEASE = ROOT / "build", ROOT / "dist", ROOT / "release"
APP = "wowFishing"
EXCLUDES = ["scipy", "pytest", "tkinter", "matplotlib", "pandas", "IPython"]  # not used at runtime


def step(msg: str) -> None:
    print(f"[build] {msg}", flush=True)


def run(cmd: list[str]) -> None:
    step(" ".join(str(c) for c in cmd))
    subprocess.run(cmd, cwd=ROOT, check=True)


def crlf(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\n", "\r\n")


def build_exe() -> Path:
    """Run PyInstaller (onedir: far fewer antivirus false positives than onefile) and return its output dir."""
    for d in (BUILD, DIST / APP):
        shutil.rmtree(d, ignore_errors=True)
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--console",
           "--name", APP, "--distpath", str(BUILD / "pyi_dist"), "--workpath", str(BUILD / "pyi_work"),
           "--specpath", str(BUILD)]
    for mod in EXCLUDES:
        cmd += ["--exclude-module", mod]
    run(cmd + [str(ROOT / "main.py")])
    return BUILD / "pyi_dist" / APP


def assemble(app_dir: Path) -> Path:
    """Lay out the folder the friend will see: launchers + README + config next to the exe."""
    out = BUILD / "stage" / APP
    shutil.rmtree(out.parent, ignore_errors=True)
    shutil.copytree(app_dir, out)
    shutil.copy2(ROOT / "config.toml", out / "config.toml")
    shutil.copy2(ROOT / "LICENSE", out / "LICENSE")  # GPL: license text must accompany the binary
    (out / "data").mkdir()
    shutil.copy2(ROOT / "data" / "splash_fingerprint.npy", out / "data" / "splash_fingerprint.npy")
    (out / "config.local.toml").write_text(
        crlf((RELEASE / "config.local.toml.template").read_text(encoding="utf-8")), encoding="utf-8", newline="")
    for bat in ("1-Test-Detection.bat", "2-Start-Fishing.bat"):
        (out / bat).write_text(crlf((RELEASE / bat).read_text(encoding="utf-8")), encoding="ascii", newline="")
    readme = (RELEASE / "README.txt").read_text(encoding="utf-8").replace("{version}", __version__)
    (out / "README.txt").write_text(crlf(readme), encoding="utf-8", newline="")
    return out


def make_zip(stage: Path) -> Path:
    DIST.mkdir(exist_ok=True)
    zip_path = DIST / f"{APP}-v{__version__}-windows.zip"
    zip_path.unlink(missing_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for f in sorted(stage.rglob("*")):
            if f.is_file():
                zf.write(f, f.relative_to(stage.parent).as_posix())
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    zip_path.with_name(zip_path.name + ".sha256").write_text(f"{digest}  {zip_path.name}\n", encoding="ascii")
    return zip_path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-tests", action="store_true")
    ap.add_argument("--keep-build", action="store_true", help="keep build/ (staging folder) for inspection")
    args = ap.parse_args()

    if not args.skip_tests:
        run([sys.executable, "-m", "pytest", "-q"])
    stage = assemble(build_exe())
    zip_path = make_zip(stage)
    if not args.keep_build:
        shutil.rmtree(BUILD / "pyi_work", ignore_errors=True)
    size_mb = zip_path.stat().st_size / 1e6
    step(f"done: {zip_path} ({size_mb:.1f} MB); staging folder: {stage}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
