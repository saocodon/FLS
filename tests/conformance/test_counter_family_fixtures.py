"""Manual-derived counter state and edge-transition witnesses."""
import json
from pathlib import Path
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession
from fls.instructions.counters import execute_counter


class CounterFamilyFixtureTests(unittest.TestCase):
    def test_counter_family_manual_fixture_matrix(self):
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-counter-family-5-55-56-223.json").read_text(encoding="utf-8"))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                if case.get("runtime_check"):
                    memory = MemoryStore(memory_profile(case["profile"]).areas)
                    counter_number = case["counter_number"]
                    if case["runtime_check"] == "counter-count-boundary":
                        self.assertFalse(execute_counter(
                            "CTR", (counter_number, 0), memory, case["profile"],
                            "binary", (False, False, False), False, {}))
                        with self.assertRaisesRegex(ValueError, "number or CNO/UPD/RST"):
                            execute_counter(
                                "CTR", (case["rejected_counter_number"], 0), memory,
                                case["profile"], "binary", (False, False, False), False, {})
                    else:
                        with self.assertRaisesRegex(ValueError, "number or CNO/UPD/RST"):
                            execute_counter(
                                "CTR", (counter_number, 0), memory, case["profile"],
                                "binary", (False, False, False), False, {})
                    continue
                result = compile_source(case["source"])
                self.assertTrue(result.valid, result.diagnostics)
                profile = case.get("profile", "D")
                memory = MemoryStore(memory_profile(profile).areas)
                for area, byte, value, width in case.get("seed", []):
                    memory.write(Address(area, byte), value, width)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory, profile_name=profile)
                if case.get("runtime_error"):
                    for bit in case.get("inputs", []):
                        session.set_input(Address("X", 0, bit), True)
                    before = memory.snapshot_bytes("D", 0, 4)
                    with self.assertRaisesRegex(ValueError, case["runtime_error"]):
                        session.run()
                    self.assertEqual(memory.snapshot_bytes("D", 0, 4), before)
                    self.assertFalse(memory.read_bit(Address("Y", 0, 1)))
                    continue
                for input_bits, checks in zip(case["inputs_by_cycle"], case["checks_by_cycle"]):
                    for bit in range(4):
                        session.set_input(Address("X", 0, bit), bit in input_bits)
                    session.run()
                    for area, byte, width, expected in checks:
                        address = Address(area, byte)
                        observed = (memory.read_bit(Address(area, byte, 0)) if area == "Y"
                                    else memory.read(address, width))
                        self.assertEqual(observed, expected)


if __name__ == "__main__":
    unittest.main()
