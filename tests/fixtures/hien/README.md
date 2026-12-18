# HIEN.txt fixture

This directory contains metadata and later independent expected values for the original full-options export at the repository root. The source file is treated as read-only; tests must never rewrite it.

`manifest.json` records its SHA-256 and structural inventory. If the root fixture changes, review the diff and update the manifest only after confirming that the machine/profile and all section/network/instruction counts are intentional.

The upcoming `expected.json` must contain expected values derived from the FANUC manual and explicit initial inputs/fixture coordinates. Do not derive expected values from the simulator handlers.
