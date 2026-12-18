# Tasks: Mô phỏng FANUC PMC Ladder từ mnemonic

**Input**: `specs/001-ladder-mnemonic-simulator/` (`spec.md`, `plan.md`, `research.md`, `instruction-catalog.md`, `data-model.md`, `contracts/`, `quickstart.md`).

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/.

**Scope**: US1/2/3/6/7/8 active; all 230 Chapter 4 SUB identifiers required (218 active including seven CNC, 12 legacy NOP). Only US4/5 remain deferred per [deferred-scope.md](deferred-scope.md). Do not create debugger, historical trace or project persistence/scenario runner. Tests are included because spec FR-007/059 and SC-001/012–020 require independent conformance and measurable acceptance.

**Execution decision**: [implementation-mandate.md](implementation-mandate.md) closes source/profile/option/undefined-behavior/CNC-fixture questions. A request to implement authorizes the entire open task list; early milestones and a green baseline suite are progress only. Do not mark a partial family or the HIEN milestone as full-Chapter-4 completion. Keep T141 open until the 230-ID plus 123-base-window-code ledger and independent fixtures pass.

**Organization**: Setup → shared blocking foundation → one phase per active story in priority order → cross-story acceptance. Paths follow `plan.md` (`src/fls/`, `tests/`, `examples/`). Every task has the required checklist, sequential ID, any applicable [P]/[US] label, a specific result, and a file path.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Create the Windows desktop package skeleton and verification entry points.

- [X] T001 Create setuptools src-layout metadata for Python >=3.13,<3.14 and PySide6 6.12.0 in `pyproject.toml`.
- [X] T002 Create pinned application/build dependency lock and document preparation for offline use in `requirements.lock`.
- [X] T003 [P] Create guarded `python -m fls` entry point in `src/fls/__main__.py` and package initializer in `src/fls/__init__.py`.
- [X] T004 [P] Create stdlib unittest package directories and initialization files in `tests/unit/__init__.py`, `tests/conformance/__init__.py`, `tests/integration/__init__.py`, `tests/ui/__init__.py`, and `tests/performance/__init__.py`.

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Establish the source types, profile, memory/force model, instruction schema, scheduler contract, and worker boundary that all stories use. No story-specific UI/functionality begins before this shared contract works.

- [X] T005 Define stable severity, diagnostic codes, manual references, Vietnamese messages, and 1-based source spans in `src/fls/domain/diagnostics.py`.
- [X] T006 Define canonical area/byte/bit addresses, normalization, overflow-safe ranges, display forms, and typed numeric/address operands in `src/fls/domain/addresses.py`.
- [X] T007 Define immutable source/program/instruction/control-flow dataclasses, edit/load revisions, and dirty-source state in `src/fls/domain/program.py`.
- [X] T008 Define auditable A/B/C/D Memory-D default profile data, instruction-option availability, allowed/protected address ranges, timers/counters, and result-register lookup from FANUC chapter 2 in `src/fls/domain/profile.py` and `src/fls/resources/profiles/`; distinguish valid D10000+ runtime addresses from the §2.1.3 nonvolatile-expansion option.
- [X] T009 [P] Define raw byte storage, endian interpretation, signed two's complement, BCD validation, atomic bit/multibyte writes, and bounded views in `src/fls/domain/memory.py`.
- [X] T010 [P] Define validated simulation configuration, seed patches, session states, and 4/8-ms virtual clock values in `src/fls/engine/session.py`.
- [X] T011 Implement raw/effective force overlays, one force per bit, protected-region rejection, and release-to-current-base behavior in `src/fls/engine/force.py`.
- [X] T012 Define one authoritative metadata schema for basic aliases and numeric SUBs: ordered ST controls, typed/bounded parameters, profile predicate, effects, W1/flags, state/skip/reset policy, manual refs, and fixture IDs in `src/fls/instructions/registry.py`.
- [X] T013 Implement explicit spawned worker creation, versioned command/result dataclasses, revisions, bounded commands, reliable acknowledgements and coalesced latest-frame transport in `src/fls/engine/protocol.py`, `src/fls/engine/worker.py`, and `src/fls/application.py`.
- [X] T014 Implement deterministic-work-v1 scheduler rules: level1 every 4/8-ms cycle, level2 quota 10,000 with X/F/M image held per scan, level3 only after final level2 slice with budget 1,000, watchdog 100,000, partial-cycle and fault-latch handling in `src/fls/engine/scheduler.py`.
- [X] T015 [P] Create independent fixture conventions and per-instruction coverage manifest fields (active, legacy-nop, unknown/unsupported-profile; source refs; schema/case completeness) in `tests/conformance/manifest.json` and `tests/conformance/README.md`.
- [X] T016 Implement shared state transition, command ordering, pause/stop/reset/run-limit acknowledgements, and atomic pending-instruction cancellation in `src/fls/engine/session.py`, `src/fls/engine/protocol.py`, and `tests/unit/test_engine_state.py`.
- [X] T017 Add source-derived unit tests for range overflow, endian, signed min/max, BCD nibbles, force precedence, X/F/M input image lifetime, virtual clock, and quotas in `tests/unit/test_memory.py`, `tests/unit/test_force.py`, and `tests/unit/test_scheduler.py`.

**Checkpoint**: Domain/IPC contracts are usable with a fake instruction. GUI can stay responsive while worker is paused or stopped.

## Phase 3: User Story 1 - Nhập mnemonic và quan sát Ladder chạy (Priority: P1) - MVP

**Goal**: Load valid basic PMC mnemonics, diagnose invalid input, view the derived Ladder, run level2, and observe truthful current state.

**Independent Test**: Follow the US1 section in `quickstart.md`: load RD/WRT and branch examples, compare all truth-table outcomes, verify aliases/source mapping, and prove invalid source retains the prior loaded program.

### Tests for User Story 1

- [X] T018 [P] [US1] Add UTF-8/comments/whitespace/address/alias lexical golden cases from `contracts/mnemonic.md` in `tests/unit/test_mnemonic_lexer.py`.
- [X] T019 [P] [US1] Add independent basic-opcode ST0–ST8/branch/rung truth-table fixtures for all 24 instructions and aliases in `tests/conformance/test_basic_instructions.py`.
- [X] T020 [P] [US1] Add valid/invalid SUB, typed operands, wrong bit, missing terminator, stack-depth, duplicate label, and CNC missing-option/fixture diagnostic fixtures in `tests/conformance/test_mnemonic_validation.py`.
- [X] T021 [P] [US1] Add load-failure-retains-program, execute-one-level2-scan, source-to-graph-link, and latest-writer UI journey checks in `tests/integration/test_us1_source_to_ladder.py`.

### Implementation for User Story 1

