# Nudger (`src/nudge.py`)

## Overview
Every N confirmed catches, sidestep briefly (alternating left/right, so no net drift). Purpose: an addon that
re-applies a lure every ~10 min collides with our casts and leaves the loop out of sync; moving the character
resets any half-finished cast/lure state before the next cast.

Safe-by-default for forgotten-running sessions: it only fires with fresh proof of fishing and defers whenever
the user looks to be playing by hand. A deferred nudge stays due and is retried after the next catch.

## Signature
```python
class Nudger:
    def __init__(self, cfg: dict, sender, guard, rng: random.Random | None = None)
    def note_catch(self) -> None            # call per confirmed catch
    def maybe_nudge(self) -> bool           # True if a strafe was sent
```

## Parameters (`[nudge]` in config.toml; missing section = disabled)
- `enabled` (bool, default false in code, true in shipped config)
- `every_catches` ([lo, hi], default [8, 15]) confirmed catches between nudges
- `left_key` / `right_key` (plain keys, default q / e) must match in-game strafe bindings
- `hold_s` ([lo, hi], default [0.10, 0.25]) strafe hold time
- `user_idle_s` (float, default 3.0) defer window after user keyboard/mouse input while WoW is focused

## Safeguards
1. Counter advances only on catches detected by the splash audio (no bites = no nudge). The controller
   additionally stops after `max_consecutive_timeouts`.
2. Called only between casts, never when `_manual` is set (movement would cancel a live channel / the user's own cast).
3. Deferred when: WoW not available; a strafe key is physically held; WoW is focused and the user was active in
   the last `user_idle_s` (our own SendInput is excluded via `sender.last_send_tick`).
4. Sender errors are logged (`nudge_failed`) and never crash the loop; the key is always released.

## Dependencies
`WindowGuard.can_send / any_key_down / is_wow_foreground / user_recently_active`, `InputSender.hold`.

## Usage
```
run.bat --dry-run --log-level DEBUG     # logs dry_run_press combo='q' instead of moving
```
Set `enabled = false` under `[nudge]` to turn it off. Logs: `nudge_sent`, `nudge_deferred reason=...`.

## Error Handling
`nudge_failed` (ERROR) on sender exceptions; the nudge stays due.

## Changelog
- v1.0.0 (2026-12-09): initial version.
