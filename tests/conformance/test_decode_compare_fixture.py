"""Manual-derived decoder, BCD comparison, and COMPB flag witnesses."""
import json
from pathlib import Path
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class DecodeCompareFixtureTests(unittest.TestCase):
    def test_decode_and_compare_manual_fixture_matrix(self):
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-decode-and-compare-4-7-15-16-32.json").read_text(encoding="utf-8"))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                result = compile_source(case["source"])
                self.assertTrue(result.valid, result.diagnostics)
                profile = case.get("profile", "A")
                memory = MemoryStore(memory_profile(profile).areas)
                for area, byte, value, width in case.get("seed", []):
                    memory.write(Address(area, byte), value, width)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory, profile_name=profile)
                for bit in case.get("inputs", []):
                    session.set_input(Address("X", 0, bit), True)
                if "runtime_error" in case:
                    with self.assertRaisesRegex(ValueError, case["runtime_error"]):
                        session.run()
                    continue
                session.run()
                for check in case["expected"]:
                    if check[0] == "Y":
                        _, byte, bit, expected = check
                        observed = memory.read_bit(Address("Y", byte, bit))
                    elif len(check) == 5:
                        _, byte, width, expected, mask = check
                        observed = memory.read(Address("R", byte), width) & mask
                    else:
                        _, byte, width, expected = check
                        observed = memory.read(Address("R", byte), width)
                    expected_value = int(expected, 16) if isinstance(expected, str) else expected
                    self.assertEqual(observed, expected_value)


if __name__ == "__main__":
    unittest.main()
