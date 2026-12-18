# Quickstart and validation guide

**Implementation status (2026-11-15)**: the UI opens `HIEN.txt`, supports explicit memory seeds and deterministic CNC fixtures, and preserves unedited Save As. The compiler/runtime/UI characterize its 696 networks. The manual inventory contains 230 SUB IDs (218 active, 12 legacy no-write NOPs); every active ID has a schema, handler and fixture link. All 123 WINDR/WINDW function codes now have assertion-backed results, A-D profile checks, applicable completion/error checks, layout/length validation, and boundary evidence. All seven CNC SUBs have success, ACT=0 and applicable error fixtures on A-D. See [chapter4-acceptance.md](../../docs/validation/chapter4-acceptance.md) for test evidence and the remaining overall acceptance gates. The scenarios below remain the end-to-end runbook; their presence does not itself assert every user-acceptance criterion passed.

**Scope**: US1/2/3/6/7/8; all 230 Chapter 4 SUB identifiers required (218 active, including seven CNC, and 12 legacy NOP). Only US4/5 deferred. The scenarios below are the target acceptance runbook; they do not imply those behaviors are already implemented.

## Prerequisites

- Windows10/11 x86-64, existing CPython3.13 `.venv`; 4 cores/8GB for performance acceptance.
- Local manual `docs/b-64513en-01-fanuc-pmc-programming_compress.pdf`.
- Install dependencies once with internet or a prepared wheelhouse. Running afterward is offline.

## Setup and launch (PowerShell)

```powershell
Set-Location 'C:/Users/alain/Desktop/FLS'
uv pip install --python .venv/Scripts/python.exe -r requirements.lock
uv pip install --python .venv/Scripts/python.exe --no-deps --no-build-isolation -e .
.venv/Scripts/python.exe -m fls
```

For a non-interactive Windows Qt + spawned-worker lifecycle check, run:

```powershell
$env:QT_QPA_PLATFORM='offscreen'
.venv/Scripts/python.exe -m fls --smoke-test
```

The smoke-test switch opens the real main window and worker, then closes the window after 1.2 seconds so the process exit and child shutdown can be checked automatically.

Lock file must include the chosen PySide6 and build backend dependencies so no-build-isolation has a prepared backend. Offline preparation may use an implementation-provided wheelhouse and `--no-index --find-links <wheelhouse>` rather than changing runtime versions. The app launches a single window plus its engine child; closing it must terminate that child. Launch errors/import/spawn issues must be visible.

## Automated verification commands

```powershell
& './.venv/Scripts/python.exe' -m unittest discover -s tests/unit -p 'test_*.py'
& './.venv/Scripts/python.exe' -m unittest discover -s tests/conformance -p 'test_*.py'
& './.venv/Scripts/python.exe' -m unittest discover -s tests/integration -p 'test_*.py'
& './.venv/Scripts/python.exe' -m unittest discover -s tests/ui -p 'test_*.py'
& './.venv/Scripts/python.exe' -m unittest discover -s tests/performance -p 'test_*.py'
```

Expected after implementation: unit/conformance/integration/UI exit0; conformance report accounts for 24 basic +218 active SUB (including all seven CNC) +12 legacy NOP and zero documented deferred SUB. It fails if an active entry or documented CNC function code lacks metadata/independent fixtures. Do not use handler output as its own oracle. Performance reports p95/count/environment and fails the SC targets when unmet. Human SC-007 is recorded separately.

Use [implementation-mandate.md](implementation-mandate.md) to resolve profile/option, undefined-result and fixture questions during implementation. The existing test suite passing is only a baseline; V3–V5 and the per-ID/function-code ledger are the full SUB acceptance gate.

## V1 — Source, Ladder and errors (US1)

1. Paste the minimal example from [contracts/mnemonic.md](contracts/mnemonic.md), choose Memory-D/extended/8ms, Validate then Load.
2. Set X0.0=1. Run1 level2scan. Expect Y0.0 raw/effective1; highlighted contact/coil map back to their source lines; latest writer points to WRT.
3. Set X0.0=0; run1scan. Expect Y0.0=0.
4. Use the branching example and try all8 combinations of X0.0/X0.1/X0.2. Expected `Y0.0=(X0.0 AND NOT X0.1) OR X0.2`; graphical parallel/series structure and mapping are correct.
5. Replace basic names with exact aliases; results match. Try bit`.8`, unknown SUB9999, missing SUB24 operand and wrong END structure. Each blocks load with line-specific Vietnamese diagnostics, retains the prior loaded program.
6. Save/open simple UTF-8 source with comments; only text is saved, not session data. Full-options Save As follows the V4 byte-preservation rules. Preview/bản nháp and loaded diagram remain distinguishable.

