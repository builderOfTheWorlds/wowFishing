# WoW Fishing Utility - Implementation Plan

## Goal
Background Windows utility: cast (key `4`) -> listen for the bobber-splash sound -> after a small random delay press interact (`ctrl+i`) -> randomized pause -> cast again. Toggle on/off with a global hotkey.

## Risks / Caveats (decided up front)
- Automating fishing is against Blizzard's ToS even with the new interact binding; account action is possible. Randomization lowers pattern risk but does not remove it. Long unattended sessions (hours, no breaks) are a stronger signal than key timing, so session limits/breaks are built in.
- Key injection only reaches the FOCUSED window. The game must be foreground while the tool runs. This conflicts with "working on the same PC" - see open questions.
- Loopback audio captures everything the PC plays (music, Teams, browser). Detection must be specific to the splash sound, not just "loud".

## Stack
- Python in project `.venv` (pin versions in requirements.txt).
- Audio capture: WASAPI loopback of default output (`pyaudiowpatch` or `soundcard`). Later option: per-process loopback for WoW only.
- Detection: numpy/scipy (band-pass + spectral fingerprint / normalized cross-correlation against a recorded splash clip).
- Input: `SendInput` with scancodes via ctypes (or `pydirectinput`); plain virtual-key events are often ignored by WoW. Modifier hold for ctrl+i with randomized hold times.
- Global toggle/panic hotkeys: `keyboard` or `pynput` listener.
- Config: `config.toml` (keys, delay ranges, thresholds, window title, limits).
- Logging: structured (key=value) per CLAUDE.md; TRACE/DEBUG/INFO levels; optional Loki push.

## Layout (per CLAUDE.md)
```
main.py                  orchestration only (load config, start controller, hotkeys)
config.toml
src/
  config_loader.py
  audio_listener.py      loopback capture -> chunk stream
  splash_detector.py     chunks -> "bite" events (fingerprint + threshold + cooldown)
  input_sender.py        SendInput press/hold of key and key combos
  humanizer.py           random delay / jitter / break generators
  window_guard.py        confirm WoW is foreground before sending keys
  fishing_controller.py  state machine
  hotkeys.py             global enable/disable/panic
tools/
  record_splash.py       capture sample clips for calibration
  calibrate_detector.py  test fingerprint/threshold against clips, print hit/miss
tests/                   pytest, mocks for audio/input
docs/                    one md per function/class
README.md
```

## State Machine
IDLE -> CASTING (send `4`) -> WAITING (listen; timeout ~25-30s) -> BITE (detected) -> REACT_DELAY (random) -> INTERACT (send ctrl+i) -> LOOT_PAUSE (random) -> CASTING ...
- WAITING timeout with no bite: recast (counts as a miss, logged).
- Ignore audio for a short window after cast and after interact (own cast/loot sounds).
- Abort to IDLE if WoW loses focus, panic hotkey pressed, or N consecutive timeouts (e.g. out of bait, wrong spot, disconnect).

## Humanization
- All delays drawn from clipped log-normal or gaussian distributions (not uniform), values configurable:
  - bite -> interact: ~0.35-1.4s (median ~0.7s), occasional slow outlier 1.5-2.5s
  - interact -> next cast: ~1.2-3.5s
  - key hold duration: ~40-140ms, random per press
- Rare "distraction" pauses (5-45s) every ~20-60 casts.
- Scheduled breaks (e.g. 3-10 min after 30-90 min), plus hard session cap with auto-stop.
- Occasional missed bite (deliberately react late/not at all, ~1-3%) so success rate is not 100%.
- No fixed seed; jitter the cast-to-first-listen timing too.

## Milestones
1. Scaffold: venv, requirements, config loader, logging, README, main.py skeleton.
2. Audio: loopback capture + `record_splash.py`; collect 10-20 clips of the splash in WoW, plus noise clips (music, ambient, other apps).
3. Detector: build fingerprint, tune threshold with `calibrate_detector.py` until zero false positives on noise clips and >95% hit on splash clips. Unit tests on recorded WAV fixtures.
4. Input: scancode sender, verify in WoW (cast with `4`, interact with ctrl+i) with a manual test command.
5. Controller: state machine with injected audio/input/clock (testable with fakes), humanizer, window guard.
6. Hotkeys + dry-run mode (logs what it would press, no input) for safe testing.
7. Live test at a fishing spot, short sessions; tune delays and timeout; log stats (casts, catches, misses, runtime).
8. Docs (docs/*.md per class), README, tests >= 80% on logic.

## Testing
- pytest; mock audio stream and SendInput; fake clock for the state machine.
- Detector tested on recorded WAVs (splash vs. noise).
- Humanizer tested for bounds and distribution spread (not constant).

## Open Questions
1. Same PC while working? Game must be foreground to receive keys. Options: second monitor with WoW kept focused and you only use mouse-free tasks, a separate PC/VM, or accept that this works only when you're not typing elsewhere.
2. Is WoW audio going to the default output device, and can the PC stay unmuted? (Loopback needs actual sound playing; headphones are fine, muted is not.)
3. Does interact also loot, or is auto-loot on? Does the cast key `4` also need bait/lure reapplication?
4. Keep detection to default-output loopback for v1 (recommended), or invest in WoW-only per-process capture?
