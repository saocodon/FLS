# Data model

**Scope**: US1/2/3/6/7/8 and all 230 Chapter 4 SUB identifiers (218 active, 12 legacy NOP), including all seven CNC SUBs. Source documents may be raw FANUC full-options bytes; runtime objects remain in memory. No project, scenario, breakpoint, trace or snapshot entities.

## Ownership and identities

UI owns the editable SourceDocument and view selection. A compiler result is immutable. Worker exclusively owns RuntimeSession, memory, forces, pulse events, timer/counter state and scheduling. All commands carry monotonically increasing command IDs; program/session revisions reject stale UI mutations. Instruction and graph IDs are stable only within one compiled program. Address identity is `(area, byte_offset, optional_bit)` after case/leading-zero normalization, never the display string.

## Entities and relationships

| Entity | Fields / representation | Invariants and relationships |
| --- | --- | --- |
| SourceDocument | Editable Ladder text, optional path, edit revision, dirty flag, optional `FanucDocument` identity | Full-options editor exposes only `%@3`; simple source stays UTF-8. Invalid draft does not replace a loaded runtime |
| FanucDocument | Original bytes, detected/declared codec, ordered section spans, original Ladder bytes/text, terminator/trailing bytes, original path/hash | Full-options markers `%@A/%@0/%@1/%@2-C2/%@3/%@4/%@5/%@E` recognized; unknown sections retained verbatim. Detection uncertainty is surfaced; byte-preserving unchanged Save As is mandatory |
| Section | Name, header/content/closing byte spans, raw bytes, known/unknown classification | A single editable `%@3` section; all other spans read-only in Ladder editing. Marker-like text inside message/comment remains content when not a valid control line |
| NetworkSource | Number, source/byte span, raw lines and newline style, instructions/blocks, net comment, edit revision | `N00001`–`N00696` in HIEN; unchanged networks serialize from original raw bytes, edited networks receive canonical FANUC numbering |
| SymbolMetadata | Canonical address, table symbol and `$1/$2` comments, inline symbol/quoted comment, source spans, conflict flags | Keep both sources on conflict; no metadata affects execution or is silently rewritten into `%@2-C2` |
| MessageTable | Parsed `%@4` A-address → message code/type/text plus raw source span | Runtime reads immutable mapping for DISPB; source section remains unchanged by Ladder edits |
| EditTransaction | Affected network IDs, before/after AST/text, source revision, validation result, undo/redo identity | Apply only after topology/schema validation; two-way source/graph mapping; invalid edit cannot become exportable state |
| ExportCandidate | New destination, original hash, changed-network IDs, generated Ladder spans, byte diff, internal-validation status, external-import evidence | Save As never overwrites original; untouched sections and networks byte-equal; “import verified” only after actual FANUC LADDER-III conversion |
| SourceSpan | 1-based line/column start/end, source revision | SUB span includes all operand lines; graph nodes and diagnostics refer to spans |
| Diagnostic | code, severity, Vietnamese message, span, manual section/printed page, optional remediation | Missing CNC option/profile/fixture has an explicit cause; errors block load, warnings do not; source/worker faults distinguished |
| InstructionDefinition | canonical name, SUB or basic opcode, aliases, scope class, ordered control pins, typed operand schema, profile predicate, effects, state policy, manual refs, handler key, fixture IDs | Unique numeric SUB; basic aliases cannot collide within basic namespace. All 218 active entries complete before enabling; 12 legacy NOPs know source arity and have no write effects |
| CompiledProgram | program ID/hash, source revision, instructions, network map, level entry/exit map, subprogram map, labels scoped by block, graph, definition/profile-policy versions, document context ID | Immutable; all 696 HIEN networks retained, all targets resolved, all structural boundaries checked. END and subprogram placement follows manual, not textual fall-through guesses |
| DecodedInstruction | ID, definition key, normalized operands, control pin binding, span, rung IDs, resolved control-flow targets | One SUB plus all operand lines is one atomic decoded instruction; no PC points into operands |
| LadderGraph | graph revision/program ID, nodes, edges, networks, source map, layout coordinates | Node types contact/negated/edge/coil/function/branch/control. Shared branches preserved; multiple coils do not imply independent evaluation |
| PMCProfile | ID/version, ordinary PMC memory A/B/C/D or `0i-F PMC(MEM-B)` from `%@0`, extended option, area descriptors, timer/counter limits, protected/work regions, result-register locator | Source-audited chapter2 limits; no DCS/real CNC. Simple source defaults Memory-D/extended on; full-options source uses its own parsed profile. Do not alias R9000 and Z blindly |
| AreaDescriptor | area symbol, valid byte intervals, semantic access capabilities, external-input ownership, sampling policy, protected intervals | Holes invalid; validate full range for multibyte operations. Internal instruction writes and manual writes have different permissions |
| SimulationConfig | profile ID, base period 4 or 8 ms, level2 instruction quota, level3 enabled/budget, watchdog count, policy version, pacing | Defaults 8 ms, quota 10,000, level3 absent/off or enabled explicitly for program containing it, budget 1,000 when enabled, watchdog 100,000; values positive and checked before load/reset |
| InitialMemory | raw byte seed patches plus timer/counter settings/work allocations | Overlapping declarations either consistently merge or error; no silent last-wins ambiguity. Edited only while Stopped; Reset uses latest accepted seeds |
| MemoryStore | bytearray per area, protected/result register views, memory revision | All views share bytes. Little-endian multibyte access; bù hai signed interpretation; BCD validates each nibble. Per-instruction writes commit in sequence |
| InputImage | scan ID, sampled X/F/M bytes, sample virtual time | Created once at start of level2 scan, held across slices; level1/3 read live. Other areas remain live unless manual explicitly requires another behavior |
| ForceEntry | bit address, 0/1 forced value, applied command ID, cycle/instruction boundary, active flag | One active entry per bit; valid/protected checks before application. Force overrides reads without replacing raw memory; no force of ST/PC/system flags or reserved work regions |
| Pulse | ID, allowed input bit, start cycle, positive duration cycles, on/off values, status pending/active/completed/cancelled | Events use base-cycle grid. Half-open ON interval `[start,start+duration)`. Reject overlap on the same input bit; temporary press events and pulses use a defined single input owner |
| RuntimeSession | session revision, state, reason, fault latch, program/profile IDs, scheduler context, memory/input image, force map, per-site states, pending commands/pulses, current/last completed cycle, partial flag | Worker-only mutable state; one program active. Runtime values not serialized. Initial state Stopped |
| ExecutionContext | level, current decoded PC, ST0–ST8, logical depth bookkeeping, call frames, COM/JMP/case scopes | Preserve independent suspended level contexts across scheduling; bounds derive from manual/profile. No debugger UI is implied by internal stacks |
| CallFrame | caller scope/return PC, saved context required by manual | Enforce legal depth and cross-level calling rules; label resolution does not leak across subprogram scopes |
| InstructionSiteState | instruction ID plus subprogram instance semantics, prior contact value/initialization flag, per-instruction pending state | Edge history is not global per-address. Skip leaves state according to documented instruction behavior. CALL repeat cases have conformance fixtures |
| TimerCounterState | kind/ID, preset, current value, units/timebase, work region, last processed tick/edge, ACT/RST state, completion | Separate configured seed from transient runtime. Shared timer numbers checked for illegal reuse. W1/result memory written only according to handler semantics |
| CncFixture | SUB/function-code key, profile/option, external input payload, window read/write data, axis/path position (including an optional signed 32-bit coordinate vector per supported path), per-parameter 1/2/4-byte widths, serial spindle count, fine-torque target-axis list (parameters 6360..6363), sample-preservation setting, compensation-point count, tool-offset system/count, response delay/completion/error, provenance, completeness/revision | Covers all seven 4.11 SUBs and Chapter 5 functions; validates widths/address ranges, time grid and option before execution. PSGN2 selects the configured path in extended format; PSGNL is single-path only. WINDR function 28 reads deterministic signed 4-byte coordinates; WINDR/13 and WINDW/14 require an explicit tool-offset count and controller family; WINDR/17 and /154 require a configured CNC parameter width for successful reads; WINDR/226 and /232 require explicit fine-torque target axes; WINDR/413 and WINDW/414 require a compensation-point count; no CNC hardware connection |
| CncRequest | instruction/site ID, SUB/function key, fixture revision, exact request bytes, path/group route, submitted/due virtual cycle, provenance | Pending request tokens are typed, revision-bound and unique per instruction site; RST/ACT/Stop or fixture replacement cancels a pending token before any result bytes commit |
| CncResponse | request key, due virtual cycle, completion/error code, data length/attribute, output bytes, W1/result, simulated provenance | Atomic commit at documented completion boundary; invalid/missing response cannot become success; all seven SUBs share transport but retain their distinct semantics |
| SimulatedMessageState | A-request snapshot, message IDs/content from MessageTable, ACT, displayed status, last-update revision | DISPB/41 derives state from `%@4` and A bits; result is explicitly labelled simulated CNC display |
| PendingInstruction | instruction ID, captured read revision, preparation cursor, temporary results, budget spent | Never expose partial writes. Pause/Stop/force may discard preparation; Resume retries from original instruction without duplicating side effects. Large writes validate full ranges before preparation |
| ObservationFrame | program/session/memory revisions, cycle/scan/time, state/reason, visible raw/live-effective values, level2 sampled values where relevant, active forces, timer/counter current values, graph execution marks, last-writer facts | Replaceable latest-state view, not a history log. Labels distinguish live inputs from sampled reads. Stale frames discarded by revision |
| RunLimit | kind continuous/base_cycles/level2_scans/until_time, positive target, starting completion counters | Counts completed units; when reached Pause at required completion boundary. until_time aligns with base grid and is not earlier than current virtual time |

