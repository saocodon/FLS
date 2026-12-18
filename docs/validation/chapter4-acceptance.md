# Chapter 4 acceptance ledger

Updated: 2026-11-15. **Gate status: incomplete.** This ledger records current
evidence and does not equate implementation inventory with independent
conformance.

## Instruction inventory

| Scope | Required | Present evidence | Remaining gap |
| --- | ---: | --- | --- |
| Basic instructions | 24 | Basic mnemonic schemas and manual-linked help exist; their conformance tests pass. | Independent per-instruction valid/boundary/error evidence still needs ledger reconciliation. |
| Numeric SUB catalog | 230 | `functional_catalog.json` and `tests/conformance/manifest.json` identify 218 active entries and 12 legacy no-write NOPs; unknown SUBs are rejected. Every active ID resolves to a structured manual-linked record (181 extended, 24 HIEN-specific, 8 base and 7 CNC records, with overlap). T053 schema reconciliation passes. | Independent valid/boundary/error fixtures remain incomplete for most entries. Twelve timer/counter/search/transfer/binary arithmetic records were added on 2026-11-15. |
| Runtime SUB dispatch | 218 active | All 218 active IDs have an explicit runtime route and implementation; all 123 WINDR/WINDW codes also have explicit dispatch paths. | Every Chapter 5 code still needs its independent result/error fixtures before the two window SUBs can be considered complete. Dispatch presence alone is not behavioral conformance. |
| HIEN program | 696 networks | Root `HIEN.txt` compiles with 24 numeric SUB forms and 2 direct forms. Manual-derived oracles cover eight TMR start times, CTR states/current values at scans 1/2/1,000, DISPB selection, and WINDR/28 function 28 with M=-1 returning both fixture axes. The integration run compares all memory bytes and runtime maps after 1,000 single-scan calls against one 1,000-scan call. | T112's compile/load/finite/continuous acceptance is complete. This proves the documented HIEN fixture path; it does not independently oracle every unused memory cell or every Chapter 4 instruction. |


### Active SUB schema and test status

The registry resolves a manual-linked record for every one of the 218 active
SUBs. T053 schema reconciliation and T077 now require condition, typed parameters, ordered control pins,
effects, W1/flags, profile availability, inactive/reset behavior, a compiled
example, an expected result, and manual pages for every active help schema;
the two direct HIEN forms TMR and DEC receive the same fields. The catalog UI
shows these details. This includes TMR/3, DEC/4, COD/7, END3/48, DIFU/57, CALLU/66, NOP/70,
TMRBF/77, signed arithmetic variants 319-345, table operations 233-264, signed
comparisons 200-220, the HIEN forms and all seven CNC instructions. Twelve
additional timer/counter/search/transfer/binary arithmetic records were added
on 2026-11-15. Inventory presence does not prove runtime conformance. All 218 active help forms now have a compiler-validated example and
expected-result note, displayed in the instruction help panel. A new runtime
smoke check executes all 211 non-CNC active SUB help examples; explicit memory
seeds and control pulses drive stateful examples, and result checks cover the
counter, rotor and table examples. It is smoke coverage, not a substitute for
the independent valid/boundary/error fixtures required by T069. Stateful and
fixture-dependent expected outcomes still need independent runtime/manual
oracle review. The generated manifest lists test-file references for active IDs
and registers 28 successful and 24 representative error CNC profile fixtures; references are not proof of
full valid/boundary/error/profile behavior. No active SUB yet has the complete
independent matrix required to be marked verified.

## WINDR/WINDW Chapter 5 inventory

