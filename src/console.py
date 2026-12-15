"""Plain-English console output for non-technical users.

The detailed key=value log still goes to the log file; this handler turns the handful of events a
person cares about into short sentences. Unmapped WARNING/ERROR events are still shown (raw) so
nothing important is silently hidden.
"""
import logging
import time

from src.logging_setup import log


class FriendlyHandler(logging.Handler):
    """Prints selected log events as readable one-liners with a clock prefix."""

    def __init__(self, stream=None, clock=time.localtime):
        super().__init__(level=logging.DEBUG)
        import sys
        self.stream = stream or sys.stdout
        self._clock = clock
        self._catches = 0

    def emit(self, record: logging.LogRecord) -> None:
        event = getattr(record, "event", None)
        if event is None:
            return
        fields = getattr(record, "fields", {}) or {}
        text = self.translate(event, fields, record.levelno)
        if text is None:
            return
        try:
            stamp = time.strftime("%H:%M:%S", self._clock())
            self.stream.write(f"[{stamp}] {text}\n")
            self.stream.flush()
        except (OSError, ValueError):
            pass  # console closed; the file log still has everything

    def translate(self, event: str, f: dict, levelno: int) -> str | None:
        """Return the sentence for an event, or None to stay quiet."""
        if event == "say":
            return str(f.get("text", ""))
        if event == "session_start":
            self._catches = 0
            return "Fishing started. Keep your character facing the water."
        if event == "cast_sent":
            return "Cast the line."
        if event == "splash_detected":
            return "Splash heard!"
        if event == "interact_sent":
            self._catches += 1
            return f"Reeled in (catch #{self._catches})."
        if event == "bite_timeout":
            return f"No bite heard this time ({f.get('consecutive', '?')} in a row)."
        if event == "too_many_timeouts_stopping":
            return ("Stopped: no bites heard several times in a row. Close this window and run "
                    "'1-Test-Detection' to check that the program can hear your game.")
        if event == "wow_not_available_stopping":
            return "Stopped: can't find the World of Warcraft window."
        if event == "session_cap_reached":
            return "Stopped: the session time limit was reached."
        if event == "session_end":
            return (f"Fishing stopped. Casts: {f.get('casts', 0)}, catches: {f.get('catches', 0)}, "
                    f"missed bites: {f.get('timeouts', 0)}.")
        if event == "distraction_pause":
            return f"Short pause ({f.get('seconds', '?')} s), like a real player."
        if event == "break_start":
            return f"Taking a break for {f.get('minutes', '?')} minutes."
        if event == "manual_cast_detected":
            return "You cast by hand - waiting for the bite."
        if event == "audio_start":
            return f"Listening to: {f.get('device', '?')}"
        if event == "audio_device_not_found":
            return (f"Audio device '{f.get('wanted', '')}' not found; using the Windows default instead. "
                    f"Set [audio] device in config.toml if that's the wrong one.")
        if event == "controller_crashed":
            return f"Something went wrong and fishing stopped ({f.get('error', '?')}). See logs/wowfishing.log."
        if levelno >= logging.WARNING:
            return f"{event} " + " ".join(f"{k}={v}" for k, v in f.items())
        return None


def say(text: str) -> None:
    """Show a message to the user (console) and record it in the log file."""
    log(logging.INFO, "say", text=text)