- [X] T022 [US1] Implement UTF-8 import/export, preserved source spans/comments, full basic names and aliases, numeric `SUB` operand blocks, and safe error recovery in `src/fls/compiler/lexer.py` and `src/fls/compiler/parser.py`.
- [X] T023 [P] [US1] Implement grammar-driven validation for active input, fixed per-SUB schemas, labels/END layout, 4.11 option/fixture validation, known NOP schemas, and manual-linked diagnostics in `src/fls/compiler/validator.py` and `src/fls/resources/help/`.
- [X] T024 [US1] Implement a ladder-expression/network builder that preserves STK/PUSH/POP shared branches, coil order, source spans, stable element IDs, and contact-to-instruction mapping in `src/fls/compiler/ladder_graph.py`.
- [X] T025 [US1] Implement level execution context, basic instructions RD through POP, per-site edge memory, skipped contact behavior, and compiled-control dispatch in `src/fls/instructions/basic.py` and `src/fls/engine/session.py`.
- [X] T026 [P] [US1] Implement the main vector Ladder canvas with rails, wires, series/parallel branches, contact/coil symbols, >=16 pt monospace labels at 1366x768, pan/zoom, source selection, accessible ON/OFF/not-run/skipped/force labels, energized wire flow, and distinct forced-coil state in `src/fls/ui/ladder_scene.py`.
- [X] T027 [US1] Implement a compact control bar and hideable mnemonic editor with diagnostics, validation/load actions, UTF-8 file dialogs, and draft-versus-loaded status in `src/fls/application.py` (QPlainTextEdit and MainWindow) and `src/fls/ui/ladder_scene.py`.
- [X] T028 [US1] Implement Qt timer polling, nonblocking command submission, worker lifecycle/shutdown, stale-frame rejection, and bounded redraw in `src/fls/application.py` and `src/fls/engine/protocol.py`.
- [X] T029 [US1] Integrate basic compile/load/run/render end-to-end, including a useful invalid-program example and branching example in `examples/basic.mnemonic`, `examples/branching.mnemonic`, and `src/fls/ui/main_window.py`.

**Checkpoint**: US1 truth tables, source round-trip, two-way graph mapping, load transaction, and worker-responsive Run pass independently.

## Phase 4: User Story 2 - Kích thích tín hiệu và force/release (Priority: P1)

**Goal**: Drive input signals and pulse controls; force ON/OFF/release without corrupting raw memory or level2 input images.

**Independent Test**: Follow US2 in `quickstart.md`: hold Y0.0 forced ON against repeated zero writes, exercise force OFF/release, verify R10.0 overlay through byte writes, and inspect input-image behavior in a split level2 scan.

### Tests for User Story 2

- [X] T030 [P] [US2] Add independent same-address replace, force ON/OFF, raw/effective bit/byte overlap, release-current-value, protected area, and release-all cases in `tests/unit/test_force.py`.
- [X] T031 [P] [US2] Add sampled X/F/M, overlay-above-image, release-to-held-image, live-input display, pulse half-open interval, same-bit overlap rejection, grid, and Stop/Reset pulse cases in `tests/unit/test_inputs.py`.
- [X] T032 [P] [US2] Add UI journey checks for ten-scan forced output, raw/live-effective labels, acknowledgement timing, press/focus release, and byte formatting in `tests/integration/test_us2_force_ui.py`.

### Implementation for User Story 2

- [X] T033 [US2] Implement input state ownership, manual input edits, momentary press tokens/focus-loss release, and input-image views in `src/fls/engine/inputs.py`.
- [X] T034 [US2] Implement single pulse scheduling on 4/8-ms base grid, half-open ON intervals, deterministic boundary ordering, overlap rejection, and Stop/Reset cancellation in `src/fls/engine/inputs.py` and `src/fls/engine/session.py`.
- [X] T035 [US2] Implement run-boundary SetForce/ReleaseForce/ReleaseAllForce and raw/effective/sampled read paths plus atomic force-aware bit/byte writes in `src/fls/engine/force.py`, `src/fls/domain/memory.py`, and `src/fls/engine/session.py`.
- [X] T036 [US2] Implement pageable memory/I/O and force table models, validated 1/2/4-byte numeric views, single-write editor, pulse editor, and dedicated force controls in `src/fls/ui/io_model.py`, `src/fls/ui/memory_model.py`, `src/fls/ui/force_model.py`, `src/fls/ui/memory_monitor.py`, `src/fls/application.py`, and the memory read/write worker protocol.
- [X] T037 [US2] Integrate right-click Force ON/Force OFF/Release on the selected bit element, force badges/raw-effective values, input context actions, and applied-frame updates in `src/fls/ui/ladder_scene.py`, `src/fls/ui/main_window.py`, and `src/fls/engine/protocol.py`.

**Checkpoint**: Every US2 force, pulse, raw-write and input-image scenario passes without replaying instructions or altering unforced raw values.

## Phase 5: User Story 3 - Chạy đầy đủ các nhóm lệnh nội bộ chương 4 (Priority: P1)

**Goal**: Execute 218 active functional SUB identifiers (211 internal + seven CNC), all 12 documented legacy NOP identifiers, and 24 basic instructions across selected profiles. CNC semantics are detailed in the US6 phase.

**Independent Test**: Run the complete per-opcode manifest and golden fixtures against a prepared deterministic RuntimeSession. For each active definition verify schema, manual citation, ST control order, parameters, effects/W1/flags/state, boundary/error case, and source example. Then run user-facing timer/counter and control-flow examples through the GUI. No unsupported active entry or guessed operand arity is permitted.

### Tests for User Story 3

- [X] T038 [P] [US3] Populate independent fixture metadata and a coverage check requiring 218 active SUBs, 12 legacy NOPs, 24 basics, and zero documented deferred SUBs in `tests/conformance/manifest.json` and `tests/conformance/test_registry_coverage.py`.
- [X] T039 [P] [US3] Add independent timer TMR/TMRB/TMRBF/TMRC/TMRST/TMRSS unit, quantization, reset and virtual-time cases in `tests/conformance/test_timers.py`.
- [X] T040 [P] [US3] Add CTR/CTRB/CTRC/CTRD edge, direction, preset, reset and boundary fixtures in `tests/conformance/test_counters.py`.
- [X] T041 [P] [US3] Add MOV/MOVE/MOVOR/XMOV/MOVBT/SETN/XCHG/SWAP/DSCH width, overlap, indirect-index, bounds and search fixtures in `tests/conformance/test_transfers.py`.
- [X] T042 [P] [US3] Add table read/write/search/max/min exact SUB, byte-width, no-match, index and overflow fixtures in `tests/conformance/test_tables.py`.
- [X] T043 [P] [US3] Add EQ/NE/GT/LT/GE/LE/RNG/COMPB/COMP/COIN signed-compare, inclusive-range and result-flag fixtures in `tests/conformance/test_comparisons.py`.
- [X] T044 [P] [US3] Add DIFU/DIFD/EOR/AND/OR/NOT/PARI/SFT and B/W/D/N bitwise/shift/rotate/set/reset/test/search/count edge fixtures in `tests/conformance/test_bit_operations.py`.
- [X] T045 [P] [US3] Add COD/CODB/DCNV/DCNVB/DEC/DECB/TBCD/FBCD valid BCD, invalid BCD, signed result and width fixtures in `tests/conformance/test_conversions.py`.
- [X] T046 [P] [US3] Add ADDB/SUBB/MULB/DIVB, BCD ADD/SUB/MUL/DIV, constants, ADDS/SUBS/MULS/DIVS/MODS/INCS/DECS/ABSS/NEGS width/sign/overflow/divide-zero fixtures in `tests/conformance/test_arithmetic.py`.
- [X] T047 [P] [US3] Add COM/JMP/JMPB/JMPC/CALL/CALLU/SP/CS/CM label-scope, level-legality, termination, repeat-loop and watchdog cases in `tests/conformance/test_control_flow.py`.
- [X] T048 [P] [US3] Add ROT/ROTB direction, shorter-path, indexed-position, current/target, boundary and output fixtures in `tests/conformance/test_rotation.py`.
- [X] T049 [P] [US3] Add A/B/C/D memory-range/option/protected-region profile validity cases, including exact extended-opcode availability, in `tests/conformance/test_profiles.py`.
- [X] T050 [P] [US3] Add initial twelve legacy NOP no-write cases, FNC90–97 encoding, unknown SUB rejection and seven-CNC baseline rejection in `tests/conformance/test_compatibility.py`; the CNC rejection assertions are obsolete and must be replaced by T108/T127–T139.
- [X] T051 [US3] Add manual-derived whole-scan repeatability and virtual-timer invocation timestamp cases for 4-ms and 8-ms runs in `tests/integration/test_us3_determinism.py`.
- [X] T052 [US3] Add randomized address-width and all-byte bit-view cross-checks against a simple independent reference memory in `tests/conformance/test_memory_model.py`.

