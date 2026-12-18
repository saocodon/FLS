"""Logical data operations from B-64513EN/01 sections 4.8.9–4.8.12."""
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class BitwiseDataTests(unittest.TestCase):
    def test_all_widths_and_logic_operations(self):
        for base, a, b, expected in ((265, -29, 85, -74), (268, -29, 85, 65),
                                      (271, -29, 85, -9), (274, -29, None, 28)):
            for offset, width in enumerate((1, 2, 4)):
                args = f'{a}\n{b}\nR10' if b is not None else f'{a}\nR10'
                result = compile_source(f'SUB 1\nRD X0.0\nSUB {base+offset}\n{args}\nWRT Y0.0\nSUB 2\nSUB 64')
                self.assertTrue(result.valid, result.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                session = RuntimeSession(memory=memory)
                session.load(result.program, memory)
                session.set_input(Address('X', 0, 0), True)
                session.run()
                self.assertEqual(memory.read(Address('R', 10), width, signed=True), expected)
                self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)

    def test_shift_last_bit_and_negative_count(self):
        for sub, value, count, expected, w1 in ((277, -127, 1, 2, 1), (281, -127, 1, 64, 1),
                                                 (277, 3, -1, 3, 0), (281, -1, 9, 0, 0)):
            source = f'SUB 1\nRD X0.0\nSUB {sub}\n{value}\n{count}\nR10\nWRT Y0.0\nSUB 2\nSUB 64'
            result = compile_source(source)
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            session.run()
            self.assertEqual(memory.read(Address('R', 10)), expected)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), w1)

    def test_rotation_carries_last_bit_and_full_revolutions(self):
        for sub, value, count, expected, w1 in ((285, -127, 1, 3, 1), (289, -127, 1, 192, 1),
                                                 (285, -127, 8, 129, 1), (289, -127, 0, 129, 0)):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\n{value}\n{count}\nR10\nWRT Y0.0\nSUB 2\nSUB 64')
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            session.run()
            self.assertEqual(memory.read(Address('R', 10)), expected)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), w1)

    def test_bit_set_reset_and_test_with_out_of_range(self):
        for sub, initial, position, expected, w1 in ((295, 0, 20, 1 << 20, 1),
                                                      (299, 1 << 20, 20, 0, 1),
                                                      (303, 1 << 20, 20, 1 << 20, 1),
                                                      (295, 7, 32, 7, 0)):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\nR10\n{position}\nWRT Y0.0\nSUB 2\nSUB 64')
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write(Address('R', 10), initial, 4)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            session.run()
            self.assertEqual(memory.read(Address('R', 10), 4), expected)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), w1)

    def test_bit_search_and_count(self):
        for sub, initial, expected, w1 in ((307, 0x100010, 4, 1), (307, 0, -1, 0),
                                            (311, 0x100010, 2, 1), (311, 0, 0, 1)):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\nR10\nR20\nWRT Y0.0\nSUB 2\nSUB 64')
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write(Address('R', 10), initial, 4)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            session.run()
            self.assertEqual(memory.read(Address('R', 20), 4, signed=True), expected)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), w1)

    def test_arbitrary_length_bit_position(self):
        for sub, initial, expected in ((296, 0, 1), (300, 1, 0), (304, 1, 1)):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\n6\nR100\n36\nWRT Y0.0\nSUB 2\nSUB 64')
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write_bit(Address('R', 104, 4), bool(initial))
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            session.run()
            self.assertEqual(memory.read_bit(Address('R', 104, 4)), expected)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)

    def test_arbitrary_length_search_and_count(self):
        for sub, expected in ((308, 36), (312, 1)):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\n6\nR100\nR200\nWRT Y0.0\nSUB 2\nSUB 64')
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write_bit(Address('R', 104, 4), True)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            session.run()
            self.assertEqual(memory.read(Address('R', 200), 4, signed=True), expected)

    def test_arbitrary_length_shift_and_rotate(self):
        for sub, expected in ((280, b'\x02\x00\x00'), (288, b'\x03\x00\x00')):
            result = compile_source(f'SUB 1\nRD X0.0\nSUB {sub}\n3\nR100\n1\nR110\nWRT Y0.0\nSUB 2\nSUB 64')
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write_bytes(Address('R', 100), b'\x01\x00\x80')
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.set_input(Address('X', 0, 0), True)
            session.run()
            self.assertEqual(memory.snapshot_bytes('R', 110, 3), expected)
            self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)
