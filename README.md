# wowFishing

## Summary
Windows background utility that automates fishing in World of Warcraft. It listens to the PC's default audio output for the bobber-splash sound, then presses the interact key to catch the fish and the cast key to start the next one, with randomized delays, pauses and breaks. Built for leveling fishing unattended.

Note: automating gameplay can violate the game's Terms of Service and risk the account. Use at your own risk.

## Prerequisites
- Windows 10/11, WoW running on the same machine (window title `World of Warcraft`, class `waApplication Window`)
- Python 3.11+ (developed on 3.14)
- WoW audio settings: Sound in Background ON; audio plays through the default output device and is not muted
- In-game keybinds: fishing on `4`, Interact on `i` (plain keys, no modifiers; see `config.toml`)

## Installation
```
git clone http://192.168.1.120:3300/gitea_admin/wowFishing.git
cd wowFishing
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```
The splash fingerprint is committed at `data/splash_fingerprint.npy`; no calibration is needed on a new machine unless detection misbehaves (see Calibration).

## Usage
```
.venv\Scripts\python.exe main.py --log-level DEBUG
```
- `ctrl+alt+f`: start/stop the fishing loop (press with WoW running; position your character at the water first)
- `ctrl+alt+q`: stop and exit
- `--dry-run`: log keypresses instead of sending them (use to test detection)

Logs go to the console and `logs/wowfishing.log`. Look for `cast_sent`, `splash_detected`, `interact_sent`. The loop stops by itself on session cap, after repeated timeouts, or if the WoW window disappears.

Quick key tests (no game loop): `.venv\Scripts\python.exe tools/send_test.py 4 5 bg` (switch windows during the 5s countdown).

## Configuration (`config.toml`)
- `[keys]`: cast / interact keys and the global hotkeys
- `[window]`: exact WoW window title/class and `mode` (`background` posts keys to WoW without focus; `foreground` uses SendInput and needs focus)
- `[audio]`: fingerprint path, similarity threshold (0.85), window length, cooldown
- `[timing]`: log-normal delay distributions (reaction, recast, key hold, bite timeout)
- `[variability]`: slow reactions, deliberate misses, distraction pauses, scheduled breaks
- `[limits]`: max consecutive timeouts, session hours, dry-run

## Calibration (only if detection is off on a new machine)
1. Record a clip with several splashes and one of ambience: `.venv\Scripts\python.exe tools/record_splash.py --seconds 60 --out clips/<name>.wav`
2. Add the splash start times to `EVENTS` in `tools/calibrate_events.py`, run it (leave-one-out scores are printed, fingerprint is rewritten), then `tools/check_hits.py` to confirm one hit per splash and none in ambience.

## Project Structure
```
main.py                  entry point: wiring + global hotkeys
config.toml              all settings
src/audio_listener.py    WASAPI loopback capture
src/splash_detector.py   fingerprint matching of the splash sound
src/fishing_controller.py  cast -> wait -> interact state machine
src/humanizer.py         randomized delays/pauses/breaks
src/input_sender.py      SendInput (foreground) and PostMessage (background) key sending
src/window_guard.py      finds/validates the WoW window
tools/                   recording, calibration, key tests
data/splash_fingerprint.npy  trained splash fingerprint
tests/                   pytest suite (run: .venv\Scripts\python.exe -m pytest)
.claude/prompts/         implementation plan
```
`clips/` (calibration audio) and `logs/` are git-ignored.