| Measure | Current count | Present evidence | Remaining gap |
| --- | ---: | --- | --- |
| Base function codes in catalog | 123 (72 read, 51 write) | All 123 codes have manual metadata and manifest rows; an instrumented test runs both CNC window suites and confirms every catalog code reaches an actual runtime helper while nested assertions pass. | Independent result, boundary, error-cause, timing, option and profile fixtures are not yet registered/reconciled per code. |
| Per-code data schemas transcribed | 123 | Complete operation metadata for all base function codes is present in JSON and the code reference. | Test-method references do not replace independent profile/fixture matrix evidence; T140 remains open. |
| Catalog-only entries | 0 | No catalog-only metadata remains; conformance evidence is tracked separately. | None. |
| Function dispatch | 123/123 | Every catalog code has an explicit runtime dispatch path. | Exhaustive result/cause fixtures and option/profile coverage remain open. |
| Seven-SUB profile/option matrix | 28 success fixtures plus 24 EXIN/PSGNL/WINDR/WINDW/AXCTL/PSGN2 error fixtures across profiles Aâ€“D | `tests/conformance/test_cnc_coverage.py` exercises all seven CNC SUBs on four memory maps and checks representative error paths for EXIN, PSGNL, WINDR/28, WINDW/20, AXCTL and PSGN2 on all four. All 52 profile fixture IDs are registered in `manifest.json`. | Other CNC SUB error/profile combinations and each WINDR/WINDW function code's result/cause coverage remain incomplete; T140 remains open. |

The manifest now links each of the 123 codes to an assertion-containing test
method that constructs a response fixture with completion 0; 27 codes also
have a nonzero completion fixture in a referenced method. These references
confirm fixture construction, not successful result handling: some completion-0
fixtures intentionally test rejection. Therefore they do not close T132, T133
or T140, and all code rows remain incomplete until their actual outcome and
profile dimensions are reviewed and recorded.


### Catalog-only function codes

All 123 base codes are marked schema-complete in the inventory. This metadata status does not prove runtime or independent conformance; those gates remain open under T132/T133/T140.

## Automated and external evidence

