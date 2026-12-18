"""Responsiveness guards for watchdog faults and legal long scan work."""
import queue
import threading
import time
import unittest

from fls.engine.protocol import Command, CommandKind
from fls.engine.worker import worker_main


class StopResponsivenessTests(unittest.TestCase):
    def test_watchdog_fault_is_latched_and_requires_reset(self):
        from fls.compiler.validator import compile_source
        from fls.domain.memory import MemoryStore
        from fls.domain.profile import memory_profile
        from fls.engine.session import RuntimeSession, SimulationConfig

        source = "SUB 1\nSUB 69\nL1\nRD X0.0\nSUB 68\nL1\nSUB 2\nSUB 64"
        result = compile_source(source)
        self.assertTrue(result.valid, result.diagnostics)
        session = RuntimeSession(memory=MemoryStore(memory_profile().areas),
                                 config=SimulationConfig(watchdog_instructions_per_cycle=16))
        session.load(result.program, session.memory)
        from fls.domain.addresses import Address
        session.set_input(Address("X", 0, 0), True)
        with self.assertRaisesRegex(RuntimeError, "Watchdog"):
            session.run()
        self.assertIsNotNone(session.fault)
        with self.assertRaisesRegex(RuntimeError, "Reset"):
            session.run()

    def test_stop_acknowledged_under_one_second_during_ten_thousand_instruction_scan(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        worker = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        worker.start()
        try:
            body = "\n".join(["RD X0.0"] * 10_000)
            source = f"SUB 1\n{body}\nWRT Y0.0\nSUB 2\nSUB 64"
            commands.put(Command(1, CommandKind.LOAD, {"source": source}, 0))
            loaded = acks.get(timeout=10)
            self.assertTrue(loaded.accepted, loaded.message)
            commands.put(Command(2, CommandKind.RUN, {"continuous": True}, loaded.session_revision))
            self.assertTrue(acks.get(timeout=5).accepted)
            time.sleep(0.02)
            before = time.perf_counter()
            commands.put(Command(3, CommandKind.STOP, {}, loaded.session_revision))
            stopped = acks.get(timeout=1.0)
            elapsed = time.perf_counter() - before
            self.assertTrue(stopped.accepted, stopped.message)
            self.assertLess(elapsed, 1.0, f"STOP acknowledgement took {elapsed:.3f}s")
        finally:
            commands.put(Command(4, CommandKind.SHUTDOWN, {}, loaded.session_revision if 'loaded' in locals() else 0))
            worker.join(timeout=2)
        self.assertFalse(worker.is_alive())

    def test_stop_acknowledged_under_one_second_during_maximum_legal_movn_block(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        worker = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        worker.start()
        revision = 0
        try:
            source = "SUB 1\nRD.NOT X0.0\nSUB 45\n9999\nR0\nR10000\nSUB 2\nSUB 64"
            commands.put(Command(1, CommandKind.LOAD, {"source": source}, 0))
            loaded = acks.get(timeout=10)
            self.assertTrue(loaded.accepted, loaded.message)
            revision = loaded.session_revision
            commands.put(Command(2, CommandKind.RUN, {"continuous": True}, revision))
            self.assertTrue(acks.get(timeout=5).accepted)
            time.sleep(0.02)
            before = time.perf_counter()
            commands.put(Command(3, CommandKind.STOP, {}, revision))
            stopped = acks.get(timeout=1.0)
            elapsed = time.perf_counter() - before
            self.assertTrue(stopped.accepted, stopped.message)
            self.assertLess(elapsed, 1.0, f"STOP during 9,999-byte MOVN took {elapsed:.3f}s")
        finally:
            commands.put(Command(4, CommandKind.SHUTDOWN, {}, revision))
            worker.join(timeout=2)
        self.assertFalse(worker.is_alive())


if __name__ == "__main__":
    unittest.main()
