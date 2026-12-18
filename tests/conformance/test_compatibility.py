import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession
from fls.instructions.registry import (CNC_SCHEMAS, LEGACY_NOP_SUBS,
    FUNCTIONAL_INSTRUCTIONS, get_sub_help)


class CompatibilityTests(unittest.TestCase):
    def test_end3_and_nop_keep_source_instruction_metadata(self):
        end3 = compile_source("SUB 1\nSUB 2\nSUB 48\nSUB 64")
        self.assertTrue(end3.valid, end3.diagnostics)
        marker = next(ins for ins in end3.program.instructions if ins.sub_id == 48)
        self.assertEqual(marker.opcode, "END3")
        self.assertEqual(marker.source_lines, ("SUB 48",))
        misplaced = compile_source("SUB 1\nSUB 48\nSUB 2\nSUB 64")
        self.assertIn("END3_ORDER", {diagnostic.code for diagnostic in misplaced.diagnostics})
        nop = compile_source("SUB 1\nSUB 70\nSUB 2\nSUB 64")
        self.assertTrue(nop.valid, nop.diagnostics)
        instruction = next(ins for ins in nop.program.instructions if ins.sub_id == 70)
        self.assertEqual((instruction.opcode, instruction.sub_id, instruction.source_lines),
                         ("NOP", 70, ("SUB 70",)))

    def test_active_nop_continues_execution_without_changing_memory(self):
        """SUB 70 is a no-write operation; see B-64513EN/01 section 4.12.16."""
        source = "SUB 1\nRD X0.0\nSUB 70\nWRT Y0.0\nSUB 2\nSUB 64"
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address("R", 20), 0x5A)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        session.set_input(Address("X", 0, 0), True)
        session.run()
        self.assertEqual(memory.read(Address("R", 20)), 0x5A)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))

    def test_legacy_nop_dispatch_has_no_memory_effect(self):
        for sub_id in sorted(LEGACY_NOP_SUBS):
            source = f"SUB 1\nSUB {sub_id}\nSUB 2\nSUB 64"
            result = compile_source(source)
            self.assertTrue(result.valid, (sub_id, result.diagnostics))
            self.assertTrue(any(d.code == "LEGACY_NOP" for d in result.diagnostics))
            memory = MemoryStore(memory_profile().areas)
            memory.write(Address("R", 20), 0x5A, 1)
            session = RuntimeSession(memory=memory)
            session.load(result.program, memory)
            session.run()
            self.assertEqual(memory.read(Address("R", 20)), 0x5A)

    def test_cnc_schemas_are_distinct_from_runtime_handler_support(self):
        self.assertEqual(set(CNC_SCHEMAS), {41, 42, 50, 51, 52, 53, 63})
        self.assertEqual(get_sub_help(51)["support_status"], "partially-implemented")
        self.assertEqual(get_sub_help(52)["support_status"], "partially-implemented")
        for sub_id in sorted({41, 42, 50, 51, 52, 53, 63}):
            self.assertEqual(FUNCTIONAL_INSTRUCTIONS[sub_id]["classification"], "Active")
            implemented = sub_id in {41, 42, 50, 53, 63}
            self.assertTrue(get_sub_help(sub_id)["schema_complete"])
            self.assertEqual(get_sub_help(sub_id)["support_status"] == "implemented", implemented)
            params = {41: '\n0', 50: '\nR320\nR350',
                      42: '\nR700', 51: '\nR700\nWRT Y0.0',
                      52: '\nR800', 53: '\n1\nR800',
                      63: '\nR320'}.get(sub_id, '')
            stack_input = "\nRD.STK X0.1" if sub_id == 53 else ""
            result = compile_source(f"SUB 1\nRD X0.0{stack_input}\nSUB {sub_id}{params}\nSUB 2\nSUB 64")
            self.assertTrue(result.valid, result.diagnostics)
            memory = MemoryStore(memory_profile().areas)
            with self.assertRaisesRegex(ValueError, 'fixture CNC'):
                RuntimeSession(memory=memory).load(result.program, memory)
        unknown = compile_source("SUB 1\nSUB 9999\nSUB 2\nSUB 64")
        self.assertIn("UNKNOWN_SUB", {d.code for d in unknown.diagnostics})


if __name__ == "__main__": unittest.main()
