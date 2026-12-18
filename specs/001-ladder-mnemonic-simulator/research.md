# Research: FANUC PMC Ladder simulator

**Date**: 2026-11-08; HIEN addendum 2026-11-12; full Chapter 4 addendum 2026-11-13 | **Scope**: US1/2/3/6/7/8 active; only US4/5 deferred. Decisions R1–R9 describe the initial baseline where superseded below.

## R1. Offline Windows desktop stack

**Decision**: Keep the existing CPython 3.13.5 virtual environment, target Python 3.13.x initially, use PySide6 6.12.0 / Qt Widgets. Launch with `python -m fls`. Use QPlainTextEdit for mnemonic, QGraphicsScene/QGraphicsView for vector Ladder, QAbstractTableModel for memory, I/O, forces, diagnostics and timer/counter tables.

**Rationale**: Repository has no application code or package manifest. Existing `.venv` is Python 3.13.5; system Python is 3.14.15, and Node/npm were not found. Qt supports selectable vector objects, model/view tables, desktop file dialogs and an offline interface. Official PySide6 6.12.0 metadata supports Python >=3.10,<3.16 and supplies a Windows x86-64 abi3 wheel. Pin this dependency in the initial application; verify installation/import in implementation rather than assume it is installed. Current environment does not have PySide6.

**Alternatives considered**: Tkinter reduces dependency size but requires more custom graphics/table behavior. Electron/Tauri adds toolchains absent from the workspace. Qt Quick adds QML without a corresponding requirement. Installer/executable packaging is deferred; running from source satisfies the current development delivery, with a documented setup command.

