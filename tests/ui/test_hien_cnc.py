"""HIEN CNC status panel shows responses and faults without invented results."""
import struct
import unittest

from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.instructions.cnc_window import execute_windr28
from fls.ui.cnc_fixture_model import format_cnc_results


class HienCncPanelTests(unittest.TestCase):
    def test_missing_windr_fixture_leaves_control_block_unchanged(self):
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address("R", 700), 28, 2)
        memory.write(Address("R", 708), 1, 2, signed=True)
        before = memory.snapshot_bytes("R", 700, 14)
        with self.assertRaisesRegex(ValueError, "fixture"):
            execute_windr28(memory, Address("R", 700), None, "D", True, 0)
        self.assertEqual(memory.snapshot_bytes("R", 700, 14), before)

    def test_display_and_coordinate_response_are_visible_with_fixture_revision_data(self):
        fixture = CncFixtureSet(3, ("window",),
            (CncResponse(51, 28, struct.pack("<h", 1), struct.pack("<i", 321), 0, 0,
                          "manual-derived HIEN coordinate"),))
        memory = MemoryStore(memory_profile().areas)
        memory.write(Address("R", 700), 28, 2)
        memory.write(Address("R", 708), 1, 2, signed=True)
        self.assertTrue(execute_windr28(memory, Address("R", 700), fixture, "D", True, 0))
        result = ("WINDR/28", "R700", memory.read(Address("R", 702), 2),
                  memory.snapshot_bytes("R", 710, 4))
        panel = format_cnc_results((result,))
        self.assertIn("WINDR/28 R700", panel)
        self.assertIn("completion=0", panel)
        self.assertIn("41 01 00 00", panel)


if __name__ == "__main__":
    unittest.main()
