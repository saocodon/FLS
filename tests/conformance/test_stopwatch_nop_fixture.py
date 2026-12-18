"""Manual-derived stopwatch timing and active NOP witnesses."""
import json
from pathlib import Path
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class StopwatchNopFixtureTests(unittest.TestCase):
    def test_stopwatch_and_nop_manual_fixture_matrix(self):
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-stopwatch-nop-54-70-221-222.json").read_text(encoding="utf-8"))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                result = compile_source(case["source"])
                if case.get("compile_invalid"):
                    self.assertFalse(result.valid)
                    continue
                if "diagnostic" in case:
                    self.assertIn(case["diagnostic"], {item.code for item in result.diagnostics})
                    continue
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                for area, byte, value, width in case.get("seed", []):
                    memory.write(Address(area, byte), value, width)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                input_rows = case["inputs_by_cycle"]
                cycles = input_rows * case.get("repeat", 1)
                ys, d0_values = [], []
                for bits in cycles:
                    for bit in range(2):
                        session.set_input(Address("X", 0, bit), bit in bits)
                    session.run()
                    ys.append(memory.read_bit(Address("Y", 0, 0)))
                    d0_values.append(memory.read(Address("D", 0), 4))
                expected_y = case.get("expected_y")
                if expected_y is not None:
                    if not isinstance(expected_y, list):
                        self.assertEqual(ys[-1], expected_y)
                    else:
                        self.assertEqual(ys, expected_y)
                expected_d0 = case.get("expected_d0")
                if expected_d0 is not None:
                    if not isinstance(expected_d0, list):
                        self.assertEqual(d0_values[-1], expected_d0)
                    else:
                        self.assertEqual(d0_values, expected_d0)
                for area, byte, width, expected in case.get("expected_memory", []):
                    self.assertEqual(memory.read(Address(area, byte), width), expected)


if __name__ == "__main__":
    unittest.main()
