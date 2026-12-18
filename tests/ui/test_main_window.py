"""Main-window guards that do not require constructing the nested Qt window class."""
import unittest
from pathlib import Path

from fls.application import (can_simulate_loaded_source, explain_missing_cnc_options,
                             required_cnc_fixture_options)


class MainWindowStateTests(unittest.TestCase):
    def test_simulate_requires_an_unchanged_loaded_source(self):
        loaded = "SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64"
        self.assertTrue(can_simulate_loaded_source(loaded, loaded, True))
        self.assertFalse(can_simulate_loaded_source(loaded + "\n; draft", loaded, True))
        self.assertFalse(can_simulate_loaded_source(loaded, loaded, False))
        self.assertFalse(can_simulate_loaded_source(loaded, None, True))

    def test_hien_cnc_requirements_are_named_and_explained_before_load(self):
        source = "SUB 41\nWRT 1\nSUB 51\nWINDR ...\nSUB 64"
        required = required_cnc_fixture_options(source)
        self.assertEqual(required, frozenset({"display", "window"}))
        guidance = explain_missing_cnc_options(required)
        self.assertIn("SUB 41 DISPB", guidance)
        self.assertIn("SUB 51/52", guidance)
        self.assertIn("CNC giả lập", guidance)
        self.assertIn("không kết nối máy CNC thật", guidance)

    def test_simple_ladder_does_not_require_cnc_fixture(self):
        self.assertEqual(required_cnc_fixture_options("SUB 1\nRD X0.0\nSUB 64"), frozenset())

    def test_actual_hien_file_requires_display_and_window_capabilities(self):
        source = (Path(__file__).resolve().parents[2] / "HIEN.txt").read_bytes().decode("utf-8-sig")
        self.assertEqual(required_cnc_fixture_options(source), frozenset({"display", "window"}))


if __name__ == "__main__":
    unittest.main()
