"""Label jumps, CALL/JMPC returns, and case dispatch from §4.12."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession
from fls.engine.session import SimulationConfig


class ControlFlowTests(unittest.TestCase):
    def execute(self, source, inputs=(), case_value=None):
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        if case_value is not None:
            memory.write(Address('D', 0), case_value, 2, signed=True)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        for bit in inputs:
            session.set_input(Address('X', 0, bit), True)
        session.run()
        return memory, session

    def test_jmpb_transfers_to_instruction_after_local_label(self):
        source = ('SUB 1\nRD X0.0\nSUB 68\nL1\nRD X0.1\nWRT Y0.0\n'
                  'SUB 69\nL1\nRD X0.2\nWRT Y0.1\nSUB 2\nSUB 64')
        memory, session = self.execute(source, inputs=(0, 1, 2))
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)
        self.assertEqual(memory.read_bit(Address('Y', 0, 1)), 1)
        self.assertEqual(session.trace[2], (True, True))

    def test_jmpb_false_condition_falls_through_without_runtime_fault(self):
        source = ('SUB 1\nRD X0.0\nSUB 68\nL1\nRD X0.1\nWRT Y0.0\n'
                  'SUB 69\nL1\nRD X0.2\nWRT Y0.1\nSUB 2\nSUB 64')
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        session.set_input(Address('X', 0, 1), True)
        session.run()
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))
        self.assertFalse(memory.read_bit(Address('Y', 0, 1)))
        self.assertEqual(session.trace[2], (False, False))

    def test_jmpc_false_condition_continues_in_subprogram_then_returns(self):
        source = ('SUB 1\nSUB 66\nP10\nRD X0.1\nWRT Y0.0\n'
                  'SUB 69\nL1\nRD X0.3\nWRT Y0.2\nSUB 2\n'
                  'SUB 71\nP10\nRD X0.2\nSUB 73\nL1\nWRT Y0.1\n'
                  'SUB 72\nSUB 64')
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        session.set_input(Address('X', 0, 1), True)
        session.run()
        self.assertTrue(memory.read_bit(Address('Y', 0, 0)))
        self.assertFalse(memory.read_bit(Address('Y', 0, 1)))

    def test_jmpc_returns_to_main_label_and_case_call_selects_one_program(self):
        jmpc = ('SUB 1\nRD X0.0\nSUB 65\nP10\nSUB 69\nL1\n'
                'RD X0.1\nWRT Y0.0\nSUB 2\nSUB 71\nP10\n'
                'RD X0.2\nWRT Y0.1\nSUB 73\nL1\nSUB 72\nSUB 64')
        memory, _ = self.execute(jmpc, inputs=(0, 1, 2))
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 1)
        self.assertEqual(memory.read_bit(Address('Y', 0, 1)), 1)

    def test_end_sp_cm_ce_markers_drive_call_and_case_control_flow(self):
        # FANUC B-64513EN/01 §2.1.9 p.65: END, SP, CM and CE delimit the
        # ladder, subprogram, and case-call regions; assert their observable
        # dispatch/return behavior through the selected output bits.
        source = ('SUB 1\nRD X0.0\nSUB 74\nD0\nSUB 75\nP10\n'
                  'SUB 75\nP20\nSUB 76\nSUB 2\n'
                  'SUB 71\nP10\nRD X0.0\nWRT Y0.0\nSUB 72\n'
                  'SUB 71\nP20\nRD X0.1\nWRT Y0.1\nSUB 72\nSUB 64')
        memory, _ = self.execute(source, inputs=(0, 1), case_value=1)
        self.assertFalse(memory.read_bit(Address('Y', 0, 0)))
        self.assertTrue(memory.read_bit(Address('Y', 0, 1)))

    def test_label_and_case_scope_errors_are_compile_time_diagnostics(self):
        missing = compile_source('SUB 1\nRD X0.0\nSUB 68\nL99\nSUB 2\nSUB 64')
        self.assertIn('MISSING_LABEL', {d.code for d in missing.diagnostics})
        illegal = compile_source('SUB 1\nSUB 73\nL1\nSUB 2\nSUB 64')
        self.assertIn('INVALID_JMPC_SCOPE', {d.code for d in illegal.diagnostics})
        missing_case = compile_source('SUB 1\nSUB 74\nD0\nSUB 75\nP99\nSUB 76\nSUB 2\nSUB 64')
        self.assertIn('MISSING_SUBPROGRAM', {d.code for d in missing_case.diagnostics})
        wrong_level = compile_source('SUB 74\nD0\nSUB 75\nP10\nSUB 76\nSUB 1\nSUB 2\nSUB 71\nP10\nSUB 72\nSUB 64')
        self.assertIn('INVALID_CS_SCOPE', {d.code for d in wrong_level.diagnostics})

    def test_backward_label_loop_is_stopped_by_watchdog(self):
        source = ('SUB 1\nSUB 69\nL1\nRD X0.0\nSUB 68\nL1\n'
                  'SUB 2\nSUB 64')
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory, config=SimulationConfig(watchdog_instructions_per_cycle=12))
        session.load(compiled.program, memory)
        session.set_input(Address('X', 0, 0), True)
        with self.assertRaisesRegex(RuntimeError, 'Watchdog'):
            session.run()

        case = ('SUB 1\nRD X0.0\nSUB 74\nD0\nSUB 75\nP10\n'
                'SUB 75\nP20\nSUB 76\nSUB 2\n'
                'SUB 71\nP10\nRD X0.0\nWRT Y0.0\nSUB 72\n'
                'SUB 71\nP20\nRD X0.1\nWRT Y0.1\nSUB 72\nSUB 64')
        memory, _ = self.execute(case, inputs=(0, 1), case_value=1)
        self.assertEqual(memory.read_bit(Address('Y', 0, 0)), 0)
        self.assertEqual(memory.read_bit(Address('Y', 0, 1)), 1)

