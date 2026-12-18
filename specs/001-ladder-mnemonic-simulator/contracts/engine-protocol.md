# Engine command and observation contract v1

Internal IPC interface between the desktop UI and one simulator child process; no HTTP service, arbitrary remote execution, debugger or persistence interface. Types are picklable dataclasses/enums, validated at the worker boundary. Do not deserialize arbitrary user-supplied pickles; IPC is only between processes created by the application.

## Transport and sequencing

- Explicit Windows `spawn`, guarded module entry. Engine/domain/compiler modules cannot import Qt. UI sends commands via a nonblocking command Queue and polls result queues through a Qt timer (16 ms, bounded processing per tick).
- Every request: `protocol_version=1`, `command_id`, `expected_session_revision`, `kind`, typed `payload`. command_id monotonically increases within worker lifetime. Duplicate IDs return the prior acknowledgement without executing again; stale revisions reject without mutation.
- Maximum 32 outstanding user commands; controls show busy/error instead of silently dropping input if capacity is reached. Command queue capacity 64, reliable acknowledgement queue capacity 128; keep at most one terminal acknowledgement per outstanding command. Unsolicited fatal/worker lifecycle events have reserved capacity and are not emitted repeatedly. Replaceable state updates use a separate latest-frame queue capacity 2.
- `Ack`: command ID, accepted/rejected/cancelled, Vietnamese diagnostic if applicable, applied session revision, virtual timestamp, cycle/scan ID and next-instruction boundary. Rejected commands never partly mutate state. UI clears “pending” only after Ack.
- Validate checks before acknowledgment; Run acknowledges start immediately after state transition, with completion reason later supplied by current view state. Force Ack refers to its actual application, not enqueue time.
- Coalesce view frames only; never drop command Acks/errors. Commands are drained before each instruction. Multiple pending operations are ordered by categories at the same boundary: ordinary input edits/pulse transitions, force/release, input sampling, execution. Preserve submission order within a category, and report actual applied order in Ack sequence fields.
- Snapshot revisions prevent stale observations from overwriting a new load/reset. No UI waits for worker `.join()`, queue reads or full event-loop processing on the GUI thread. On shutdown request graceful exit; after a finite timeout use process termination and report worker loss. This does not imply state recovery/snapshot support.

## Commands

| Kind | Payload | Legal state and result |
| --- | --- | --- |
| Validate | Ladder source + source/document revision + profile from `%@0` or explicit simple-source config + message context `%@4` | Any UI state; compiles a candidate without active-state mutation, returns diagnostics and graph preview identified as unexecuted; full-options non-Ladder sections are never parsed as instructions |
| Load | validated candidate/program identity + document/profile/message identity + seeds + optional coordinate fixture | Stopped only; revalidate all identities, initialize new session atomically, clear force/pulse/time, return new revisions; failed load retains prior session |
| Run | continuous, positive base-cycle count, positive level2-scan count, or aligned until-time; pacing | Stopped or Paused, loaded and not fault-latched; count completed units from current context; auto-Pause on limit |
| Pause | none | Running → Paused at next safe boundary; if already Paused/Stopped idempotent acknowledgment |
| Stop | none | Running/Paused → Stopped; discard pending instruction, retain committed memory/time/forces, abandon partial scan and clear control contexts for next run; cancel pulses and restore active pulse-owned OFF baselines |
| Reset | none | Any loaded state → Stopped; seed memory and preset settings restored, force/pulse/time/site/context state cleared, fault cleared |
| SetPacing | real/slow/fast + positive factor | Changes wall-clock pacing only; no virtual time mutation |
| ConfigureSession | selected profile, base period, budgets, option | Stopped only before a fresh load/reset; require transactional revalidation and reinitialization, never reinterpret existing bytes silently |
| ConfigureSeeds | byte patches + timer/counter settings | Stopped only; validate fully, update initial values; user may apply through Reset; no project serialization |
| ConfigureCncFixture | function-28 axis list/signed coordinates + revision/provenance | Stopped only before Load/Reset; reject invalid axis/length/function, never synthesize coordinates; affects WINDR/51 only |
| WriteMemory | address + width + entered type/value | Stopped/Paused/Running, within manual-edit permissions; apply before next instruction or now if Stopped; raw write once, no persistent force |
| SetInput | eligible input bit + 0/1 | Same boundary rules; reject active pulse ownership conflict |
| PressInput/ReleaseInput | eligible bit + press token | Momentary input with explicit release; focus loss releases owned press tokens so inputs do not remain stuck |
| SchedulePulse | eligible bit + aligned start cycle/time + positive duration | Start not earlier than next available cycle boundary; if Stopped at time0 can target cycle0. Reject overlaps; ON interval half-open, reset/stop cancellation explicit |
| SetForce | bit + 0/1 | Eligible signal domain, protected region checks; replaces existing force for same bit; next instruction sees overlay |
| ReleaseForce | bit | Remove one overlay; no-op if absent, never restore stale raw value |
| ReleaseAllForces | none | Atomically remove all overlays without resetting other runtime state |
| Observe | selected visible ranges/elements | Validated bounded subscription (200 visible memory/I/O rows for performance target); no arbitrary expression/watch execution |
| Shutdown | none | Stop accepting work, release process resources, terminate child gracefully |

