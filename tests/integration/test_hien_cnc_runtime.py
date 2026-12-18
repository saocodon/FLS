"""Worker integration for HIEN CNC fixture identity and safe failed-load behavior."""
import queue
import threading
import unittest

from fls.domain.fanuc_document import MessageEntry, ProfileMetadata
from fls.engine.cnc_fixture import CncFixtureSet
from fls.engine.protocol import Command, CommandKind
from fls.engine.session import SeedPatch
from fls.engine.worker import worker_main


class HienCncWorkerTests(unittest.TestCase):
    def test_dispb_message_and_fixture_identity_survive_worker_frames(self):
        commands, acknowledgements, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        worker = threading.Thread(target=worker_main,
                                  args=(commands, acknowledgements, frames), daemon=True)
        worker.start()
        revision = 0
        try:
            source = "SUB 1\nRD X0.0\nSUB 41\n100\nSUB 2\nSUB 64"
            profile = ProfileMetadata("0i-F PMC(MEM-B)", "BCD", {}, "HIEN fixture")
            messages = {"A0.0": MessageEntry("A0.0", 1000, "EMERGENCY STOP")}
            fixtures = CncFixtureSet(7, ("display",), (), display_capacity=1, provenance="manual-derived test")
            commands.put(Command(1, CommandKind.LOAD, {
                "source": source, "profile": profile, "messages": messages,
                "cnc_fixtures": fixtures, "seed_patches": (SeedPatch("A", 0, b"\x01"),),
            }, 0))
            loaded = acknowledgements.get(timeout=3)
            self.assertTrue(loaded.accepted, loaded.message)
            revision = loaded.session_revision
            commands.put(Command(2, CommandKind.SET_INPUT, {"address": "X0.0", "value": True}, revision))
            self.assertTrue(acknowledgements.get(timeout=3).accepted)
            commands.put(Command(3, CommandKind.RUN, {"cycles": 1}, revision))
            ran = acknowledgements.get(timeout=3)
            self.assertTrue(ran.accepted, ran.message)
            frame = frames.get(timeout=3)
            self.assertEqual(frame.displayed_messages, (("A0.0", "EMERGENCY STOP"),))
            self.assertEqual(frame.cnc_results[0][:3], ("DISPB/41", "A9000", 0))
            self.assertEqual(len(frame.cnc_results[0][3]), 250)
            self.assertEqual(frame.cnc_fixture_revision, 7)
            self.assertEqual(frame.cnc_fixture_provenance, ("manual-derived test",))

            commands.put(Command(4, CommandKind.LOAD, {"source": "SUB 1\nRD X0.8"}, revision))
            rejected = acknowledgements.get(timeout=3)
            self.assertFalse(rejected.accepted)
            self.assertEqual(rejected.session_revision, revision)
            commands.put(Command(5, CommandKind.SHUTDOWN, {}, revision))
            self.assertTrue(acknowledgements.get(timeout=3).accepted)
        finally:
            if worker.is_alive():
                commands.put(Command(99, CommandKind.SHUTDOWN, {}, revision))
            worker.join(timeout=3)
        self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
