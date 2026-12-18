"""Deterministic decoded-instruction work accounting for PMC scan levels.

This policy schedules reproducible simulator work; it does not claim to emulate
controller CPU time. Program counters and input images are owned by RuntimeSession.
"""
from dataclasses import dataclass
from enum import StrEnum


class ExecutionLevel(StrEnum):
    LEVEL1 = "level1"
    LEVEL2 = "level2"
    LEVEL3 = "level3"


@dataclass(frozen=True, slots=True)
class SchedulerConfig:
    cycle_ms: int = 8
    level2_quota: int = 10_000
    level3_budget: int = 1_000
    watchdog: int = 100_000
    level3_enabled: bool = False

    def __post_init__(self):
        if self.cycle_ms not in (4, 8):
            raise ValueError("Chu kỳ nền phải là 4 hoặc 8 ms")
        if min(self.level2_quota, self.level3_budget, self.watchdog) <= 0:
            raise ValueError("Quota và watchdog phải dương")


@dataclass(frozen=True, slots=True)
class WorkAllowance:
    accepted: int
    exhausted: bool
    fault: str | None = None


@dataclass
class DeterministicScheduler:
    """Tracks cycle, slice and watchdog budgets without wall-clock dependence."""

    config: SchedulerConfig = SchedulerConfig()
    virtual_time_ms: int = 0
    cycle_number: int = 0
    instructions_this_cycle: int = 0
    level2_instructions_this_slice: int = 0
    level3_instructions_this_window: int = 0
    level2_slices_this_scan: int = 0
    level2_scans_completed: int = 0
    cycle_active: bool = False
    scan_active: bool = False
    level2_scan_complete_this_cycle: bool = False
    level3_window_active: bool = False

    def consume_one(self, level: ExecutionLevel) -> str | None:
        """Account one executed instruction without allocating a result object.

        Returns ``watchdog`` or ``level2-quota`` when the caller must fault or
        start the next level-2 slice. ``None`` means the work was accounted.
        """
        if not self.cycle_active:
            raise ValueError("A cycle must be active before consuming instructions")
        if self.instructions_this_cycle >= self.config.watchdog:
            return "watchdog"
        if level is ExecutionLevel.LEVEL2:
            if not self.scan_active or self.level3_window_active:
                raise RuntimeError("Level 2 requires an active scan slice")
            if self.level2_instructions_this_slice >= self.config.level2_quota:
                return "level2-quota"
            self.level2_instructions_this_slice += 1
        elif level is ExecutionLevel.LEVEL3:
            if not self.level3_window_active:
                raise RuntimeError("Level 3 requires an eligible active window")
            if self.level3_instructions_this_window >= self.config.level3_budget:
                return "level3-budget"
            self.level3_instructions_this_window += 1
        self.instructions_this_cycle += 1
        return None

    def begin_cycle(self) -> None:
        if self.cycle_active:
            raise RuntimeError("Chu kỳ trước chưa kết thúc")
        self.cycle_active = True
        self.instructions_this_cycle = 0
        self.level2_slices_this_scan = 0
        self.level2_scan_complete_this_cycle = False
        self.level3_window_active = False
        self.begin_level2_scan()

    def begin_level2_scan(self) -> None:
        if not self.cycle_active:
            raise RuntimeError("Chưa bắt đầu chu kỳ")
        if self.level2_scan_complete_this_cycle:
            raise RuntimeError("A completed level-2 scan cannot restart in the same cycle")
        if self.scan_active:
            raise RuntimeError("Scan level 2 trước chưa hoàn tất")
        self.scan_active = True
        self.level2_instructions_this_slice = 0

    def consume(self, level: ExecutionLevel, count: int = 1) -> WorkAllowance:
        if not self.cycle_active or count <= 0:
            raise ValueError("Cần chu kỳ đang chạy và số lệnh dương")
        remaining_watchdog = self.config.watchdog - self.instructions_this_cycle
        if remaining_watchdog <= 0:
            return WorkAllowance(0, True, "watchdog")
        accepted = min(count, remaining_watchdog)
        if level is ExecutionLevel.LEVEL2:
            if not self.scan_active or self.level3_window_active:
                raise RuntimeError("Level 2 cần scan đang mở")
            remaining = self.config.level2_quota - self.level2_instructions_this_slice
            accepted = min(accepted, max(0, remaining))
            self.level2_instructions_this_slice += accepted
        elif level is ExecutionLevel.LEVEL3:
            if not self.level3_window_active:
                raise RuntimeError("Level 3 requires an active window")
            remaining = self.config.level3_budget - self.level3_instructions_this_window
            accepted = min(accepted, max(0, remaining))
            self.level3_instructions_this_window += accepted
        self.instructions_this_cycle += accepted
        exhausted = accepted < count
        fault = "watchdog" if accepted < count and accepted == remaining_watchdog else None
        return WorkAllowance(accepted, exhausted, fault)

    def finish_level2_slice(self, *, scan_complete: bool) -> None:
        if not self.scan_active:
            raise RuntimeError("Không có slice level 2 đang chạy")
        self.scan_active = False
        self.level2_slices_this_scan += 1
        if scan_complete:
            self.level2_scans_completed += 1
            self.level2_scan_complete_this_cycle = True

    def begin_level3_window(self, *, level2_scan_complete: bool) -> None:
        if (not self.config.level3_enabled or not level2_scan_complete
                or not self.level2_scan_complete_this_cycle or self.level3_window_active):
            raise RuntimeError("Level 3 chỉ chạy sau scan level 2 hoàn tất và khi được bật")
        self.level3_instructions_this_window = 0
        self.level3_window_active = True

    def finish_cycle(self) -> None:
        if not self.cycle_active or self.scan_active:
            raise RuntimeError("Chu kỳ chưa sẵn sàng hoàn tất")
        self.level3_window_active = False
        self.cycle_active = False
        self.virtual_time_ms += self.config.cycle_ms
        self.cycle_number += 1