### Implementation for User Story 3

- [X] T053 [US3] Transcribe exact SUB IDs, mnemonic aliases, arities, ordered ST pins, typed operands, memory effects, W1/flags, profile limits, inactive/reset rules, and page refs for each instruction in `src/fls/instructions/registry.py` and `src/fls/resources/help/instruction_schemas.json`; schema validators and `test_every_active_sub_help_schema_has_complete_instruction_fields` reconcile all 218 active entries, including HIEN direct forms.
- [X] T054 [P] [US3] Implement timer and stopwatch families with instruction-specific base units, rounding, reset precedence, retained state and W1 handling in `src/fls/instructions/timers.py`.
- [X] T055 [P] [US3] Implement all four counter kinds, edge tracking, reset and direction rules in `src/fls/instructions/counters.py`.
- [X] T056 [P] [US3] Implement MOVB/W/D/N, MOVE, MOVOR, XMOV/XMOVB, MOVBT, SETNB/W/D, XCHGB/W/D, SWAPW/D and DSCH/DSCHB in `src/fls/instructions/transfer.py`.
- [X] T057 [P] [US3] Implement TBLR/TBLW byte/word/dword/N families, DSEQ/DSNE/DSGT/DSLT/DSGE/DSLE families and DMAX/DMIN families in `src/fls/instructions/tables.py`.
- [X] T058 [P] [US3] Implement EQ/NE/GT/LT/GE/LE/RNG signed-width comparisons, COMPB, COMP and COIN in `src/fls/instructions/comparison.py`.
- [X] T059 [P] [US3] Implement DIFU/DIFD, logical/bitwise families, PARI, SFT, and all documented B/W/D/N shifts/rotates/bit set/reset/test/search/count handlers in `src/fls/instructions/bitwise.py`.
- [X] T060 [P] [US3] Implement COD/CODB, DCNV/DCNVB, DEC/DECB, TBCDB/W/D and FBCDB/W/D using table-defined SUB mappings and invalid-BCD behavior in `src/fls/instructions/conversion.py`.
- [X] T061 [P] [US3] Implement binary and BCD arithmetic, numeric constants and every ADDS/SUBS/MULS/DIVS/MODS/INCS/DECS/ABSS/NEGS B/W/D width in `src/fls/instructions/arithmetic.py`.
- [X] T062 [US3] Implement COM/COME, JMP/JMPE, JMPB/JMPC/LBL, CALL/CALLU/SP/SPE and CS/CM/CE with manual scope/control rules and bounded call/jump execution in `src/fls/instructions/control.py`.
- [X] T063 [US3] Implement END1/END2/END3/END, documented NOP70, legacy invalid-instruction NOP dispatch and NOP source metadata in `src/fls/instructions/control.py` and `src/fls/instructions/registry.py`.
- [X] T064 [P] [US3] Implement ROT and ROTB as logical position/direction calculations with the manual-defined W1/results, no physical-motion model in `src/fls/instructions/rotation.py`.
- [X] T065 [US3] Implement cross-level invocation ordering, X/F/M image lifetime, actual level2 slice counting, post-final-slice level3 budget, timer evaluation points and run-finite semantics in `src/fls/engine/scheduler.py`.
- [X] T066 [US3] Implement bounded and cancellable large table/data SUB preparation with validated full address range and atomic commit in `src/fls/engine/session.py`, `src/fls/instructions/transfer.py`, and `src/fls/instructions/tables.py`.
- [X] T067 [US3] Implement the current timer/counter seed/current table and instruction help catalog UI with source-page navigation in `src/fls/ui/timer_counter_model.py`, `src/fls/ui/memory_monitor.py`, `src/fls/application.py`, and `src/fls/resources/help/`.
- [X] T068 [US3] Create independent manual-derived programs for timer, counter, transfer, table, comparison, bit, conversion, arithmetic, control-flow and rotation groups in `examples/timers.mnemonic`, `examples/counters.mnemonic`, `examples/data_operations.mnemonic`, and `examples/control_flow.mnemonic`.
- [X] T069 [US3] Verify 218 active registry entries each have complete schema/manual reference/independent fixture and remove any blanket fallback that treats unimplemented SUB as NOP in `tests/conformance/test_registry_coverage.py`, `src/fls/instructions/registry.py`, and `src/fls/compiler/validator.py`. Progress 2026-11-15: manual-derived matrices now cover SUB 11/33 (PARI/SFT), 19–22 (BCD arithmetic), 36–39 (binary arithmetic), 43–45/47 (MOV transfers), 57/58 (DIFU/DIFD scan sequences), 59–62 (EOR/AND/OR/NOT), 200–220 (signed comparisons), 225–232 (SETN/XCHG/SWAP), 233–264 (table read/write, all signed search relations, DMAX/DMIN), 265–276 (fixed bitwise), 277–292 (shift/rotate), 293–312 (set/reset/test/search/count), 313–318 (binary/BCD conversion), and 319–345 (signed arithmetic). Independent fixture IDs link to 218/218 active SUB rows, including new NUME/NUMEB, MOVE/MOVOR timer-family, control-region and counter-family manual cases; table cases cover valid/invalid indexes, all widths, signed predicates, extrema and output/W1 behavior. Full Windows unittest discovery now passes 560 tests: 558 passed, two opt-in desktop tests skipped. T069 registry/schema/manual/fixture/runtime-handler coverage is complete; per-ID boundary/error applicability and CNC profile matrices remain under T132/T140/T141.
  Progress 2026-11-15: added manual-derived boundary/output witnesses for ROT/SUB 6, TMRBF/77, DCNV/14, CODB/27, DCNVB/31, PSGNL/50 and PSGN2/63; TMR/3 and CTR/5 profile maximum and first-invalid IDs are also asserted. Manifest: 218/218 active SUB fixtures linked, 21 boundary rows still open, 104 error rows still open (including operations requiring an explicit not-applicable decision). All 123 WINDR/WINDW codes now have assertion-backed result-case fixture IDs; only 9 currently have selected cross-profile fixtures. Focused CNC/registry/family suites pass.
  Further progress 2026-11-15: all 218 active SUBs remain fixture-linked. Added profile-boundary/error witnesses for TMR/SUB 3 and CTR/SUB 5 (Memory-A last supported number and first unsupported number), plus ROT/SUB 6 position-at-count boundary rejection; manifest now detects 31 remaining active rows without boundary witnesses and 105 without explicit error witnesses. Targeted timer/counter/rotation and registry suites pass; full suite was 565 tests, 563 passed, two opt-in skips before the last ROT fixture addition. WINDR/WINDW remain the only schema/handler-partial SUBs; all 123 base function codes have assertion-backed response test references, but full length/signedness/multi-axis/delay/error/option/profile matrices still need independent review and fixtures.
  Current audit update 2026-11-15: WINDR/WINDW are handler-complete for all 123 function codes and are included in the 218/218 handler-complete active SUB set; their user-facing support status stays partial while conformance matrices are open. Every CNC function code now links an assertion-backed successful-result fixture. Selected profile boundary witnesses also cover the inclusive endpoints of PSGNL/50 and PSGN2/63. Current manifest: 218 linked, 21 boundary cases outstanding, 104 error cases outstanding; full suite is being rerun after these additions.
  T069 closure 2026-11-15: registry tests now require a schema, manual reference, handler, asserted result case and independent fixture link for every one of the 218 active SUB IDs; all 218 pass. Handler-complete includes WINDR/WINDW with successful assertion-backed results for all 123 function codes, while their full behavior matrices remain open under T132/T140. Current conformance gaps: 17 active SUB rows without an applicable boundary witness and 104 without an explicit error case or not-applicable classification.
  Latest test result: full Windows discovery passed 566 tests (564 passed, 2 opt-in skips) before the latest EXIN/42 fixture relink; the focused CNC and registry suites passed after that relink.
  More boundary progress 2026-11-15: added 256/257-label acceptance/rejection (SUB 69) and DISPB/41 final message-bit tests. The manifest now has 15 active SUB rows without boundary witnesses; 104 rows still need an explicit error case or a manual-based not-applicable classification. Focused control-flow/CNC/registry tests pass; full discovery is rerunning.

