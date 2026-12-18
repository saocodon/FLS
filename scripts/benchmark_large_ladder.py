"""Quick offscreen compile, scan, and redraw benchmark for the 300-rung demo."""
from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
from statistics import median
from time import perf_counter

from PySide6.QtWidgets import QApplication
from fls.compiler.validator import compile_source
from fls.compiler.ladder_graph import build_rungs
from fls.domain.memory import MemoryStore
from fls.domain.profile import memory_profile
from fls.engine.protocol import Observation
from fls.engine.session import RuntimeSession
from fls.ui.ladder_scene import LadderView

source = Path("examples/large-logic-300.mnemonic").read_text(encoding="utf-8")
start = perf_counter()
result = compile_source(source)
compile_ms = (perf_counter() - start) * 1000
if not result.valid:
    raise SystemExit(result.diagnostics)

app = QApplication.instance() or QApplication([])
view = LadderView()
view.resize(1440, 800)
start = perf_counter()
view.set_program(result.program)
app.processEvents()
draw_ms = (perf_counter() - start) * 1000

profile = memory_profile("D")
memory = MemoryStore(profile.areas)
session = RuntimeSession(memory=memory)
session.load(result.program, memory, profile_name="D")
scan_samples = []
for _ in range(30):
    start = perf_counter()
    session.run(1)
    scan_samples.append((perf_counter() - start) * 1000)

trace = tuple((i, False, False) for i, ins in enumerate(result.program.instructions)
              if ins.opcode in {"RD", "RD.NOT", "AND", "AND.NOT", "OR", "OR.NOT"})
marks = tuple((i, "executed") for i in range(len(result.program.instructions)))
frame = Observation(1, "Paused", 240, 30,
                    {f"X{i}": (0, 0, None) for i in range(38)}
                    | {f"Y{i}": (0, 0, None) for i in range(38)},
                    (), (), trace=trace, marks=marks)
redraw_samples = []
for _ in range(20):
    start = perf_counter()
    view.set_frame(frame)
    app.processEvents()
    redraw_samples.append((perf_counter() - start) * 1000)

print(f"rungs={len(build_rungs(result.program))} instructions={len(result.program.instructions)}")
print(f"compile_ms={compile_ms:.2f}")
print(f"initial_scene_build_ms={draw_ms:.2f} scene_items={len(view.scene().items())}")
print(f"scan_ms_median={median(scan_samples):.3f} scan_ms_max={max(scan_samples):.3f}")
print(f"full_redraw_ms_median={median(redraw_samples):.2f} redraw_ms_max={max(redraw_samples):.2f}")
view.close()


