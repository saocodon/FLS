"""Manual-derived call, label, and case-control flow witnesses."""
import json
from pathlib import Path
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession, SimulationConfig


class ControlFlowCallFixtureTests(unittest.TestCase):
    def test_control_flow_call_manual_fixture_matrix(self):
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-control-flow-call-65-76.json").read_text(encoding="utf-8"))
        represented = set()
        for case in fixture["cases"]:
            represented.update(case["sub_ids"])
            with self.subTest(case=case["id"]):
                source = case.get("source")
                if "generated_cm_count" in case:
                    cm_rows = "".join("SUB 75\nP1\n" for _ in range(case["generated_cm_count"]))
                    source = ("SUB 1\nRD X0.0\nSUB 74\nD0\n" + cm_rows +
                              "SUB 76\nSUB 2\nSUB 71\nP1\nSUB 72\nSUB 64")
                result = compile_source(source)
                if case["case_kind"] == "error":
                    self.assertIn(case["diagnostic"], {item.code for item in result.diagnostics})
                    continue
                self.assertTrue(result.valid, result.diagnostics)
                if case.get("compile_only"):
                    continue
                memory = MemoryStore(memory_profile().areas)
                for area, byte, value, width in case.get("seed", []):
                    memory.write(Address(area, byte), value, width)
                session = RuntimeSession(memory=memory,
                    config=SimulationConfig(**case["scheduler"]) if case.get("scheduler") else None)
                session.load(result.program, memory)
                for bit in case.get("inputs", []):
                    session.set_input(Address("X", 0, bit), True)
                if case.get("outputs_by_cycle"):
                    for cycle, expected_outputs in enumerate(case["outputs_by_cycle"]):
                        session.run(1)
                        self.assertEqual([memory.read_bit(Address("Y", 0, bit))
                                          for bit in range(len(expected_outputs))],
                                         [bool(value) for value in expected_outputs])
                        self.assertEqual(session.level3_pc, case["level3_pc_by_cycle"][cycle])
                    continue
                session.run()
                for area, byte, bit, expected in case["expected"]:
                    self.assertEqual(memory.read_bit(Address(area, byte, bit)), bool(expected))
        self.assertTrue({48, 65, 66, 68, 69, 71, 72, 73, 74, 75, 76} <= represented)


if __name__ == "__main__":
    unittest.main()
