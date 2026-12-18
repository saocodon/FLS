"""Momentary input tokens own and restore the sampled raw input value."""
import unittest

from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.session import RuntimeSession


class InputOwnershipTests(unittest.TestCase):
    def make_session(self):
        memory = MemoryStore(memory_profile().areas)
        result = compile_source("SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64")
        self.assertTrue(result.valid, result.diagnostics)
        session = RuntimeSession(memory=memory)
        session.load(result.program, memory)
        return session, memory

    def test_press_tokens_release_to_prepress_value_and_block_manual_edit(self):
        session, memory = self.make_session()
        address = Address("X", 0, 0)
        session.press_input(address, "mouse-a")
        session.press_input(address, "mouse-b")
        self.assertEqual(memory.read_bit(address), 1)
        with self.assertRaisesRegex(ValueError, "đang được giữ"):
            session.set_input(address, False)
        session.release_input("mouse-a")
        self.assertEqual(memory.read_bit(address), 1)
        session.release_input("mouse-b")
        self.assertEqual(memory.read_bit(address), 0)

    def test_stop_releases_momentary_press(self):
        session, memory = self.make_session()
        address = Address("X", 0, 0)
        session.press_input(address, "mouse")
        session.stop()
        self.assertEqual(memory.read_bit(address), 0)


if __name__ == "__main__":
    unittest.main()
