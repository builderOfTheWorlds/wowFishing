"""State machine: cast -> wait for splash -> humanized delay -> interact -> repeat."""
import logging
import threading
import time

from src.logging_setup import log, TRACE

_MANUAL = object()  # _wait_for_bite result: the user recast by hand, so the bite timer must restart
_MANUAL_DEBOUNCE_S = 1.0  # collapse key auto-repeat / duplicate hook callbacks into one recast
_OWN_CAST_ECHO_S = 0.5    # foreground SendInput is seen by keyboard hooks; ignore it shortly after our own cast


class FishingController:
    def __init__(self, cfg, listener, detector, sender, guard, humanizer, clock=time.monotonic, nudger=None):
        self.cfg = cfg
        self.nudger = nudger
        self.listener = listener
        self.detector = detector
        self.sender = sender
        self.guard = guard
        self.h = humanizer
        self.clock = clock
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._start_lock = threading.Lock()
        self._manual = threading.Event()
        self._last_manual = float("-inf")
        self._own_cast_until = float("-inf")
        self.stats = {"casts": 0, "catches": 0, "timeouts": 0, "skipped": 0, "manual_casts": 0}

    # --- lifecycle -------------------------------------------------
    def start(self) -> None:
        with self._start_lock:  # check-and-start must be atomic, or concurrent starts spawn two loops
            if self.running:
                log(logging.DEBUG, "start_ignored_already_running")
                return
            self._stop.clear()
            self._thread = threading.Thread(target=self._run, daemon=True, name="fishing")
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def notify_manual_cast(self) -> bool:
        """The user cast the line by hand: restart the bite timer instead of casting again over it.

        Returns True if accepted. Ignored when not running, while our own cast is being sent
        (foreground SendInput is visible to the keyboard hook), and for duplicates within 1 s.
        """
        now = self.clock()
        if not self.running:
            log(logging.DEBUG, "manual_cast_ignored", reason="not_running")
            return False
        if now < self._own_cast_until:
            log(logging.DEBUG, "manual_cast_ignored", reason="own_cast_echo")
            return False
        if now - self._last_manual < _MANUAL_DEBOUNCE_S:
            log(logging.DEBUG, "manual_cast_ignored", reason="duplicate")
            return False
        self._last_manual = now
        self._manual.set()
        log(logging.INFO, "manual_cast_detected")
        return True

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _sleep(self, seconds: float, wake_on_manual: bool = False) -> bool:
        """Interruptible sleep. Returns False if stop requested, or (wake_on_manual) a manual cast arrived."""
        if not wake_on_manual:
            return not self._stop.wait(seconds)
        deadline = self.clock() + seconds
        while True:
            if self._stop.is_set() or self._manual.is_set():
                return False
            remaining = deadline - self.clock()
            if remaining <= 0:
                return True
            self._stop.wait(min(0.1, remaining))

    # --- loop -------------------------------------------------------
    def _run(self) -> None:
        keys, lim = self.cfg["keys"], self.cfg["limits"]
        started = self.clock()
        self.h.schedule_next_break(started)
        consecutive_timeouts = 0
        log(logging.INFO, "session_start")
        try:
            # The toggle hotkey (ctrl+alt+f) is usually still held; a cast sent now would arrive as ctrl+alt+4.
            waited = 0.0
            while self.guard.modifiers_down() and waited < 10 and not self._stop.is_set():
                self._stop.wait(0.05)
                waited += 0.05
            log(logging.DEBUG, "modifiers_released", waited_s=round(waited, 2))
            self._sleep(self.h.rng.uniform(1.0, 2.5))
            while not self._stop.is_set():
                if self.clock() - started > lim["max_session_hours"] * 3600:
                    log(logging.INFO, "session_cap_reached"); break
                if not self.guard.can_send():
                    log(logging.WARNING, "wow_not_available_stopping"); break

                if self._manual.is_set():  # user already cast by hand; adopt it rather than recasting over it
                    log(logging.INFO, "manual_cast_adopted")
                    self.stats["manual_casts"] += 1
                else:
                    self._own_cast_until = float("inf")
                    try:
                        self.sender.tap(keys["cast"])
                    finally:
                        self._own_cast_until = self.clock() + _OWN_CAST_ECHO_S
                    log(logging.DEBUG, "cast_sent", key=keys["cast"], foreground=self.guard.foreground_title())
                    self.stats["casts"] += 1

                bite = self._await_bite()
                caught = False
                if bite is None:  # stopped
                    break
                if bite:
                    consecutive_timeouts = 0
                    if self.h.should_skip_bite():
                        self.stats["skipped"] += 1
                        log(logging.DEBUG, "bite_skipped_deliberately")
                    else:
                        react = self.h.reaction()
                        if not self._sleep(react): break
                        if not self.guard.can_send():
                            log(logging.WARNING, "wow_not_available_stopping"); break
                        self.sender.tap(keys["interact"])
                        log(logging.DEBUG, "interact_sent", key=keys["interact"], reaction_s=round(react, 2))
                        self.stats["catches"] += 1
                        caught = True
                        if self.nudger:
                            self.nudger.note_catch()
                else:
                    self.stats["timeouts"] += 1
                    consecutive_timeouts += 1
                    log(logging.WARNING, "bite_timeout", consecutive=consecutive_timeouts)
                    if consecutive_timeouts >= lim["max_consecutive_timeouts"]:
                        log(logging.ERROR, "too_many_timeouts_stopping"); break

                if not self._idle_after_catch(): break
                # Sidestep only between casts (movement would cancel a live channel), only after a confirmed
                # catch, and never over a cast the user just made by hand.
                if caught and self.nudger and not self._manual.is_set():
                    self.nudger.maybe_nudge()
                    self.stats["nudges"] = self.nudger.nudges
        except Exception as exc:
            log(logging.ERROR, "controller_crashed", error=repr(exc), stats=self.stats)
        finally:
            log(logging.INFO, "session_end", **self.stats)

    def _idle_after_catch(self) -> bool:
        """Recast delay, distraction pause, break. False = stop requested.

        A manual cast cuts the idle short (returns True); the main loop then adopts that cast.
        """
        if not self._sleep(self.h.recast_delay(), wake_on_manual=True):
            return not self._stop.is_set()
        pause = self.h.distraction_pause()
        if pause:
            log(logging.INFO, "distraction_pause", seconds=round(pause, 1))
            if not self._sleep(pause, wake_on_manual=True):
                return not self._stop.is_set()
        brk = self.h.break_due(self.clock())
        if brk:
            log(logging.INFO, "break_start", minutes=round(brk / 60, 1))
            if not self._sleep(brk, wake_on_manual=True):
                return not self._stop.is_set()
        return True

    def _await_bite(self):
        """Post-cast ignore window, then wait for the bite. A manual recast restarts both.

        True = bite, False = timeout, None = stop requested.
        """
        while True:
            self._manual.clear()
            self.listener.drain()
            self.detector.reset()
            if not self._sleep(self.h.post_cast_ignore(), wake_on_manual=True):
                if self._stop.is_set():
                    return None
                log(logging.INFO, "bite_timer_reset", reason="manual_cast", phase="post_cast_ignore")
                self.stats["manual_casts"] += 1
                continue
            result = self._wait_for_bite()
            if result is _MANUAL:
                log(logging.INFO, "bite_timer_reset", reason="manual_cast", phase="waiting")
                self.stats["manual_casts"] += 1
                continue
            return result

    def _wait_for_bite(self):
        """True = bite, False = timeout, None = stop requested, _MANUAL = user recast by hand."""
        deadline = self.clock() + self.cfg["timing"]["bite_timeout_s"]
        while self.clock() < deadline:
            if self._stop.is_set():
                return None
            if self._manual.is_set():
                return _MANUAL
            chunk = self.listener.read(timeout=0.2)
            if chunk is not None and self.detector.feed(chunk):
                return True
        return False
