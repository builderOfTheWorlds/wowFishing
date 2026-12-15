# build_release (tools/build_release.py)

## Overview
Builds the zip a non-technical user downloads: a PyInstaller exe (no Python needed), the default
`config.toml`, the splash fingerprint, a `config.local.toml` of friend-safe overrides, two double-click
launchers and a plain-language `README.txt`. Source files for the shipped extras live in `release/`.

## Signature
`python tools/build_release.py [--skip-tests] [--keep-build]`

## Parameters
- `--skip-tests` (optional, default off): don't run pytest before building.
- `--keep-build` (optional, default off): keep `build/pyi_work` (PyInstaller scratch).

## Return Value
Exit code 0 on success. Writes `dist/wowFishing-v<version>-windows.zip` and `dist/...zip.sha256`.
The staging folder (what the zip contains) stays in `build/stage/wowFishing/` for inspection.
`build/` and `dist/` are git-ignored.

## Dependencies
`requirements-dev.txt` (pyinstaller, pinned) installed in the project `.venv`; version comes from `src/version.py`.
Excludes unused heavy modules (scipy, matplotlib, ...) from the exe.

## Usage Examples
```
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe tools/build_release.py
.venv\Scripts\python.exe tools/build_release.py --skip-tests --keep-build
```
Smoke test a build the way a friend would: unzip somewhere else and run
`wowFishing.exe --test-mode` and `wowFishing.exe --dry-run` from a different working directory.

## Release checklist
1. Bump `src/version.py`, run tests, build.
2. Smoke test the unzipped build (above).
3. Tag `vX.Y.Z`, create a GitHub release, attach the zip and the `.sha256` file.

## Design notes
- `onedir`, not `onefile`: one-file exes unpack to temp on every start and trigger more antivirus false positives.
- The exe `chdir`s to its own folder at startup (`main.py`, `FROZEN`), so `config.toml`, `data/` and `logs/` are found
  however it is launched.
- `config.local.toml` is the user-edit file: it is merged over `config.toml` by `src/config_loader.py`.
- The exe is unsigned; Windows SmartScreen shows a one-time warning.

## Error Handling
PyInstaller or pytest failure aborts the build (non-zero exit via `subprocess.run(check=True)`).

## Changelog
- v1.0.0 (2026-12-14): initial release builder.