## V2 — Force, memory overlap and pulses (US2)

1. Minimal program with X0.0=0 continually writes Y0.0=0. ForceON Y0.0 and run10scans: raw0/effective1 throughout, force visible on all relevant views and in force list.
2. ForceOFF the same bit: one force entry, effective0. Release: raw value controls output again. ReleaseAll affects only overlays.
3. Seed R10=0. Force R10.0 ON. Write R10 byte0 with memory editor, then use a manual-derived MOVB fixture writing byte0: raw0/effective1 in both cases, unaffected bits remain0. Release exposes raw0.
4. Reset and schedule X0.0 ON at cycle5 for3cycles. Use zero-based cycle IDs: cycles5/6/7 readON, cycle8 readsOFF; show exact ON/OFF times. Run finite batches to inspect boundaries. Off-grid times/overlapping pulses reject with explanation.
5. Use a split-level2 fixture: change live X/F/M between slices. Unforced level2 retains scan image; force applies before next instruction above that image. Release returns level2 to held image until next scan while live I/O remains separately visible.
6. Pause during Running: clock/memory stable except explicit manual writes/force. Stop retains committed memory/force and marks incomplete cycle; Reset returns seed/time0 and clears force/pulses.

## V3 — Timers, counters and full instruction coverage (US3)

1. Load TMRB24ms example from mnemonic contract. With ACT first evaluated at t0 and period8ms, assert W1=0 at timer invocation t16, W1=1 at invocation t24. Because clock advances after each completed cycle, after4cycles the clock is32ms and last-execution timestamp24ms. Until24ms stops before the invocation at24; do not use it as an assertion of that invocation's output.
2. Pause for10seconds real time then resume: virtual elapsed/preset behavior unchanged. Repeat8ms and4ms periods; apply each timer's source-defined timebase/quantization, including TMR preset rounding. Check on-delay, off-delay, reset and stopwatch variants.
3. For every counter type, hold inputON across scans and confirm edge behavior, reset priority, count direction and boundary behavior from source.
4. Run every conformance fixture from [instruction-catalog.md](instruction-catalog.md): width/signed/BCD, invalid BCD, divide0, overflow, indexed transfers, overlapping memory, table search no-match, bit-boundary operations, labels/call/case/common-line and ROT/ROTB. Each expected result/carry/W1/shared flag has a manual page reference.
5. RST=1/ACT=0 still resets applicable SUB. Test first-scan and skipped transition contacts independently at multiple instruction sites.
6. Test FBCD316/317/318, TBCD313/314/315, RNGD220 and SUBSD3244bytes to prevent reintroducing documented manual typos.
7. For each memory A/B/C/D and option on/off, valid ranges accept, invalid/protected ranges reject. Exercise END1/2/3 and separate level contexts; level3 runs only after final level2 slice.
8. Backward JMPB/JMPC loop: Stop <=1second; watchdog gives source cause. A large valid block operation still accepts Pause/Stop without exposing partial writes. No event-loop freeze or orphan process.
9. All seven CNC SUB41/42/50/51/52/53/63 parse/load with supported profile/option and explicit fixtures; missing option/fixture or unknown function code gives a specific cause. V4 covers the HIEN pair, V5 covers all seven. Legacy NOPs accept verified operands, warn and perform no runtime writes; unknown SUB does not become NOP.

## V4 — HIEN.txt full-options load, simulation and export (US3/US7/US8)

