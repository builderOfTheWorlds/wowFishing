"""Randomized timing: log-normal delays, rare pauses, breaks."""
import math
import random


class Humanizer:
    def __init__(self, cfg: dict, rng: random.Random | None = None):
        self.t = cfg["timing"]
        self.v = cfg["variability"]
        self.rng = rng or random.Random()
        self._casts_until_distraction = self._pick_distraction_interval()
        self._next_break_at = None  # monotonic seconds, set by start_session

    def _lognormal(self, spec: dict) -> float:
        value = spec["median"] * math.exp(self.rng.gauss(0, spec["sigma"]))
        return min(max(value, spec["min"]), spec["max"])

    def post_cast_ignore(self) -> float:
        return self._lognormal(self.t["post_cast_ignore"])

    def reaction(self) -> float:
        delay = self._lognormal(self.t["reaction"])
        if self.rng.random() < self.v["late_reaction_chance"]:
            delay += self.rng.uniform(1.5, 2.5)
        return delay

    def recast_delay(self) -> float:
        return self._lognormal(self.t["recast_delay"])

    def key_hold_s(self) -> float:
        return self._lognormal(self.t["key_hold_ms"]) / 1000.0

    def should_skip_bite(self) -> bool:
        return self.rng.random() < self.v["skip_bite_chance"]

    def _pick_distraction_interval(self) -> int:
        lo, hi = self.v["distraction_every"]
        return self.rng.randint(lo, hi)

    def distraction_pause(self) -> float | None:
        """Call once per cast; returns seconds to pause or None."""
        self._casts_until_distraction -= 1
        if self._casts_until_distraction > 0:
            return None
        self._casts_until_distraction = self._pick_distraction_interval()
        lo, hi = self.v["distraction_s"]
        return self.rng.uniform(lo, hi)

    def schedule_next_break(self, now: float) -> None:
        lo, hi = self.v["break_every_min"]
        self._next_break_at = now + self.rng.uniform(lo, hi) * 60

    def break_due(self, now: float) -> float | None:
        """Returns break length in seconds if one is due, else None."""
        if self._next_break_at is None or now < self._next_break_at:
            return None
        lo, hi = self.v["break_min"]
        self.schedule_next_break(now)
        return self.rng.uniform(lo, hi) * 60
