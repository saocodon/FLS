"""Chapter 4.7 comparison cases derived from B-64513EN/01 pp. 325-345."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class ComparisonConformanceTests(unittest.TestCase):
    def run_simple(self, sub_id, parameters):
        source = f"SUB 1\nRD X0.0\nSUB {sub_id}\n{parameters}\nWRT Y0.0\nSUB 2\nSUB 64"
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        session.set_input(Address("X", 0, 0), True)
        session.run()
        return memory.read_bit(Address("Y", 0, 0))

    def test_all_signed_width_and_relation_subs_including_inclusive_rng(self):
        relations = (("eq", 0, lambda a, b: a == b), ("ne", 3, lambda a, b: a != b),
                     ("gt", 6, lambda a, b: a > b), ("lt", 9, lambda a, b: a < b),
                     ("ge", 12, lambda a, b: a >= b), ("le", 15, lambda a, b: a <= b))
        for offset, width in enumerate((1, 2, 4)):
            for name, base, evaluate in relations:
                with self.subTest(name=name, width=width):
                    sub_id = 200 + base + offset
                    actual = self.run_simple(sub_id, "-1\n1")
                    self.assertEqual(actual, evaluate(-1, 1))
        for sub_id in (218, 219, 220):
            with self.subTest(sub_id=sub_id):
                self.assertTrue(self.run_simple(sub_id, "-2\n2\n2"))
                self.assertTrue(self.run_simple(sub_id, "2\n-2\n-2"))
                self.assertFalse(self.run_simple(sub_id, "-2\n2\n3"))

    def test_bcd_comp_and_coin_constants_and_invalid_bcd(self):
        for sub_id, equal_expected in ((15, True), (16, True)):
            source = (f"SUB 1\nRD X0.0\nRD.STK X0.1\nSUB {sub_id}\n0\n25\nR0\n"
                      "WRT Y0.0\nPOP\nSUB 2\nSUB 64")
            compiled = compile_source(source)
            self.assertTrue(compiled.valid, compiled.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            memory.write(Address("R", 0), 0x25)
            session = RuntimeSession(memory=memory)
            session.load(compiled.program, memory)
            session.set_input(Address("X", 0, 0), False)  # BYT=0
            session.set_input(Address("X", 0, 1), True)   # ACT=1
            session.run()
            self.assertEqual(memory.read_bit(Address("Y", 0, 0)), equal_expected)

        source = "SUB 1\nRD X0.0\nRD.STK X0.1\nSUB 16\n0\n25\nR0\nWRT Y0.0\nPOP\nSUB 2\nSUB 64"
        compiled = compile_source(source)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address("R", 0), 0x26)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        session.set_input(Address("X", 0, 0), False)
        session.set_input(Address("X", 0, 1), True)
        session.run()
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        memory.write(Address("R", 0), 0x2A)
        with self.assertRaisesRegex(ValueError, "BCD"):
            session.run()

    def test_compb_updates_zero_negative_and_overflow_result_flags(self):
        source = "SUB 1\nRD X0.0\nSUB 32\n1\n-1\nR0\nSUB 2\nSUB 64"
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile("B").areas)
        memory.write(Address("R", 0), 0)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory, profile_name="B")
        session.set_input(Address("X", 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address("R", 9000)) & 0x23, 0x02)  # -1 < 0

        memory.write(Address("R", 0), 0xFF)
        session.run()
        self.assertEqual(memory.read(Address("R", 9000)) & 0x23, 0x01)  # -1 == -1


if __name__ == "__main__":
    unittest.main()