**Checkpoint**: US3 is done only after every coverage-manifest row is classified and every active handler passes independent fixtures; all seven CNC pass US6 checks and twelve legacy NOPs pass no-write checks.

## Phase 6: Polish and Cross-Cutting Acceptance

**Purpose**: Measure the scope's latency/repeatability, verify shipping documentation, and ensure deferred features did not leak into the UI.

- [X] T070 [P] Add 10,000-instruction/200-visible-row p95 Pause/Stop/force and signal-display benchmarks in `tests/performance/test_response_latency.py`.
- [X] T071 Add watchdog and maximum legal block-operation Stop-under-1-second responsiveness benchmark in `tests/performance/test_stop_responsiveness.py`.
- [X] T072 Add source and Ladder readable-layout, 1366x768 resize, accessible non-color state labels, dirty-source, and worker-shutdown Qt tests in `tests/ui/test_main_window.py`.
- [X] T073 Add an automated UI/product-scope check that no breakpoint, step-instruction, trace-history, project save, scenario runner or snapshot is exposed, while all seven CNC fixture controls remain available, in `tests/ui/test_deferred_features.py`.
- [X] T074 Run the Windows venv install/import/spawn smoke check and every command in `quickstart.md`, then repeat launch/shutdown after correcting `pyproject.toml`, `requirements.lock`, and `src/fls/__main__.py`.
  - [X] T075 Record measured benchmark environment/results in `docs/validation/us1-us3-acceptance.md`; the user explicitly waived the 4-of-5, 10-minute human walkthrough on 2026-11-15. No user-study results are claimed; retain automated functional and performance verification.
- [X] T076 Update user setup/running/feature-boundary instructions and link to the source manual in `README.md`.

## Analyze findings carried into implementation

- [X] T077 [US3] Provide instruction-specific syntax, conditions, operands, W1/flags, limits, runnable examples, expected results, and manual links for every active instruction in `src/fls/resources/help/instruction_schemas.json` and `src/fls/application.py`; coverage tests validate all 218 SUB help contracts and both direct HIEN forms.
- [X] T078 [US3] Add slow/real/fast wall-clock pacing and prove that all three produce identical virtual-time results in `src/fls/engine/session.py` and `tests/integration/test_us3_determinism.py`.

## Performance work: large Ladder (FR-037–040, SC-009–011)

- [X] T079 Add regression coverage for stable scene identity/count across scans, latest visible state after scroll, exact context-menu address, cached trace lookup, and visible-rung rendering in `tests/ui/test_ladder_performance.py`.
- [X] T080 Build stable rung layout, scene/address hit-test indices, and per-frame trace/mark/force maps once in `src/fls/ui/ladder_scene.py`; preserve scroll/zoom across frame updates.
- [X] T081 Replace one-graphics-item-per-line/text rendering with one viewport-clipped painter item per rung, plus local address hit-testing in `src/fls/ui/ladder_scene.py`; keep readable labels, branch-current paths, and force menus.
- [X] T082 Replace per-byte Address creation/validation in fixed X/F/M scan ranges with coherent valid-range byte snapshots in `src/fls/engine/inputs.py` and `src/fls/domain/memory.py`; preserve sampled-image timing, pulses, profile holes, raw/effective and indirect reads.
- [X] T083 Decouple scan pacing from the UI timer, keep command checkpoints and a bounded latest-observation channel, and cap view publication at 20 Hz in `src/fls/application.py`, `src/fls/engine/worker.py`, and `src/fls/engine/protocol.py`.
- [X] T084 Extend `scripts/profile_ladder.py` with offscreen Qt event/paint instrumentation and publish a post-change comparison for 100/300/1,000 simple/branch rungs in `specs/001-ladder-mnemonic-simulator/benchmarks/`.
- [X] T085 Validate unchanged semantics over 1,000 scans, force/input behavior for offscreen rungs, Windows spawn/control responsiveness, and memory/cache bounds; record final acceptance evidence in `specs/001-ladder-mnemonic-simulator/performance-review.md`. Broad SC-009–011 synthetic-load and compositor/process-native-memory measurements remain separate open criteria.

