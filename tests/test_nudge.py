import random

import pytest

from src.nudge import Nudger


class _Sender:
    last_send_tick = 1234

    def __init__(self):
        self.holds = []

    def hold(self, key, seconds):
        self.holds.append((key, seconds))


class _Guard:
    def __init__(self, can_send=True, key_down=False, foreground=True, active=False):
        self.can, self.key_down, self.fg, self.active = can_send, key_down, foreground, active
        self.own_tick_seen = None

    def can_send(self): return self.can
    def any_key_down(self, keys): return self.key_down
    def is_wow_foreground(self): return self.fg

    def user_recently_active(self, window_s, own_tick=None):
        self.own_tick_seen = own_tick
        return self.active


def _nudger(guard=None, **nudge):
    cfg = {"nudge": {"enabled": True, "every_catches": [3, 3], **nudge}}
    sender = _Sender()
    return Nudger(cfg, sender, guard or _Guard(), random.Random(1)), sender


def _catches(n, nudger):
    for _ in range(n):
        nudger.note_catch()


def test_disabled_never_nudges():
    n, sender = _nudger(enabled=False)
    _catches(50, n)
    assert n.maybe_nudge() is False and sender.holds == []


def test_missing_config_section_means_disabled():
    n = Nudger({}, _Sender(), _Guard())
    _catches(50, n)
    assert n.maybe_nudge() is False


def test_nudges_only_after_enough_confirmed_catches():
    n, sender = _nudger()
    _catches(2, n)
    assert n.maybe_nudge() is False
    _catches(1, n)
    assert n.maybe_nudge() is True and len(sender.holds) == 1
    assert n.maybe_nudge() is False  # counter reset


def test_no_catches_means_no_nudge_even_if_called_repeatedly():
    n, sender = _nudger()
    assert not any(n.maybe_nudge() for _ in range(100)) and sender.holds == []


def test_alternates_left_and_right_with_hold_in_range():
    n, sender = _nudger(left_key="q", right_key="e", hold_s=[0.1, 0.2])
    for _ in range(6):
        _catches(3, n)
        assert n.maybe_nudge()
    keys = [k for k, _ in sender.holds]
    assert all(a != b for a, b in zip(keys, keys[1:]))
    assert set(keys) == {"q", "e"}
    assert all(0.1 <= s <= 0.2 for _, s in sender.holds)


@pytest.mark.parametrize("guard, reason", [
    (_Guard(can_send=False), "wow_not_available"),
    (_Guard(key_down=True), "move_key_held"),
    (_Guard(foreground=True, active=True), "user_active_in_wow"),
])
def test_blocked_nudge_is_deferred_not_lost(guard, reason):
    n, sender = _nudger(guard)
    assert n._block_reason() == reason
    _catches(3, n)
    assert n.maybe_nudge() is False and sender.holds == [] and n.deferred == 1
    guard.can, guard.key_down, guard.active = True, False, False
    assert n.maybe_nudge() is True  # still due once it is safe


def test_user_activity_ignored_when_wow_not_focused():
    n, sender = _nudger(_Guard(foreground=False, active=True))
    _catches(3, n)
    assert n.maybe_nudge() is True


def test_passes_senders_own_tick_to_activity_check():
    guard = _Guard()
    n, _ = _nudger(guard)
    _catches(3, n)
    n.maybe_nudge()
    assert guard.own_tick_seen == 1234


def test_sender_error_does_not_propagate_and_nudge_stays_due():
    n, sender = _nudger()

    def boom(key, seconds):
        raise OSError("PostMessage failed")
    sender.hold = boom
    _catches(3, n)
    assert n.maybe_nudge() is False and n.nudges == 0
    del sender.hold
    assert n.maybe_nudge() is True


# --- controller integration ------------------------------------------------------------------
def test_controller_nudges_after_catch_and_not_after_timeout(cfg, monkeypatch):
    from test_core import _manual_ctl, _wait_until

    ctl, sender = _manual_ctl(cfg, monkeypatch, bite_timeout=0.3, hits=1)
    sender.hold = lambda key, s: sender.taps.append(("hold", key))
    ctl.nudger = Nudger({"nudge": {"enabled": True, "every_catches": [1, 1]}}, sender, _Guard(), random.Random(2))
    ctl.start()
    assert _wait_until(lambda: any(isinstance(t, tuple) for t in sender.taps))
    ctl._thread.join(5)  # then the next cast times out -> session ends (max_consecutive_timeouts = 1)
    holds = [t for t in sender.taps if isinstance(t, tuple)]
    assert len(holds) == 1  # exactly one nudge, after the catch; none after the timeout
    assert sender.taps.index(holds[0]) > sender.taps.index(cfg["keys"]["interact"])
    assert ctl.stats["nudges"] == 1


@pytest.fixture
def cfg():
    from src.config_loader import load_config
    return load_config("config.toml")


# --- sender --------------------------------------------------------------------------------
def test_hold_presses_and_releases_key_for_requested_time_and_stamps_tick(monkeypatch):
    from src.input_sender import InputSender

    class H:
        rng = random.Random(0)
        def key_hold_s(self): return 0.05

    events, sleeps = [], []
    s = InputSender(H(), sleep=sleeps.append)
    monkeypatch.setattr(s, "_key", lambda code, up: events.append((code, up)))
    s.hold("q", 0.2)
    assert events == [(0x10, False), (0x10, True)]
    assert 0.2 in sleeps
    assert isinstance(s.last_send_tick, int)


def test_background_sender_does_not_stamp_tick(monkeypatch):
    from src.input_sender import BackgroundInputSender

    class H:
        rng = random.Random(0)
        def key_hold_s(self): return 0.05

    s = BackgroundInputSender(H(), lambda: 1, sleep=lambda x: None)
    monkeypatch.setattr(s, "_key", lambda code, up: None)
    s.hold("e", 0.1)
    assert s.last_send_tick is None
