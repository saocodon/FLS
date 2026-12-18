import queue
import threading
import unittest
import multiprocessing as mp
import time
from fls.engine.protocol import Command, CommandKind
from fls.engine.worker import worker_main
from fls.domain.fanuc_document import ProfileMetadata
from fls.engine.session import SeedPatch


class WorkerProtocolTests(unittest.TestCase):
    def test_load_carries_profile_and_rejects_unknown_model(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue()
        thread = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        thread.start()
        source = 'SUB 1\nRD X0.0\nTMR 251\nWRT Y0.0\nSUB 2\nSUB 64'
        profile = ProfileMetadata('0i-F PMC(MEM-B)', 'BCD', {}, 'test')
        commands.put(Command(1, CommandKind.LOAD, {'source': source, 'profile': profile}, 0))
        loaded = acks.get(timeout=2)
        self.assertTrue(loaded.accepted, loaded.message)
        self.assertEqual(loaded.result.program.profile_context.counter_data_type, 'BCD')
        commands.put(Command(2, CommandKind.RUN, {'cycles': 1}, loaded.session_revision))
        failed = acks.get(timeout=2)
        self.assertFalse(failed.accepted)
        self.assertIn('Memory-B', failed.message)
        commands.put(Command(3, CommandKind.STOP, {}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        unknown = ProfileMetadata('unrecognized', 'BCD', {}, 'test')
        commands.put(Command(4, CommandKind.LOAD, {'source': source, 'profile': unknown}, loaded.session_revision))
        rejected = acks.get(timeout=2)
        self.assertFalse(rejected.accepted)
        self.assertEqual(rejected.session_revision, loaded.session_revision)
        commands.put(Command(5, CommandKind.SHUTDOWN, {}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        thread.join(timeout=2)

    def test_load_applies_seed_patches_and_0i_f_managed_io_profile(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue()
        thread = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        thread.start()
        source = 'SUB 1\nRD X1000.0\nWRT Y1000.0\nSUB 2\nSUB 64'
        profile = ProfileMetadata('0i-F PMC(MEM-B)', 'BCD', {}, 'test')
        commands.put(Command(1, CommandKind.LOAD, {
            'source': source, 'profile': profile,
            'seed_patches': (SeedPatch('X', 1000, b'\x01'),)
        }, 0))
        loaded = acks.get(timeout=2)
        self.assertTrue(loaded.accepted, loaded.message)
        commands.put(Command(2, CommandKind.RUN, {'cycles': 1}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        frame = frames.get(timeout=2)
        self.assertEqual(frame.values['Y1000'][:2], (1, 1))
        commands.put(Command(3, CommandKind.SHUTDOWN, {}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        thread.join(timeout=2)
        self.assertFalse(thread.is_alive())

    def test_validate_load_run_and_shutdown_acknowledge(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue()
        thread = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        thread.start()
        source = "SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64"
        commands.put(Command(1, CommandKind.VALIDATE, {"source": source}, 0))
        validate = acks.get(timeout=2)
        self.assertTrue(validate.accepted)
        self.assertTrue(validate.result.valid)
        commands.put(Command(2, CommandKind.LOAD, {"source": source}, 0))
        loaded = acks.get(timeout=2)
        self.assertTrue(loaded.accepted, loaded.message)
        commands.put(Command(3, CommandKind.LOAD, {"source": "RD X0.8"}, loaded.session_revision))
        rejected = acks.get(timeout=2)
        self.assertFalse(rejected.accepted)
        self.assertEqual(rejected.session_revision, loaded.session_revision)
        commands.put(Command(4, CommandKind.SET_INPUT, {"address": "X0.0", "value": False}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        commands.put(Command(5, CommandKind.SET_FORCE, {"address": "Y0.0", "value": True}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        commands.put(Command(6, CommandKind.RUN, {"cycles": 1}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        frame = frames.get(timeout=2)
        self.assertEqual(frame.virtual_time_ms, 8)
        self.assertEqual(frame.values["Y0"][:2], (0, 1))
        commands.put(Command(7, CommandKind.SHUTDOWN, {}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        thread.join(timeout=2)
        self.assertFalse(thread.is_alive())

    def test_pageable_memory_read_force_overlay_and_typed_single_write(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        thread = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        thread.start()
        commands.put(Command(1, CommandKind.LOAD,
            {"source": "SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64"}, 0))
        loaded = acks.get(timeout=2)
        self.assertTrue(loaded.accepted, loaded.message)
        revision = loaded.session_revision
        commands.put(Command(2, CommandKind.WRITE_MEMORY,
            {"address": "R2", "width": 2, "value": -12, "signed": True}, revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        commands.put(Command(3, CommandKind.SET_FORCE, {"address": "R2.0", "value": True}, revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        commands.put(Command(4, CommandKind.READ_MEMORY,
            {"area": "R", "start": 0, "count": 4}, revision))
        page = acks.get(timeout=2)
        self.assertTrue(page.accepted, page.message)
        self.assertEqual(page.result.values[2:], ((244, 245, None), (255, 255, None)))
        commands.put(Command(5, CommandKind.WRITE_MEMORY,
            {"address": "X0", "width": 1, "value": 1}, revision))
        self.assertFalse(acks.get(timeout=2).accepted)
        commands.put(Command(6, CommandKind.SHUTDOWN, {}, revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        thread.join(timeout=2)
        self.assertFalse(thread.is_alive())

    def test_timer_current_state_is_in_observation_frame(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        thread = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        thread.start()
        source = "SUB 1\nRD X0.0\nSUB 24\n1\n8\nWRT Y0.0\nSUB 2\nSUB 64"
        commands.put(Command(1, CommandKind.LOAD, {"source": source}, 0))
        loaded = acks.get(timeout=2)
        self.assertTrue(loaded.accepted, loaded.message)
        commands.put(Command(2, CommandKind.SET_INPUT, {"address": "X0.0", "value": True},
                             loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        commands.put(Command(3, CommandKind.RUN, {"cycles": 1}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        frame = frames.get(timeout=2)
        self.assertEqual(frame.timer_states, (("TMRB/1", 0, 8, False),))
        commands.put(Command(4, CommandKind.SHUTDOWN, {}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        thread.join(timeout=2)

    def test_stop_cancels_large_table_scan_without_partial_result_write(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        thread = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        thread.start()
        source = ("SUB 1\nRD.NOT X0.0\nSUB 242\n9000\nD100\n0\n1\nD200\n"
                  "SUB 2\nSUB 64")
        commands.put(Command(1, CommandKind.LOAD, {"source": source,
            "seed_patches": (SeedPatch("D", 200, bytes((0x5A, 0xA5))),)}, 0))
        loaded = acks.get(timeout=3)
        self.assertTrue(loaded.accepted, loaded.message)
        revision = loaded.session_revision
        commands.put(Command(2, CommandKind.RUN, {"cycles": 1}, revision))
        commands.put(Command(3, CommandKind.STOP, {}, revision))
        run_ack = acks.get(timeout=3)
        stop_ack = acks.get(timeout=3)
        self.assertEqual((run_ack.command_id, stop_ack.command_id), (2, 3))
        self.assertTrue(run_ack.accepted, run_ack.message)
        self.assertTrue(stop_ack.accepted, stop_ack.message)
        commands.put(Command(4, CommandKind.READ_MEMORY,
            {"area": "D", "start": 200, "count": 2}, revision))
        read = acks.get(timeout=3)
        self.assertTrue(read.accepted, read.message)
        self.assertEqual(tuple(item[0] for item in read.result.values), (0x5A, 0xA5))
        commands.put(Command(5, CommandKind.SHUTDOWN, {}, revision))
        self.assertTrue(acks.get(timeout=3).accepted)
        thread.join(timeout=3)
        self.assertFalse(thread.is_alive())

    def test_continuous_worker_publishes_latest_frame_and_pauses_at_scan_boundary(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        thread = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        thread.start()
        source = "SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64"
        commands.put(Command(1, CommandKind.LOAD, {"source": source}, 0))
        loaded = acks.get(timeout=2)
        self.assertTrue(loaded.accepted, loaded.message)
        commands.put(Command(2, CommandKind.RUN, {"continuous": True}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        time.sleep(0.10)
        commands.put(Command(3, CommandKind.PAUSE, {}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        final = frames.get(timeout=2)
        self.assertEqual(final.state, "Paused")
        paused_cycle = final.cycle
        self.assertGreater(paused_cycle, 1, "continuous mode must advance beyond its first scan")
        time.sleep(0.04)
        self.assertTrue(frames.empty())
        commands.put(Command(4, CommandKind.SHUTDOWN, {}, loaded.session_revision))
        self.assertTrue(acks.get(timeout=2).accepted)
        thread.join(timeout=2)
        self.assertFalse(thread.is_alive())
        self.assertGreater(paused_cycle, 0)

    def test_windows_spawn_worker_smoke(self):
        context = mp.get_context("spawn")
        commands, acks, frames = context.Queue(8), context.Queue(8), context.Queue(2)
        process = context.Process(target=worker_main, args=(commands, acks, frames), daemon=True)
        process.start()
        try:
            source = "SUB 1\nRD X0.0\nWRT Y0.0\nSUB 2\nSUB 64"
            commands.put(Command(1, CommandKind.VALIDATE, {"source": source}, 0))
            ack = acks.get(timeout=10)
            self.assertTrue(ack.accepted)
            self.assertTrue(ack.result.valid)
            commands.put(Command(2, CommandKind.LOAD, {"source": source}, 0))
            # Windows spawn and command acknowledgements can be delayed when
            # the full Qt/offscreen suite leaves the host under CPU load.
            loaded = acks.get(timeout=10)
            self.assertTrue(loaded.accepted, loaded.message)
            commands.put(Command(3, CommandKind.RUN, {"continuous": True}, loaded.session_revision))
            self.assertTrue(acks.get(timeout=15).accepted)
            time.sleep(0.06)
            commands.put(Command(4, CommandKind.PAUSE, {}, loaded.session_revision))
            self.assertTrue(acks.get(timeout=15).accepted)
            deadline = time.monotonic() + 15
            final = frames.get(timeout=15)
            while final.state != "Paused" and time.monotonic() < deadline:
                final = frames.get(timeout=max(0.01, deadline - time.monotonic()))
            self.assertEqual(final.state, "Paused")
            self.assertGreater(final.cycle, 0)
            commands.put(Command(5, CommandKind.SHUTDOWN, {}, loaded.session_revision))
            self.assertTrue(acks.get(timeout=15).accepted)
        finally:
            process.join(timeout=5)
            if process.is_alive(): process.terminate(); process.join(timeout=1)
            commands.close(); acks.close(); frames.close()
        self.assertFalse(process.is_alive())


if __name__ == "__main__": unittest.main()
