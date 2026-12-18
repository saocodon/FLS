"""Compile the runnable, manual-derived group examples shipped with the app."""
import unittest
from pathlib import Path

from fls.compiler.validator import compile_source


ROOT = Path(__file__).resolve().parents[2]


class ExampleProgramTests(unittest.TestCase):
    def test_all_group_examples_compile_without_diagnostics(self):
        for filename in ("timers.mnemonic", "counters.mnemonic",
                         "data_operations.mnemonic", "control_flow.mnemonic"):
            with self.subTest(example=filename):
                source = (ROOT / "examples" / filename).read_text(encoding="utf-8")
                result = compile_source(source)
                self.assertTrue(result.valid, result.diagnostics)
                self.assertTrue(result.program.instructions)

    def test_data_operations_example_covers_requested_instruction_families(self):
        source = (ROOT / "examples" / "data_operations.mnemonic").read_text(encoding="utf-8")
        for sub_id in (233, 200, 62, 313, 319, 26):
            with self.subTest(sub_id=sub_id):
                self.assertIn(f"SUB {sub_id}\n", source)
        self.assertIn("D100", source)
        self.assertIn("R52", source)


if __name__ == "__main__":
    unittest.main()
