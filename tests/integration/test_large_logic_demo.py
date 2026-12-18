from pathlib import Path
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class LargeLogicDemoTests(unittest.TestCase):
    def test_large_logic_demo_compiles_with_branches_and_level_terminators(self):
        source = Path("examples/large-logic-300.mnemonic").read_text(encoding="utf-8")
        result = compile_source(source)

        self.assertTrue(result.valid, result.diagnostics)
        opcodes = [instruction.opcode for instruction in result.program.instructions]
        self.assertEqual(opcodes.count("WRT"), 300)
        self.assertEqual(opcodes.count("TMRB"), 1)
        self.assertEqual(opcodes.count("TMRBF"), 1)
        self.assertGreaterEqual(opcodes.count("RD.STK"), 290)
        self.assertGreaterEqual(opcodes.count("OR.STK"), 290)
        self.assertGreaterEqual(opcodes.count("OR"), 90)
        self.assertEqual(opcodes.count("END1"), 1)
        self.assertEqual(opcodes.count("END2"), 1)
        self.assertEqual(opcodes.count("END"), 1)

        session = RuntimeSession(cycle_ms=4)
        session.load(result.program, MemoryStore(memory_profile("D").areas))
        session.set_input(Address.parse("X0.0", bit_required=True), True)
        session.set_input(Address.parse("X0.1", bit_required=True), True)
        session.run(201)
        self.assertEqual(session.memory.read_bit(Address.parse("Y20.0", bit_required=True)), 1)
        self.assertEqual(session.memory.read_bit(Address.parse("Y20.1", bit_required=True)), 1)
        session.set_input(Address.parse("X0.0", bit_required=True), False)
        session.set_input(Address.parse("X0.1", bit_required=True), False)
        session.run(151)
        self.assertEqual(session.memory.read_bit(Address.parse("Y20.0", bit_required=True)), 0)
        self.assertEqual(session.memory.read_bit(Address.parse("Y20.1", bit_required=True)), 0)


if __name__ == "__main__":
    unittest.main()
