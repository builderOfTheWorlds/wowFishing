"""Occasional sidestep to break out-of-sync casting (e.g. an addon re-applying a lure every 10 min).

Safety: the nudge only fires when there is fresh evidence the loop is really fishing (a catch was
confirmed by the splash audio), and it defers whenever the user looks to be playing by hand.
"""
import logging
import random

from src.logging_setup import log, TRACE

_DEFAULTS = {
    "enabled": False,
    "every_catches": [8, 15],   # confirmed catches between nudges (random in range)
    "left_key": "q",            # strafe-left binding
    "right_key": "e",           # strafe-right binding
    "hold_s": [0.10, 0.25],     # how long the strafe key is held
    "user_idle_s": 3.0,         # defer if WoW is focused and the user touched keyboard/mouse this recently
}


class Nudger:
    def __init__(self, cfg: dict, sender, guard, rng: random.Random | None = None):
        self.n = {**_DEFAULTS, **cfg.get("nudge", {})}
        self.sender = sender
        self.guard = guard
        self.rng = rng or random.Random()
        self._catches_left = self._pick_interval()
        self._go_left = self.rng.random() < 0.5  # alternate afterwards so net drift stays ~zero
        self.nudges = 0
        self.deferred = 0

    @property
    def enabled(self) -> bool:
        return bool(self.n["enabled"])

    def _pick_interval(self) -> int:
        lo, hi = self.n["every_catches"]
        return self.rng.randint(lo, hi)

    def note_catch(self) -> None:
        """Call once per catch confirmed by the splash detector (and answered with interact)."""
        if self.enabled:
            self._catches_left -= 1
            log(TRACE, "nudge_counter", catches_left=self._catches_left)

    def maybe_nudge(self) -> bool:
        """Sidestep if one is due and it is safe. Returns True if a nudge was sent.

        A deferred nudge stays due and is retried after the next catch.
        """
        if not self.enabled or self._catches_left > 0:
            return False
        reason = self._block_reason()
        if reason:
            self.deferred += 1
            log(logging.DEBUG, "nudge_deferred", reason=reason, deferred=self.deferred)
            return False
        key = self.n["left_key"] if self._go_left else self.n["right_key"]
        lo, hi = self.n["hold_s"]
        hold = self.rng.uniform(lo, hi)
        try:
            self.sender.hold(key, hold)
        except Exception as exc:  # a failed nudge must never take the fishing loop down
            log(logging.ERROR, "nudge_failed", key=key, error=repr(exc))
            return False
        self._go_left = not self._go_left
        self._catches_left = self._pick_interval()
        self.nudges += 1
        log(logging.INFO, "nudge_sent", key=key, hold_s=round(hold, 3), nudges=self.nudges)
        return True

    def _block_reason(self) -> str | None:
        g = self.guard
        if not g.can_send():
            return "wow_not_available"
        if g.any_key_down([self.n["left_key"], self.n["right_key"]]):
            return "move_key_held"
        # Background mode with WoW unfocused: the user's input goes to another window, so it is no signal.
        if g.is_wow_foreground() and g.user_recently_active(
                self.n["user_idle_s"], getattr(self.sender, "last_send_tick", None)):
            return "user_active_in_wow"
        return None
