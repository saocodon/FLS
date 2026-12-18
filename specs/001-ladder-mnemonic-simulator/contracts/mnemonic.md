# Mnemonic and FANUC full-options contract v2

This is the public source and Save As interface for US1/US3/US7/US8. Numeric `SUB <id>` is the standard functional encoding; `HIEN.txt` also uses direct `TMR <number>` and `DEC <address>` forms mapped to SUB 3/4 semantics. Do not add IEC aliases or silently synthesize END markers.

## File and lexical rules

- Simple source: UTF-8, optional UTF-8 BOM, LF or CRLF accepted; new simple-source export UTF-8/LF. Full-options: retain raw bytes/section order/newlines/encoding decision/Control-Z; unchanged Save As byte-identical and edited Save As rewrites changed `%@3` networks only. Display line/column positions are 1-based in original Ladder section.
- Case-insensitive opcodes/area names, leading address zeros normalized. Spaces/tabs separate tokens; blank lines ignored.
- `;` starts a mnemonic comment; `;(symbol)`, `"quoted comment"` and `;[network comment]` are metadata, never operands. Escaped quotes and marker-like text inside message/comment fields do not start sections. Source byte/line limits must be explicit and diagnostic, not truncated text.
- `Nxxxxx:` may prefix the first instruction of a network. One basic instruction, SUB header, direct TMR/DEC or typed operand occurs per executable line. Printed manual step numbers, `(PRM)` and page/table headings are not input syntax.

```ebnf
source       = { blank | comment | network_prefix?, ( basic_line | sub_block | direct_timer | direct_decode ) } ;
network_prefix = 'N', five_decimal_digits, ':' ;
basic_line   = bit_op, whitespace, bit_address, endline
             | stack_op, endline ;
sub_block    = 'SUB', whitespace, unsigned_decimal, endline,
               operands_required_by_definition ;
direct_timer = 'TMR', whitespace, unsigned_decimal, endline ;
direct_decode = 'DEC', whitespace, byte_address, endline,
                decode_parameter_line ;
bit_address  = area, unsigned_decimal, optional_space, '.', digit_0_to_7 ;
byte_address = area, unsigned_decimal ;
label_ref    = 'L', unsigned_decimal ;
program_ref  = 'P', unsigned_decimal ;
integer      = [ '+' | '-' ], decimal_digits ;
```

`area` and parameter kinds are checked against the selected profile/definition. Numeric operands use decimal as documented in chapter4; hex/binary/BCD display conversion in the memory editor does not change source syntax. A parameter is a whole normalized line matching the instruction's declared operand type: address, integer, label/program reference or an explicitly documented structured value/table continuation. Variable-length definitions declare their count source and bounded continuation grammar; the parser must not treat operand-looking lines as independent instructions. If an instruction embeds a data table, its definition owns that source representation and complete size check.

`bit_op`: RD, RD.NOT, WRT, WRT.NOT, AND, AND.NOT, OR, OR.NOT, RD.STK, RD.NOT.STK, SET, RST, RDPT, ANDPT, ORPT, RDPT.STK, RDNT, ANDNT, ORNT, RDNT.STK, plus exact aliases from spec FR-002, including observed `RD.STK.NOT`. `stack_op`: AND.STK/AS, OR.STK/OS, PUSH/PS, POP/PP. Unchanged networks retain original spelling/numbering; changed networks use validated FANUC syntax. Bare names such as MOVB, TMRB or END2 require explicit documented grammar before acceptance.

## Full-options document boundary

- Parse `%@A` envelope and known `%@0`, `%@1`, `%@2-C2`, `%@3`, `%@4`, `%@5`, `%@E` control lines; retain unknown sections and trailing bytes unchanged. Only `%@3` is executable/editable. Profile `%@0` and messages `%@4` are load context.
- Each network has number, raw byte span, source span, net comment and ordered instructions. A `SUB` owns exactly the continuation rows declared by its schema, including variable-length `SUB 27`; do not discard rows until the next SUB. `DEC <address>` owns its numeric continuation line; `TMR <number>` is complete on one line. Header comments and inline annotations do not change operand count.
- Inline and `%@2-C2` symbol/comment values retain source and conflicts. Search/display can use both; execution cannot. A block span covers header and all parameter lines.
- Unchanged Save As equals original bytes. Edited Save As confines byte diff to changed `%@3` networks; other sections/networks, order and Control-Z remain identical. Validate number/topology/stack/schema/profile/control flow before writing; track external import evidence separately.

## Source examples

Minimal level-2 program with empty level 1:

```text
; END1 — empty level 1
SUB 1
RD X0.0
WRT Y0.0
SUB 2
SUB 64
```

Nested logical expression `(X0.0 AND NOT X0.1) OR X0.2`:

```text
SUB 1
RD X0.0
AND.NOT X0.1
RD.STK X0.2
OR.STK
WRT Y0.0
SUB 2
SUB 64
```

Fixed on-delay TMRB (SUB 24): ACT, timer number 1, preset 24 ms, W1 coil Y0.0. The values are entered on separate lines without a literal `(PRM)` prefix.

```text
SUB 1
RD X0.0
SUB 24
1
24
WRT Y0.0
SUB 2
SUB 64
```

Fixed off-delay TMRBF (SUB 77) uses the same two parameter lines: timer number, then preset milliseconds. Its WRT coil is the `W1` timer relay.

```text
SUB 1
RD X0.0
SUB 77
2
600
WRT Y0.1
SUB 2
SUB 64
```

## Compilation and load guarantees

- Metadata in [instruction-catalog.md](../instruction-catalog.md) determines dispatch. Full schemas come from the exact chapter4 tables before each entry is enabled; missing schema is a build/coverage failure.
- Check all source, all label/call/control scopes, stack usage, END1/END2/optional END3/subprogram/END layout, level-specific limitations, profile option and operand ranges. A conditional unreachable branch does not bypass validation.
- Normalize whitespace/aliases but retain original source spans and comments in the editor. No hidden program transformations that add END or choose a different SUB.
- Collect recoverable diagnostics without guessing operand counts after an unknown SUB. Resynchronize only at a definite instruction/header, and suppress cascading errors whose parse context is unknown.
- Basic stack depth validation understands fixed nine-bit register shifts; semantics tests prove ST0–ST8 behavior. Compiler tracks invalid structural use, not an invented unlimited value stack.
- NOP70 and twelve legacy-NOP encodings require verified parameter schemas. Canonical plain SUB70 is a no-op with zero semantic operands; any FANUC export comment/form-feed positional metadata is accepted only with an explicit validated schema. Do not consume arbitrary trailing lines as metadata.
- Distinguish unknown SUB from a documented CNC SUB whose profile/option/fixture is missing. SUB 41/42/50/51/52/53/63 all require typed schemas and handlers; a known CNC opcode must never be classified as globally deferred. SUB49 is documented legacy DISP and emits a compatibility warning. Any `FEATURE_DEFERRED_CNC` diagnostic for these seven IDs is a registry gap until removed.
- Errors have code, severity, Vietnamese explanation, source span and manual reference; warnings can coexist with a valid program. Validating cannot mutate active memory. Loading is allowed only Stopped and is atomic; a failed load retains the old program and session.

## Required registry conformance fields

Every active definition must supply ordered control pins/ST locations, operand count or bounded count rule, typed operand validators, level/profile legality, inactive/reset behavior, memory effect range, W1 and shared flags, state initialization/skip policy and manual-derived cases. Parameter count cannot be inferred from the instruction's compiled memory size. Errata in the catalog are fixed source interpretations, covered by explicit tests.