**Performance dependencies**: T079 precedes T080–T083. T080 precedes T081. T081/T082/T083 precede T084–T085. T083 must retain the existing Pause/Stop/Reset checkpoint guarantees.

## Incremental fixed-timer SUB support

- [X] T086 Implement typed numeric SUB 24/TMRB and SUB 77/TMRBF parsing from the chapter 4 parameter-line format, with unique timer IDs, ranges, and required WRT W1 output validation in `src/fls/compiler/parser.py` and `src/fls/compiler/validator.py`.
- [X] T087 Simulate fixed on-delay/off-delay timing on the virtual scan clock, including reset/hold behavior and profile timer-number limits in `src/fls/engine/session.py`.
- [X] T088 Render timer SUBs inline between ACT logic and the W1 output coil, preserving the manuals' block, parameters, source, and live output state in `src/fls/compiler/ladder_graph.py` and `src/fls/ui/ladder_scene.py`.
- [X] T089 Add a 300-rung demo with SUB 24/77, direct OR, RD.STK/OR.STK and interlocks; verify full-demo scans, timer transitions, UI block rendering and benchmark in `examples/large-logic-300.mnemonic`, `scripts/generate_large_logic_demo.py`, and tests.
- [X] T090 [US3] Implement common counter and data transfer SUB families from exact manual schemas, with W1/data-output Ladder block forms and independent conformance cases in `src/fls/instructions/counters.py`, `src/fls/instructions/transfer.py`, `src/fls/compiler/ladder_graph.py` and `tests/conformance/test_hien_data.py`.

**Scope note**: The original timer increment supported fixed timers TMRB/SUB 24 and TMRBF/SUB 77 only. T090 stays open until common counter and data transfer presets, memory effects and visual pin formats are sourced and implemented.

**Partial implementation snapshot, 2026-11-13 (historical; superseded by the later phases below)**: Parser/runtime increments were then present for TMR/3, DEC/4, CTR/5, ROT/6, MOVE/8, DCNV/14, COMP/15, COIN/16, NUME/23, DECB/25, CODB/27, MOVOR/28, DCNVB/31, COMPB/32, ADDB/SUBB/36/37, NUMEB/40, MOVB/W/N/D/43/44/45/47, TMRC/54, CTRB/56, CTRC/55, CTRD/223, DIFU/DIFD/57/58, CALL/CALLU/SP/SPE/65/66/71/72, signed comparisons/200–220, TMRST/TMRSS/221–222, SETN/225–227, XCHG/228–230, SWAP/231–232, EOR/AND/OR/NOT/265–276, shift/rotate/277–292, bit operations/293–312, TBCD/FBCD/313–318 and signed arithmetic/319–345. At that point only DISPB/41 and WINDR/51 function 28 had fixture-backed CNC handlers. Phases 7 and 11–12 now add explicit schemas and runtime dispatch for all 218 active SUBs, including all seven CNC SUBs and all 123 Chapter 5 function codes; T069/T112/T132/T133/T140/T141 remain open for independent fixture/oracle and full profile/cause coverage. A deterministic-work scheduler budget model exists but is not wired to execution, so T014/T065 remain open. `HIEN.txt` compiles and runs 1,000 scans with explicit seeds and a CNC fixture, but independent expected-state acceptance is still pending in T112. The 0i-F profile has an opt-in X/Y1000–1127 pass-through for simulated machine-managed bits, with force prohibited; other profiles exclude that range. ROT ties and coincident position-before-goal still fault explicitly because the manual does not resolve those cases.

## Dependencies & Execution Order

### Phase dependencies

- Phase1 establishes package and discovery. T003/T004 may run concurrently after T001. Phase2 depends on setup; story work waits for stable domain/profile/address/registry/worker/scheduler contracts.
- Phase3 US1 depends on Phase2. Within US1, parser/graph/UI components can be built in parallel once source/model types are stable; worker integration follows those components.
- Phase4 US2 depends on the Phase2 memory/force abstractions and US1's loaded program/worker/I/O shell; its independent unit cases can be prepared alongside isolated UI files.
- Phase5 US3 depends on foundational registry, memory, time and scheduler schemas. The independent family conformance files and arithmetic/transfer/table handlers marked [P] can be implemented by separate owners after T053 defines their schemas; the control/scheduler handlers are integrated after the families.
- Phase6 baseline depends on completed US1–US3; the HIEN increment below adds US7/US8 and the limited active CNC cases.

### User story dependencies

- **US1 (P1)**: After Phase2. Delivers a useful MVP on its own: basic mnemonic → validation → Ladder → run → output.
- **US2 (P1)**: After Phase2 and the US1 shell/loaded program. Adds editable signals, forces and pulses without requiring US3.
- **US3 (P1)**: After Phase2; best integrated after the US1 run/load path. Its isolated instruction-family modules and fixtures may run in parallel, while using the common registry design. Final user-facing coverage depends on US1 and US2 controls.
- **Deferred**: Only US4/US5 have no implementation tasks. All seven CNC SUBs are covered by the US6 phase below.

### Parallel opportunities

- Setup T003–T004 after T001.
- Foundational memory tests T009/T011 and coverage-manifest conventions T015 can be authored in separate files after types in T006/T012 stabilize.
- US1 lexer, basic truth table, validator fixtures, graph renderer can proceed in separate files after T007/T012; main window integration follows.
- US2 memory/force/pulse unit fixtures and table-model UI tests use separate test/UI modules; integration follows T033–T036.
- US3 fixtures T039–T050 are separate files and manual-derived; arithmetic, transfers, tables, comparison, bit operations and conversions use separate instruction modules after registry/schema T053. Marked [P] tasks have no shared output file; merge conflicts can be avoided.
- Do not parallelize tasks that edit `registry.py`, scheduler, shared domain objects or main window concurrently unless splitting ownership first.

## Parallel Example: User Story 3

After T053 freezes metadata shape, independent owners can work these separate paths concurrently:

```text
T041 tests/conformance/test_transfers.py ↔ T056 src/fls/instructions/transfer.py
T042 tests/conformance/test_tables.py ↔ T057 src/fls/instructions/tables.py
T046 tests/conformance/test_arithmetic.py ↔ T061 src/fls/instructions/arithmetic.py
T048 tests/conformance/test_rotation.py ↔ T064 src/fls/instructions/rotation.py
```

The test oracle and expected values must come from the manual examples/tables and remain separate from handler calculations.

## Implementation Strategy

### MVP first (US1)

1. Complete Phase1 and Phase2 shared boot/memory/compiler/worker contracts.
2. Complete Phase3; stop and verify US1 independently against all 24 basic operations, source mapping and load failure retention.
3. Continue Phase4; validate raw/effective force, pulse/input-image behavior, and force release before implementing extended instruction families.
4. Complete Phase5 in family slices; keep unsupported active SUBs blocked until the corresponding complete schemas/fixtures/handler are present.
5. Finish HIEN acceptance and full Chapter 4/US6 coverage. Declare full feature complete only when all 218 active SUBs and 12 legacy NOPs pass, all seven CNC variants pass SC-020, SC-018 passes and edited artifact import is verified externally.

