"""ROTB binary positioning cases from B-64513EN/01 §4.13.2."""
import json
from pathlib import Path
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class RotationTests(unittest.TestCase):
    def test_rot_and_rotb_manual_fixture_matrix(self):
        fixture = json.loads((Path(__file__).parents[1] / "fixtures" /
                              "chapter4-rotation-6-26.json").read_text(encoding="utf-8"))
        for case in fixture["cases"]:
            with self.subTest(case=case["id"]):
                result = compile_source(case["source"])
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                for area, byte, value, width in case["seed"]:
                    memory.write(Address(area, byte), value, width)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                for bit in case["inputs"]:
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
                    else:
                        _, byte, width, expected = check
                        observed = memory.read(Address("R", byte), width)
                    self.assertEqual(observed, expected)

    def execute(self, *, direction=True, position=False, incremental=True, active=True,
                current=1, target=7, count=8):
        source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n'
                  'RD.STK X0.4\nSUB 26\n1\nR0\nR1\nR2\nR10\n'
                  'WRT Y0.0\nPOP\nPOP\nPOP\nPOP\nSUB 2\nSUB 64')
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address('R', 0), count)
        memory.write(Address('R', 1), current)
        memory.write(Address('R', 2), target)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        for bit, value in ((0, False), (1, direction), (2, position),
                           (3, incremental), (4, active)):
            session.set_input(Address('X', 0, bit), value)
        session.run()
        return memory

    def test_shorter_reverse_direction_and_forward_only(self):
        reverse = self.execute()
        self.assertEqual(reverse.read(Address('R', 10)), 2)
        self.assertTrue(reverse.read_bit(Address('Y', 0, 0)))
        forward = self.execute(direction=False)
        self.assertEqual(forward.read(Address('R', 10)), 6)
        self.assertFalse(forward.read_bit(Address('Y', 0, 0)))

    def test_position_before_target_and_inactive_hold(self):
        before = self.execute(position=True, incremental=False)
        self.assertEqual(before.read(Address('R', 10)), 0)
        retained = self.execute(active=False)
        self.assertEqual(retained.read(Address('R', 10)), 0)

    def test_rejects_out_of_range_position_without_writing(self):
        with self.assertRaisesRegex(ValueError, "vị trí ngoài"):
            self.execute(current=8, target=2)

    def test_rotb_widths_one_two_and_four_bytes(self):
        for width in (1, 2, 4):
            source = ('SUB 1\nRD X0.0\nRD.STK X0.1\nRD.STK X0.2\nRD.STK X0.3\n'
                      'RD.STK X0.4\nSUB 26\n' + str(width) + '\nR0\nR4\nR8\nR12\n'
                      'WRT Y0.0\nPOP\nPOP\nPOP\nPOP\nSUB 2\nSUB 64')
            compiled = compile_source(source)
            self.assertTrue(compiled.valid, compiled.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write(Address('R', 0), 12, width)
            memory.write(Address('R', 4), 3, width)
            memory.write(Address('R', 8), 11, width)
            session = RuntimeSession(memory=memory)
            session.load(compiled.program, memory)
            for bit, value in ((0, True), (1, True), (2, True), (3, True), (4, True)):
                session.set_input(Address('X', 0, bit), value)
            session.run()
            self.assertEqual(memory.read(Address('R', 12), width), 3)
            self.assertTrue(memory.read_bit(Address('Y', 0, 0)))

