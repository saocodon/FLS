"""Reproducible offscreen diagnostics, not monitor-presented frame latency."""
import argparse
import cProfile
import json
import math
import os
import platform
import pstats
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from time import perf_counter

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6 import __version__ as qt_version
from PySide6.QtGui import QFont, QFontDatabase, QFontInfo
from PySide6.QtWidgets import QApplication
from fls.compiler.validator import compile_source
from fls.domain.addresses import Address
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.protocol import Observation
from fls.engine.session import RuntimeSession
from fls.ui.ladder_scene import LadderView


def measure(call, n):
    samples = []
    for _ in range(n):
        start = perf_counter()
        call()
        samples.append((perf_counter() - start) * 1000)
    return {"n": n, "median_ms": round(median(samples), 3),
            "p95_ms": round(sorted(samples)[math.ceil(n * .95) - 1], 3),
            "max_ms": round(max(samples), 3)}


def profile(call):
    profiler = cProfile.Profile()
    profiler.enable()
    for _ in range(3):
        call()
    profiler.disable()
    rows = [{"function": f"{Path(file).name}:{line}:{name}", "calls": values[1],
             "own_ms": round(values[2] * 1000, 3), "cumulative_ms": round(values[3] * 1000, 3)}
            for (file, line, name), values in pstats.Stats(profiler).stats.items() if "fls" in file]
    return sorted(rows, key=lambda row: row["cumulative_ms"], reverse=True)[:12]


class PaintView(LadderView):
    def __init__(self):
        self.paints = 0
        super().__init__()

    def paintEvent(self, event):
        self.paints += 1
        super().paintEvent(event)


def run_case(app, count, branched, n):
    lines = []
    for i in range(count):
        lines.append(f"RD X0.{i % 8}")
        if branched:
            lines.extend((f"AND.NOT X1.{i % 8}", f"RD.STK X2.{i % 8}", "OR.STK"))
        lines.append(f"WRT Y{i // 8}.{i % 8}")
    source = "\n".join((*lines, "SUB 1", "SUB 2", "SUB 64"))
    compile_times = measure(lambda: compile_source(source), n)
    result = compile_source(source)
    if not result.valid:
        raise ValueError(result.diagnostics)
    view = PaintView()
    view.resize(1366, 768)
    view.show()
    app.processEvents()
    build = measure(lambda: view.set_program(result.program), 1)
    app.processEvents()
    memory = MemoryStore(memory_profile("D").areas)
    session = RuntimeSession(memory=memory)
    session.load(result.program, memory)
    session.run(1)
    scans = measure(lambda: session.run(1), n)
    sampling = measure(lambda: session.inputs.begin_cycle(0), n)
    keys = {Address(op.area, op.byte) for ins in result.program.instructions
            for op in ins.operands if isinstance(op, Address)}
    frames = []
    for value in (0x55, 0xAA):
        for byte in range(3):
            memory.write(Address("X", byte), value)
        session.run(1)
        frames.append(Observation(1, "Paused", session.virtual_time_ms,
                      session.virtual_time_ms // session.cycle_ms,
                      {str(a): (memory.read(a), memory.read(a), session.inputs.sampled.get((a.area, a.byte)))
                       for a in keys}, (), (),
                      trace=tuple((i, cond, out) for i, (cond, out) in session.trace.items()),
                      marks=tuple(session.marks.items())))
    iteration = 0

    def update():
        nonlocal iteration
        iteration += 1
        view.set_frame(frames[iteration % 2])

    update()
    app.processEvents()
    updates = measure(update, n)
    app.processEvents()
    scroll_iteration = 0

    def scroll():
        nonlocal scroll_iteration
        scroll_iteration += 1
        bar = view.verticalScrollBar()
        bar.setValue(round(bar.maximum() * ((scroll_iteration % 31) + 1) / 32))
        app.processEvents()

    view.paints = 0
    paused = measure(scroll, 30)
    paused_paints = view.paints

    def running_scroll():
        update()
        scroll()

    running = measure(running_scroll, n)
    case = {"rungs": count, "shape": "branch" if branched else "simple",
            "instructions": len(result.program.instructions), "scene_items": len(view.scene().items()),
            "compile": compile_times, "initial_scene_build": build,
            "scan": scans, "input_sampling_only": sampling,
            "sampled_input_bytes": len(session.inputs.sampled), "set_frame_only": updates,
            "paused_scroll_and_event_paint": paused, "paused_scroll_paint_events": paused_paints,
            "update_then_scroll_and_event_paint": running}
    if count == 300:
        case["scan_profile_3_calls"] = profile(lambda: session.run(1))
        case["update_profile_3_calls"] = profile(update)
    view.close()
    view.deleteLater()
    app.processEvents()
    return case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rungs", nargs="+", type=int, default=[100, 300, 1000])
    parser.add_argument("--samples", type=int, default=5)
    parser.add_argument("--output", type=Path, default=Path("tmp/performance-review.json"))
    args = parser.parse_args()
    if args.samples < 1 or any(n < 1 or n > 1024 for n in args.rungs):
        parser.error("positive samples and 1..1024 rungs required")
    app = QApplication.instance() or QApplication([])
    font_file = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / "consola.ttf"
    font_id = QFontDatabase.addApplicationFont(str(font_file)) if font_file.exists() else -1
    font = QFont("Consolas", 16)
    font_available = font_id >= 0 and "Consolas" in QFontDatabase.applicationFontFamilies(font_id)
    report = {"timestamp_utc": datetime.now(timezone.utc).isoformat(),
              "environment": {"os": platform.platform(), "python": platform.python_version(),
                              "pyside": qt_version, "logical_cpus": os.cpu_count(),
                              "ladder_font": "Consolas", "ladder_font_available": font_available,
                              "font_point_size": font.pointSize(), "font_resolved_family": QFontInfo(font).family(),
                              "qt_platform": os.environ["QT_QPA_PLATFORM"], "window": [1366, 768]},
              "limitations": ["Offscreen timings exclude compositor/monitor presentation, physical wheel input and IPC.",
                              "Other processes were not stopped; small samples are diagnostic, not acceptance.",
                              "set_frame excludes event-paint time; combined update+scroll drives the Qt event loop without a spawned worker."],
              "cases": []}
    for branched in (False, True):
        for count in args.rungs:
            case = run_case(app, count, branched, args.samples)
            report["cases"].append(case)
            print(json.dumps(case, ensure_ascii=False), flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
