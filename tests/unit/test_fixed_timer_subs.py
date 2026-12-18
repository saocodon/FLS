import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


def timer_program(sub_id=24, timer_number=1, preset_ms=16):
    return compile_source(
        f"SUB 1\nRD X0.0\nSUB {sub_id}\n{timer_number}\n{preset_ms}\n"
        "WRT Y20.0\nSUB 2\nSUB 64")


class FixedTimerSubTests(unittest.TestCase):
    def make_session(self, result):
        session = RuntimeSession(cycle_ms=8)
        session.load(result.program, MemoryStore(memory_profile("D").areas))
        return session

    def test_tmrb_delays_output_and_resets_when_act_goes_low(self):
        result = timer_program()
        self.assertTrue(result.valid, result.diagnostics)
        session = self.make_session(result)
        session.set_input(Address.parse("X0.0", bit_required=True), True)

        session.run(2)
        output = Address.parse("Y20.0", bit_required=True)
        self.assertEqual(session.memory.read_bit(output), 0)
        session.run(1)
        self.assertEqual(session.memory.read_bit(output), 1)
        session.set_input(Address.parse("X0.0", bit_required=True), False)
        session.run(1)
        self.assertEqual(session.memory.read_bit(output), 0)

    def test_tmrbf_keeps_output_on_for_delay_after_act_falls(self):
        result = timer_program(77)
        self.assertTrue(result.valid, result.diagnostics)
        session = self.make_session(result)
        from fls.domain.addresses import Address
        address = Address.parse("X0.0", bit_required=True)
        output = Address.parse("Y20.0", bit_required=True)
        session.set_input(address, True)
        session.run(1)
        self.assertEqual(session.memory.read_bit(output), 1)
        session.set_input(address, False)
        session.run(2)
        self.assertEqual(session.memory.read_bit(output), 1)
        session.run(1)
        self.assertEqual(session.memory.read_bit(output), 0)

    def test_timer_block_requires_params_unique_number_and_w1_coil(self):
        malformed = compile_source("SUB 1\nRD X0.0\nSUB 24\n1\nWRT Y0.0\nSUB 2\nSUB 64")
        duplicate = compile_source(
            "SUB 1\nRD X0.0\nSUB 24\n1\n8\nWRT Y0.0\n"
            "RD X0.1\nSUB 77\n1\n8\nWRT Y0.1\nSUB 2\nSUB 64")
        self.assertFalse(malformed.valid)
        self.assertIn("SUB_OPERANDS", {item.code for item in malformed.diagnostics})
        self.assertFalse(duplicate.valid)
        self.assertIn("DUPLICATE_TIMER", {item.code for item in duplicate.diagnostics})


if __name__ == "__main__":
    unittest.main()
