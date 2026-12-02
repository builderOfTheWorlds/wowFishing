"""State machine: cast -> wait for splash -> humanized delay -> interact -> repeat."""
import logging
import threading
import time

from src.logging_setup import log, TRACE


class FishingController:
    def __init__(self, cfg, listener, detector, sender, guard, humanizer, clock=time.monotonic):
        self.cfg = cfg
        self.listener = listener
        self.detector = detector
        self.sender = sender
        self.guard = guard
        self.h = humanizer
        self.clock = clock
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.stats = {"casts": 0, "catches": 0, "timeouts": 0, "skipped": 0}

    # --- lifecycle -------------------------------------------------
    def start(self) -> None:
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True, name="fishing")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _sleep(self, seconds: float) -> bool:
        """Interruptible sleep. Returns False if stop requested."""
        return not self._stop.wait(seconds)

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

                self.sender.tap(keys["cast"])
                log(logging.DEBUG, "cast_sent", key=keys["cast"], foreground=self.guard.foreground_title())
                self.stats["casts"] += 1
                self.listener.drain()
                self.detector.reset()
                if not self._sleep(self.h.post_cast_ignore()): break

                bite = self._wait_for_bite()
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
                else:
                    self.stats["timeouts"] += 1
                    consecutive_timeouts += 1
                    log(logging.WARNING, "bite_timeout", consecutive=consecutive_timeouts)
                    if consecutive_timeouts >= lim["max_consecutive_timeouts"]:
                        log(logging.ERROR, "too_many_timeouts_stopping"); break

                if not self._sleep(self.h.recast_delay()): break
                pause = self.h.distraction_pause()
                if pause:
                    log(logging.INFO, "distraction_pause", seconds=round(pause, 1))
                    if not self._sleep(pause): break
                brk = self.h.break_due(self.clock())
                if brk:
                    log(logging.INFO, "break_start", minutes=round(brk / 60, 1))
                    if not self._sleep(brk): break
        except Exception as exc:
            log(logging.ERROR, "controller_crashed", error=repr(exc), stats=self.stats)
        finally:
            log(logging.INFO, "session_end", **self.stats)

    def _wait_for_bite(self):
        """True = bite, False = timeout, None = stop requested."""
        deadline = self.clock() + self.cfg["timing"]["bite_timeout_s"]
        while self.clock() < deadline:
            if self._stop.is_set():
                return None
            chunk = self.listener.read(timeout=0.2)
            if chunk is not None and self.detector.feed(chunk):
                return True
        return False
