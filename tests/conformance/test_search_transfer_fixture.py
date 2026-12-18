"""Manual-derived table search and indexed transfer witnesses."""
import json
from pathlib import Path
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class SearchTransferFixtureTests(unittest.TestCase):
    def test_table_search_transfer_manual_fixture_matrix(self):
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-search-transfer-17-18-34-35.json").read_text(encoding="utf-8"))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                result = compile_source(case["source"])
                self.assertTrue(result.valid, result.diagnostics)
                profile = case.get("profile", "A")
                memory = MemoryStore(memory_profile(profile).areas)
                for seed in case.get("seed", []):
                    area, byte, value, *widths = seed
                    if isinstance(value, str):
                        data = bytes.fromhex(value)
                        memory.write_bytes(Address(area, byte), data)
                    else:
                        memory.write(Address(area, byte), value, widths[0] if widths else 1)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory, profile_name=profile)
                if "input_variants" in case:
                    for variant_index, bits in enumerate(case["input_variants"]):
                        memory = MemoryStore(memory_profile(profile).areas)
                        for seed in case.get("seed", []):
                            area, byte, value, *widths = seed
                            if isinstance(value, str):
                                memory.write_bytes(Address(area, byte), bytes.fromhex(value))
                            else:
                                memory.write(Address(area, byte), value, widths[0] if widths else 1)
                        session = RuntimeSession(memory=memory)
                        session.load(result.program, memory, profile_name=profile)
                        for bit in range(4):
                            session.set_input(Address("X", 0, bit), bit in bits)
                        session.run()
                        for area, byte, width, expected in case["expected_variants"][variant_index]:
                            self.assertEqual(memory.read(Address(area, byte), width), expected)
                    continue
                for bit in case.get("inputs", []):
                    session.set_input(Address("X", 0, bit), True)
                if case.get("runtime_error"):
                    with self.assertRaises(ValueError):
                        session.run()
                    for area, byte, width, expected in case["preserve"]:
                        self.assertEqual(memory.read(Address(area, byte), width), expected)
                    continue
                session.run()
                for check in case["expected"]:
                    if check[0] == "Y":
                        _, byte, bit, expected = check
                        observed = memory.read_bit(Address("Y", byte, bit))
                    else:
                        _, byte, width, expected = check
                        if isinstance(expected, str):
                            observed = memory.snapshot_bytes("R", byte, width)
                            expected = bytes.fromhex(expected)
                        else:
                            observed = memory.read(Address("R", byte), width)
                    self.assertEqual(observed, expected)


if __name__ == "__main__":
    unittest.main()