No StepInstruction/StepRung/StepInto/Breakpoint/SaveProject/RestoreSnapshot/RunScenario or generic CNCResponse messages exist. The bounded local ConfigureCncFixture supports only the active WINDR/51 function 28. Run N scans is an execution limit, not a debugger operation.

## State/fault rules

States follow [data-model.md](../data-model.md). A fault latch is independent of displayed state: Stop from Faulted may enter Stopped to permit corrected reload, but Run remains blocked until Reset or a successful Load clears the latch. Source edits never change the loaded program. Pause/Stop received during long SUB preparation discard uncommitted work at a chunk checkpoint; Resume re-executes that instruction from its unchanged pre-state. Force received during preparation discards and restarts preparation after applying the force. No command can observe a half-written block.

## Scheduler and virtual timestamps

Policy `deterministic-work-v1`: process boundary inputs and force; sample level2 X/F/M only if starting a new level2 scan; execute level1; execute a level2 instruction quota (default10,000); if END2 reached, count completed scan and allow optional level3 budget (default1,000); complete base cycle and increase virtual time by period. Level2 image remains until END2/new scan; level contexts do not share transient logic/call state incorrectly. Do not start a second level2 scan in the same base cycle after END2.

The instruction timestamp is the **start time of its base cycle**. Observations include `virtual_time_ms` (next base-cycle start after completed cycles) and `last_execution_time_ms`, plus whether a cycle is partial. Example: ACT first processed at t=0, TMRB24ms is still OFF at invocation t=16 and ON at invocation t=24; after completing that t=24 cycle the clock reads32ms with last-execution24ms. “Until24ms” pauses after completing cycles t=0/8/16 and does not imply the instruction at t=24 has run. This rule avoids an off-by-one timer claim.

For Run N level2 scans, honor completion of the current partial scan as the first completed unit, then finish that base cycle including eligible level3 work before auto-Pause. Run N base cycles similarly includes any current partial cycle. Until-time is a future aligned completion boundary. Watchdog or Stop takes precedence over a run limit. During Pause virtual time is frozen; wall-clock pacing is not part of semantics.

Level2 quota counts decoded instructions, not physical CPU time. Watchdog aggregates instructions across all levels in one base cycle. Long handlers also have validated maximum ranges, bounded preparation checkpoints and a cancellation budget. Dynamic calls/jumps can change actual number of level2 slices, shown in status rather than promised fixed.

## Observation frame

Latest frame contains program/session revisions, state and reason, fault latch, current/last execution time, completed cycles/scans/actual slice count, partial-cycle flag, visible byte raw/live-effective/sampled-effective values, active forces, timer/counter current state, latest writer per visible address and graph marks (energized/false/skipped/not-yet-executed). Graph marks have last-execution cycle/scan identity so stale values are not shown as current.

Default emit cap20Hz and immediate state/Ack wakeups; UI may merge frames, engine does not skip instructions for drawing. Timer/counter display and latest-writer facts are current-state inspection; no historical trace retention/export or debugger stack display is introduced.

For a full-options program, program identity includes Ladder digest plus profile ID/version and immutable message-table digest. The observation also carries pending/completed/error request state for all seven CNC SUBs, DISPB message IDs/content, window function/completion/data length/W1, axis/path position and source-linked marks for rendered SUB blocks; every CNC value is labelled simulated. Fixture revision changes affect only subsequent evaluations and cannot rewrite prior raw document bytes. If a required fixture is absent, produce a stable pending/fault state per instruction and do not acknowledge fabricated success. The fixture command/ack contains revision, SUB/function key, payload, due virtual cycle and response/error provenance; reject stale revisions and malformed lengths atomically.

## Error classes

- Compile: syntax, invalid parameter/range, profile/option, structural/stack/call target errors, unknown SUB or function code not documented for the selected controller. Parser errors report network/SUB/span and suppress structural cascades when a block was skipped.
- Command: stale session, invalid state, invalid address/type, protected write/force, off-grid pulse, queue busy.
- Runtime: documented instruction domain violation, undefined-by-manual case, watchdog, call/stack bound.
- Infrastructure: worker startup/import/exit, protocol mismatch. UI must not relabel a crashed worker as successful Stop.

All include a stable code and Vietnamese message; source-caused errors include instruction span and printed manual reference. Recovery actions are explicit, not automatic source substitution.
