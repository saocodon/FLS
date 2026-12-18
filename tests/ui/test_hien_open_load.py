"""Failed HIEN draft loads retain the previously loaded runtime and source."""
import queue
import threading
import unittest

from fls.application import can_simulate_loaded_source
from fls.engine.protocol import Command, CommandKind
from fls.engine.worker import worker_main


class HienOpenLoadTests(unittest.TestCase):
    def test_dirty_draft_cannot_simulate_and_failed_load_keeps_loaded_program(self):
        loaded_source = "SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64"
        draft = loaded_source + "\nSUB 9999"
        self.assertFalse(can_simulate_loaded_source(draft, loaded_source, True))
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        worker = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        worker.start()
        revision = 0
        try:
            commands.put(Command(1, CommandKind.LOAD, {"source": loaded_source}, revision))
            loaded = acks.get(timeout=3)
            self.assertTrue(loaded.accepted, loaded.message)
            revision = loaded.session_revision
            commands.put(Command(2, CommandKind.LOAD, {"source": draft}, revision))
            failed = acks.get(timeout=3)
            self.assertFalse(failed.accepted)
            self.assertEqual(failed.session_revision, revision)
            commands.put(Command(3, CommandKind.SET_INPUT, {"address": "X0.0", "value": True}, revision))
            self.assertTrue(acks.get(timeout=3).accepted)
            commands.put(Command(4, CommandKind.RUN, {"cycles": 1}, revision))
            self.assertTrue(acks.get(timeout=3).accepted)
            self.assertEqual(frames.get(timeout=3).values["Y0"][0] & 1, 1)
            commands.put(Command(5, CommandKind.SHUTDOWN, {}, revision))
            self.assertTrue(acks.get(timeout=3).accepted)
        finally:
            if worker.is_alive():
                commands.put(Command(99, CommandKind.SHUTDOWN, {}, revision))
            worker.join(timeout=3)
        self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
