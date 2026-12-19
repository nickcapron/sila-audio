"""Swing direction, and muted/soloed-out tracks keeping their place."""
from __future__ import annotations

import pytest

from sila.engine import clock as clock_module
from sila.engine.clock import PlaybackClock
from sila.engine.sequencer import Sequencer
from sila.models.project import ProjectModel, TrackModel
from sila.models.step import Step, TrigCondition


class _FakeTime:
    """Stands in for the time module: sleeping moves the clock, nothing waits."""

    def __init__(self) -> None:
        self.now = 0.0

    def perf_counter(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class _SilentAudio:
    stream_died = False
    healthy = True


def _tick_times(monkeypatch, swing: float, count: int) -> list[float]:
    """When each tick fires, in steps (0.1 s per 16th)."""
    fake = _FakeTime()
    monkeypatch.setattr(clock_module, "time", fake)
    seq = Sequencer(ProjectModel(swing=swing))
    clock = PlaybackClock(seq, {}, _SilentAudio())
    clock._interval = 0.1
    clock._running = True
    times: list[float] = []

    def tick():
        times.append(fake.now / 0.1)
        if len(times) == count:
            clock._running = False
        return []

    seq.tick = tick
    clock._run()
    return times


@pytest.mark.parametrize("swing, expected", [
    (0.0, [0, 1, 2, 3, 4, 5]),
    (0.5, [0, 1.25, 2, 3.25, 4, 5.25]),
    (1.0, [0, 1.5, 2, 3.5, 4, 5.5]),
])
def test_swing_plays_off_beats_late(monkeypatch, swing, expected):
    assert _tick_times(monkeypatch, swing, 6) == pytest.approx(expected)


def _project(*tracks: TrackModel) -> Sequencer:
    return Sequencer(ProjectModel(tracks=list(tracks)))


def _track(name: str, steps: int = 4, **step_args) -> TrackModel:
    return TrackModel(name=name, step_count=steps,
                      steps=[Step(active=True, **step_args) for _ in range(steps)])


def _steps(events) -> dict[str, int]:
    return {e.track_id: e.step_index for e in events}


def test_muted_track_comes_back_in_time():
    a, b = _track("a"), _track("b")
    seq = _project(a, b)
    seq.tick()
    a.muted = True
    for _ in range(2):
        assert a.id not in _steps(seq.tick())
    a.muted = False
    assert _steps(seq.tick()) == {a.id: 3, b.id: 3}


def test_soloed_out_track_comes_back_in_time():
    a, b = _track("a"), _track("b")
    seq = _project(a, b)
    seq.tick()
    b.solo = True
    for _ in range(2):
        assert a.id not in _steps(seq.tick())
    b.solo = False
    assert _steps(seq.tick()) == {a.id: 3, b.id: 3}


def test_loops_are_counted_while_muted():
    a = _track("a", steps=2, trig_condition=TrigCondition.ONE_IN_2)
    seq = _project(a)
    a.muted = True
    for _ in range(2):          # loop 1 passes in silence
        seq.tick()
    a.muted = False
    assert [len(seq.tick()) for _ in range(4)] == [0, 0, 1, 1]
