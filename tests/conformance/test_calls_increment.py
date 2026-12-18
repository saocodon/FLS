"""CALL/SP/SPE dispatch from B-64513EN/01 sections 1.4.4 and 4.12.8–11."""
import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class CallTests(unittest.TestCase):
    def test_conditional_call_and_return(self):
        source = ('N00001: SUB 1\nN00002: RD X0.0\nSUB 65\nP1\nWRT Y0.1\n'
                  'N00003: SUB 2\nN00004: SUB 71\nP1\nN00005: RD X0.1\nWRT Y0.0\n'
                  'N00006: SUB 72\nN00007: SUB 64')
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        session.set_input(Address('X', 0, 1), True)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)
        session.set_input(Address('X', 0, 0), True)
        session.run()
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)
        self.assertEqual(memory.read_bit(Address('Y', 0, 1)), 1)
        sub_write = next(i for i, ins in enumerate(compiled.program.instructions)
                         if ins.opcode == 'WRT' and ins.operands[0] == Address('Y', 0, 0))
        session.set_input(Address('X', 0, 0), False)
        session.run()
        self.assertEqual(session.marks[sub_write], 'skipped')

    def test_missing_and_duplicate_subprogram_are_rejected(self):
        missing = compile_source('SUB 1\nRD X0.0\nSUB 65\nP1\nSUB 2\nSUB 64')
        self.assertIn('MISSING_SUBPROGRAM', {d.code for d in missing.diagnostics})
        duplicate = compile_source('SUB 1\nSUB 2\nSUB 71\nP1\nSUB 72\nSUB 71\nP1\nSUB 72\nSUB 64')
        self.assertIn('DUPLICATE_SUBPROGRAM', {d.code for d in duplicate.diagnostics})

    def test_recursive_and_excessive_nesting_are_rejected(self):
        recursive = compile_source('SUB 1\nSUB 2\nSUB 71\nP1\nSUB 66\nP1\nSUB 72\nSUB 64')
        self.assertIn('RECURSIVE_CALL', {d.code for d in recursive.diagnostics})
        source = 'SUB 1\nSUB 2\n'
        for n in range(1, 10):
            source += f'SUB 71\nP{n}\n'
            if n < 9:
                source += f'SUB 66\nP{n+1}\n'
            source += 'SUB 72\n'
        source += 'SUB 64'
        self.assertIn('CALL_DEPTH', {d.code for d in compile_source(source).diagnostics})
