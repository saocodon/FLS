"""Independent ST0 and edge truth tables for the 24 basic instructions."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession
from fls.instructions.registry import BASIC_INSTRUCTIONS


class BasicInstructionConformanceTests(unittest.TestCase):
    def run_program(self, body, inputs, *, seed_output=0):
        compiled = compile_source("SUB 1\n" + body + "\nSUB 2\nSUB 64")
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write_bit(Address("Y", 0, 0), bool(seed_output))
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        for address, value in inputs.items():
            session.set_input(Address.parse(address, bit_required=True), value)
        session.run()
        return memory.read_bit(Address("Y", 0, 0))

    def test_every_basic_alias_decodes_to_its_canonical_operation(self):
        for name, definition in BASIC_INSTRUCTIONS.items():
            suffix = " X0.0" if definition.operand_types else ""
            prefix = "PUSH\n" if name == "POP" or name in {"AND.STK", "OR.STK"} else ""
            suffix_stack = "\nPOP" if name == "PUSH" or name in {
                "RD.STK", "RD.NOT.STK", "RDPT.STK", "RDNT.STK"} else ""
            canonical = compile_source(f"SUB 1\n{prefix}{name}{suffix}{suffix_stack}\nSUB 2\nSUB 64")
            self.assertTrue(canonical.valid, canonical.diagnostics)
            for alias in definition.aliases:
                with self.subTest(name=name, alias=alias):
                    parsed = compile_source(f"SUB 1\n{prefix}{alias}{suffix}{suffix_stack}\nSUB 2\nSUB 64")
                    self.assertTrue(parsed.valid, parsed.diagnostics)
                    self.assertEqual([i.opcode for i in parsed.program.instructions],
                                     [i.opcode for i in canonical.program.instructions])

    def test_rd_and_write_contact_truth_tables(self):
        for value in (False, True):
            with self.subTest(value=value):
                self.assertEqual(self.run_program("RD X0.0\nWRT Y0.0", {"X0.0": value}), int(value))
                self.assertEqual(self.run_program("RD.NOT X0.0\nWRT Y0.0", {"X0.0": value}), int(not value))
                self.assertEqual(self.run_program("RD X0.0\nWRT.NOT Y0.0", {"X0.0": value}), int(not value))

    def test_and_or_contact_and_stack_truth_tables(self):
        for left in (False, True):
            for right in (False, True):
                inputs = {"X0.0": left, "X0.1": right}
                cases = (
                    ("AND X0.1", left and right), ("AND.NOT X0.1", left and not right),
                    ("OR X0.1", left or right), ("OR.NOT X0.1", left or not right),
                    ("RD.STK X0.1\nOR.STK", left or right),
                    ("RD.NOT.STK X0.1\nOR.STK", left or not right),
                    ("PUSH\nRD X0.1\nAND.STK", left and right),
                    ("PUSH\nRD X0.1\nOR.STK", left or right),
                )
                for instructions, expected in cases:
                    with self.subTest(left=left, right=right, instructions=instructions):
                        body = f"RD X0.0\n{instructions}\nWRT Y0.0"
                        self.assertEqual(self.run_program(body, inputs), int(expected))

    def test_set_reset_respect_st0_and_existing_coil_state(self):
        for act in (False, True):
            for old in (False, True):
                inputs = {"X0.0": act}
                self.assertEqual(self.run_program("RD X0.0\nSET Y0.0", inputs, seed_output=old),
                                 int(old or act))
                self.assertEqual(self.run_program("RD X0.0\nRST Y0.0", inputs, seed_output=old),
                                 int(old and not act))

    def test_edge_contacts_produce_one_scan_rising_and_falling_pulses(self):
        for opcode, sequence, expected in (
            ("RDPT", (False, True, True, False), (0, 1, 0, 0)),
            ("RDNT", (True, False, False, True), (0, 1, 0, 0)),
        ):
            compiled = compile_source(f"SUB 1\n{opcode} X0.0\nWRT Y0.0\nSUB 2\nSUB 64")
            self.assertTrue(compiled.valid, compiled.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            session = RuntimeSession(memory=memory)
            session.load(compiled.program, memory)
            actual = []
            for value in sequence:
                session.set_input(Address("X", 0, 0), value)
                session.run()
                actual.append(memory.read_bit(Address("Y", 0, 0)))
            self.assertEqual(actual, list(expected))

    def test_remaining_edge_contacts_are_composed_with_st0(self):
        for contact, sequence, edge, combine in (
            ("ANDPT", (False, True, True, False), 1, "RD X0.1\nANDPT X0.0"),
            ("ORPT", (False, True, True, False), 1, "RD X0.1\nORPT X0.0"),
            ("ANDNT", (True, False, False, True), 1, "RD X0.1\nANDNT X0.0"),
            ("ORNT", (True, False, False, True), 1, "RD X0.1\nORNT X0.0"),
        ):
            for enabled in (False, True):
                source = f"SUB 1\n{combine}\nWRT Y0.0\nSUB 2\nSUB 64"
                compiled = compile_source(source)
                self.assertTrue(compiled.valid, compiled.diagnostics)
                memory = MemoryStore(memory_profile().areas)
                session = RuntimeSession(memory=memory)
                session.load(compiled.program, memory)
                outputs = []
                for value in sequence:
                    session.set_input(Address("X", 0, 0), value)
                    session.set_input(Address("X", 0, 1), enabled)
                    session.run()
                    outputs.append(memory.read_bit(Address("Y", 0, 0)))
                expected = [int((enabled and value) if contact.startswith("AND")
                                else (enabled or value)) for value in (0, edge, 0, 0)]
                self.assertEqual(outputs, expected)

    def test_edge_stack_contacts_and_push_pop_preserve_prior_logic(self):
        for opcode, sequence in (("RDPT.STK", (False, True, True, False)),
                                 ("RDNT.STK", (True, False, False, True))):
            compiled = compile_source(f"SUB 1\nRD X0.1\n{opcode} X0.0\nOR.STK\nWRT Y0.0\nSUB 2\nSUB 64")
            self.assertTrue(compiled.valid, compiled.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            session = RuntimeSession(memory=memory)
            session.load(compiled.program, memory)
            outputs = []
            for edge_value in sequence:
                session.set_input(Address("X", 0, 0), edge_value)
                session.set_input(Address("X", 0, 1), False)
                session.run()
                outputs.append(memory.read_bit(Address("Y", 0, 0)))
            self.assertEqual(outputs, [0, 1, 0, 0])
        self.assertEqual(self.run_program("RD X0.0\nPUSH\nRD X0.1\nPOP\nWRT Y0.0",
                                          {"X0.0": True, "X0.1": False}), 1)


if __name__ == "__main__":
    unittest.main()