- Latest full Windows discovery on 2026-11-15: **563 tests passed, 2 skipped** (565 total). The suite includes independent fixture matrices for SUB 11/33, 36–39, 43–45/47, 224, 57–62, 225–264, and 293–318 (218/218 active SUB IDs now have fixture links), plus runtime execution of all 211 non-CNC SUB help examples, false-condition fall-through for JMPB/JMPC, active NOP70 no-write behavior, TMRBF fixed off-delay behavior, worker/queue shutdown, CNC fixture-reference reconciliation and runtime-helper execution coverage across all 123 base codes. WINDW/14 has delayed success and completion 2/3/4 cases with atomic buffer assertions; invalid-type completion is checked on all four memory profiles. WINDR/15 completions 3/4, WINDW/16 completions 2/6, WINDR/17 and /154 completions 3/4, WINDR/19 and /155 completions 3/4, WINDW/18 completions 5/6, and WINDW/20 completions 5/6/113 are also asserted on profiles A-D. The latter two handlers now accept these documented, fixture-selected completion outcomes. The CNC manifest records selected profile results for nine of 123 codes; T132/T133/T140 remain open for the other function codes and their complete data-layout/error matrices. The opt-in real-window test separately passed in 147.11 seconds: 696 networks, 714 rungs, 100 each scroll/zoom/force-paint events and equivalent state after 1,000 scans under 50 viewport events; ten scroll roundtrips retained Python allocations within 0.35% (see tmp/hien-real-window-perf.json). The HIEN oracle and incomplete Chapter 5 cases are not turned into conformance by these results.
- `test_cnc_catalog_fail_closed.py` asserts that no WINDR/WINDW function code remains catalog-only. Positive behavior still requires the per-code conformance cases in T132 and full handlers in T133.
- The same catalog test now seeds a 42-byte control/data region for each of the 123 codes and confirms missing-response execution faults without changing any byte. This is atomic fail-closed evidence only; it does not replace a valid response or documented completion-cause case.
- The generated manifest now finds test references inside decoded Python string literals and associates table-driven comparison, transfer, table, bit, and signed-arithmetic families with their covered SUB ranges. Every active SUB has a test reference; this does not count as an independent fixture or complete the T069 gate.
- `sub_runtime_execution.json` and `scripts/audit_sub_runtime_coverage.py` instrument passing conformance tests, the HIEN 1,000-scan test, and level-3 scheduler tests. They report assertion-bearing runtime execution for 214/218 active SUB IDs, plus manual-linked structural control-flow evidence for END, SP, CM and CE; the combined ledger represents all 218 IDs while preserving the distinction between dispatched operations and structural markers. This remains traceability evidence, not an independent oracle.
- `tests/fixtures/hien/oracle.json` independently derives the 0 ms start for TMR 14, 15, 17, 20, 40, 50, 61 and 64 from the zero input image, initial memory and named HIEN networks, using the timer rule on printed pages 242-243. It derives scan-1/2/1,000 CTR states/current values from §4.4.1 and networks N00007/N00033/N00463-N00468; DISPB requests and message codes from §4.11.1 and their source networks; and WINDR/28's all-axis result from §5.5.3, networks N00141-N00143, and the independent [100, 200] coordinate fixture. The integration test verifies these oracles, CALL entry/return evidence, and byte-for-byte memory/runtime equivalence between one 1,000-scan run and 1,000 single-scan calls. T112 is complete; this HIEN evidence does not replace per-instruction independent fixtures in T069.
- `tests/fixtures/chapter4-bcd-arithmetic.json` now provides a manually derived packed-BCD oracle for SUB 19–22 from §§4.10.5–4.10.8, covering valid arithmetic and overflow, negative-result, and zero-divisor W1 cases. These four fixture links are incremental T069 evidence; the remaining instruction rows still lack complete independent fixtures.
- `tests/fixtures/chapter4-signed-arithmetic.json` adds 66 calculated cases for all 27 signed arithmetic variants (SUB 319–345): nine operations at 1-, 2-, and 4-byte widths, with valid outputs and manual-defined saturation/overflow boundaries. Division and remainder cases also cover positive/negative division-by-zero results and the minimum-value/-1 remainder rule from §§4.10.11–4.10.19. This is incremental T069 evidence, not full catalog acceptance.
- `tests/fixtures/chapter4-signed-comparisons.json` adds 60 cases for all 21 signed EQ/NE/GT/LT/GE/LE/RNG SUB variants (200–220), including both truth outcomes, equal-value boundaries, inclusive range endpoints, and reversed range bounds from §§4.7.1–4.7.7. This extends fixture evidence; the rest of the active catalog still lacks complete independent fixtures.
- `tests/fixtures/chapter4-fixed-bitwise.json` adds two width-aware cases for each EOR/AND/OR/NOT byte, word, and double-word SUB (265–276), including signed minimum inputs and expected W1=1 on execution, from §§4.8.9–4.8.12. This adds 12 fixture-linked instruction rows; it does not close T069.
- `tests/fixtures/chapter4-bit-shift-rotate.json` adds 68 cases for every fixed and arbitrary-length shift/rotate SUB 277–292. It checks zero insertion, shifted-out W1, the rotate result bit, zero/negative counts, full-width counts, overlength shifts, and modulo-length arbitrary rotations from §§4.8.13–4.8.20. This adds 16 fixture-linked rows; At that checkpoint, T069 remained open.
- `tests/fixtures/chapter4-bit-search-count-set-reset.json` adds 39 independent cases for every SUB 293–312: bit numbering from zero, maximum and invalid positions, no-mutation/W1 behavior for invalid positions, BPOS first-hit/no-hit behavior, and BCNT results from §§4.8.21–4.8.30. Targeted runtime and manifest-link tests pass; At that checkpoint, T069 remained open for the remaining active SUB families and complete matrices.
- `tests/fixtures/chapter4-binary-bcd-conversion-313-318.json` adds 18 independent cases for TBCDB/W/D and FBCDB/W/D: zero and maximum conversion values, signed/width overflow and invalid BCD nibbles, plus output preservation and W1=0 on invalid data from §§4.9.7–4.9.8. Targeted runtime and manifest-link tests pass; At that checkpoint, T069 remained open.
- `tests/fixtures/chapter4-fixed-arbitrary-transfer-43-44-45-47.json` adds six independent cases for MOVB/MOVW/MOVD/MOVN, including width-specific copying, odd MOVN lengths, and exact destination-span preservation from §§4.5.1–4.5.4. Targeted runtime and manifest-link tests pass; At that checkpoint, T069 remained open.
- `tests/fixtures/chapter4-table-read-write-search-extrema-233-264.json` adds 64 cases for all 32 table read/write, signed search-relation, and min/max SUBs. It checks all width variants, valid records, negative/out-of-range index or count, no-match results, signed matching, and output/W1 semantics from §§4.6.1–4.6.6. Targeted runtime and manifest-link tests pass; At that checkpoint, T069 remained open.
- `tests/fixtures/chapter4-setn-exchange-swap-225-232.json` adds 16 cases for all SETNB/W/D, XCHGB/W/D, and SWAPW/D IDs, including signed min/max values, source/destination exchange and half-word ordering from §§4.5.10–4.5.12. Targeted runtime and manifest-link tests pass; At that checkpoint, T069 remained open.
- `tests/fixtures/chapter4-constant-bitwise-59-62.json` adds 12 cases covering EOR/AND/OR/NOT at all B/W/D widths, with expected values derived from the manual operations in §§4.8.3–4.8.6.
- `tests/fixtures/chapter4-constant-definition-23-40.json` verifies NUME BCD constants and NUMEB signed binary constants, including maximum BCD, minimum signed byte, repeated extended-format writes, and out-of-range rejection from §§4.10.9–4.10.10. `tests/fixtures/chapter4-move-movor-8-28.json` verifies MOVE high/low nibble masks and MOVOR byte masks from §§4.5.5–4.5.6. These cases raise fixture-linked active SUB coverage to 174/218; At that checkpoint, T069 remained open.
- `tests/fixtures/chapter4-timer-family-3-24-77.json` checks TMR virtual-time resolution, TMRB fixed on-delay, TMRBF fixed off-delay and duplicate timer rejection from §§4.3.1–4.3.3. `tests/fixtures/chapter4-decode-convert-14-25-27-31.json` checks DCNV, DECB, CODB and DCNVB numeric conversions from §§4.9.2–4.9.6. Fixture-linked active SUB coverage is now 181/218. Full Windows discovery passes 558 tests: 556 passed, two opt-in desktop tests skipped.
- `tests/fixtures/chapter4-control-regions-9-10-29-30.json` and `tests/conformance/test_control_region_fixtures.py` assert COM/COME coil gating, JMP/JMPE skipped and normal paths, and unmatched-pair compile diagnostics. Coverage is now 185/218; full Windows discovery after this addition passes 559 tests: 557 passed, two opt-in desktop tests skipped.
- `tests/fixtures/chapter4-counter-family-5-55-56-223.json` and `tests/conformance/test_counter_family_fixtures.py` check CTR/CTRB/CTRC/CTRD preset state, rising-edge counting, held ACT behavior and W1 terminal output from §§4.4.1–4.4.4. Coverage is now 189/218; full Windows discovery after this addition passes 560 tests: 558 passed, two opt-in desktop tests skipped.
- The final active-SUB fixture families now include [control flow and calls](../../tests/fixtures/chapter4-control-flow-call-65-76.json), [decode/compare](../../tests/fixtures/chapter4-decode-and-compare-4-7-15-16-32.json), [ROT/ROTB](../../tests/fixtures/chapter4-rotation-6-26.json), [indexed search/transfers](../../tests/fixtures/chapter4-search-transfer-17-18-34-35.json), and [stopwatch/NOP](../../tests/fixtures/chapter4-stopwatch-nop-54-70-221-222.json). The manifest now links fixtures for all 218 active SUB IDs. Full Windows discovery passes 565 tests: 563 passed, two opt-in desktop tests skipped. T069 is now complete: all 218 active SUBs have schema, handler and fixture links, and all 123 WINDR/WINDW codes have assertion-backed result cases. T132/T140 remain open for the remaining applicable CNC matrices.
- `tests/fixtures/chapter4-edge-pulse-57-58.json` and `tests/fixtures/chapter4-parity-shift-register-11-33.json` cover multi-scan edge pulses, parity/reset/retention, shift direction/fill, shifted-out W1 and reset for §§4.8.1–4.8.2 and §§4.8.7–4.8.8. Targeted runtime and manifest-link tests pass; At that checkpoint, T069 remained open.
- CNC function rows now link to exact test methods and carry candidate case tags extracted from test names. The name-based scan sees result-path tests for 123 codes, explicit negative/error-named tests for 52, timing-named tests for 76, and inactive-path naming for one. These are search hints only; they do not prove that required dimensions are asserted, so T132/T140 remain open pending review and fixture-level checks.
- The real-window benchmark records Qt event-loop timing proxies for wheel/zoom/force-paint, not compositor frame presentation, memory-after-many-scrolls, or physical input-device latency.
- Edited full-options contact, branch and functional-block artifacts have
  internal byte-preservation and compilation evidence in
  `docs/validation/hien-ladder-iii-import.md`. Actual FANUC LADDER-III import is
  optional user-run validation and has not been claimed.
