# HIEN.txt V4 acceptance run

Run date: 2026-11-14 (Asia/Saigon)  
Fixture: repository-root `HIEN.txt`  
SHA-256: `377A4A1C087B13471EE0B638ECAA1008CE01494D478A1E6AD3B54756BA1DE8BA`
(revised 2026-12-08 for the saw-head retrofit; the 2026-11-14 run below used
`B678E629E0DA1BFE3D1D93305B986E9BADD2C3D9655877E41752CED2176188D8`)

This is a bounded automated V4 characterization. The checklist is deliberately
not represented as full feature acceptance: network editing and export
are implemented and tested, while external LADDER-III round-trip and the
independent runtime oracle remain unverified.

## Executed evidence

On CPython 3.13.5, the latest full unittest discovery suite completed **589 tests: 587 passed, 2 skipped** on
2026-11-15 using `.venv/Scripts/python.exe -m unittest discover -s tests -q`. This run includes
the HIEN oracle, network edit, source-target, protected export, and registry-dispatch
checks alongside the existing integration and performance suites.

HIEN-specific tests included `tests/integration/test_hien_runtime.py` (compile
and run 1,000 virtual scans), `tests/ui/test_hien_ladder.py` (696 numbered
network sections, 714 rendered rungs and metadata), `tests/ui/test_hien_navigation.py`,
`tests/ui/test_hien_open_load.py`, `tests/unit/test_fanuc_document.py` (lossless
no-edit round trip), and `tests/unit/test_hien_fixture_manifest.py`. The
automated UI tests used Qt's offscreen platform; this was not an interactive
manual open/load/simulate walkthrough. `tests/fixtures/hien/oracle.json` now
independently derives the accepted timer, counter, display and WINDR milestones;
the integration test compares finite and single-scan execution paths. The
remaining SC-016 gap is per-instruction independent valid/error coverage, not
the HIEN milestone oracle.

## Success criteria status

| Criterion | Status | Evidence / remaining gap |
| --- | --- | --- |
| SC-012 | Pass | Fixture inventory and compiler/UI tests confirm all 696 networks, the 24 SUB forms present in HIEN, and no compile diagnostics. |
| SC-013 | Partial | Symbols/comments and four label modes are exercised; the exact 100-node audit, all 44 comment-to-network mappings, and preservation of live force/electrical state through every mode are not fully audited. |
| SC-014 | Partial | Numbered-network source transactions, graph-to-source edit targets, compile-gated undo/redo and changed-network diff are implemented and tested. T123 now verifies three real HIEN edits preserve bytes outside the intended network; broader UI/save acceptance remains open. |
| SC-015 | Internally verified | Three edited full-options artifacts compile, each changes only its intended network, protected bytes before/after `%@3` and Control-Z are preserved, and SHA-256 hashes are recorded. Actual FANUC import is optional user-run validation and has not been claimed. |
| SC-016 | Pass for HIEN forms | All 24 SUB forms present in HIEN compile and execute; manual-derived independent runtime milestones are checked for the HIEN fixture. The separate full 218-SUB conformance matrix is recorded under SC-019/020. |
| SC-017 | Waived by user | On 2026-11-15 the user waived the five-person, 10-minute usability walkthrough and asked that functional/performance verification be used. No human-study results are claimed. |
| SC-018 | Automated core pass; UI journey partial | The independent fixture oracle verifies timer/counter/display/WINDR milestones and single-scan versus 1,000-cycle equivalence. The real-window test verifies 696-network rendering, scroll/zoom/force-paint and viewport changes during 1,000 scans. A fully automated click-through of the file picker, Load button, and continuous Pause/Stop controls remains unverified. |

The runtime oracle is manual-derived and independently asserted; the source file's expected-state characterization is not treated as an oracle by itself. FANUC LADDER-III import is optional user validation. The real-window 696-network benchmark and viewport equivalence run is recorded in the performance review and `tmp/hien-real-window-perf.json`. The five-person walkthrough was waived. SC-018's remaining gap is automated UI control-path coverage, not documented instruction/CNC behavior. T141's all-SUB/CNC inventory reconciliation is complete.






