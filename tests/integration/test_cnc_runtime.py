"""Worker-level CNC fixture revision, pending and lifecycle ordering."""
import queue
import threading
import unittest

from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.engine.protocol import CncFixtureAck, Command, CommandKind
from fls.engine.session import SeedPatch
from fls.engine.worker import worker_main


class CncRuntimeWorkerTests(unittest.TestCase):
    def test_fixture_revision_replaces_pending_reply_and_lifecycle_is_ordered(self):
        commands, acknowledgements, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        worker = threading.Thread(target=worker_main,
                                  args=(commands, acknowledgements, frames), daemon=True)
        worker.start()
        command_id = 0
        revision = 0

        def send(kind, payload=None):
            nonlocal command_id, revision
            command_id += 1
            commands.put(Command(command_id, kind, payload or {}, revision))
            ack = acknowledgements.get(timeout=3)
            self.assertEqual(ack.command_id, command_id)
            revision = ack.session_revision
            return ack

        def frame():
            result = frames.get(timeout=3)
            while not frames.empty():
                result = frames.get_nowait()
            return result

        first = CncFixtureSet(1, ("external-input",), (
            CncResponse(42, None, bytes((1, 2, 3)), bytes((7, 8, 9)), 0, 50,
                        "obsolete response", effective_cycle=50),), provenance="fixture one")
        second = CncFixtureSet(2, ("external-input",), (
            CncResponse(42, None, bytes((1, 2, 3)), bytes((21, 22, 23)), 0, 2,
                        "replacement response", effective_cycle=3),), provenance="fixture two")
        third = CncFixtureSet(3, ("external-input",), (
            CncResponse(42, None, bytes((1, 2, 3)), bytes((31, 32, 33)), 0, 90,
                        "future response", effective_cycle=100),), provenance="fixture three")
        try:
            loaded = send(CommandKind.LOAD, {
                "source": "SUB 1\nRD X0.0\nSUB 42\nR100\nWRT Y0.0\nSUB 2\nSUB 64",
                "cnc_fixtures": first,
                "seed_patches": (SeedPatch("R", 100, bytes((1, 1, 2, 3))),),
            })
            self.assertTrue(loaded.accepted, loaded.message)
            incompatible = CncFixtureSet(2, ("window",), (), provenance="wrong option")
            rejected = send(CommandKind.SET_CNC_FIXTURE, {"fixture": incompatible})
            self.assertFalse(rejected.accepted)
            self.assertIn("missing options: external-input", rejected.message)
            self.assertTrue(send(CommandKind.SET_INPUT, {"address": "X0.0", "value": True}).accepted)
            self.assertTrue(send(CommandKind.RUN, {"cycles": 1}).accepted)
            pending = frame()
            self.assertEqual(pending.cnc_states, (("EXIN/42", "pending", 1),))

            self.assertTrue(send(CommandKind.PAUSE).accepted)
            changed = send(CommandKind.SET_CNC_FIXTURE, {"fixture": second})
            self.assertTrue(changed.accepted, changed.message)
            self.assertEqual(changed.result, CncFixtureAck(2))
            self.assertEqual(frame().cnc_fixture_revision, 2)

            stale = send(CommandKind.SET_CNC_FIXTURE, {"fixture": first})
            self.assertFalse(stale.accepted)
            self.assertIn("Stale CNC fixture revision", stale.message)
            self.assertEqual(stale.session_revision, revision)

            self.assertTrue(send(CommandKind.SET_FORCE, {"address": "X0.1", "value": True}).accepted)
            self.assertTrue(send(CommandKind.RUN, {"cycles": 3}).accepted)
            completed = frame()
            self.assertEqual(completed.cnc_fixture_revision, 2)
            self.assertEqual(completed.cnc_states, (("EXIN/42", "completed", 2),))
            self.assertEqual(completed.cnc_results[-1],
                             ("EXIN/42", "R100", 0, bytes((21, 22, 23))))
            self.assertEqual(completed.forces, (("X0.1", True),))

            self.assertTrue(send(CommandKind.SET_CNC_FIXTURE, {"fixture": third}).accepted)
            self.assertTrue(send(CommandKind.SET_INPUT, {"address": "X0.0", "value": False}).accepted)
            self.assertTrue(send(CommandKind.RUN, {"cycles": 1}).accepted)
            self.assertTrue(send(CommandKind.SET_INPUT, {"address": "X0.0", "value": True}).accepted)
            self.assertTrue(send(CommandKind.RUN, {"cycles": 1}).accepted)
            self.assertEqual(frame().cnc_states, (("EXIN/42", "pending", 3),))
            self.assertTrue(send(CommandKind.STOP).accepted)
            stopped = frame()
            self.assertEqual(stopped.cnc_states, ())
            self.assertTrue(send(CommandKind.RESET).accepted)
            reset = frame()
            self.assertEqual(reset.cnc_results, ())
            self.assertEqual(reset.forces, ())
        finally:
            command_id += 1
            commands.put(Command(command_id, CommandKind.SHUTDOWN, {}, revision))
            worker.join(timeout=3)
        self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
