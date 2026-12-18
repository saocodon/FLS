import unittest
from types import SimpleNamespace

from fls.application import observed_scan_period_ms


class StatusDisplayTests(unittest.TestCase):
    def test_scan_period_uses_virtual_time_per_completed_scan(self):
        self.assertEqual(observed_scan_period_ms(SimpleNamespace(cycle=10, virtual_time_ms=80)), 8)
        self.assertEqual(observed_scan_period_ms(SimpleNamespace(cycle=10, virtual_time_ms=40)), 4)
        self.assertEqual(observed_scan_period_ms(SimpleNamespace(cycle=0, virtual_time_ms=0)), 8)


if __name__ == "__main__":
    unittest.main()
