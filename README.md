# FANUC PMC Ladder Simulator

Desktop simulator project for the FANUC PMC mnemonic language documented in the [local programming manual](docs/b-64513en-01-fanuc-pmc-programming_compress.pdf). The required scope is all 230 Chapter 4 SUB identifiers: 218 active instructions, including seven CNC SUBs with deterministic simulated responses, plus 12 documented compatibility NOPs. The implementation includes mnemonic validation, a live Ladder view, raw/effective force overlays, virtual 4/8 ms input sampling, finite and continuous scans, timer/counter/arithmetic/table/bit-operation families, and parsed `HIEN.txt` full-options context.

All 218 active Chapter 4 SUBs have schemas, handlers and independent fixture coverage; the other 12 documented IDs are compatibility NOPs. All 123 WINDR/WINDW function codes have runtime and conformance coverage. The full test suite passes. Some end-to-end UI and broad performance acceptance checks remain open; see [`chapter4-acceptance.md`](docs/validation/chapter4-acceptance.md) and the [HIEN acceptance record](docs/validation/hien-acceptance.md) for details.

## Run on Windows

Use the existing CPython 3.13 environment. Prepare the pinned dependencies from PyPI or a wheelhouse:

```powershell
uv pip install --python .venv/Scripts/python.exe -r requirements.lock
uv pip install --python .venv/Scripts/python.exe --no-deps --no-build-isolation -e .
.venv/Scripts/python.exe -m fls
```

For an offline wheelhouse, add `--no-index --find-links <wheelhouse>` to both `uv pip install` commands. Run the app from the repository root; its engine runs in a spawned worker process.

## Build a portable Windows app

The portable build bundles Python, PySide6/Qt, the programming manual PDF, and the 300-network demo. On a build machine with Python 3.13 and network access, install the pinned build tool and run:

```powershell
uv pip install --python .venv/Scripts/python.exe -r requirements.lock
uv pip install --python .venv/Scripts/python.exe -r requirements-packaging.lock
uv pip install --python .venv/Scripts/python.exe --no-deps --no-build-isolation -e .
./scripts/build_portable.ps1
```

Copy the complete `dist/portable/FLS` folder to the target Windows machine and run `FLS.exe`; Python does not need to be installed there. The folder is about 130 MB and must stay intact. `FLS.exe --large-demo` opens the bundled large demo.

## Demo the Ladder view

```powershell
.venv/Scripts/python.exe -m fls --demo
```

The demo loads a small parallel-branch mnemonic, starts scanning, changes the energized input path, then briefly forces and releases the output. Right-click a contact or coil to open its force menu.

For a 300-network demo with direct OR, `RD.STK`/`OR.STK` branches, interlocks, fixed on/off-delay timer blocks (`SUB 24`/`SUB 77`), and the `SUB 1` / `SUB 2` / `SUB 64` program terminators:

```powershell
.venv/Scripts/python.exe -m fls --large-demo
.venv/Scripts/python.exe scripts/generate_large_logic_demo.py  # regenerate the checked-in example
.venv/Scripts/python.exe scripts/benchmark_large_ladder.py
```

The demo source is [`examples/large-logic-300.mnemonic`](examples/large-logic-300.mnemonic). Timer input lines contain the parameter values without a literal `(PRM)` prefix, as in the project's mnemonic contract.

## FANUC LADDER-III full-options files

Open a full-options text file with **Mở…**. The editor shows its `%@3` ladder section and retains the original bytes of the other sections. Saving an unchanged file asks for a new path and preserves every byte. The label selector can show symbol/comment metadata from `%@2-C2` for supported, loaded ladder programs; hover over an element for its full table comment.

`HIEN.txt` can be opened, compiled, rendered, simulated with explicit CNC fixtures, and saved unchanged. Network-level graph editing/export preserves protected metadata and has internal byte-diff and compilation tests. No edited artifact has been import-verified in FANUC LADDER-III. Unsupported input is reported through diagnostics; unknown SUBs are not silently treated as NOPs.

When you press **Nạp mạch** on a program that uses CNC operations, the app opens the CNC fixture editor if the needed fixture options are missing. For HIEN, `display` supplies simulated display-message support for SUB 41/DISPB, and `window` supplies simulated CNC window data for SUB 51/WINDR. The default fixture includes WINDR/0's 14-byte system identity (`SIMULATED-0i-F`), so HIEN can run even before memory seeds are set. Apply a fixture to continue loading. These are offline simulated values; the app does not connect to a CNC machine. Continuous **Simulate** keeps scanning until you press **Pause** or **Stop**.

## Legacy PMC models (manual B-61863E/14)

A full-options file whose `%@0` profile names a legacy PMC model (for example `PMC-RA1`) opens with a compatibility profile: Memory-A address ranges plus machine-managed I/O (`X/Y1000..1127`), no Extended PMC Ladder Instructions (SUB 221–345), and `END1`/`END2` terminators without requiring `SUB 64`. `NUMEB` (SUB 40) accepts the unsigned constants produced by FANUC LADDER-III (for example `128` for one byte) as well as negative two's-complement values. Legacy CNC window writes that have no matching fixture response are acknowledged deterministically for simulation and appear in the CNC results list. `DAINICHI-2.TXT` (PMC-RA1) compiles and runs with the default CNC fixture.

For separate scan, input sampling, state-update and scroll/paint diagnostics at 100/300/1,000 rungs:

```powershell
.venv/Scripts/python.exe scripts/profile_ladder.py
```

Results default to `tmp/performance-review.json`. These offscreen measurements exclude monitor presentation and IPC; see the [performance review and proposed requirements](specs/001-ladder-mnemonic-simulator/performance-review.md).

## Verify the current implementation

```powershell
$env:PYTHONPATH = 'src'
.venv/Scripts/python.exe -m unittest discover -s tests -v
.venv/Scripts/python.exe -m compileall -q src tests
```

The source contract, target scope, and deferred US4/US5 stories are tracked in [`specs/001-ladder-mnemonic-simulator/`](specs/001-ladder-mnemonic-simulator/). Chapter 5 window-code inventory is in [`cnc-function-codes.md`](specs/001-ladder-mnemonic-simulator/cnc-function-codes.md); current acceptance limits are listed in [`chapter4-acceptance.md`](docs/validation/chapter4-acceptance.md).
