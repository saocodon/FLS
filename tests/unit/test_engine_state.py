"""Worker acknowledgements and runtime state transitions stay ordered."""
import queue
import threading
import unittest

from fls.engine.protocol import Command, CommandKind
from fls.engine.worker import worker_main


class EngineStateTests(unittest.TestCase):
    def test_load_finite_run_pause_stop_reset_and_stale_command_acknowledgements(self):
        commands, acknowledgements, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        worker = threading.Thread(target=worker_main,
                                  args=(commands, acknowledgements, frames), daemon=True)
        worker.start()
        command_id = 0
        revision = 0

        def send(kind, payload=None, *, expected_revision=None, explicit_id=None):
            nonlocal command_id, revision
            used_id = explicit_id if explicit_id is not None else command_id + 1
            command_id = max(command_id, used_id)
            commands.put(Command(used_id, kind, payload or {},
                                 revision if expected_revision is None else expected_revision))
            ack = acknowledgements.get(timeout=3)
            self.assertEqual(ack.command_id, used_id)
            revision = ack.session_revision
            return ack

        def latest_frame():
            frame = frames.get(timeout=3)
            while not frames.empty():
                frame = frames.get_nowait()
            return frame

        try:
            loaded = send(CommandKind.LOAD, {
                "source": "SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64"
            })
            self.assertTrue(loaded.accepted, loaded.message)
            self.assertEqual(loaded.session_revision, 1)
            self.assertEqual(latest_frame().state, "Stopped")

            ran = send(CommandKind.RUN, {"cycles": 2})
            self.assertTrue(ran.accepted, ran.message)
            frame = latest_frame()
            self.assertEqual((frame.state, frame.cycle, frame.virtual_time_ms), ("Paused", 2, 16))

            paused = send(CommandKind.PAUSE)
            self.assertTrue(paused.accepted, paused.message)
            self.assertEqual(latest_frame().state, "Paused")

            stopped = send(CommandKind.STOP)
            self.assertTrue(stopped.accepted, stopped.message)
            self.assertEqual(latest_frame().state, "Stopped")

            before_reset_revision = revision
            reset = send(CommandKind.RESET)
            self.assertTrue(reset.accepted, reset.message)
            self.assertEqual(reset.session_revision, before_reset_revision + 1)
            reset_frame = latest_frame()
            self.assertEqual((reset_frame.state, reset_frame.virtual_time_ms), ("Stopped", 0))

            stale = send(CommandKind.RUN, {"cycles": 1}, expected_revision=before_reset_revision)
            self.assertFalse(stale.accepted)
            self.assertIn("phiên mô phỏng", stale.message.casefold())
            old_order = send(CommandKind.PAUSE, explicit_id=1)
            self.assertFalse(old_order.accepted)
            self.assertIn("cũ", old_order.message.casefold())
        finally:
            command_id += 1
            commands.put(Command(command_id, CommandKind.SHUTDOWN, {}, revision))
            worker.join(timeout=3)
        self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