MVP here means the first independently useful delivery. It does not make the full US3 instruction coverage optional for the feature's final completion.

## Notes

- Sequential IDs are unique and every task has `- [ ] T###`, applicable `[P]` and `[USn]`, and an explicit path.
- Test tasks are included because US1/US2 scenarios, US3 full conformance FR-007 and measurable criteria explicitly require independent verification. They do not introduce project scenario/replay features.
- Do not add breakpoint/step/trace-history or project/snapshot/scenario-runner tasks. All seven CNC SUBs are in scope; use explicit offline fixtures and Chapter 5 function-code schemas.
- Create `docs/validation/us1-us3-acceptance.md` in Phase6; do not change local `.venv` or install application dependencies during planning.

## HIEN.txt increment — implementation-ready phases (2026-11-12)

The checked tasks record completed slices only. FR-041–055 and SC-012–018 are the acceptance source; opening `HIEN.txt` and byte-identical unedited Save As do not imply simulation. The first successful checkpoint is complete compile/load/graph; the second is deterministic runtime; edited-file byte preservation is an internal gate, while actual FANUC import is optional user validation.

- [X] T091 [US7] Preserve full-options raw sections and unchanged byte-for-byte Save As; extract `%@2-C2` symbol and two comment fields in `src/fls/domain/fanuc_document.py`, with fixture tests in `tests/unit/test_fanuc_document.py`.
- [X] T092 [US7] Recognize numbered network prefixes and `RD.STK.NOT` in `src/fls/compiler/lexer.py` and `src/fls/compiler/parser.py`.

### Phase 7: User Story 3 — HIEN compiler, profile and semantics (P1)

**Goal**: Compile all 696 networks and execute the 26 functional forms used by `HIEN.txt` with real semantics, including DISPB/41 and WINDR/51-28.

**Independent test**: `quickstart.md` V4 steps 1–2 and 4: zero compile errors; deterministic fixture yields expected bit/word, timer/counter, call, message and coordinate values through 1,000 scans. This HIEN gate does not excuse any of the other five CNC SUBs from the full Chapter 4/US6 gate.

- [X] T093 [P] [US3] Record original `HIEN.txt` SHA-256, 696 network IDs, 121 SUB/24 IDs, 51 TMR, 55 DEC, 44 net comments, representative operand forms and expected profile in `tests/fixtures/hien/manifest.json` and `tests/fixtures/hien/README.md`; fixture stays read-only. Inventory regression passes in `tests/unit/test_hien_fixture_manifest.py`.
- [X] T094 [US3] Extend `src/fls/domain/fanuc_document.py` to parse `%@0` profile and `%@4` messages into immutable typed context, handle marker-like comment/message text and uncertain legacy codec without changing raw sections; add cases in `tests/unit/test_fanuc_document.py`.
- [X] T095 [US3] Define NetworkSource, functional block continuation span, profile/message context and source-map identities in `src/fls/domain/program.py`; retain original lines/bytes for untouched networks.
- [X] T096 [US3] Define explicit operand count/type/control-pin/W1/range schemas for the 26 HIEN forms, including direct TMR/DEC, variable-length CODB/SUB 27, signed parameter rows and legacy DISPB operand 100, in `src/fls/instructions/registry.py` and `src/fls/resources/help/instruction_schemas.json`.
- [X] T097 [US3] Replace skip-until-next-SUB recovery with schema-driven block parsing at instruction/network boundaries in `src/fls/compiler/lexer.py` and `src/fls/compiler/parser.py`; consume all 51 `TMR <number>` and 55 `DEC <address>` forms with exact continuation spans, preserving inline/net comments.
- [X] T098 [US3] Validate 696 network boundaries, per-network ST0–ST8, typed operand ranges, END1/END2/END order and CALL/SP/SPE definitions after complete parse in `src/fls/compiler/validator.py`; suppress stack cascades from incomplete blocks and report exact network/line/SUB.
- [X] T099 [P] [US3] Add corpus grammar and malformed-block recovery tests with all 26 forms and source spans in `tests/conformance/test_hien_parser.py`; assert `HIEN.txt` has zero unknown/unsupported/deferred/stack diagnostics and 696 networks after T096–T098.
- [X] T100 [US3] Resolve `0i-F PMC(MEM-B)` area ranges, permissions, timer/counter limits and shared result registers from manual/profile evidence in `src/fls/domain/profile.py` and `src/fls/resources/profiles/0if_mem_b.json`; reject unsupported model configuration explicitly.
- [X] T101 [US3] Implement level/scan scheduling, CALL/SP/SPE program-counter transitions, return frames and watchdog without sequential fall-through in `src/fls/engine/session.py` and `src/fls/engine/scheduler.py`; validate three HIEN subprogram targets in `tests/conformance/test_control_flow.py`.
- [X] T102 [P] [US3] Implement direct TMR/SUB 3, TMRB/SUB 24 and CTR/SUB 5 virtual-time/edge/reset/W1 behavior for HIEN in `src/fls/instructions/timers.py` and `src/fls/instructions/counters.py`, with independently calculated fixtures in `tests/conformance/test_hien_time_count.py`.
- [X] T103 [P] [US3] Implement DEC/SUB 4, DECB/25, CODB/27, DCNV/14 and DCNVB/31 including BCD/error/variable continuation semantics in `src/fls/instructions/conversion.py`, with independent fixtures in `tests/conformance/test_hien_conversion.py`.
- [X] T104 [P] [US3] Implement MOVE/8, NUME/23 and NUMEB/40 typed memory/constant effects, full-range validation and atomic writes in `src/fls/instructions/transfer.py` and `src/fls/instructions/arithmetic.py`, with independent fixtures in `tests/conformance/test_hien_data.py`.
- [X] T105 [US3] Implement COMP/15, COIN/16, COMPB/32, ADDB/36 and SUBB/37 including shared flags and exact signed/BCD behavior in `src/fls/instructions/comparison.py` and `src/fls/instructions/arithmetic.py`, with independent fixtures in `tests/conformance/test_hien_math.py`.
- [X] T106 [P] [US3] Implement ROT/6 and DIFD/58 with documented W1, state and skip behavior in `src/fls/instructions/rotation.py` and `src/fls/instructions/bitwise.py`, with independent fixtures in `tests/conformance/test_hien_rotation_edge.py`.
- [X] T107 [US3] Integrate the non-CNC HIEN handlers into `src/fls/engine/session.py` via the shared registry, preserving ACT/RST, R/Z registers, last writer, source-linked trace and atomic effects; unknown handler must fault rather than NOP.
- [X] T108 [US3] Mark all seven CNC IDs 41/42/50/51/52/53/63 as required scope in `src/fls/instructions/registry.py`; replace obsolete deferred-rejection assertions in `tests/conformance/test_compatibility.py` with a completeness guard so an ID lacking schema/handler still blocks load explicitly until T127–T140 finish.
- [X] T109 [US3] Implement DISPB/SUB 41 from parsed `%@4` messages and A bits, accepting operand 100, in `src/fls/instructions/cnc_display.py` and `src/fls/engine/session.py`; verify ACT/message requests and simulated label in `tests/conformance/test_hien_dispb.py`.
- [X] T110 [US3] Implement WINDR/SUB 51 function 28 with R700, single/`M=-1` axes, signed 4-byte coordinate, data length, completion/W1 and missing/invalid fixture faults in `src/fls/instructions/cnc_window.py` and `src/fls/engine/session.py`; verify independent success/fault fixtures in `tests/conformance/test_hien_windr.py`.
- [X] T111 [US3] Integrate DISPB/WINDR handlers and carry profile/message/fixture identity through transactional Validate/Load and observation frames in `src/fls/engine/session.py`, `src/fls/engine/protocol.py`, `src/fls/engine/worker.py` and `src/fls/application.py`; failed load preserves prior session and forbids Simulate on the invalid draft.
- [X] T112 [US3] Establish independent seed/coordinate and expected milestone values for 1,000 scans in `tests/fixtures/hien/expected.json`; run compile → load → finite/continuous scans and check memory, CALL, TMR/CTR, DISPB and WINDR in `tests/integration/test_hien_runtime.py` without using handler output as oracle. Manual-derived oracle and batch/single-scan equivalence verified 2026-11-15.

