# wowFishing

## Summary
Windows background utility that automates fishing in World of Warcraft. It listens to the PC's default audio output for the bobber-splash sound, then presses the interact key to catch the fish and the cast key to start the next one, with randomized delays, pauses and breaks. Built for leveling fishing unattended.

Note: automating gameplay can violate the game's Terms of Service and risk the account. Use at your own risk.

## Download (no Python needed)
Get `wowFishing-vX.Y.Z-windows.zip` from the Releases page, unzip it, and follow the `README.txt` inside.
It contains two double-click launchers: `1-Test-Detection.bat` (listens only, presses no keys) and
`2-Start-Fishing.bat`. The exe is unsigned, so Windows SmartScreen will warn once ("More info" > "Run anyway").
Verify the download against the `.sha256` file on the release page if you like.

## Prerequisites (running from source)
- Windows 10/11, WoW running on the same machine (window title `World of Warcraft`, class `waApplication Window`)
- Python 3.11+ (developed on 3.14)
- WoW audio settings: Sound in Background ON; audio plays through the default output device and is not muted
- In-game keybinds: cast on `;`, Interact on `i` (plain keys, no modifiers; see `config.toml`)

## Installation (from source)
```
git clone <repo-url>
cd wowFishing
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```
The splash fingerprint is committed at `data/splash_fingerprint.npy`; no calibration is needed on a new machine unless detection misbehaves (see Calibration).

## Usage
```
run.bat                      (or double-click it)
run.bat --dry-run --log-level DEBUG
```
`run.bat` creates `.venv` and installs `requirements.txt` on first run (and again whenever it changes), then starts `main.py`, passing any arguments through. It is equivalent to `.venv\Scripts\python.exe main.py ...`.
- `ctrl+alt+f`: start/stop the fishing loop (press with WoW running; position your character at the water first)
- Manual recast: while the loop runs, pressing the cast key yourself in WoW restarts the bite timer (the loop won't cast over you;
  if it was idle between catches it adopts your cast). Only counts when WoW is focused. Disable with `detect_manual_cast = false` in `[keys]`.
- `ctrl+alt+q`: stop and exit
- `--dry-run`: log keypresses instead of sending them (use to test detection)
- `--test-mode`: listen only, never press a key. Prints `Splash heard!` for each detected bite, a status line every
  10 s (game sound level, closest match to a splash) and a summary on exit. Use it first on any new machine.
- `--verbose`: raw `key=value` log lines on the console instead of the plain-English output

The console shows short plain-English lines. The full structured log (`cast_sent`, `splash_detected`, `interact_sent`, ...)
always goes to `logs/wowfishing.log`. Machine-specific overrides go in `config.local.toml` (git-ignored, deep-merged over `config.toml`).
The loop stops by itself on session cap, after repeated timeouts, or if the WoW window disappears.
Building the release zip: see `docs/build_release.md`.

Quick key tests (no game loop): `.venv\Scripts\python.exe tools/send_test.py 4 5 bg` (switch windows during the 5s countdown).

## Configuration (`config.toml`)
- `[keys]`: cast / interact keys, the global hotkeys, and `detect_manual_cast`
- `[window]`: exact WoW window title/class and `mode` (`background` posts keys to WoW without focus; `foreground` uses SendInput and needs focus)
- `[audio]`: `device` (name substring of the loopback device WoW plays to; must match WoW's output, which may differ from the Windows default; blank = default), fingerprint path, similarity threshold (0.85), window length, cooldown, and the ambient-noise gate:
  `min_snr_db` (12) / `snr_sustain_s` (0.5) / `snr_floor_db` / `background_s` require the splash to rise at least `min_snr_db` above the
  rolling background (1-8 kHz) and stay elevated for `snr_sustain_s`. This keeps steady ambience (water, wind) and short blips from
  triggering the interact key; set `min_snr_db = 0` to disable. Raise it if you still get early interacts, lower it if real bites are missed.
- `[timing]`: log-normal delay distributions (reaction, recast, key hold, bite timeout)
- `[variability]`: slow reactions, deliberate misses, distraction pauses, scheduled breaks
- `[nudge]`: every 8-15 confirmed catches, sidestep briefly (alternating `left_key`/`right_key`, which must match your in-game strafe bindings) so an addon's periodic lure re-apply can't leave the loop out of sync. It only fires after a catch the audio confirmed, never over a live cast, and is skipped while you are active in WoW or holding a strafe key. `enabled = false` turns it off. See `docs/nudge.md`.
- `[limits]`: max consecutive timeouts, session hours, dry-run

## Troubleshooting detection in a new area
1. Run with `--log-level DEBUG`; each hit logs `similarity`, `rms`, `peak_db`. Hits within ~2.5 s of a cast are false (the bobber is still landing).
2. Record what the detector hears while it runs: `.venv\Scripts\python.exe tools/record_splash.py --seconds 300 --out clips/area.wav`
3. `.venv\Scripts\python.exe tools/analyze_recording.py clips/area.wav` prints ambient rms and every window cluster that matches the fingerprint.
   If most windows already match (ambient resembles the fingerprint), similarity alone cannot tell a bite apart; rely on the `min_snr_db` gate.

## Calibration (only if detection is off on a new machine)
1. Record a clip with several splashes and one of ambience: `.venv\Scripts\python.exe tools/record_splash.py --seconds 60 --out clips/<name>.wav`
2. Add the splash start times to `EVENTS` in `tools/calibrate_events.py`, run it (leave-one-out scores are printed, fingerprint is rewritten), then `tools/check_hits.py` to confirm one hit per splash and none in ambience.

## Project Structure
```
run.bat                  one-step launcher (venv + deps + main.py)
main.py                  entry point: wiring + global hotkeys
config.toml              all settings
src/audio_listener.py    WASAPI loopback capture
src/splash_detector.py   fingerprint matching of the splash sound
src/fishing_controller.py  cast -> wait -> interact state machine
src/humanizer.py         randomized delays/pauses/breaks
src/nudge.py             safe periodic sidestep (see docs/nudge.md)
src/input_sender.py      SendInput (foreground) and PostMessage (background) key sending
src/window_guard.py      finds/validates the WoW window
src/console.py           plain-English console output (log handler + say())
src/listen_test.py       --test-mode loop (detect and report, no keys)
src/preflight.py         startup checklist text
src/version.py           release version
release/                 files shipped in the zip (launchers, friend README, config.local.toml template)
tools/                   recording, calibration, key tests, build_release.py
data/splash_fingerprint.npy  trained splash fingerprint
tests/                   pytest suite (run: .venv\Scripts\python.exe -m pytest)
.claude/prompts/         implementation plan
```
`clips/` (calibration audio) and `logs/` are git-ignored.

## License
GPL-3.0-or-later. See `LICENSE`. Source: https://github.com/builderOfTheWorlds/wowFishing