## Memory reads and force precedence

1. Resolve/validate address and requested width before access; internal handlers use the same byte store and an explicit access purpose.
2. Select raw live bytes for ordinary reads, or retained X/F/M image for level2 input reads.
3. Apply force mask for eligible signal bits to the selected bytes. Protected internal state accesses cannot be forced.
4. Interpret width/signedness/BCD as defined by the instruction, not by UI number formatting.
5. Writes update raw bytes atomically and preserve unrelated bits for bit writes. Overlay remains separate. UI displays raw and live-effective values; if an instruction read a held input image, show sampled-effective values distinctly.

Release exposes the appropriate unforced base: live raw for output/live reads, held input image for a level2 read until next scan. This does not restore an old output value or mutate input images. Hardware-specific I/O transfers beyond documented sampling are not emulated.

## Session transitions

| From | Command/event | To | Effect |
| --- | --- | --- | --- |
| Stopped | Validate | Stopped | Diagnostics only, no runtime replacement |
| Stopped | Load valid source/config | Stopped | Transactionally replace program, initialize from seeds, clear forces/transients/time; increment session revision |
| Stopped | Run with loaded program | Running | Start next cycle at current retained memory; first load/reset starts time 0 |
| Running | Pause or run limit reached | Paused | Freeze at next safe instruction/required completion boundary, keep partial cycle/context |
| Paused | Resume/Run | Running | Continue saved cycle/context; fresh run limit replaces old one |
| Running/Paused/Faulted | Stop | Stopped | Abandon unfinished cycle, preserve committed raw memory/time/forces, clear execution stacks/pending preparation, point next run to level1 then next level2 scan; discard partial input image, mark cycle partial; if fault-latched retain that latch and keep Run blocked |
| Any loaded state | Reset | Stopped | Restore seeds, time/counters 0, no force/pulse/runtime site state; program remains loaded |
| Running | Watchdog/semantics error | Faulted | Preserve committed state, record source cause, discard uncommitted instruction; no clock advance for failed cycle |
| Faulted | Run | Faulted | Reject with recovery hint |
| Faulted or fault-latched Stopped | Reset; or Stop then successful Load | Stopped | Clear fault, initialize session; source correction is not applied implicitly |
| Any | Worker lost | UI disconnected/fault banner | Disable mutations/Run; offer restart worker and reload source, no claim of state recovery |

