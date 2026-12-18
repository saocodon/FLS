# US1–US3 acceptance evidence

Updated: 2026-11-15 (Asia/Saigon)

The latest full automated discovery completed **589 tests: 587 passed, 2 skipped** on Windows with
CPython 3.13.5 and PySide6 6.12.0 using:

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests -q
```

The real Qt-window/application-process smoke is opt-in to keep full discovery
stable under Windows spawn load. Run it directly with:

```powershell
$env:FLS_RUN_QT_SMOKE = "1"
.venv/Scripts/python.exe -m unittest tests.integration.test_application_lifecycle -q
```

The run includes the Windows spawn-worker smoke check, source-to-Ladder and
force/input journeys, deterministic 1,000-scan equivalence, HIEN's 1,000-scan
characterization, 696-network rendering, scroll/zoom state retention, Stop
responsiveness, bounded scene-item counts, network edit transactions, and
full-options export protection tests. It also executes all 211 non-CNC active
SUB help examples after applying documented seeds to stateful examples, checks
counter/rotor/table results, and verifies false-condition JMPB/JMPC fall-through.
These runtime examples are smoke coverage and do not replace T069's independent
fixtures. An instrumented nested run also exercises every one of the 123 CNC
window codes through an actual handler while its test assertions pass. The
SUB runtime audit records assertion-bearing execution for 214 of 218 active IDs,
plus separate structural control-flow evidence for END, SP, CM, and CE;
the four remaining IDs (END, SP, CM, CE) are structural markers covered through
control-flow integration. The conformance manifest records this separately from
fixture-validity and profile-matrix gates. Qt UI tests run with the offscreen
platform; they do not measure monitor presentation or physical input latency.
The HIEN 1,000-scan fixture has independent manual-derived oracles for eight
variable-timer start times, counter states/current values at scans 1, 2, and
1,000, DISPB message selection, and WINDR/28's two-axis response. The integration
test verifies CALL execution and compares all memory bytes and runtime state
after a 1,000-scan batch with 1,000 one-scan runs. This closes T112; it does not
replace the per-instruction fixtures required by T069.

The available structural benchmark is
[`after-2026-11-09.json`](../../specs/001-ladder-mnemonic-simulator/benchmarks/after-2026-11-09.json).
It records Windows 10 build 19045, CPython 3.13.5, PySide6 6.12.0, eight logical
CPUs, 1366×768, Consolas 16 pt, and Qt `offscreen`. At 1,000 branched rungs it
measured 64.9 ms median initial scene construction, 11.2 ms median scan, 6.4 ms
median frame update, 4.1 ms paused-scroll p95, and 12.4 ms combined update and
scroll p95. These are diagnostic offscreen measurements and exclude display
compositing, physical wheel input, and worker IPC in the combined update.

A visible Windows 10 run (build 19045, CPython 3.13.5, Qt Windows, 1366×768)
rendered all 696 HIEN networks/714 rungs and compared state after 1,000 scans
while processing 50 viewport events. The latest run took 147.11 seconds;
scroll/zoom/force-paint event-loop timing proxies had p95 values 24.66/28.37/
29.76 ms. Retained Python allocations changed by +0.35% across ten scroll
roundtrips. Run-to-run scan times varied substantially, and Qt/C++/GPU memory
and compositor presentation were not measured. Detailed evidence is in
[`performance-review.md`](../../specs/001-ladder-mnemonic-simulator/performance-review.md).

The 2026-11-15 rerun completed the same visible HIEN workload in 83.97 s. Event
loop p95 proxies were 5.69 ms for scroll, 7.71 ms for zoom and 9.16 ms for
force paint; Python retained allocations rose 1.27% over ten scroll
roundtrips. Functional state matched across 1,000 scans with viewport events.
These measurements are focused evidence and do not satisfy the unrun
SC-009/010 workload and presentation matrix.

The user explicitly waived the five-person, 10-minute usability walkthrough on
2026-11-15 and asked that acceptance focus on functionality and performance.
T075 is therefore closed by waiver for the human-study portion; no user ratings
or completion times are claimed. The automated interaction and performance
evidence above remains the basis for this acceptance record.






