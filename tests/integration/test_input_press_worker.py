"""Momentary input press/release commands cross the worker boundary safely."""
import queue
import threading
import unittest

from fls.engine.protocol import Command, CommandKind
from fls.engine.worker import worker_main


class InputPressWorkerTests(unittest.TestCase):
    def test_press_release_and_stop_publish_consistent_input_image(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        worker = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        worker.start()
        revision = 0
        try:
            commands.put(Command(1, CommandKind.LOAD,
                {"source": "SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64"}, 0))
            loaded = acks.get(timeout=3)
            self.assertTrue(loaded.accepted, loaded.message)
            revision = loaded.session_revision
            commands.put(Command(2, CommandKind.PRESS_INPUT,
                {"address": "X0.0", "token": "mouse-1"}, revision))
            self.assertTrue(acks.get(timeout=3).accepted)
            commands.put(Command(3, CommandKind.RUN, {"cycles": 1}, revision))
            self.assertTrue(acks.get(timeout=3).accepted)
            pressed = frames.get(timeout=3)
            self.assertEqual(pressed.values["X0"][0] & 1, 1)
            self.assertEqual(pressed.values["X0"][2] & 1, 1)

            commands.put(Command(4, CommandKind.RELEASE_INPUT, {"token": "mouse-1"}, revision))
            self.assertTrue(acks.get(timeout=3).accepted)
            commands.put(Command(5, CommandKind.RUN, {"cycles": 1}, revision))
            self.assertTrue(acks.get(timeout=3).accepted)
            released = frames.get(timeout=3)
            self.assertEqual(released.values["X0"][0] & 1, 0)
            self.assertEqual(released.values["X0"][2] & 1, 0)

            commands.put(Command(6, CommandKind.PRESS_INPUT,
                {"address": "X0.0", "token": "mouse-2"}, revision))
            self.assertTrue(acks.get(timeout=3).accepted)
            commands.put(Command(7, CommandKind.STOP, {}, revision))
            self.assertTrue(acks.get(timeout=3).accepted)
            self.assertEqual(frames.get(timeout=3).values["X0"][0] & 1, 0)
            commands.put(Command(8, CommandKind.SHUTDOWN, {}, revision))
            self.assertTrue(acks.get(timeout=3).accepted)
        finally:
            if worker.is_alive():
                commands.put(Command(99, CommandKind.SHUTDOWN, {}, revision))
            worker.join(timeout=3)
        self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
