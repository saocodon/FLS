"""Worker command latency smoke benchmark on a 10k-op scan."""
import queue
import statistics
import threading
import time
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from types import SimpleNamespace
import unittest

from PySide6.QtWidgets import QApplication
from fls.compiler.validator import compile_source

from fls.engine.protocol import Command, CommandKind
from fls.engine.worker import worker_main
from fls.ui.ladder_scene import LadderView


class ResponseLatencyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_pause_stop_force_and_observation_ack_p95(self):
        commands, acks, frames = queue.Queue(), queue.Queue(), queue.Queue(2)
        worker = threading.Thread(target=worker_main, args=(commands, acks, frames), daemon=True)
        worker.start()
        revision = 0
        command_id = 0

        def send(kind, payload=None, timeout=2):
            nonlocal command_id
            command_id += 1
            started = time.perf_counter()
            commands.put(Command(command_id, kind, payload or {}, revision))
            ack = acks.get(timeout=timeout)
            self.assertTrue(ack.accepted, ack.message)
            return (time.perf_counter() - started) * 1000

        try:
            body = "\n".join("RD X0.0" for _ in range(10_000))
            commands.put(Command(1, CommandKind.LOAD,
                {"source": f"SUB 1\n{body}\nWRT Y0.0\nSUB 2\nSUB 64"}, 0))
            command_id = 1
            loaded = acks.get(timeout=10)
            self.assertTrue(loaded.accepted, loaded.message)
            revision = loaded.session_revision

            durations = {"force": [], "pause": [], "stop": []}
            for sample in range(10):
                run_ms = send(CommandKind.RUN, {"continuous": True})
                self.assertLess(run_ms, 1000)
                durations["force"].append(send(CommandKind.SET_FORCE,
                    {"address": "Y0.0", "value": bool(sample % 2)}))
                durations["pause"].append(send(CommandKind.PAUSE))
                durations["stop"].append(send(CommandKind.STOP))
                self.assertTrue(frames.get(timeout=2).cycle >= 0)

            p95 = {name: sorted(values)[-1] for name, values in durations.items()}
            self.assertTrue(all(value < 1000 for value in p95.values()), p95)
            self.assertTrue(all(statistics.median(values) < 250 for values in durations.values()), durations)
        finally:
            command_id += 1
            commands.put(Command(command_id, CommandKind.SHUTDOWN, {}, revision))
            worker.join(timeout=3)
        self.assertFalse(worker.is_alive())

    def test_200_rung_signal_display_update_and_visible_paint_p95(self):
        source = "\n".join(line for index in range(200)
                           for line in ("RD X0.0", f"WRT Y{index // 8}.{index % 8}"))
        source += "\nSUB 1\nSUB 2\nSUB 64"
        compiled = compile_source(source)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        view = LadderView()
        view.resize(1366, 768)
        view.set_program(compiled.program)
        view.show()
        self.app.processEvents()
        samples = []
        try:
            for cycle in range(20):
                on = cycle % 2 == 0
                values = {"X0": (1 if on else 0, 1 if on else 0, 1 if on else 0)}
                for byte in range(25):
                    values[f"Y{byte}"] = (0, 0xFF if on else 0, None)
                frame = SimpleNamespace(cycle=cycle + 1,
                    trace=tuple((index * 2, on, on) for index in range(200)),
                    marks=tuple((index, "executed") for index in range(400)),
                    values=values, forces=())
                started = time.perf_counter()
                view.set_frame(frame)
                view.viewport().repaint()
                self.app.processEvents()
                samples.append((time.perf_counter() - started) * 1000)
            p95 = sorted(samples)[-1]
            self.assertLess(p95, 100, f"200-rung signal display p95 {p95:.1f} ms")
            self.assertEqual(len(view.rung_items), 200)
        finally:
            view.close()
            self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
