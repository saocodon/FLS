"""Current timer/counter runtime rows from immutable observation snapshots."""
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TimerRow:
    name: str
    start_or_register: str
    elapsed_or_current: str
    output: str


@dataclass(frozen=True, slots=True)
class CounterRow:
    name: str
    current: str
    complete: str


class TimerCounterModel:
    def __init__(self):
        self.timers: tuple[TimerRow, ...] = ()
        self.counters: tuple[CounterRow, ...] = ()

    def update(self, timer_states, counter_states):
        self.timers = tuple(TimerRow(name,
            "idle" if started is None else f"{started} ms",
            f"{current} ms / raw", "ON" if output else "OFF")
            for name, started, current, output in timer_states)
        self.counters = tuple(CounterRow(name, "—" if current is None else str(current),
                                          "DONE" if done else "not done")
                              for name, current, done in counter_states)
