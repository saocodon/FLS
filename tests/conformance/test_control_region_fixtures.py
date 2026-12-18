"""Manual-derived output and structural-error witnesses for COM/JMP regions."""
import json
from pathlib import Path
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class ControlRegionFixtureTests(unittest.TestCase):
    def test_control_region_manual_fixture_matrix(self):
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-control-regions-9-10-29-30.json").read_text(encoding="utf-8"))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                result = compile_source(case["source"])
                if case["case_kind"] == "error":
                    self.assertIn(case["diagnostic"], {item.code for item in result.diagnostics})
                    continue
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                for bit in case["inputs"]:
                    session.set_input(Address("X", 0, bit), True)
                session.run()
                for area, byte, bit, expected in case["expected"]:
                    self.assertEqual(memory.read_bit(Address(area, byte, bit)), bool(expected))


if __name__ == "__main__":
    unittest.main()
