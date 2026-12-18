import unittest
from fls.domain.addresses import Address
from fls.domain.memory import AreaSpec, MemoryStore
from fls.engine.inputs import InputController
from fls.domain.profile import memory_profile
from fls.engine.force import ForceTable
from fls.engine.session import RuntimeSession


class InputTests(unittest.TestCase):
    def setUp(self):
        self.memory = MemoryStore({"X": AreaSpec(0, 1), "Y": AreaSpec(0, 1), "F": AreaSpec(0, 1), "M": AreaSpec(0, 1)})
        self.inputs = InputController(self.memory, 4)

    def test_half_open_pulse_samples_on_cycles_start_through_end_minus_one(self):
        bit = Address("X", 0, 0)
        self.inputs.schedule_pulse(bit, 5, 3)
        samples = []
        for cycle in range(9):
            self.inputs.begin_cycle(cycle)
            samples.append(bool(self.inputs.sampled[("X", 0)] & 1))
        self.assertEqual(samples, [False, False, False, False, False, True, True, True, False])

    def test_overlap_and_non_input_rejected(self):
        bit = Address("X", 0, 0)
        self.inputs.schedule_pulse(bit, 4, 3)
        with self.assertRaises(ValueError): self.inputs.schedule_pulse(bit, 6, 2)
        with self.assertRaises(ValueError): self.inputs.set_input(Address("Y", 0, 0), True)

    def test_held_sample_survives_live_edit(self):
        bit = Address("F", 1, 2)
        self.inputs.set_input(bit, True)
        self.inputs.begin_cycle(0)
        self.inputs.set_input(bit, False)
        self.assertTrue(self.inputs.sampled[("F", 1)] & (1 << 2))
        self.assertFalse(self.memory.read_bit(bit))

    def test_force_overlay_sits_above_sample_and_release_reveals_held_value(self):
        bit = Address("X", 0, 3)
        self.memory.write_bit(bit, True)
        session = RuntimeSession(memory=self.memory, inputs=self.inputs)
        self.inputs.begin_cycle(0)
        self.memory.write_bit(bit, False)
        session.forces = ForceTable()
        session.forces.set(bit, False)
        self.assertFalse(session.read_bit(bit))
        self.assertFalse(self.memory.read_bit(bit))
        session.forces.release(bit)
        self.assertTrue(session.read_bit(bit))
        self.assertFalse(self.memory.read_bit(bit))

    def test_stop_cancels_active_pulse_to_off_baseline(self):
        bit = Address("X", 0, 0)
        self.inputs.schedule_pulse(bit, 3, 4)
        self.inputs.begin_cycle(3)
        self.assertTrue(self.memory.read_bit(bit))
        self.inputs.stop()
        self.assertFalse(self.memory.read_bit(bit))

    def test_overlapping_press_tokens_release_only_after_last_token(self):
        bit = Address("X", 0, 1)
        self.inputs.press(bit, "mouse")
        self.inputs.press(bit, "keyboard")
        self.inputs.release_press("mouse")
        self.assertTrue(self.memory.read_bit(bit))
        self.inputs.release_press("keyboard")
        self.assertFalse(self.memory.read_bit(bit))

    def test_snapshot_reads_valid_ranges_without_per_byte_memory_calls(self):
        class CountingMemory(MemoryStore):
            byte_reads = 0
            def read(self, address, width=1, *, signed=False):
                self.byte_reads += 1
                return super().read(address, width, signed=signed)

        memory = CountingMemory(memory_profile("D").areas)
        controller = InputController(memory, 8)
        previous = controller.sampled
        sample = controller.begin_cycle(0)
        self.assertEqual(memory.byte_reads, 0)
        self.assertEqual(sample.get(("X", 127)), 0)
        self.assertIsNone(sample.get(("X", 128)))
        self.assertEqual(sample.get(("X", 200)), 0)
        self.assertEqual(len(sample), 8960)
        controller.begin_cycle(1)
        self.assertIsNone(previous.get(("X", 0)))



if __name__ == "__main__": unittest.main()
