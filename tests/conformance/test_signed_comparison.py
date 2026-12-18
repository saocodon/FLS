"""Signed compare and inclusive range per manual sections 4.7.1–4.7.7."""
import unittest
import json
from pathlib import Path
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class SignedComparisonTests(unittest.TestCase):
    def test_independent_signed_comparison_200_to_220_manual_fixture_matrix(self):
        # FANUC B-64513EN/01 §§4.7.1-4.7.7 specify the signed comparisons;
        # the range comparison includes both endpoints and permits reversed bounds.
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-signed-comparisons.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-SIGNED-COMPARE-200-220")
        self.assertEqual(len(fixture["cases"]), 60)
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, set(range(200, 221)))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                parameters = "\n".join(str(value) for value in case["arguments"])
                source = (f"SUB 1\nRD X0.0\nSUB {case['sub_id']}\n{parameters}\n"
                          "WRT Y0.0\nSUB 2\nSUB 64")
                result = compile_source(source)
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address("X", 0, 0), True)
                session.run()
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), case["expected"])

    def test_all_widths_and_relations(self):
        for base, a, b, expected in ((200, -3, -3, 1), (203, -3, 3, 1),
                                     (206, 3, -3, 1), (209, -3, 3, 1),
                                     (212, 3, 3, 1), (215, 3, 3, 1)):
            for offset in range(3):
                with self.subTest(sub=base + offset):
                    source = f'SUB 1\nRD X0.0\nSUB {base+offset}\n{a}\n{b}\nWRT Y0.0\nSUB 2\nSUB 64'
                    result = compile_source(source)
                    self.assertTrue(result.valid, result.diagnostics)
                    memory = MemoryStore(memory_profile().areas)
                    session = RuntimeSession(memory=memory)
                    session.load(result.program, memory)
                    session.set_input(Address('X', 0, 0), True)
                    session.run()
                    self.assertEqual(memory.read_bit(Address('Y', 0, 0)), expected)
                    session.set_input(Address('X', 0, 0), False)
                    session.run()
                    self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)

    def test_range_accepts_reversed_limits_and_both_endpoints(self):
        for sub in (218, 219, 220):
            for value, expected in ((-2, 1), (3, 1), (4, 0)):
                result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\n3\n-2\n{value}\nWRT Y0.0\nSUB 2\nSUB 64')
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address('X', 0, 0), True)
                session.run()
                self.assertEqual(memory.read_bit(Address('Y', 0, 0)), expected)