Force survives Stop so the user can inspect and restart under the same applied forces; Reset/reload clears it. Pulse reset cancels all events. Stop cancels active/pending pulses, restores OFF baseline for active pulse-owned external inputs before retaining final input memory, and reports cancellation. This is a simulator policy, not persistent power-cycle emulation.

## Validation and numerical rules

- Byte offsets nonnegative, bit 0–7, widths and lengths fit wholly inside a valid area interval; calculations cannot wrap address arithmetic.
- User-entered numbers must fit requested display type. Instruction overflow/wrapping/flags are defined separately per opcode by the source.
- Result-register updates are shared in execution order; a later SUB can overwrite flags that the user has not yet consumed.
- Timer preset units and quantization are instruction metadata; pulse-grid validation is separate.
- Instruction-work quota is a reproducible scheduler policy, not a claimed CPU execution cost; chunk preparation does not add virtual time or repeat side effects.
- No external connection, persistence migration or snapshot ID is required. A local deterministic `CncFixture` is required for WINDR/51; it is session data, not a network service.

## Full-options load and export invariants

1. Open retains every raw section byte; parse `%@3` into NetworkSource records and `%@2-C2`/`%@4` into immutable metadata. The compiler receives Ladder text plus profile/message context; only the Ladder participates in instruction parsing.
2. A numeric SUB and its typed continuation lines form one DecodedInstruction; direct `TMR <number>` has no continuation, direct `DEC <address>` has its documented continuation. SourceSpan includes all consumed lines and line-number prefixes/comments remain available for display/export.
3. Parser recovery never advances past the next definite instruction/network boundary. Structural validation is deferred if an incomplete network would produce misleading stack/END errors.
4. Successful Load atomically changes program, profile, message mapping and fixture revision. Failed Load retains old session and editable full-options document; UI labels both identities clearly.
5. Serialize changed networks only; unchanged document Save As is byte-identical, including Control-Z. Save As with edits requires internal validation and reports external-import verification separately.

