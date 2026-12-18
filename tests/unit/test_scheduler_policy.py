import unittest

from fls.engine.scheduler import DeterministicScheduler, ExecutionLevel, SchedulerConfig


class DeterministicSchedulerTests(unittest.TestCase):
    def test_level2_slice_quota_and_split_scan_retain_cycle_time(self):
        scheduler = DeterministicScheduler(SchedulerConfig(level2_quota=3))
        scheduler.begin_cycle()
        result = scheduler.consume(ExecutionLevel.LEVEL2, 5)
        self.assertEqual(result.accepted, 3)
        self.assertTrue(result.exhausted)
        self.assertIsNone(result.fault)
        scheduler.finish_level2_slice(scan_complete=False)
        scheduler.begin_level2_scan()
        self.assertEqual(scheduler.consume(ExecutionLevel.LEVEL2, 2).accepted, 2)
        scheduler.finish_level2_slice(scan_complete=True)
        self.assertEqual(scheduler.level2_slices_this_scan, 2)
        self.assertEqual(scheduler.level2_scans_completed, 1)
        scheduler.finish_cycle()
        self.assertEqual(scheduler.virtual_time_ms, 8)

    def test_level3_is_only_available_after_complete_scan_and_has_own_budget(self):
        scheduler = DeterministicScheduler(SchedulerConfig(level3_enabled=True, level3_budget=2))
        scheduler.begin_cycle()
        with self.assertRaises(RuntimeError): scheduler.begin_level3_window(level2_scan_complete=False)
        scheduler.finish_level2_slice(scan_complete=True)
        scheduler.begin_level3_window(level2_scan_complete=True)
        self.assertEqual(scheduler.consume(ExecutionLevel.LEVEL3, 3).accepted, 2)
        scheduler.finish_cycle()

    def test_level3_window_cannot_open_until_level2_scan_completes(self):
        scheduler = DeterministicScheduler(SchedulerConfig(level3_enabled=True))
        scheduler.begin_cycle()
        with self.assertRaises(RuntimeError):
            scheduler.begin_level3_window(level2_scan_complete=True)
        scheduler.finish_level2_slice(scan_complete=True)
        scheduler.begin_level3_window(level2_scan_complete=True)
        with self.assertRaises(RuntimeError):
            scheduler.begin_level2_scan()
        scheduler.finish_cycle()

    def test_watchdog_is_aggregate_across_levels(self):
        scheduler = DeterministicScheduler(SchedulerConfig(watchdog=4))
        scheduler.begin_cycle()
        self.assertEqual(scheduler.consume(ExecutionLevel.LEVEL1, 3).accepted, 3)
        result = scheduler.consume(ExecutionLevel.LEVEL2, 3)
        self.assertEqual(result.accepted, 1)
        self.assertEqual(result.fault, "watchdog")

    def test_invalid_budget_rejected(self):
        for kwargs in ({"cycle_ms": 6}, {"level2_quota": 0}, {"watchdog": 0}):
            with self.assertRaises(ValueError): SchedulerConfig(**kwargs)


if __name__ == "__main__": unittest.main()