**Evidence**: [PySide6 6.12.0 package maintained by the Qt project](https://pypi.org/project/PySide6/6.12.0/), [Qt modules](https://doc.qt.io/qtforpython-6/api.html), [QGraphicsView](https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QGraphicsView.html). Stack choice is a design inference, not a requirement of the manual.

## R2. Engine isolation and responsiveness

**Decision**: Pure-Python, Qt-free simulator engine in one child process created explicitly through `multiprocessing.get_context('spawn')`; Qt remains in the main process/thread. Use typed, picklable command/result objects, sequence IDs, reliable acknowledgements and a separate coalesced view channel. No server/network/API service.

**Rationale**: GUI must remain responsive even under backward jumps. Engine owns all memory, force, program-counter and clock state; UI cannot mutate it directly. Poll commands before each decoded instruction and at bounded continuation checkpoints inside long data operations. Cap instruction count at the spec watchdog limit, and bound internal work separately so a single large SUB cannot monopolize the worker. Startup uses an import-safe guarded entry point.

**Alternatives considered**: GUI-thread execution can block Stop. A QThread keeps event handling separate but CPU-bound Python work still shares interpreter execution; a process offers stronger isolation. Shared mutable memory complicates ordering and force semantics; deltas are sufficient at the stated 200-row observation scale.

**Evidence**: [Python 3.13 multiprocessing](https://docs.python.org/3.13/library/multiprocessing.html), [Qt GUI/thread ownership rules](https://doc.qt.io/qtforpython-6.10/overviews/qtdoc-threads-qobject.html). Detailed transport bounds are specified in [contracts/engine-protocol.md](contracts/engine-protocol.md).

## R3. Deterministic scheduling policy, not CPU emulation

**Decision**: Version scheduler policy `deterministic-work-v1`. Base cycle 4 or 8 ms, default 8. Level 1 executes once each cycle. Level 2 executes a slice of up to a configured deterministic number of decoded instructions, default 10,000, preserving PC/ST/call state between slices. END2 completes a scan; expose actual slice count instead of promising a fixed division number. Level 3 is off when absent; if present, provide an explicit nonzero work budget, default 1,000 instructions, only after the final level-2 slice. Resume its saved position at the next eligible window; END3 restarts it at a later window. Aggregate cycle watchdog default 100,000 instructions is independent of slice quotas.

**Rationale**: Manual 1.4.3 pp.16–17 explicitly allows variable level-2 division count and schedules level 3 only in remaining time after the last division. Actual CPU timing is not defined by program text alone. A versioned instruction-work policy is reproducible and honest. The quotas are simulator allocations, not measured PMC execution times. Arithmetic/data SUB counts as one decoded instruction for watchdog/slice accounting; lengths are bounded separately and its side effects commit atomically.

**Alternatives considered**: Executing the entire program as one undifferentiated loop gives incorrect priorities. A fixed promised division count fails with jump/call changes. Wall-clock-based slicing changes results with machine speed. Exact CPU emulation is outside scope.

## R4. Input images, force and pause

**Decision**: Implement shared byte memory plus level-2 input image for **X/F/M** sampled once at start of each level-2 scan; retain it across slices. Levels 1/3 use live input memory. Force overlay applies after selecting the read base, including above level-2 snapshots; force release returns to the unforced read base for that level. All memory writes still update live raw bytes; derived UI shows live raw/effective values and labels level-2 sampled values when relevant.

**Rationale**: Manual 1.4.5 pp.29–30 distinguishes synchronized level-2 X/F/M images from live inputs. Applying force above the image satisfies next-instruction force behavior. Releasing an input force during a split scan reveals that scan's held image to level 2 until next sampling, whereas the I/O panel shows current live raw input. This distinction must be visible to avoid implying a sampling violation.

**Decision**: Manual commands apply before the next instruction; a SUB is one atomic decoded instruction with its parameter lines. Pause freezes virtual time and saves the partially executed cycle. Long SUB handlers work in bounded internal chunks using temporary output; Pause/Stop can cancel a pending uncommitted SUB and preserve the pre-instruction state for Resume, never expose half a block write. Force received during preparation cancels/restarts preparation before the instruction commits. Stop abandons the current cycle and marks it partial; Reset returns to user seed values and clears forces/transients.

**Alternatives considered**: A single value array destroys the distinction between raw and forced output. Applying force only at scan boundaries violates responsiveness. Re-sampling inputs every level-2 slice violates the manual. Partial SUB writes make Pause/resume nondeterministic.

## R5. Virtual timer semantics and transient stimulus

**Decision**: Advance virtual time only when a base cycle completes. Run at real/slow/fast display pacing independent of execution semantics. Timers use virtual deadlines/ticks and the specific rounding/units documented for their instruction, including TMR preset quantization from 4.3.1 p.243. An ACT transition committed at virtual time t starts timing from t; check elapsed time on documented processing ticks/invocations, including split scans. Do not add one base period merely because ACT is first observed.

**Decision**: Retain only single-pulse controls and Run N base cycles/N completed level-2 scans/Until time. Pulse start/duration uses the 4/8 ms grid; off-grid stimulus is rejected. Do not confuse stimulus-grid rejection with the distinct timer-preset rounding rules. No user scenario files, assertions runner, debugger stepping, trace or replay UI.

**Alternatives considered**: UI timers or sleep duration must not drive simulated elapsed time. Removing every finite-run control would prevent practical deterministic acceptance of US3; retaining basic bounded runs does not restore US4.

## R6. Instruction registry and source precedence

**Decision**: Implement explicit basic-opcode aliases and functional SUB registry. Registry entry contains arities, ordered control pins, typed parameters, enabled profiles, effects, state policy, manual reference, handler and conformance cases. Parser, checker, executor, help and Ladder renderer share this metadata. No generic execute-as-NOP fallback.

**Decision (updated 2026-11-13)**: All Chapter 4 SUBs are required: 218 active handlers including all seven CNC identifiers, plus 12 documented legacy NOPs with their actual parameter lengths and warnings. No known Chapter 4 SUB is globally deferred. Registry status must still show what code actually supports until every handler and independent fixture exists. Catalog: [instruction-catalog.md](instruction-catalog.md).

**Rationale**: One metadata source prevents a block drawing with a different control order than execution. Detailed tables/examples take precedence over inconsistent headings. FBCDB/W/D uses 316/317/318; 313/314/315 belongs to TBCDB/W/D. RNGD is 220 despite a repeated RNGB typo in a summary table. These errata must become explicit fixtures.

**Alternatives considered**: Implementing only generic IEC Ladder logic would not satisfy FANUC PMC semantics. Inferring SUB names or parameter counts from naming patterns is unsafe. Treating every CNC operation as immediate success would hide handshake, data-layout and fault behavior.

## R7. Testing and storage boundaries

**Decision**: Use standard-library `unittest` discovery with table-driven `subTest` cases, golden expected states and deterministic engine tests. Qt integration checks may use bundled `PySide6.QtTest` helpers. No additional test dependency is required. Use `pyproject.toml`, setuptools build backend and `src/fls` layout; dependency versions locked when installing in implementation. Source import/export is UTF-8 text; all session data stays in memory. No project schema/database/snapshot format is introduced.

**Rationale**: Kernel semantics merit comprehensive independent expected-value tests. Reversible planning edits do not need application tests; current verification only checks artifact consistency. Tests of the future engine are specified in quickstart, not claimed to have run.

**Alternatives considered**: Pytest is viable but offers no essential capability for this initial scope. SQLite, project serialization and trace storage implement deferred US5. Qt test utilities avoid inventing a second UI automation toolchain.

## R8. HIEN full-options source and exact parser boundaries (2026-11-12)

**Decision**: Treat `HIEN.txt` as a byte-preserving `FanucDocument` containing a single executable `%@3` section, profile `%@0`, symbol/comments `%@2-C2` and message table `%@4`. Build explicit network/block AST before validation. A block schema owns exactly its continuation lines; errors recover at the next definite instruction or `Nxxxxx:` boundary. This prevents an unsupported SUB from swallowing later WRT/networks and creating false stack errors. The UI/worker load contract passes parsed profile/message context with the Ladder source.

**Evidence**: Local fixture inspection found 696 numbered networks, 121 `SUB` lines with 24 distinct IDs, 51 direct `TMR <number>` lines and 55 direct `DEC <address>` lines. DEC has a following numeric parameter line, while TMR does not. `SUB 27` has variable continuation length; signed parameter values occur. Parser now recognizes all direct TMR/DEC forms and recovers at the next instruction, but `compile_source` still returns 173 diagnostics (85 unsupported SUB, 2 CNC marked deferred in code, 86 likely cascading stack). Stack diagnostics are not independent evidence of source error. See [spec.md](spec.md) FR-049–055.

**Rationale**: Parsing by whole network/typed block provides source mapping, graph topology and reliable error recovery for both simulation and network-level export. A full-options file cannot be reduced to plain UTF-8/LF source without losing model bytes and import compatibility.

**Alternatives considered**: Split at every line and guess operand lines from indentation; this loses variable-length blocks and comments. Reparse the entire file as executable text; this interprets model/title/message sections as opcodes. Normalize all bytes on Save As; this violates FR-042.

## R9. CNC fixtures and import evidence (2026-11-12)

**Decision (HIEN-first, broadened by R10)**: DISPB/41 takes parsed `%@4` messages and current A request bits. WINDR/51 function 28 from R700 has an explicit signed coordinate fixture, single-axis and `M=-1` modes, and deterministic completion/W1. Missing fixture fails visibly. R10 extends this to all documented CNC functions. Edited full-options export is considered internally validated until the specific artifact is accepted by FANUC LADDER-III Mnemonic to Source for `0i-F PMC(MEM-B)`.

**Rationale**: The HIEN program invokes both functions; rejecting them prevents any simulation, while always returning success invents machine data. Internal byte-preservation and grammar checks are required for edited exports. Actual LADDER-III import is optional user-run validation and must never be claimed from internal checks alone.

**Alternatives considered**: NOP fallbacks and arbitrary coordinates would conceal logic errors. Requiring a physical CNC would prevent offline simulation. Automatically marking export “import-compatible” based only on byte diff would not verify LADDER-III's accepted grammar.

## R10. Full Chapter 4 and CNC simulator coverage (2026-11-13)

**Decision**: The 230 identifiers in Chapter 2.1.9/Chapter 4 form the coverage ledger: 218 active semantics, including DISPB/41, EXIN/42, PSGNL/50, WINDR/51, WINDW/52, AXCTL/53 and PSGN2/63, plus 12 legacy NOP semantics from 4.14. For CNC, use a typed deterministic fixture/response store keyed by SUB, function code and profile/option. Requests have virtual-time due points; handlers own their distinct ACT/RST/W1, memory and error rules. Enumerate every documented Chapter 5 function code for WINDR/WINDW and its buffer layout before declaring those entries complete. Keep function 28/HIEN as an early integration milestone.

**Evidence**: Local B-64513EN/01 §4.11 pp478–515 explicitly lists seven CNC SUBs. Its mnemonic tables give EXIN one four-byte-control-area address, WINDR/WINDW one control-data address each, AXCTL a DI/DO group and axis-control address with RST priority, PSGN2 one position-control address, and PSGNL control/output addresses. Chapter 5 defines window function codes and data layouts. The full list is the source of truth, not the function 28 example. [instruction-catalog.md](instruction-catalog.md) records the block matrix and page anchors.

**Rationale**: The user now requires every documented SUB, so the former five-CNC exception is removed. Offline fixtures make control logic testable without a physical CNC, while explicit pending/error results avoid fabricated machine responses. The 12 legacy NOPs are still “supported” exactly as the manual specifies, rather than being promoted to fictitious hardware functions.

**Alternatives considered**: Retain the HIEN-only CNC slice (does not meet full coverage); instant-success stubs (incorrect semantics); require a real CNC (would prevent offline simulation).

## Resolution and remaining implementation checks

All architectural choices are resolved for this plan. There are no user clarification blockers. During implementation, source transcription of per-instruction operands/pins, every CNC function-code/buffer rule, profile bounds and exact error outputs is mandatory before enabling each registry entry; this is conformance work, not permission to guess. Validate dependency installation, Windows spawn startup, large-SUB cancellation, UI latency and the full conformance suite before claiming completion. Constitution remains an unratified template and supplies no enforceable project-specific gates.

## R11. Resolve implementation blockers without changing Chapter 4 scope (2026-11-13)

**Decision**: [implementation-mandate.md](implementation-mandate.md) is the execution decision record. The local manual's §2.1.3 p51 says the 40KB nonvolatile data-table expansion option affects whether D10000+ survives power-off for Memory-C/D; it does not redefine the runtime address ranges in §2.1.6 pp54–55. Separate this option from optional instruction availability. For source/destination overlap or other behavior explicitly described by the manual as not guaranteed, reject that input with a cited diagnostic and atomic no-write behavior rather than choosing an arbitrary result. Existing Chapter 4 detail-table errata are resolved in [instruction-catalog.md](instruction-catalog.md). Full coverage remains 218 active IDs, 12 documented NOPs and the 123 base WINDR/WINDW codes plus applicable path variants.

**Evidence and rationale**: These are directly actionable choices from the local manual, and they remove the previously stated profile/option ambiguity. Missing controller-only data is supplied by explicit, typed deterministic fixtures. External LADDER-III import is optional user-run validation for edited files, not a prerequisite to implementing the simulator or completing repository tasks. No further user scope decision is needed to start or continue SUB work.
