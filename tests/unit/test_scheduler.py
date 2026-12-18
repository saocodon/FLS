import unittest
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession, SeedPatch, SimulationConfig


class RuntimeTests(unittest.TestCase):
    def test_simulation_configuration_and_seed_patches_validate(self):
        self.assertEqual(SimulationConfig(base_period_ms=4).base_period_ms, 4)
        self.assertEqual(RuntimeSession(config=SimulationConfig(base_period_ms=4)).cycle_ms, 4)
        with self.assertRaises(ValueError): SimulationConfig(base_period_ms=6)
        with self.assertRaises(ValueError): SimulationConfig(level2_instruction_quota=0)
        with self.assertRaises(ValueError): SimulationConfig(pacing="turbo")
        with self.assertRaises(ValueError): SeedPatch("R", 0, b"")
        self.assertEqual(SeedPatch("r", 2, b"\x01").area, "R")

    def test_basic_level2_scan_and_virtual_clock(self):
        compiled = compile_source("SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64")
        profile = memory_profile("D")
        session = RuntimeSession(memory=MemoryStore(profile.areas))
        session.load(compiled.program, session.memory)
        session.set_input(Address("X", 0, 0), True)
        session.run(1)
        self.assertTrue(session.memory.read_bit(Address("Y", 0, 0)))
        self.assertEqual(session.virtual_time_ms, 8)

    def test_runtime_level2_quota_splits_actual_scan_without_resampling_inputs(self):
        source = ("RD X0.0\nWRT Y0.0\nSUB 1\n"
                  "RD X0.1\nWRT Y0.1\nRD X0.2\nWRT Y0.2\nRD X0.3\nWRT Y0.3\n"
                  "SUB 2\nSUB 64")
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory,
            config=SimulationConfig(base_period_ms=4, level2_instruction_quota=3))
        session.load(compiled.program, memory)
        for bit in range(4):
            session.set_input(Address("X", 0, bit), True)
        session.run()
        self.assertEqual(session.level2_slices_last_cycle, 3)
        self.assertTrue(all(memory.read_bit(Address("Y", 0, bit)) for bit in range(4)))
        self.assertEqual(session.inputs.sampled[("X", 0)] & 0x0F, 0x0F)
        self.assertEqual(session.virtual_time_ms, 4)

    def test_level3_runs_after_end2_and_resumes_at_next_finite_cycle(self):
        source = ("SUB 1\nRD X0.0\nWRT Y0.0\nRD X0.1\nWRT Y0.1\nSUB 2\n"
                  "RD X0.2\nWRT Y0.2\nSUB 48\nSUB 64")
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory, config=SimulationConfig(
            level3_enabled=True, level3_instruction_budget=1))
        session.load(compiled.program, memory)
        for bit in range(3):
            session.set_input(Address("X", 0, bit), True)
        session.run(1)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        self.assertTrue(memory.read_bit(Address("Y", 0, 1)))
        self.assertFalse(memory.read_bit(Address("Y", 0, 2)))
        self.assertEqual(session.level3_pc, 7)
        self.assertEqual(session.virtual_time_ms, 8)
        session.run(1)
        self.assertTrue(memory.read_bit(Address("Y", 0, 2)))
        self.assertEqual(session.level3_pc, 8)
        session.run(1)
        self.assertIsNone(session.level3_pc)
        self.assertEqual(session.virtual_time_ms, 24)

    def test_watchdog_is_aggregate_across_levels_and_latches_until_reset(self):
        source = "SUB 70\nSUB 70\nSUB 1\nSUB 70\nSUB 2\nSUB 64"
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory, config=SimulationConfig(
            watchdog_instructions_per_cycle=4))
        session.load(compiled.program, memory)
        with self.assertRaisesRegex(RuntimeError, "Watchdog"):
            session.run()
        self.assertEqual(session.state.value, "Faulted")
        self.assertTrue(session.partial_cycle)
        with self.assertRaisesRegex(RuntimeError, "Reset"):
            session.run()
        session.reset()
        self.assertIsNone(session.fault)
        self.assertFalse(session.partial_cycle)

    def test_force_overlay_does_not_change_raw_output(self):
        compiled = compile_source("SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64")
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(compiled.program, memory)
        session.set_force(Address("Y", 0, 0), True)
        session.run()
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        self.assertTrue(session.read_bit(Address("Y", 0, 0)))
        session.forces.release(Address("Y", 0, 0))
        self.assertFalse(session.read_bit(Address("Y", 0, 0)))

    def test_parallel_branch_truth_table(self):
        source = "SUB 1\nRD X0.0\nAND.NOT X0.1\nRD.STK X0.2\nOR.STK\nWRT Y0.0\nSUB 2\nSUB 64"
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        profile = memory_profile()
        for a in (False, True):
            for b in (False, True):
                for c in (False, True):
                    memory = MemoryStore(profile.areas)
                    session = RuntimeSession(memory=memory)
                    session.load(compiled.program, memory)
                    session.set_input(Address("X", 0, 0), a)
                    session.set_input(Address("X", 0, 1), b)
                    session.set_input(Address("X", 0, 2), c)
                    session.run()
                    self.assertEqual(bool(memory.read_bit(Address("Y", 0, 0))), (a and not b) or c)

    def test_set_and_reset_preserve_manual_rules_and_reset_restores_seed(self):
        set_program = compile_source("SUB 1\nRD X0.0\nSET Y0.0\nSUB 2\nSUB 64").program
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(set_program, memory)
        session.set_input(Address("X", 0, 0), False)
        memory.write_bit(Address("Y", 0, 0), True)
        session.run()
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        reset_program = compile_source("SUB 1\nRD X0.0\nRST Y0.0\nSUB 2\nSUB 64").program
        session.stop()
        session.load(reset_program, memory)
        session.set_input(Address("X", 0, 0), True)
        session.run()
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))
        session.reset()
        self.assertFalse(memory.read_bit(Address("X", 0, 0)))
        self.assertEqual(session.virtual_time_ms, 0)

    def test_scheduled_input_pulse_drives_scan_boundaries(self):
        program = compile_source("SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64").program
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(program, memory)
        session.schedule_pulse(Address("X", 0, 0), 5, 3)
        session.run(8)
        self.assertTrue(memory.read_bit(Address("Y", 0, 0)))
        session.run(1)
        self.assertFalse(memory.read_bit(Address("Y", 0, 0)))

    def test_reset_cancels_pulse_and_restores_initial_input(self):
        program = compile_source("SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64").program
        memory = MemoryStore(memory_profile().areas)
        session = RuntimeSession(memory=memory)
        session.load(program, memory)
        session.schedule_pulse(Address("X", 0, 0), 0, 3)
        session.run(1)
        self.assertTrue(memory.read_bit(Address("X", 0, 0)))
        session.reset()
        self.assertFalse(memory.read_bit(Address("X", 0, 0)))


if __name__ == "__main__": unittest.main()
