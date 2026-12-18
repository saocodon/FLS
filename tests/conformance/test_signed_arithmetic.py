"""Signed arithmetic saturation from B-64513EN/01 sections 4.10.11–13."""
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class SignedArithmeticTests(unittest.TestCase):
    def test_all_signed_arithmetic_width_variants_execute_a_manual_valid_case(self):
        cases = []
        for base, left, right, result in (
                (319, 9, 3, 12), (322, 9, 3, 6), (325, 9, 3, 27),
                (328, 9, 3, 3), (331, 10, 3, 1)):
            cases.extend((base + offset, (left, right, "R10"), result, width)
                         for offset, width in enumerate((1, 2, 4)))
        for base, initial, result in ((334, 9, 10), (337, 9, 8)):
            cases.extend((base + offset, ("R10",), result, width)
                         for offset, width in enumerate((1, 2, 4)))
        for base, initial, result in ((340, -9, 9), (343, -9, 9)):
            cases.extend((base + offset, (initial, "R10"), result, width)
                         for offset, width in enumerate((1, 2, 4)))

        for sub, operands, expected, width in cases:
            with self.subTest(sub=sub):
                params = "\n".join(map(str, operands))
                result = compile_source(
                    f"SUB 1\nRD X0.0\nSUB {sub}\n{params}\nWRT Y0.0\nSUB 2\nSUB 64")
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                if 334 <= sub <= 339:
                    memory.write(Address("R", 10), 9, width, signed=True)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address("X", 0, 0), True)
                session.run()
                self.assertEqual(memory.read(Address("R", 10), width, signed=True), expected)
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), 1)

    def test_normal_and_saturated_results(self):
        for base, a, b, expected in ((319, 9, 3, 12), (322, 9, 3, 6), (325, 9, 3, 27)):
            for offset, width in enumerate((1, 2, 4)):
                with self.subTest(sub=base + offset):
                    result = compile_source(f'SUB 1\nRD X0.0\nSUB {base + offset}\n{a}\n{b}\nR10\nWRT Y0.0\nSUB 2\nSUB 64')
                    self.assertTrue(result.valid, result.diagnostics)
                    memory = MemoryStore(memory_profile().areas)
                    session = RuntimeSession(memory=memory)
                    session.load(result.program, memory)
                    session.set_input(Address('X', 0, 0), True)
                    session.run()
                    self.assertEqual(memory.read(Address('R', 10), width, signed=True), expected)
                    self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)
        result = compile_source('SUB 1\nRD X0.0\nSUB 319\n127\n1\nR10\nWRT Y0.0\nSUB 2\nSUB 64')
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address('R', 10), signed=True), 127)
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)

    def test_division_and_remainder_signs_and_zero(self):
        for sub, a, b, expected, w1 in ((328, -20, 3, -6, 1), (331, -20, 3, -2, 1),
                                         (328, 10, 0, 127, 0), (331, -10, 0, -128, 0),
                                         (328, -128, -1, 127, 0), (331, -128, -1, 0, 1)):
            with self.subTest(sub=sub, a=a, b=b):
                result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\n{a}\n{b}\nR10\nWRT Y0.0\nSUB 2\nSUB 64')
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address('X', 0, 0), True)
                session.run()
                self.assertEqual(memory.read(Address('R', 10), signed=True), expected)
                self.assertEqual(memory.read_bit(Address('Y', 0, 0)), w1)

    def test_absolute_and_negate_saturate_minimum(self):
        for sub in (340, 343):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\n-128\nR10\nWRT Y0.0\nSUB 2\nSUB 64')
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            session.run()
            self.assertEqual(memory.read(Address('R', 10), signed=True), 127)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)

    def test_increment_decrement_in_place_at_limits(self):
        for sub, initial, expected, w1 in ((334, 126, 127, 1), (334, 127, 127, 0),
                                           (337, -127, -128, 1), (337, -128, -128, 0)):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\nR10\nWRT Y0.0\nSUB 2\nSUB 64')
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write(Address('R', 10), initial, signed=True)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            session.run()
            self.assertEqual(memory.read(Address('R', 10), signed=True), expected)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), w1)
