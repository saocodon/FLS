"""Opt-in desktop run; requires a visible Windows Qt session and real monitor."""
import json
import gc
import os
import platform
import statistics
import time
import tracemalloc
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if os.environ.get("FLS_RUN_REAL_WINDOW_PERF") == "1":
    os.environ.pop("QT_QPA_PLATFORM", None)
else:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtWidgets import QApplication, QMainWindow

from fls.compiler.validator import compile_source
from fls.domain.fanuc_document import FanucDocument
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.cnc_fixture import CncFixtureSet, CncResponse
from fls.engine.session import RuntimeSession
from fls.ui.ladder_scene import LadderView


ROOT = Path(__file__).resolve().parents[2]


@unittest.skipUnless(os.environ.get("FLS_RUN_REAL_WINDOW_PERF") == "1",
                     "Set FLS_RUN_REAL_WINDOW_PERF=1 in an interactive desktop session")
class HienRealWindowPerformanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        if cls.app.platformName().lower() in {"offscreen", "minimal", "minimalvnc"}:
            raise RuntimeError("A visible Windows Qt platform is required for this run")

    def make_session(self, document, program):
        expected = json.loads((ROOT / "tests" / "fixtures" / "hien" / "expected.json").read_text(encoding="utf-8"))
        profile = memory_profile("B", machine_managed_io_passthrough=True)
        memory = MemoryStore(profile.areas)
        session = RuntimeSession(memory=memory)
        data = expected["cnc_fixture"]
        response = CncResponse(51, data["WINDR_51_function"],
            int(data["WINDR_axis_request"]).to_bytes(2, "little", signed=True),
            b"".join(int(value).to_bytes(4, "little", signed=True)
                     for value in data["WINDR_response_coordinates_i32"]), 0, 0,
            "HIEN manual-derived real-window equivalence fixture")
        fixture = CncFixtureSet(data["revision"], tuple(data["options"]), (response,),
            tuple(data["coordinates_i32"]), data["display_capacity"], data["provenance"])
        session.load(program, memory, profile_name="B", cnc_fixtures=fixture)
        memory.write(Address("R", 700), expected["memory_seed"]["R700/2"], 2)
        memory.write(Address("R", 708), expected["memory_seed"]["R708/2:signed"], 2, signed=True)
        session.seed_bytes = {area: bytes(data) for area, data in memory.data.items()}
        return session

    def test_696_network_scroll_zoom_force_and_viewport_invariance(self):
        document = FanucDocument((ROOT / "HIEN.txt").read_bytes())
        compiled = compile_source(document.editor_text, profile_context=document.profile,
                                  message_context=document.messages)
        self.assertTrue(compiled.valid, compiled.diagnostics)
        window = QMainWindow()
        view = LadderView(window)
        window.setCentralWidget(view)
        window.resize(1366, 768)
        view.set_symbols(document.symbols)
        view.set_program(compiled.program)
        window.show()
        self.app.processEvents()
        if not window.isVisible():
            raise RuntimeError("The real-window performance run requires a visible window")
        self.assertEqual(sum(label.startswith("N") and label[1:6].isdigit()
                             for label in view.section_labels), 696)
        self.assertEqual(len(view.rungs), 714)
        # Warm the actual viewport, font cache, layout and compositor.
        self.app.processEvents()
        time.sleep(5)
        self.app.processEvents()
        baseline, viewport_session = self.make_session(document, compiled.program), self.make_session(document, compiled.program)
        scroll_ms, zoom_ms, force_ms = [], [], []
        try:
            viewport = view.viewport()
            position = QPoint(viewport.width() // 2, viewport.height() // 2)
            global_position = QPointF(viewport.mapToGlobal(position))
            # Sample Python allocation growth separately. Keeping tracemalloc
            # active during millions of ladder-instruction allocations distorts
            # the 1,000-scan runtime by orders of magnitude.
            tracemalloc.start()
            for index in range(25):
                view.set_frame(type("Frame", (), {"cycle": index + 1, "trace": (),
                    "marks": (), "values": {},
                    "forces": (("Y0.0", bool(index % 2)),)})())
                viewport.repaint()
                self.app.processEvents()
            _current, peak_bytes = tracemalloc.get_traced_memory()
            first_scroll_retained = None
            max_scroll_retained = 0
            for _ in range(10):
                view.verticalScrollBar().setValue(view.verticalScrollBar().maximum())
                self.app.processEvents()
                view.verticalScrollBar().setValue(0)
                self.app.processEvents()
                gc.collect()
                retained, _peak = tracemalloc.get_traced_memory()
                if first_scroll_retained is None:
                    first_scroll_retained = retained
                max_scroll_retained = max(max_scroll_retained, retained)
            self.assertLessEqual(max_scroll_retained, first_scroll_retained * 1.10)
            tracemalloc.stop()

            for index in range(100):
                event = QWheelEvent(QPointF(position), global_position, QPoint(),
                    QPoint(0, -120 if index % 2 else 120), Qt.MouseButton.NoButton,
                    Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
                started = time.perf_counter()
                self.app.sendEvent(viewport, event)
                self.app.processEvents()
                scroll_ms.append((time.perf_counter() - started) * 1000)
            for index in range(100):
                event = QWheelEvent(QPointF(position), global_position, QPoint(),
                    QPoint(0, -120 if index % 2 else 120), Qt.MouseButton.NoButton,
                    Qt.KeyboardModifier.ControlModifier, Qt.ScrollPhase.NoScrollPhase, False)
                started = time.perf_counter()
                self.app.sendEvent(viewport, event)
                self.app.processEvents()
                zoom_ms.append((time.perf_counter() - started) * 1000)
            for index in range(100):
                state = ("Y0.0", bool(index % 2))
                frame = type("Frame", (), {"cycle": index + 1, "trace": (), "marks": (),
                    "values": {}, "forces": (state,)})()
                started = time.perf_counter()
                view.set_frame(frame)
                viewport.repaint()
                self.app.processEvents()
                force_ms.append((time.perf_counter() - started) * 1000)
            # Keep the visible window responsive while the non-UI baseline
            # session scans in the background. A single run(1000) on the Qt
            # thread makes Windows label the window as hung even though the
            # runtime is making progress.
            baseline_started = time.perf_counter()
            with ThreadPoolExecutor(max_workers=1) as executor:
                baseline_future = executor.submit(baseline.run, 1000)
                while not baseline_future.done():
                    self.app.processEvents()
                    time.sleep(0.005)
                baseline_future.result()
            baseline_ms = (time.perf_counter() - baseline_started) * 1000
            viewport_started = time.perf_counter()
            viewport_events = 0
            # Run the unchanged 1,000-scan workload as one call, while the Qt
            # thread continues to scroll/zoom and paint force changes. Calling
            # run(1) a thousand times rebuilt scheduler/control metadata each
            # time and made the benchmark measure Python setup, not viewport
            # invariance under a continuous runtime session.
            with ThreadPoolExecutor(max_workers=1) as executor:
                viewport_future = executor.submit(viewport_session.run, 1000)
                while not viewport_future.done() or viewport_events < 50:
                    self.app.processEvents()
                    if viewport_events < 50:
                        modifier = (Qt.KeyboardModifier.ControlModifier
                                    if viewport_events % 2 else Qt.KeyboardModifier.NoModifier)
                        delta = -120 if viewport_events % 4 < 2 else 120
                        event = QWheelEvent(QPointF(position), global_position, QPoint(),
                            QPoint(0, delta), Qt.MouseButton.NoButton, modifier,
                            Qt.ScrollPhase.NoScrollPhase, False)
                        self.app.sendEvent(viewport, event)
                        view.set_frame(type("Frame", (), {"cycle": viewport_events + 1,
                            "trace": (), "marks": (), "values": {},
                            "forces": (("Y0.0", bool(viewport_events % 2)),)})())
                        viewport.repaint()
                        self.app.processEvents()
                        viewport_events += 1
                    if not viewport_future.done():
                        time.sleep(0.005)
                viewport_future.result()
            viewport_ms = (time.perf_counter() - viewport_started) * 1000
            self.assertEqual(baseline.virtual_time_ms, viewport_session.virtual_time_ms)
            self.assertEqual({key: bytes(value) for key, value in baseline.memory.data.items()},
                             {key: bytes(value) for key, value in viewport_session.memory.data.items()})
            self.assertEqual(baseline.counters, viewport_session.counters)
            self.assertEqual(baseline.variable_timers, viewport_session.variable_timers)
        finally:
            tracemalloc.stop()
            window.close()
            self.app.processEvents()

        def summarize(values):
            ordered = sorted(values)
            return {"median_ms": statistics.median(ordered),
                    "p95_ms": ordered[max(0, int(0.95 * len(ordered)) - 1)],
                    "max_ms": max(ordered)}

        report = {"platform": platform.platform(), "python": platform.python_version(),
            "qt_platform": QApplication.platformName(), "window": [1366, 768],
            "networks": 696, "rungs": 714, "warmup_seconds": 5, "events_each": 100,
            "scroll": summarize(scroll_ms), "zoom": summarize(zoom_ms),
            "force_paint": summarize(force_ms), "peak_traced_python_bytes": peak_bytes,
            "python_retained_bytes_after_first_scroll_roundtrip": first_scroll_retained,
            "python_max_retained_bytes_after_ten_roundtrips": max_scroll_retained,
            "baseline_1000_scan_ms": baseline_ms,
            "viewport_1000_scan_ms": viewport_ms,
            "viewport_events_during_scan": viewport_events,
            "logical_equivalence_scans": 1000,
            "timing_method": "Event dispatch to Qt processEvents return; force timing also requests repaint.",
            "limitations": [
                "Event timing is a Qt event-loop proxy, not compositor or physical display presentation timing.",
                "Tracemalloc excludes Qt/C++ heap and GPU compositor allocations.",
                "This HIEN workload does not cover every SC-009/SC-010 synthetic load or running-state input case."]}
        target = ROOT / "tmp" / "hien-real-window-perf.json"
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        self.assertTrue(target.is_file())


if __name__ == "__main__":
    unittest.main()