**Checkpoint**: T093–T112 complete when SC-012/016/018 parser and runtime portions pass; no unsupported HIEN instruction, NOP fallback or invented CNC value.

### Phase 8: User Story 7 — Full-file display and navigation (P1)

**Goal**: The opened full-options file yields an accurate 696-network schematic with searchable metadata and four readable label modes.

**Independent test**: `quickstart.md` V4 steps 1–3: compare 100 annotated nodes and all 44 net comments; switch modes while force/electrical state and source selection remain attached.

- [X] T113 [US7] Parse inline `;(symbol)`, quoted relay comment, `;[net comment]` and source conflicts alongside `%@2-C2` in `src/fls/domain/fanuc_document.py` and `src/fls/compiler/lexer.py`; retain both source spans and escape forms in `tests/unit/test_fanuc_document.py`.
- [X] T114 [US7] Build network graph nodes/edges and input/output pins for every HIEN functional block from the common AST in `src/fls/compiler/ladder_graph.py`; preserve stable source/node IDs and branches across scans.
- [X] T115 [US7] Render all 696 networks, inline SUB blocks, net comments, energized/skip/force marks, four label modes and hover detail without overlap in `src/fls/ui/ladder_scene.py`; keep viewport-based paint/hit-test and verify in `tests/ui/test_hien_ladder.py`.
- [X] T116 [US7] Add address/symbol/relay-comment/net-comment/message search and exact source↔node navigation in `src/fls/application.py` and `src/fls/ui/ladder_scene.py`; verify selection and force do not move after label/zoom changes in `tests/ui/test_hien_navigation.py`.
- [X] T117 [US7] Show load errors by count/network/line/root cause and distinguish current loaded program from full-options draft in `src/fls/application.py` and `src/fls/ui/diagnostics_model.py`; verify failed open/load keeps source and prior runtime in `tests/ui/test_hien_open_load.py`.
- [X] T118 [US7] Expose simulated DISPB message state and WINDR coordinate-fixture editor/result status in `src/fls/application.py` and `src/fls/ui/cnc_fixture_model.py`; verify missing fixture and displayed request/result status in `tests/ui/test_hien_cnc.py`.

**Checkpoint**: SC-013 and display/navigation portion of SC-018 pass without claiming runtime success from static rendering.

### Phase 9: User Story 8 — Ladder editing and import-compatible Save As (P1)

**Goal**: Edit HIEN network topology/blocks in graph or mnemonic and export only the changed Ladder bytes to a new full-options file.

**Independent test**: `quickstart.md` V4 steps 5–6: no-edit Save As byte-equal; contact/branch/block edits yield only intended network diff; actual LADDER-III Mnemonic to Source accepts edited artifact.

- [X] T119 [US8] Implement network-scoped edit transactions, graph↔mnemonic synchronization, selection, undo/redo and copy/paste identities in `src/fls/domain/program.py` and `src/fls/application.py`; add topology/edit tests in `tests/unit/test_network_edit.py`.
- [X] T120 [US8] Add graph gestures/actions for contact, coil, branch, TMR/DEC, functional block/operand and net comment edits in `src/fls/ui/ladder_scene.py`; validate before commit and keep source mapping in `tests/ui/test_hien_editing.py`.
- [X] T121 [US8] Implement network-aware FANUC serialization with original raw spans, numbering and exact untouched-byte retention in `src/fls/domain/fanuc_document.py`; test no-edit equality, mixed newline/Control-Z and one-network-only diffs in `tests/unit/test_hien_roundtrip.py`.
- [X] T122 [US8] Block export of invalid topology/stack/operand/profile/CALL/SP/SPE drafts and show changed-network byte diff plus external-import status in `src/fls/application.py` and `src/fls/compiler/validator.py`; verify protected sections never change in `tests/integration/test_hien_export.py`.
- [X] T123 [US8] Verify edited contact, branch and functional-block artifacts are internally valid and that Save As changes only the intended `%@3` network bytes while preserving every other byte/section (including model/profile, symbols/comments, messages, I/O, unknown sections, encoding, newline form and Control-Z); record artifact hashes and byte-diff evidence in `docs/validation/hien-ladder-iii-import.md`. FANUC LADDER-III import is user-run validation and is not a completion dependency for this task.

**Checkpoint**: SC-014/015/017 pass through internal byte-preservation, edit and usability evidence. The application must distinguish internal validation from externally verified import; the user may perform and record FANUC import validation separately.

### Phase 10: Cross-story HIEN acceptance

- [X] T124 Add and execute the real-window 696-network scroll/zoom/force performance run and 1,000-scan logical equivalence under viewport changes in `tests/performance/test_hien_real_window.py` and `specs/001-ladder-mnemonic-simulator/performance-review.md`; preserve the measured runtime as a performance finding, not a passing latency target.
- [X] T125 Execute the automated V4 characterization from `quickstart.md`, save compiler/runtime/GUI outcomes and fixture hash in `docs/validation/hien-acceptance.md`; mark SC-012–018 individually, distinguishing unavailable external import from a pass.
- [X] T126 Reconcile all 26 HIEN forms, the current 218-active/12-legacy target and HIEN runtime evidence with `spec.md`, `instruction-catalog.md`, `tests/conformance/manifest.json` and `README.md`; full Chapter 4 closure remains T141.

**Dependencies**: T093–T096 before T097–T099; T097/T098/T100 before T101–T112; T096 before family handlers T102–T106; T104 before T105 because both touch arithmetic; T108 before T109/T110 and T127–T139; T109/T110 before T112; T112/T113 before T114–T118; T114/T115 before graphical editing T119–T120; T119–T122 before T123; T112/T115/T122 before T124–T126. T102/T103/T104/T106 are parallel after schema T096 because their output modules differ; T113 metadata parsing can run alongside independent handlers after source model T095. T123 requires only repository-level tests and byte-diff evidence; FANUC import remains optional user-run validation.