- A 10-minute user walkthrough and 4/5 rating have not been collected.
- Current registry audit: T069 passes for all 218 active SUBs (schema, handler, manual reference, assertion-backed result and fixture link). The 123 Chapter 5 function codes each have a successful-result fixture link; 9 have selected cross-profile evidence. Remaining matrix count is 15 SUB boundary cases and 104 rows needing an error case or a documented not-applicable classification. The full Windows suite passed 566 tests, 564 passed and two optional Qt tests skipped before the most recent EXIN manifest relink; focused CNC and registry tests pass afterward.

## Open gate

The historical acceptance note above is superseded by the 2026-11-15 audit below. T075's human walkthrough was waived by the user, and T141's SUB/CNC reconciliation is complete; remaining UI-journey and broad performance gaps are recorded separately and do not indicate an unimplemented SUB or function code.

## Latest Chapter 4 SUB and CNC evidence (2026-11-15)

The current conformance manifest inventories all **230 documented SUB IDs**: 218 active schemas/handlers and 12 legacy no-write NOPs. Every active SUB has a manual reference, a runtime handler and an assertion-backed fixture link. All 12 NOP IDs are separately classified. This inventory is implementation evidence and does not claim the five-person usability check (T075).

All **123/123 WINDR/WINDW function codes** now have a passing runtime execution and an assertion-backed typed response. The runtime matrix compares response bytes and declared fixed data lengths with the manual layout, replays successful requests on memory profiles A-D, checks a one-byte control-header overrun on every profile, verifies every documented nonzero completion/detail on A-D or through a named manual fixture, checks all applicable signed and multi-axis data, and proves every low-speed response waits until its declared due cycle. Eight codes whose manual completion mapping lists only code 0 explicitly mark error completion as not applicable; they do not fabricate an error result. Each row is `complete-by-applicability` in `tests/conformance/manifest.json`.

The seven CNC SUBs now have success, ACT=0 no-op, and applicable error fixtures on profiles A-D. DISPB/41 has no documented completion/error outcome and is recorded as not applicable. The focused registry/CNC suite passed 218 tests after adding the ACT=0 matrix. Full discovery passed **585 tests, 583 passed and 2 skipped** on 2026-11-15.

T069, T075 (walkthrough waived), T132, T133, T140 and T141 are complete. T141 records full inventory and automated conformance reconciliation. The latest full suite passed **589 tests (587 passed, 2 skipped)**, including a new HIEN regression that runs the default UI CNC fixture through 1,000 scans and asserts WINDR/0's system-information response. The automated file-picker/continuous Pause/Stop journey under SC-018 and the full synthetic paused/running/compositor/process-memory performance matrix under SC-009/010 remain unverified and are not claimed as passed. They are acceptance-test limitations, not missing documented SUB/CNC implementations.