1. Use the original root `HIEN.txt` unchanged; record SHA-256 and byte count. In the UI choose **Mở…** and select it. Expect all sections retained, profile `0i-F PMC(MEM-B)`, 696 networks (`N00001`–`N00696`), 24 numeric SUB IDs, 51 direct TMR, 55 direct DEC and 44 net comments. Section `%@0/%@1/%@2-C2/%@4/%@5` lines never appear as opcodes.
2. Press **Nạp mạch**. If the required simulated CNC capabilities are not configured, the app opens **CNC giả lập…** and explains the missing options. For HIEN, `display` is the simulated display-message capability used by SUB 41/DISPB; `window` is simulated CNC window data used by SUB 51/WINDR. The default fixture includes WINDR/0's required 14-byte system identity (`SIMULATED-0i-F`), so the file can run before seeds are set. Apply the fixture to continue loading; it does not connect to a real CNC. For deterministic expected values, configure seed inputs and WINDR function-28 axis-coordinate data. Use **Seed bộ nhớ…** for values such as `R700/2=28`, `R708/2=-1` and the Memory-B BCD counter presets; these are example starting values, not captured machine state. Record actual seed values and independent expected point measurements in `tests/fixtures/hien/expected.json`. Expect zero compiler errors, a loaded 696-network graph and no unknown/unsupported SUB, TMR, DEC or stack diagnostics. Missing/invalid fixture must give a specific error/fault and never simulated success.
3. Switch Address, Symbol, Address + Symbol and Address + Symbol + Comment; inspect at least 100 metadata-bearing nodes and all 44 net comments. Search address, symbol, relay comment, net comment and message. Labels/force/electrical state stay attached to the same node.
4. Run one scan, finite scans and then 1.000 scans with the same seed/fixture. Compare selected bit/word, timer/counter, CALL/SP/SPE, DISPB message and WINDR completion/data-length/signed-coordinate/W1 states with independent expected values. Repeat at slow/real/fast pacing and during scroll/zoom; logic matches at the same virtual milestones and runtime does not fault. Exercise force ON/OFF/release on a visible and offscreen node.
5. Save As without edits to a new path and compare bytes with `HIEN.txt`; expect exact equality including Control-Z. Edit one contact, one branch and one functional block/network, inspect diff, undo/redo, Save As another path. Expect byte equality outside the edited network spans and all non-Ladder sections.
6. FANUC LADDER-III import is optional user-run validation. If performed, record the application version/import result and compare resulting topology/operands; internal checks must continue to be labeled “kiểm tra nội bộ” until then. This step does not block implementation acceptance.

This runbook is a future gate, not evidence that current code passes. The exact source/IPC/UI rules are in [contracts/mnemonic.md](contracts/mnemonic.md), [contracts/engine-protocol.md](contracts/engine-protocol.md) and [contracts/ui.md](contracts/ui.md).

## V5 — Full Chapter 4 and CNC coverage (US3/US6)

1. Generate the coverage ledger from [instruction-catalog.md](instruction-catalog.md) and the local manual: exactly 230 SUB IDs, 218 active and 12 legacy NOP; no documented ID is deferred. Every active ID has source page, typed operands/control pins, handler and independent expected-value fixture. Verify the 123 base window codes in [cnc-function-codes.md](cnc-function-codes.md), plus applicable path offsets, each layout/option; reject only codes absent from the documented profile, with a precise cause.
2. For EXIN/42, seed external-data response and run ACT=1 with a two-cycle delay. Check no premature W1 or memory write, then exact completion data/code at the due cycle. Repeat with error, missing response, busy handshake and ACT=0. Compare against the §4.11.2 table, not another handler.
3. For WINDR/51 and WINDW/52, exercise every documented function code with a typed buffer and profile option. Check control header, data length/number/attribute, signedness/byte order, atomic read/write, delayed completion W1, error code and invalid address/length. Preserve function-28 R700/single-axis/`M=-1` as the HIEN regression.
4. For AXCTL/53, exercise group number, axis-control data, ACT pending/completion/error, RST=1/ACT=1 reset priority and cancellation of buffered commands. For PSGN2/63 test basic and extended formats, path/axis, position range boundaries and W1; for PSGNL/50 test its 29-byte control area and output address/result, including ACT=0.
5. For DISPB/41, compare `%@4` A-bit request/message state with simulated display output, including legacy operand 100. For all seven CNC IDs, repeat with missing option/fixture and malformed response; no case may produce unconfigured success or hide that values are simulated.
6. Run the non-CNC families, 12 legacy NOP cases, profile A/B/C/D boundaries and global coverage check. V5 passes only when SC-001/019/020 and the independent fixtures pass; V4 passing alone is insufficient.

## Repeatability and performance

- Engine tests initialize the same memory/pulse inputs and run1000cycles at slow/real/fast pacing. Every sampled state/flag must match. This is automated verification, not a shipped scenario runner/replay feature.
- Benchmark10,000 executed instructions/cycle,200visible rows, representative branches/forces. Record latency from user command submission to applied Ack/visible state over at least100commands after warm-up: p95<=200ms; input-to-view p95<=250ms. Record Windows/CPU/RAM/period, actual execution throughput, and whether wall-clock lag occurred.
- Repeat Stop under a backward loop and a maximum-length valid data operation. Maximum Stop latency<=1second. Missing/dead child is a worker error, not a passing Stop result.
- Five Ladder-literate users follow integrated instructions. At least4complete input→Ladder→I/O→force/release→finite run→timer/counter inspection in10minutes. This US1–3 usability check does not require the separate V5 CNC matrix or deferred debugger/project actions.

## Completion evidence

Keep test outputs, per-instruction coverage report, benchmark measurements, LADDER-III import evidence and human acceptance notes in the implementation review. They are validation evidence, not a new product trace/report subsystem. This guide does not mark any future test as passed. Continue using [tasks.md](tasks.md) for implementation.
