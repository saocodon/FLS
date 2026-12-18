import unittest
from queue import Queue

from fls.engine.protocol import (Command, CommandKind, Observation, enqueue_command,
                                 observation_is_current)


class ProtocolTests(unittest.TestCase):
    def test_bounded_command_submit_never_waits_for_queue_capacity(self):
        commands = Queue(maxsize=1)
        first = Command(1, CommandKind.RUN, {"cycles": 1})
        second = Command(2, CommandKind.STOP, {})
        self.assertTrue(enqueue_command(commands, first))
        self.assertFalse(enqueue_command(commands, second))
        self.assertEqual(commands.get_nowait(), first)
        self.assertTrue(enqueue_command(commands, second))

    def test_versioned_messages_are_plain_pickleable_values(self):
        import pickle
        command = Command(3, CommandKind.SET_INPUT, {"address": "X0.0", "value": True}, 7)
        observation = Observation(7, "Paused", 8, 1, {}, (), ())
        self.assertEqual(pickle.loads(pickle.dumps(command)), command)
        self.assertEqual(pickle.loads(pickle.dumps(observation)), observation)

    def test_old_revision_and_protocol_observations_are_dropped(self):
        frame = Observation(7, "Paused", 8, 1, {}, (), ())
        self.assertTrue(observation_is_current(frame, 7))
        self.assertFalse(observation_is_current(frame, 8))
        from dataclasses import replace
        self.assertFalse(observation_is_current(replace(frame, protocol_version=0), 7))


if __name__ == "__main__":
    unittest.main()
