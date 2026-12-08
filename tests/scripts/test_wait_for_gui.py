"""scripts/wait_for_gui.py: bounded wait for the GUI health endpoint."""
from __future__ import annotations

import wait_for_gui


class _Clock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


def test_returns_true_once_endpoint_answers():
    clock = _Clock()
    answers = iter([False, False, True])
    ok = wait_for_gui.wait(
        "http://example.invalid/health", 60, 3,
        probe_fn=lambda _u: next(answers), sleep=clock.sleep, now=clock.now,
    )
    assert ok is True
    assert clock.t == 6


def test_gives_up_after_bounded_time():
    clock = _Clock()
    ok = wait_for_gui.wait(
        "http://example.invalid/health", 10, 3,
        probe_fn=lambda _u: False, sleep=clock.sleep, now=clock.now,
    )
    assert ok is False
    assert 10 <= clock.t < 10 + 3


def test_probe_false_when_nothing_listens():
    assert wait_for_gui.probe("http://127.0.0.1:9/health", timeout=0.5) is False
