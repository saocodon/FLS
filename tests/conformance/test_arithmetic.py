"""Chapter 4.10 arithmetic boundary cases."""
import unittest
import json
from pathlib import Path

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class ArithmeticTests(unittest.TestCase):
    def run_program(self, source, seeds=(), inputs=(2,)):
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        for address, value, width in seeds:
            memory.write(address, value, width)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        for bit in inputs:
            session.set_input(Address('X', 0, bit), True)
        session.run()
        return memory

    def test_bcd_add_and_subtract_error_w1(self):
        for sub, left, right, expected, error in (
            (19, 0x72, 19, 91, 0), (19, 0x90, 20, 55, 1),
            (20, 0x81, 32, 49, 0), (20, 0x12, 20, 55, 1),
        ):
            source = (f'SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nSUB {sub}\n'
                      f'0\nR0\n{right}\nR10\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64')
            memory = self.run_program(source, ((Address('R', 0), left, 1), (Address('R', 10), 0x55, 1)))
            self.assertEqual(memory.read_bcd(Address('R', 10), 1), expected)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), error)

    def test_bcd_mul_and_zero_divisor(self):
        source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nSUB 21\n'
                  '0\nR0\n4\nR10\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64')
        memory = self.run_program(source, ((Address('R', 0), 0x23, 1),))
        self.assertEqual(memory.read_bcd(Address('R', 10), 1), 92)
        self.assertFalse(memory.read_bit(Address('Y', 0, 0)))
        source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nSUB 22\n'
                  '0\nR0\n0\nR10\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64')
        memory = self.run_program(source, ((Address('R', 0), 0x45, 1),))
        self.assertEqual(memory.read(Address('R', 10)), 0)
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))

    def test_multiply_and_divide_binary(self):
        for sub, dividend, rhs, expected in ((38, 6, 4, 24), (39, 24, 4, 6)):
            source = (f'SUB 1\nRD X0.0\nRD.STK X0.1\nSUB {sub}\n1\nR0\n{rhs}\nR10\n'
                      'WRT Y0.0\nPOP\nSUB 2\nSUB 64')
            memory = self.run_program(source, ((Address('R', 0), dividend, 1),), inputs=(1,))
            self.assertEqual(memory.read(Address('R', 10)), expected)
            self.assertFalse(memory.read_bit(Address('Y', 0, 0)))

    def test_binary_division_remainder_and_zero_divisor_retain_destination(self):
        source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nSUB 39\n1\nR0\n4\nR10\n'
                  'WRT Y0.0\nPOP\nSUB 2\nSUB 64')
        memory = self.run_program(source, ((Address('R', 0), 23, 1),), inputs=(1,))
        self.assertEqual(memory.read(Address('R', 10)), 5)
        self.assertEqual(memory.read(Address('Z', 2)), 3)
        source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nSUB 39\n1\nR0\n0\nR10\n'
                  'WRT Y0.0\nPOP\nSUB 2\nSUB 64')
        memory = self.run_program(source, ((Address('R', 0), 23, 1), (Address('R', 10), 77, 1)), inputs=(1,))
        self.assertEqual(memory.read(Address('R', 10)), 77)
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))

    def test_binary_subtraction_and_bcd_division(self):
        source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nSUB 37\n1\nR0\n4\nR10\n'
                  'WRT Y0.0\nPOP\nSUB 2\nSUB 64')
        memory = self.run_program(source, ((Address('R', 0), 15, 1),), inputs=(1,))
        self.assertEqual(memory.read(Address('R', 10)), 11)
        source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nSUB 22\n'
                  '0\nR0\n3\nR10\nWRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64')
        memory = self.run_program(source, ((Address('R', 0), 0x81, 1),))
        self.assertEqual(memory.read_bcd(Address('R', 10), 1), 27)
        self.assertFalse(memory.read_bit(Address('Y', 0, 0)))

    def test_independent_bcd_19_to_22_manual_fixture_matrix(self):
        # FANUC B-64513EN/01 §§4.10.5-4.10.8 define the operations and W1
        # conditions. Expected packed BCD values below come from the fixture's
        # arithmetic derivation, not from the implementation under test.
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-bcd-arithmetic.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-BCD-19-22-ARITHMETIC")
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, {19, 20, 21, 22})
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                operation = case["operation"]
                first = next(case[key] for key in
                             ("augend_bcd", "minuend_bcd", "multiplicand_bcd", "dividend_bcd")
                             if key in case)
                source = ("SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\n"
                          f"SUB {case['sub_id']}\n0\nR0\n{case['constant']}\nR10\n"
                          "WRT Y0.0\nPOP\nPOP\nSUB 2\nSUB 64")
                memory = self.run_program(
                    source,
                    ((Address("R", 0), first, 1),
                     (Address("R", 10), case.get("initial_destination_bcd", 0x55), 1)))
                expected_destination = case.get("expected_bcd", case.get("expected_destination_bcd"))
                self.assertEqual(memory.read(Address("R", 10), 1), expected_destination)
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), case["expected_w1"])

    def test_independent_signed_arithmetic_319_to_345_manual_fixture_matrix(self):
        # FANUC B-64513EN/01 §§4.10.11-4.10.19 define the signed operations,
        # saturation limits, MODS remainder sign, and W1 output polarity.
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-signed-arithmetic.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-SIGNED-319-345-ARITHMETIC")
        self.assertEqual(len({case["sub_id"] for case in fixture["cases"]}), 27)
        self.assertEqual(len(fixture["cases"]), 66)
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                parameters = "\n".join(str(value) for value in case["arguments"])
                source = (f"SUB 1\nRD X0.0\nSUB {case['sub_id']}\n{parameters}\n"
                          "WRT Y0.0\nSUB 2\nSUB 64")
                width = case["width_bytes"]
                seed = []
                if "initial_value" in case:
                    mask = (1 << (8 * width)) - 1
                    seed.append((Address("R", 10), case["initial_value"] & mask, width))
                memory = self.run_program(source, tuple(seed), inputs=(0,))
                self.assertEqual(memory.read(Address("R", 10), width, signed=True),
                                 case["expected_result"])
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), bool(case["expected_w1"]))

    def test_independent_binary_arithmetic_36_to_39_manual_fixture_matrix(self):
        fixture_path = Path(__file__).parents[1] / "fixtures" / "chapter4-binary-arithmetic-36-39.json"
        fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
        self.assertEqual(fixture["fixture_id"], "CH4-BINARY-ARITHMETIC-36-39")
        self.assertEqual({case["sub_id"] for case in fixture["cases"]}, {36, 37, 38, 39})
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                params = "\n".join(map(str, case["args"]))
                source = (f"SUB 1\nRD X0.0\nRD.STK X0.1\nSUB {case['sub_id']}\n"
                          f"{params}\nWRT Y0.0\nPOP\nSUB 2\nSUB 64")
                memory = self.run_program(
                    source,
                    ((Address("R", 0), case["left"], 1),
                     (Address("R", 10), case["initial_output"], 1)),
                    inputs=(1,))
                self.assertEqual(memory.read(Address("R", 10)), case["expected_output"])
                self.assertEqual(memory.read_bit(Address("Y", 0, 0)), bool(case["expected_w1"]))
                if "expected_remainder" in case:
                    self.assertEqual(memory.read(Address("Z", 2)), case["expected_remainder"])

    def test_all_signed_arithmetic_ids_and_widths_have_executable_results(self):
        for family, base, expected in (
            ('add', 319, 7), ('sub', 322, 3), ('mul', 325, 10),
            ('div', 328, 2), ('mod', 331, 1), ('inc', 334, 6),
            ('dec', 337, 4), ('abs', 340, 5), ('neg', 343, -5),
        ):
            for offset, width in enumerate((1, 2, 4)):
                sub = base + offset
                if family in {'inc', 'dec'}:
                    parameters = 'R10'
                elif family == 'abs':
                    parameters = '-5\nR10'
                elif family == 'neg':
                    parameters = '5\nR10'
                else:
                    parameters = f'5\n2\nR10'
                source = f'SUB 1\nRD X0.0\nSUB {sub}\n{parameters}\nWRT Y0.0\nSUB 2\nSUB 64'
                seeds = ((Address('R', 10), 5, width),) if family in {'inc', 'dec'} else ()
                memory = self.run_program(source, seeds, inputs=(0,))
                self.assertEqual(memory.read(Address('R', 10), width, signed=True), expected,
                                 f'{family} SUB {sub}')