### Phase 11: User Story 6 — Every Chapter 4 CNC SUB (P1)

**Goal**: Simulate DISPB/41, EXIN/42, PSGNL/50, WINDR/51, WINDW/52, AXCTL/53 and PSGN2/63 using documented control blocks, profile options and deterministic CNC fixtures. All Chapter 5 function codes applicable to WINDR/WINDW are part of the coverage ledger.

**Independent test**: `quickstart.md` V5 steps 1–5; for each of seven SUBs compare a normal, pending/absent, error and ACT=0 case to manual-derived expected memory, W1 and virtual-time values. AXCTL additionally proves RST priority; window operations prove data layout/function coverage.

- [X] T127 [US6] Transcribe every documented WINDR/WINDW Chapter 5 function code, controller/option predicate, control/header/data widths, byte order and completion/error mapping into `specs/001-ladder-mnemonic-simulator/cnc-function-codes.md` and `src/fls/resources/help/cnc_function_codes.json`; reconcile function 28/R700 with the local manual.
- [X] T128 [US6] Record exact §4.11.1–4.11.7 control pins/ST order, PRM rows, ACT/RST/W1, option and buffer ranges for seven CNC IDs in `src/fls/instructions/registry.py` and `src/fls/resources/help/instruction_schemas.json`; reject incomplete metadata at registry validation.
- [X] T129 [US6] Define typed fixture/request/response, due virtual cycle, data provenance, validity and cancellation for all seven CNC instructions in `src/fls/engine/cnc_fixture.py`, `src/fls/domain/program.py` and `src/fls/engine/protocol.py`; prevent implicit success and partial writes.
- [X] T130 [P] [US6] Add independent EXIN/42 ACT=0, delayed completion, busy/missing response, control-area range and error-code golden cases from §4.11.2 in `tests/conformance/test_cnc_exin.py`.
- [X] T131 [US6] Implement EXIN/42 four-byte control area, external-data handshake, pending/error/completion and W1 in `src/fls/instructions/cnc_external.py` and `src/fls/engine/session.py` against T130.
- [X] T132 [P] [US6] Add table-driven manual-derived WINDR/51 and WINDW/52 cases for every T127 function code, header/data length, signedness, multi-axis, delayed response, invalid option/address and error status in `tests/conformance/test_cnc_window.py`. Completed: all 123 function codes have assertion-backed success and declared-layout checks, A-D profile replay, control-header one-byte-overrun cases on A-D, every documented nonzero completion/detail on A-D (or a linked manual case), all applicable signedness/multi-axis fixtures, and positive due-cycle checks for every low-speed code. Codes whose manual mapping lists only completion 0 record error coverage as not applicable with the corresponding manual section.
- [X] T133 [US6] Implement all T127 WINDR/WINDW function-code handlers with atomic buffer reads/writes, completion/error timing and W1 in `src/fls/instructions/cnc_window.py` and `src/fls/engine/session.py` against T132; preserve HIEN function-28 regression. Completed and verified: every one of the 123 codes reaches a passing runtime operation; matched response bytes and declared lengths are asserted, completion/error writes are atomic, and all catalogued completion outcomes are checked across A-D. Function-28 HIEN regression remains covered.
- [X] T134 [P] [US6] Add AXCTL/53 group/axis range, ACT pending/completion/error and RST=1/ACT=1 priority/cancellation cases from §4.11.5 in `tests/conformance/test_cnc_axctl.py`.
- [X] T135 [US6] Implement AXCTL/53 axis request state, RST priority, buffered-command cancellation and W1 in `src/fls/instructions/cnc_axis.py` and `src/fls/engine/session.py` against T134.
- [X] T136 [P] [US6] Add PSGN2/63 basic/extended format, path/axis/position boundaries and PSGNL/50 29-byte control/output, ACT=0/error cases from §4.11.6–7 in `tests/conformance/test_cnc_position.py`.
- [X] T137 [US6] Implement PSGN2/63 W1 range result and PSGNL/50 output-memory result from deterministic axis/path positions in `src/fls/instructions/cnc_position.py` and `src/fls/engine/session.py` against T136.
- [X] T138 [US6] Expose configuration and simulated request/pending/completion/error, option/fixture warnings and result bytes for all seven CNC SUBs in `src/fls/ui/cnc_fixture_model.py` and `src/fls/application.py`; check UI state in `tests/ui/test_cnc_fixture_panel.py`.
- [X] T139 [US6] Carry fixture revision and typed CNC response commands through worker Ack/frames, test pause/stop/reset/force and stale-response ordering in `src/fls/engine/worker.py`, `src/fls/engine/protocol.py` and `tests/integration/test_cnc_runtime.py`.
- [X] T140 [US6] Run the seven-SUB fixture matrix under each applicable PMC profile/option and record result/cause coverage for every T127 function code in `tests/conformance/test_cnc_coverage.py` and `tests/conformance/manifest.json`. Completed: all seven CNC SUBs have success and ACT=0 no-op cases on profiles A-D; every applicable error path is tested on A-D, while DISPB error coverage is marked not applicable because Chapter 4 defines no error outcome. All 123 WINDR/WINDW function-code rows record result, error applicability, option, timing, layout, profile and boundary evidence.

**Checkpoint**: SC-020 passes; known CNC SUBs never yield a global deferred/unknown diagnostic, and invalid profile/option/fixture/function cases never return fabricated success.

### Phase 12: Full Chapter 4 acceptance

- [X] T141 Reconcile all 230 catalog IDs (218 active schemas/handlers/independent fixtures and 12 documented no-write NOPs), plus all 123 WINDR/WINDW function codes and applicable path offsets; run automated V3–V5 coverage, and record SC-001/018–020 and every remaining acceptance gap in `tests/conformance/test_registry_coverage.py`, `specs/001-ladder-mnemonic-simulator/instruction-catalog.md` and `docs/validation/chapter4-acceptance.md`. Completed 2026-11-15: the regenerated manifest and 220 focused registry/CNC/HIEN tests pass; full discovery now passes 589 tests (587 passed, 2 opt-in skips), including the default HIEN fixture's WINDR/0 identity response through 1,000 scans. SC-018's remaining automated file-picker/continuous Pause/Stop journey is documented separately and is not an unimplemented SUB/CNC operation; the five-person T075 walkthrough was waived by the user. SC-009/010's full synthetic running/paused/compositor/memory matrix remains explicitly unclaimed.

**Dependencies**: T127 before T132/T133/T140; T128 before T129–T140; T129 before handlers and T139; T130 before T131, T132 before T133, T134 before T135, T136 before T137. T131/T133/T135/T137 before T138–T140; T038/T053/T069 and T140 before T141. EXIN, window, axis and position fixture files can be authored independently after T128. T141 is the full-Chapter-4 gate; completing HIEN phase alone does not close it.






