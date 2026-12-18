# Edited full-options Save As validation

Status: **internal byte-preservation verified** (2026-11-14). Actual import into
FANUC LADDER-III has not been run and is optional user validation; no claim of
external import verification is made.

The source fixture `HIEN.txt` was not modified during this validation. (It was
intentionally revised later, on 2026-12-08, for the saw-head retrofit; the
byte-preservation results below describe the earlier fixture.) Three edited full-options files
were generated under `tmp/`, reloaded, compiled using their embedded profile and
message context, and compared with the original through `FanucDocument`:

| Edit | Artifact | Changed network | SHA-256 | Internal result |
|---|---|---|---|---|
| Contact opcode `OR.NOT` to `AND.NOT` | `tmp/hien-t123-contact.txt` | N00003 | `96d7a4d8f12694f7c6faafca1e1d2fa3cfd3a582a89a7604327b71112f3d152b` | Compile valid; only N00003 changed |
| Add parallel branch with `RD.STK`, `AND`, `OR.STK` | `tmp/hien-t123-branch.txt` | N00010 | `8e26356b38767460b0f92f6686365b945b33b3ca4ee120650ffb4fc9b7f7adcf` | Compile valid; only N00010 changed |
| Change WINDR control operand `R700` to `R702` | `tmp/hien-t123-block.txt` | N00141 | `0baddf25543740626d549eac20de20f25ddfbbf4b98279d1b076729d6a320884` | Compile valid; only N00141 changed |

For all three artifacts, raw bytes before `%@3` and after `%@3` match the source,
including profile/model, symbols/comments, messages, I/O/unknown sections,
encoding and trailing Control-Z. No-edit serialization of each artifact is
byte-identical. `tests/unit/test_hien_roundtrip.py` covers exact byte retention
for untouched networks and edits; `tests/integration/test_hien_export.py` covers
protected sections and invalid-export rejection.

The hashes identify the prepared artifacts. Import acceptance, if the user
chooses to perform it, should compare FANUC's resulting topology and operands.
