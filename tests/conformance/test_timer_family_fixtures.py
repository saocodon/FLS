"""Manual-derived runtime witnesses for Chapter 4 timers."""
import json
from pathlib import Path
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession
from fls.instructions.timers import execute_variable_timer


class TimerFamilyFixtureTests(unittest.TestCase):
    def test_timer_family_manual_fixture_matrix(self):
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-timer-family-3-24-77.json").read_text(encoding="utf-8"))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                if case.get("runtime_check"):
                    memory = MemoryStore(memory_profile(case["profile"]).areas)
                    if case["runtime_check"] == "timer-count-boundary":
                        self.assertFalse(execute_variable_timer(
                            case["timer_number"], memory, case["profile"], 0, False, {}))
                        with self.assertRaisesRegex(ValueError, "exceeds Memory-A timer count"):
                            execute_variable_timer(
                                case["rejected_timer_number"], memory, case["profile"],
                                0, False, {})
                    else:
                        with self.assertRaisesRegex(ValueError, "exceeds Memory-A timer count"):
                            execute_variable_timer(
                                case["timer_number"], memory, case["profile"], 0, False, {})
                    continue
                if case.get("duplicate_timer"):
                    source = ("SUB 1\nRD X0.0\nSUB 24\n1\n16\nWRT Y0.0\n"
                              "RD X0.1\nSUB 24\n1\n16\nWRT Y0.1\nSUB 2\nSUB 64")
                    result = compile_source(source)
                    self.assertFalse(result.valid)
                    continue
                if case["sub_id"] == 3:
                    result = compile_source(case["source"])
                    self.assertTrue(result.valid, result.diagnostics)
                    memory = MemoryStore(memory_profile().areas)
                    memory.write(Address(case["seed_area"], case["seed_address"]),
                                 case["seed_value"], case["seed_width"])
                    session = RuntimeSession(cycle_ms=case["cycle_ms"], memory=memory)
                    session.load(result.program, memory)
                    session.set_input(Address("X", 0, 0), True)
                    observed = []
                    for _ in range(case["cycles"]):
                        session.run()
                        observed.append(memory.read_bit(Address("Y", 0, 0)))
                    self.assertEqual(observed, case["expected_outputs"])
                    continue
                source = (f"SUB 1\nRD X0.0\nSUB {case['sub_id']}\n" +
                          "\n".join(map(str, case["args"])) +
                          "\nWRT Y0.0\nSUB 2\nSUB 64")
                result = compile_source(source)
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                sequence = case.get("input_sequence", [1] * case.get("cycles", 1))
                observed = []
                for value in sequence:
                    session.set_input(Address("X", 0, 0), bool(value))
                    session.run()
                    observed.append(memory.read_bit(Address("Y", 0, 0)))
                self.assertEqual(observed, case.get("expected_outputs", [case.get("expected_output")]))


if __name__ == "__main__":
    unittest.main()
