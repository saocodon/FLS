"""Keep intentionally deferred product controls out of the compact UI."""
import json
from pathlib import Path
import re
import unittest

from fls.ui.cnc_fixture_model import DEFAULT_CNC_FIXTURE_JSON


ROOT = Path(__file__).resolve().parents[2]


class DeferredFeaturesUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "src/fls/application.py").read_text(encoding="utf-8")

    def test_toolbar_does_not_expose_deferred_debug_or_project_controls(self):
        labels = re.findall(r'QPushButton\("([^"\n]*)"\)', self.source)
        visible_text = " ".join(labels).casefold()
        forbidden = ("breakpoint", "step instruction", "step-instruction", "trace history",
                     "trace-history", "scenario runner", "scenario-runner", "snapshot")
        for phrase in forbidden:
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, visible_text)
        self.assertNotIn("save_project", self.source.casefold())
        self.assertNotIn("project_save", self.source.casefold())

    def test_cnc_fixture_editor_lists_all_seven_sub_families(self):
        self.assertIn("DEFAULT_CNC_FIXTURE_JSON", self.source)
        fixture = json.loads(DEFAULT_CNC_FIXTURE_JSON)
        family_controls = {
            "display": {41}, "external-input": {42}, "position": {50, 63},
            "window": {51, 52}, "axis-control": {53},
        }
        enabled = {sub_id for option, sub_ids in family_controls.items()
                   if option in fixture["options"] for sub_id in sub_ids}
        self.assertEqual(enabled, {41, 42, 50, 51, 52, 53, 63})
        system_info = next(response for response in fixture["responses"]
                           if response["sub_id"] == 51 and response["function_code"] == 0)
        self.assertEqual(bytes.fromhex(system_info["data_hex"]), b"SIMULATED-0i-F")


if __name__ == "__main__":
    unittest.main()
