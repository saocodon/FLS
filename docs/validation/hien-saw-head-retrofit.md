# HIEN.txt saw-head retrofit (2026-12-08)

The No.1 tool magazine hardware in `HIEN.txt` was reassigned to a two-position
saw head. This is a ladder/text change only; it has not been imported into
FANUC LADDER-III or tested on a machine.

Fixture SHA-256:
`377A4A1C087B13471EE0B638ECAA1008CE01494D478A1E6AD3B54756BA1DE8BA`

## Signal map

| Function | Address | Symbol / comment |
|---|---|---|
| Saw 0 deg command | R30.0 | `M26F` / `SAW 0` |
| Saw 90 deg command | R30.1 | `M27F` / `SAW 90` |
| Saw 0 deg mode latch | R30.2 | `SAW0C` / `SAW 0 MODE` |
| Saw 90 deg mode latch | R30.3 | `SAW90C` / `SAW 90 MODE` |
| Saw index done | R30.4 | `SAWDONE` / `SAW INDEX DONE` |
| Saw rotate to 90 (ON = 90, OFF = 0) | Y5.2 | `SAW90` / `SAW 90` |
| Saw rotation unlock | Y5.0 | `UNLOCK-R` / `SAW UNLOCK ROT` |
| Saw head up output / sensor | Y2.3 / X5.1 | `H1UP.M` / `SAWUP.S` |
| Saw head down output / sensor | Y2.4 / X5.0 | `H1DW.M` / `SAWDN.S` |
| Saw lock at 0 deg sensor | X5.4 | `SAWLK0.S` / `SAW LOCK 0 SENSOR` |
| Saw lock at 90 deg sensor | X5.5 | `SAWLK90.S` / `SAW LOCK 90 SENSOR` |
| Saw 0 deg position sensor | X6.0 | `SAW0.S` / `SAW 0 SENSOR` |
| Saw 90 deg position sensor | X6.1 | `SAW90.S` / `SAW 90 SENSOR` |

## Sequence

1. `M26` or `M27` forces the 1st head up (`K10.0` cleared, `Y2.3` on) and waits
   for `X5.1`.
2. The corresponding mode latch (`R30.2` for 0 deg, `R30.3` for 90 deg) is set.
   The two modes are mutually exclusive.
3. `Y5.0` unlocks the rotation pin; `Y5.2` is OFF for 0 deg and ON for 90 deg.
   Rotation is only permitted while the head is up.
4. At the target position the relevant position sensor (`X6.0` / `X6.1`) and
   lock sensor (`X5.4` / `X5.5`) confirm completion and allow the M-function
   finish.
5. The mode latch holds `Y5.2` while the head goes down for machining, so a
   90 deg setting is not lost during the cut.

## Networks changed

- `N00209`: the M-code zero comparison now reads `R0` (the BCD M code produced
  by `N00212`/`DCNV`) instead of the binary `F10` signal. This avoids a BCD
  `COMP` on a binary M code and lets `DEC 2611` see BCD `26` in `R0`, so
  W1/`R30.0` sets for M26.
- `N00231`-`N00233`: saw mode latches and index-done state.
- `N00314`: forces the 1st head up while `M26`/`M27` is active.
- `N00316`, `N00319`, `N00611`, `N00612`: head up/down sensor references.
- `N00504`: `M26`/`M27` finish conditions use the new position/lock sensors.
- `N00551`: `Y5.2` is driven by the saw 90 deg mode (level 2).
- `N00552`: `Y5.0` is the saw unlock output (level 2).
- `N00587`, `N00594`: the same output logic also exists in level 3. This is
  redundant when level 3 runs and is harmless when it does not.
- The saw bits were moved from `R25`/`R26` to `R30` because the MAG1AD value is
  written as four bytes at `R24`-`R27` by the `ADDB` at `N00565`, which would
  otherwise clear the saw latches every scan.
- `N00598`, `N00606`: MAG1 alarm timers are inhibited while a saw mode is
  active, preventing false magazine alarms during saw indexing.
- `N00613`-`N00616`: timer comments follow the reassigned sensors.

## Verification

- `FanucDocument` parses the file with 696 networks and 2,199 symbols.
- `compile_source` reports no diagnostics.
- Protected sections `0`, `1`, `4` and `5` and the trailing Control-Z are
  byte-identical to the pre-edit file.
- Full unittest discovery: 601 tests, 599 passed, 2 skipped.
