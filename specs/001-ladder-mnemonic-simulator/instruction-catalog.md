# Chapter 4 instruction catalog

Status: implementation coverage reference for US1/2/3/6/7/8 and every SUB in Chapter 4. All seven CNC SUBs are required; US4/5 remain deferred. Registry/handler status must be measured separately from this planned scope.

Execution and ambiguity decisions are fixed in [implementation-mandate.md](implementation-mandate.md). Each row below is a mandatory coverage item, not permission to stop after transcribing or implementing a few examples. The detailed Chapter 4 mnemonic table and semantics must be entered per ID before that ID can count as supported.

Source: local FANUC PMC Programming Manual B-64513EN/01, UTF-8 extraction `tmp/pdfs/fanuc-pmc.txt`, original document under `docs/`. Page numbers are printed manual pages, not PDF indices. This is an implementation coverage checklist, not an executable registry.

## Coverage and dispatch

- 24 basic mnemonics (2.1.7 p56; 4.1 pp206-235).
- 230 functional SUB identifiers (2.1.9 pp64-69): 218 active including all seven CNC identifiers, and 12 documented legacy no-ops. All 211 non-CNC active identifiers, seven CNC identifiers and 12 legacy no-ops must be accounted for before claiming Chapter 4 coverage.
- Extended PMC instructions are in scope even when the original controller requires an option.
- All seven CNC IDs (DISPB/41, EXIN/42, PSGNL/50, WINDR/51, WINDW/52, AXCTL/53, PSGN2/63) are recognized as required schemas/handlers; deterministic fixtures gate their runtime. All 123 WINDR/WINDW base-function entries have manual schemas; their per-code handler and independent fixture matrix remains open, so recognizing these SUBs does not mean every CNC operation is implemented. Each operation needs explicit fixtures, profile/option checks and independent conformance cases; no CNC SUB may be silently treated as a NOP.
- `HIEN.txt` contains 24 distinct SUB IDs and 26 functional forms when direct `TMR` and `DEC` forms are counted. It compiles and renders 696 networks and has a 1,000-scan runtime characterization, but `tests/fixtures/hien/expected.json` is still provisional and is not an independent runtime oracle. Current fixture identity, counts and status are recorded in the `hien_characterization` section of `tests/conformance/manifest.json` and [the HIEN acceptance report](../../docs/validation/hien-acceptance.md).
- Numeric `SUB <id>` is the manual encoding. Any accepted named functional spelling must resolve to the same registry entry. `(PRM)` marks following parameters in manual tables; parser normalization must document accepted source text syntax.
- Context distinguishes basic AND/OR from functional SUB 60/SUB 61, and subtraction named SUB from the dispatch opcode. Do not invent IEC aliases such as LD.

## Basic instructions

| Mnemonic | Operand arity | Required behavior |
|---|---:|---|
| `RD` | 1 | Bit address |
| `RD.NOT` | 1 | Bit address |
| `WRT` | 1 | Bit address |
| `WRT.NOT` | 1 | Bit address |
| `AND` | 1 | Bit address |
| `AND.NOT` | 1 | Bit address |
| `OR` | 1 | Bit address |
| `OR.NOT` | 1 | Bit address |
| `RD.STK` | 1 | Bit address |
| `RD.NOT.STK` | 1 | Bit address |
| `AND.STK` | 0 | Stack operation; chapter 4.1 rules |
| `OR.STK` | 0 | Stack operation; chapter 4.1 rules |
| `SET` | 1 | Bit address |
| `RST` | 1 | Bit address |
| `RDPT` | 1 | Bit address; per-instruction transition history |
| `ANDPT` | 1 | Bit address; per-instruction transition history |
| `ORPT` | 1 | Bit address; per-instruction transition history |
| `RDPT.STK` | 1 | Bit address; per-instruction transition history |
| `RDNT` | 1 | Bit address; per-instruction transition history |
| `ANDNT` | 1 | Bit address; per-instruction transition history |
| `ORNT` | 1 | Bit address; per-instruction transition history |
| `RDNT.STK` | 1 | Bit address; per-instruction transition history |
| `PUSH` | 0 | Stack operation; chapter 4.1 rules |
| `POP` | 0 | Stack operation; chapter 4.1 rules |

Source p56; derive exact ST0/ST1-ST8, temporary PUSH/POP stack, overflow/underflow, and edge behavior from 4.1 pp206-235. Periods are significant. PUSH and POP are separate instructions even though 4.1.24 groups both under one heading.

## Functional registry

`Active` requires real execution semantics and manual-derived fixtures. `Legacy NOP` requires documented source compatibility and no runtime action, with a visible compatibility classification. Instruction memory size is not a parameter-arity specification.

| SUB | Mnemonic / named alias | Meaning | Scope | Mapping reference |
|---:|---|---|---|---|
| 1 | `END1` | End of first-level program | Active | 2.1.9 p64 |
| 2 | `END2` | End of second-level program | Active | 2.1.9 p64 |
| 3 | `TMR` | Timer processing | Active | 2.1.9 p64 |
| 4 | `DEC` | Decoding | Active | 2.1.9 p64 |
| 5 | `CTR` | Counter processing | Active | 2.1.9 p64 |
| 6 | `ROT` | Rotation control | Active | 2.1.9 p64 |
| 7 | `COD` | Code conversion | Active | 2.1.9 p64 |
| 8 | `MOVE` | Data transfer after logical product | Active | 2.1.9 p64 |
| 9 | `COM` | Common line control | Active | 2.1.9 p64 |
| 10 | `JMP` | Jump | Active | 2.1.9 p64 |
| 11 | `PARI` | Parity check | Active | 2.1.9 p64 |
| 14 | `DCNV` | Data conversion | Active | 2.1.9 p64 |
| 15 | `COMP` | Comparison | Active | 2.1.9 p64 |
| 16 | `COIN` | Coincidence check | Active | 2.1.9 p64 |
| 17 | `DSCH` | Data search | Active | 2.1.9 p64 |
| 18 | `XMOV` | Index modification data transfer | Active | 2.1.9 p64 |
| 19 | `ADD` | Addition | Active | 2.1.9 p64 |
| 20 | `SUB` | Subtraction | Active | 2.1.9 p64 |
| 21 | `MUL` | Multiplication | Active | 2.1.9 p64 |
| 22 | `DIV` | Division | Active | 2.1.9 p64 |
| 23 | `NUME` | Constant definition | Active | 2.1.9 p64 |
| 24 | `TMRB` | Fixed-timer processing | Active | 2.1.9 p64 |
| 25 | `DECB` | Binary decoding | Active | 2.1.9 p64 |
| 26 | `ROTB` | Binary rotation control | Active | 2.1.9 p64 |
| 27 | `CODB` | Binary code conversion | Active | 2.1.9 p64 |
| 28 | `MOVOR` | Data transfer after logical sum | Active | 2.1.9 p64 |
| 29 | `COME` | End of common line control | Active | 2.1.9 p64 |
| 30 | `JMPE` | End of jump | Active | 2.1.9 p64 |
| 31 | `DCNVB` | Extended data conversion | Active | 2.1.9 p64 |
| 32 | `COMPB` | Binary comparison | Active | 2.1.9 p64 |
| 33 | `SFT` | Shift register | Active | 2.1.9 p64 |
| 34 | `DSCHB` | Binary data search | Active | 2.1.9 p64 |
| 35 | `XMOVB` | Index modification binary data transfer | Active | 2.1.9 p64 |
| 36 | `ADDB` | Binary addition | Active | 2.1.9 p64 |
| 37 | `SUBB` | Binary subtraction | Active | 2.1.9 p64 |
| 38 | `MULB` | Binary multiplication | Active | 2.1.9 p64 |
| 39 | `DIVB` | Binary division | Active | 2.1.9 p64 |
| 40 | `NUMEB` | Binary constant definition | Active | 2.1.9 p64 |
| 41 | `DISPB` | Message display | Active: simulated message table | 2.1.9 p64 |
| 42 | `EXIN` | External data input | Active: simulated external response | 2.1.9 p64; 4.11.2 pp492–497 |
| 43 | `MOVB` | 1-byte transfer | Active | 2.1.9 p64 |
| 44 | `MOVW` | 2-byte transfer | Active | 2.1.9 p64 |
| 45 | `MOVN` | Transfer of arbitrary number of bytes | Active | 2.1.9 p64 |
| 46 | `SPCNT` | Spindle control | Legacy NOP | 2.1.9 p64 |
| 47 | `MOVD` | 4-byte transfer | Active | 2.1.9 p65 |
| 48 | `END3` | End of third-level program | Active | 2.1.9 p65 |
| 49 | `DISP` | Message display | Legacy NOP | 2.1.9 p65 |
| 50 | `PSGNL` | Position signal | Active: simulated axis position | 2.1.9 p65; 4.11.7 pp512–515 |
| 51 | `WINDR` | CNC window data read | Active: all documented window functions | 2.1.9 p65; 4.11.3 pp498–500 |
| 52 | `WINDW` | CNC window data write | Active: all documented window functions | 2.1.9 p65; 4.11.4 pp501–502 |
| 53 | `AXCTL` | PMC axis control | Active: simulated axis response | 2.1.9 p65; 4.11.5 pp503–507 |
| 54 | `TMRC` | Timer processing | Active | 2.1.9 p65 |
| 55 | `CTRC` | Counter processing | Active | 2.1.9 p65 |
| 56 | `CTRB` | Counter processing | Active | 2.1.9 p65 |
| 57 | `DIFU` | Rising-edge detection | Active | 2.1.9 p65 |
| 58 | `DIFD` | Falling-edge detection | Active | 2.1.9 p65 |
| 59 | `EOR` | Exclusive OR | Active | 2.1.9 p65 |
| 60 | `AND` | Logical AND | Active | 2.1.9 p65 |
| 61 | `OR` | Logical OR | Active | 2.1.9 p65 |
| 62 | `NOT` | Logical NOT | Active | 2.1.9 p65 |
| 63 | `PSGN2` | Position signal | Active: simulated axis position | 2.1.9 p65; 4.11.6 pp508–511 |
| 64 | `END` | End of ladder program | Active | 2.1.9 p65 |
| 65 | `CALL` | Conditional subprogram call | Active | 2.1.9 p65 |
| 66 | `CALLU` | Unconditional subprogram call | Active | 2.1.9 p65 |
| 68 | `JMPB` | Label jump 1 | Active | 2.1.9 p65 |
| 69 | `LBL` | Label | Active | 2.1.9 p65 |
| 70 | `NOP` | No operation | Active | 2.1.9 p65 |
| 71 | `SP` | Subprogram | Active | 2.1.9 p65 |
| 72 | `SPE` | End of subprogram | Active | 2.1.9 p65 |
| 73 | `JMPC` | Label jump 2 | Active | 2.1.9 p65 |
| 74 | `CS` | Case call | Active | 2.1.9 p65 |
| 75 | `CM` | Sub program call in case call | Active | 2.1.9 p65 |
| 76 | `CE` | End of case call | Active | 2.1.9 p65 |
| 77 | `TMRBF` | Fixed off-delay timer | Active | 2.1.9 p65 |
| 90 | `FNC90` | Arbitrary-function instruction 1 | Legacy NOP | 2.1.9 p65 |
| 91 | `FNC91` | Arbitrary-function instruction 2 | Legacy NOP | 2.1.9 p65 |
| 92 | `FNC92` | Arbitrary-function instruction 3 | Legacy NOP | 2.1.9 p65 |
| 93 | `FNC93` | Arbitrary-function instruction 4 | Legacy NOP | 2.1.9 p65 |
| 94 | `FNC94` | Arbitrary-function instruction 5 | Legacy NOP | 2.1.9 p65 |
| 95 | `FNC95` | Arbitrary-function instruction 6 | Legacy NOP | 2.1.9 p65 |
| 96 | `FNC96` | Arbitrary-function instruction 7 | Legacy NOP | 2.1.9 p65 |
| 97 | `FNC97` | Arbitrary-function instruction 8 | Legacy NOP | 2.1.9 p65 |
| 98 | `MMCWR` | MMC window data read | Legacy NOP | 2.1.9 p65 |
| 99 | `MMCWW` | MMC window data write | Legacy NOP | 2.1.9 p65 |
| 200 | `EQB` | Signed Binary Comparison (=)(1 byte length) | Active | 2.1.9 p66 |
| 201 | `EQW` | Signed Binary Comparison (=)(2 byte length) | Active | 2.1.9 p66 |
| 202 | `EQD` | Signed Binary Comparison (=)(4 byte length) | Active | 2.1.9 p66 |
| 203 | `NEB` | Signed Binary Comparison (≠)(1 byte length) | Active | 2.1.9 p66 |
| 204 | `NEW` | Signed Binary Comparison (≠)(2 byte length) | Active | 2.1.9 p66 |
| 205 | `NED` | Signed Binary Comparison (≠)(4 byte length) | Active | 2.1.9 p66 |
| 206 | `GTB` | Signed Binary Comparison (>)(1 byte length) | Active | 2.1.9 p66 |
| 207 | `GTW` | Signed Binary Comparison (>)(2 byte length) | Active | 2.1.9 p66 |
| 208 | `GTD` | Signed Binary Comparison (>)(4 byte length) | Active | 2.1.9 p66 |
| 209 | `LTB` | Signed Binary Comparison (<)(1 byte length) | Active | 2.1.9 p66 |
| 210 | `LTW` | Signed Binary Comparison (<)(2 byte length) | Active | 2.1.9 p66 |
| 211 | `LTD` | Signed Binary Comparison (<)(4 byte length) | Active | 2.1.9 p66 |
| 212 | `GEB` | Signed Binary Comparison (≧)(1 byte length) | Active | 2.1.9 p66 |
| 213 | `GEW` | Signed Binary Comparison (≧)(2 byte length) | Active | 2.1.9 p66 |
| 214 | `GED` | Signed Binary Comparison (≧)(4 byte length) | Active | 2.1.9 p66 |
| 215 | `LEB` | Signed Binary Comparison (≦)(1 byte length) | Active | 2.1.9 p66 |
| 216 | `LEW` | Signed Binary Comparison (≦)(2 byte length) | Active | 2.1.9 p66 |
| 217 | `LED` | Signed Binary Comparison (≦)(4 byte length) | Active | 2.1.9 p66 |
| 218 | `RNGB` | Signed Binary Comparison (range)(1 byte length) | Active | 2.1.9 p66 |
| 219 | `RNGW` | Signed Binary Comparison (range)(2 byte length) | Active | 2.1.9 p66 |
| 220 | `RNGD` | Signed Binary Comparison (range)(4 byte length) | Active | 2.1.9 p66 |
| 221 | `TMRST` | Stop watch timer (1 ms accuracy) | Active | 2.1.9 p66 |
| 222 | `TMRSS` | Stop watch timer (1 sec accuracy) | Active | 2.1.9 p66 |
| 223 | `CTRD` | Counter processing (4 byte length) | Active | 2.1.9 p66 |
| 224 | `MOVBT` | Bit transfer | Active | 2.1.9 p66 |
| 225 | `SETNB` | Data setting (1 byte length) | Active | 2.1.9 p66 |
| 226 | `SETNW` | Data setting (2 byte length) | Active | 2.1.9 p66 |
| 227 | `SETND` | Data setting (4 byte length) | Active | 2.1.9 p66 |
| 228 | `XCHGB` | Data exchange (1 byte length) | Active | 2.1.9 p66 |
| 229 | `XCHGW` | Data exchange (2 byte length) | Active | 2.1.9 p66 |
| 230 | `XCHGD` | Data exchange (4 byte length) | Active | 2.1.9 p66 |
| 231 | `SWAPW` | Data swap (2 byte length) | Active | 2.1.9 p66 |
| 232 | `SWAPD` | Data swap (4 byte length) | Active | 2.1.9 p66 |
| 233 | `TBLRB` | Reading data from table (1 byte length) | Active | 2.1.9 p66 |
| 234 | `TBLRW` | Reading data from table (2 byte length) | Active | 2.1.9 p66 |
| 235 | `TBLRD` | Reading data from table (4 byte length) | Active | 2.1.9 p66 |
| 236 | `TBLRN` | Reading data from table (Arbitrary byte length) | Active | 2.1.9 p66 |
| 237 | `TBLWB` | Writing data to table (1 byte length) | Active | 2.1.9 p66 |
| 238 | `TBLWW` | Writing data to table (2 byte length) | Active | 2.1.9 p66 |
| 239 | `TBLWD` | Writing data to table (4 byte length) | Active | 2.1.9 p66 |
| 240 | `TBLWN` | Writing data to table (Arbitrary byte length) | Active | 2.1.9 p67 |
| 241 | `DSEQB` | Searching data from table (=)(1 byte length) | Active | 2.1.9 p67 |
| 242 | `DSEQW` | Searching data from table (=)(2 byte length) | Active | 2.1.9 p67 |
| 243 | `DSEQD` | Searching data from table (=)(4 byte length) | Active | 2.1.9 p67 |
| 244 | `DSNEB` | Searching data from table (≠)(1 byte length) | Active | 2.1.9 p67 |
| 245 | `DSNEW` | Searching data from table (≠)(2 byte length) | Active | 2.1.9 p67 |
| 246 | `DSNED` | Searching data from table (≠)(4 byte length) | Active | 2.1.9 p67 |
| 247 | `DSGTB` | Searching data from table (>)(1 byte length) | Active | 2.1.9 p67 |
| 248 | `DSGTW` | Searching data from table (>)(2 byte length) | Active | 2.1.9 p67 |
| 249 | `DSGTD` | Searching data from table (>)(4 byte length) | Active | 2.1.9 p67 |
| 250 | `DSLTB` | Searching data from table (<)(1 byte length) | Active | 2.1.9 p67 |
| 251 | `DSLTW` | Searching data from table (<)(2 byte length) | Active | 2.1.9 p67 |
| 252 | `DSLTD` | Searching data from table (<)(4 byte length) | Active | 2.1.9 p67 |
| 253 | `DSGEB` | Searching data from table (≧)(1 byte length) | Active | 2.1.9 p67 |
| 254 | `DSGEW` | Searching data from table (≧)(2 byte length) | Active | 2.1.9 p67 |
| 255 | `DSGED` | Searching data from table (≧)(4 byte length) | Active | 2.1.9 p67 |
| 256 | `DSLEB` | Searching data from table (≦)(1 byte length) | Active | 2.1.9 p67 |
| 257 | `DSLEW` | Searching data from table (≦)(2 byte length) | Active | 2.1.9 p67 |
| 258 | `DSLED` | Searching data from table (≦)(4 byte length) | Active | 2.1.9 p67 |
| 259 | `DMAXB` | Maximum data (1 byte length) | Active | 2.1.9 p67 |
| 260 | `DMAXW` | Maximum data (2 byte length) | Active | 2.1.9 p67 |
| 261 | `DMAXD` | Maximum data (4 byte length) | Active | 2.1.9 p67 |
| 262 | `DMINB` | Minimum data (1 byte length) | Active | 2.1.9 p67 |
| 263 | `DMINW` | Minimum data (2 byte length) | Active | 2.1.9 p67 |
| 264 | `DMIND` | Minimum data (4 byte length) | Active | 2.1.9 p67 |
| 265 | `EORB` | Exclusive OR (1 byte length) | Active | 2.1.9 p67 |
| 266 | `EORW` | Exclusive OR (2 byte length) | Active | 2.1.9 p67 |
| 267 | `EORD` | Exclusive OR (4 byte length) | Active | 2.1.9 p67 |
| 268 | `ANDB` | Logical AND (1 byte length) | Active | 2.1.9 p67 |
| 269 | `ANDW` | Logical AND (2 byte length) | Active | 2.1.9 p67 |
| 270 | `ANDD` | Logical AND (4 byte length) | Active | 2.1.9 p67 |
| 271 | `ORB` | Logical OR (1 byte length) | Active | 2.1.9 p67 |
| 272 | `ORW` | Logical OR (2 byte length) | Active | 2.1.9 p67 |
| 273 | `ORD` | Logical OR (4 byte length) | Active | 2.1.9 p67 |
| 274 | `NOTB` | Logical NOT (1 byte length) | Active | 2.1.9 p67 |
| 275 | `NOTW` | Logical NOT (2 byte length) | Active | 2.1.9 p67 |
| 276 | `NOTD` | Logical NOT (4 byte length) | Active | 2.1.9 p67 |
| 277 | `SHLB` | Bit shift left (1 byte length) | Active | 2.1.9 p67 |
| 278 | `SHLW` | Bit shift left (2 byte length) | Active | 2.1.9 p67 |
| 279 | `SHLD` | Bit shift left (4 byte length) | Active | 2.1.9 p67 |
| 280 | `SHLN` | Bit shift left (Arbitrary byte length) | Active | 2.1.9 p68 |
| 281 | `SHRB` | Bit shift right (1 byte length) | Active | 2.1.9 p68 |
| 282 | `SHRW` | Bit shift right (2 byte length) | Active | 2.1.9 p68 |
| 283 | `SHRD` | Bit shift right (4 byte length) | Active | 2.1.9 p68 |
| 284 | `SHRN` | Bit shift right (Arbitrary byte length) | Active | 2.1.9 p68 |
| 285 | `ROLB` | Bit rotation left (1 byte length) | Active | 2.1.9 p68 |
| 286 | `ROLW` | Bit rotation left (2 byte length) | Active | 2.1.9 p68 |
| 287 | `ROLD` | Bit rotation left (4 byte length) | Active | 2.1.9 p68 |
| 288 | `ROLN` | Bit rotation left (Arbitrary byte length) | Active | 2.1.9 p68 |
| 289 | `RORB` | Bit rotation right (1 byte length) | Active | 2.1.9 p68 |
| 290 | `RORW` | Bit rotation right (2 byte length) | Active | 2.1.9 p68 |
| 291 | `RORD` | Bit rotation right (4 byte length) | Active | 2.1.9 p68 |
| 292 | `RORN` | Bit rotation right (Arbitrary byte length) | Active | 2.1.9 p68 |
| 293 | `BSETB` | Bit set (1 byte length) | Active | 2.1.9 p68 |
| 294 | `BSETW` | Bit set (2 byte length) | Active | 2.1.9 p68 |
| 295 | `BSETD` | Bit set (4 byte length) | Active | 2.1.9 p68 |
| 296 | `BSETN` | Bit set (Arbitrary byte length) | Active | 2.1.9 p68 |
| 297 | `BRSTB` | Bit reset (1 byte length) | Active | 2.1.9 p68 |
| 298 | `BRSTW` | Bit reset (2 byte length) | Active | 2.1.9 p68 |
| 299 | `BRSTD` | Bit reset (4 byte length) | Active | 2.1.9 p68 |
| 300 | `BRSTN` | Bit reset (Arbitrary byte length) | Active | 2.1.9 p68 |
| 301 | `BTSTB` | Bit test (1 byte length) | Active | 2.1.9 p68 |
| 302 | `BTSTW` | Bit test (2 byte length) | Active | 2.1.9 p68 |
| 303 | `BTSTD` | Bit test (4 byte length) | Active | 2.1.9 p68 |
| 304 | `BTSTN` | Bit test (Arbitrary byte length) | Active | 2.1.9 p68 |
| 305 | `BPOSB` | Bit search (1 byte length) | Active | 2.1.9 p68 |
| 306 | `BPOSW` | Bit search (2 byte length) | Active | 2.1.9 p68 |
| 307 | `BPOSD` | Bit search (4 byte length) | Active | 2.1.9 p68 |
| 308 | `BPOSN` | Bit search (Arbitrary byte length) | Active | 2.1.9 p68 |
| 309 | `BCNTB` | Bit count (1 byte length) | Active | 2.1.9 p68 |
| 310 | `BCNTW` | Bit count (2 byte length) | Active | 2.1.9 p68 |
| 311 | `BCNTD` | Bit count (4 byte length) | Active | 2.1.9 p68 |
| 312 | `BCNTN` | Bit count (Arbitrary byte length) | Active | 2.1.9 p68 |
| 313 | `TBCDB` | Binary to BCD conversion (1 byte length) | Active | 2.1.9 p68 |
| 314 | `TBCDW` | Binary to BCD conversion (2 byte length) | Active | 2.1.9 p68 |
| 315 | `TBCDD` | Binary to BCD conversion (4 byte length) | Active | 2.1.9 p68 |
| 316 | `FBCDB` | BCD to Binary conversion (1 byte length) | Active | 2.1.9 p68 |
| 317 | `FBCDW` | BCD to Binary conversion (2 byte length) | Active | 2.1.9 p68 |
| 318 | `FBCDD` | BCD to Binary conversion (4 byte length) | Active | 2.1.9 p68 |
| 319 | `ADDSB` | Addition (1 byte length) | Active | 2.1.9 p68 |
| 320 | `ADDSW` | Addition (2 byte length) | Active | 2.1.9 p69 |
| 321 | `ADDSD` | Addition (4 byte length) | Active | 2.1.9 p69 |
| 322 | `SUBSB` | Subtraction (1 byte length) | Active | 2.1.9 p69 |
| 323 | `SUBSW` | Subtraction (2 byte length) | Active | 2.1.9 p69 |
| 324 | `SUBSD` | Subtraction (4 byte length; chapter 2 says 3 in error) | Active | 2.1.9 p69 |
| 325 | `MULSB` | Multiplication (1 byte length) | Active | 2.1.9 p69 |
| 326 | `MULSW` | Multiplication (2 byte length) | Active | 2.1.9 p69 |
| 327 | `MULSD` | Multiplication (4 byte length) | Active | 2.1.9 p69 |
| 328 | `DIVSB` | Division (1 byte length) | Active | 2.1.9 p69 |
| 329 | `DIVSW` | Division (2 byte length) | Active | 2.1.9 p69 |
| 330 | `DIVSD` | Division (4 byte length) | Active | 2.1.9 p69 |
| 331 | `MODSB` | Remainder (1 byte length) | Active | 2.1.9 p69 |
| 332 | `MODSW` | Remainder (2 byte length) | Active | 2.1.9 p69 |
| 333 | `MODSD` | Remainder (4 byte length) | Active | 2.1.9 p69 |
| 334 | `INCSB` | Increment (1 byte length) | Active | 2.1.9 p69 |
| 335 | `INCSW` | Increment (2 byte length) | Active | 2.1.9 p69 |
| 336 | `INCSD` | Increment (4 byte length) | Active | 2.1.9 p69 |
| 337 | `DECSB` | Decrement (1 byte length) | Active | 2.1.9 p69 |
| 338 | `DECSW` | Decrement (2 byte length) | Active | 2.1.9 p69 |
| 339 | `DECSD` | Decrement (4 byte length) | Active | 2.1.9 p69 |
| 340 | `ABSSB` | Absolute value (1 byte length) | Active | 2.1.9 p69 |
| 341 | `ABSSW` | Absolute value (2 byte length) | Active | 2.1.9 p69 |
| 342 | `ABSSD` | Absolute value (4 byte length) | Active | 2.1.9 p69 |
| 343 | `NEGSB` | Sign inversion (1 byte length) | Active | 2.1.9 p69 |
| 344 | `NEGSW` | Sign inversion (2 byte length) | Active | 2.1.9 p69 |
| 345 | `NEGSD` | Sign inversion (4 byte length) | Active | 2.1.9 p69 |

## Chapter 4 semantic source groups

| Group | Printed pages | Required coverage |
|---|---|---|
| 4.2 functional encoding | 236-240 | ST control order, typed PRMs, W1 chaining, R9000-R9005 / Z0-Z5 result registers |
| 4.3 timers | 241-254 | TMR, TMRB, TMRBF, TMRC, TMRST, TMRSS; time bases, reset, retained state |
| 4.4 counters | 255-267 | CTR, CTRB, CTRC, CTRD; edges, reset, presets, rollover |
| 4.5 transfer | 268-300 | All MOV/MOVE/MOVOR/XMOV, bit transfer, setting/exchange/swap, DSCH/DSCHB |
| 4.6 table data | 301-323 | Table read/write, table searches, maxima/minima; match/no-match and limits |
| 4.7 comparison | 324-345 | All signed binary width/range variants; COMPB/COMP/COIN |
| 4.8 bit operation | 346-419 | Edges, Boolean operations, parity/shift register, shifts/rotates, set/reset/test/search/count; all widths |
| 4.9 conversion | 420-439 | COD/CODB, DCNV/DCNVB, DEC/DECB, TBCD/FBCD variants; tables and BCD validity |
| 4.10 arithmetic | 440-477 | Binary/BCD operations/constants; signed width variants, remainder, increment/decrement, abs/negation; overflow and division errors |
| 4.11 CNC | 478-515 | All seven CNC SUBs active with explicit fixtures; WINDR/51 function 28 is the HIEN integration case |
| 4.12 control | 516-539 | Common/jump blocks, labels, calls/subprograms, level/end markers, NOP, case blocks |
| 4.13 rotation | 540-546 | ROT/ROTB are active logical calculation/control instructions; no physical motion model required |
| 4.14 invalid instructions | 547 | Twelve legacy NOP identifiers; no spindle/MMC simulation |
| 4.15 programming notes | 548 | Applicable execution and retained-state restrictions |

Intervals are navigation aids. Use the exact instruction subsection and mnemonic table before coding. The complete registry above determines coverage.

## Confirmed encoding examples and limits

### Incremental implementation status

The current simulator implements timer SUB 24 (`TMRB`, fixed on-delay) and SUB 77 (`TMRBF`, fixed off-delay). Both use a unique timer number, a fixed millisecond preset and one following `WRT` output for W1. Their inline Ladder blocks follow manual figures 4.3.2(a) and 4.3.3(a), printed pp. 244 and 246. Timer tolerance is one configured scan interval (4/8 ms); all other functional SUB entries remain unimplemented unless listed separately below. All seven CNC entries above are **target scope**, not currently implemented.

## HIEN.txt implementation slice

`HIEN.txt` has 696 numbered networks `N00001:`–`N00696:`. Its Ladder contains 24 numeric SUB IDs `1, 2, 5, 6, 8, 14, 15, 16, 23, 24, 25, 27, 31, 32, 36, 37, 40, 41, 51, 58, 64, 65, 71, 72`, plus direct `TMR <timer-number>` (SUB 3 semantics) and `DEC <address>` (SUB 4 semantics). Direct TMR occurs 51 times and direct DEC occurs 55 times. Do not assume either is encoded as a literal `SUB 3`/`SUB 4` block in this fixture. A `SUB 27` block has variable continuation length, so the parser must use its declared parameter count, not a fixed number of following lines.

| HIEN family | Required schema/execution evidence |
| --- | --- |
| END1/END2/END, CALL/SP/SPE | Resolve level boundaries, `P1`–`P3` targets, return position and watchdog; preserve source order and prevent accidental fall-through. |
| TMR, TMRB, CTR, DEC, DECB | Parse direct versus SUB forms, timer/counter seed and state, ACT/RST priority, W1 output, BCD/number conversion and operand bounds per manual. |
| ROT, MOVE, DCNV, COMP, COIN, NUME, CODB, DCNVB, COMPB, ADDB, SUBB, NUMEB, DIFD | Typed source schema, shared memory/flags, signedness/BCD, width and exact effects; independent golden and invalid-operand case for each SUB ID. |
| DISPB/41 | Accept legacy operand `100`, use `%@4` and A request bits; show simulated CNC message status without inventing hardware response. |
| WINDR/51 | Accept the `R700` control area in the fixture, function code 28, `M=-1`/single axis, completion/data length/signed coordinate/W1; missing or incompatible fixture must be observable error. |

## CNC 4.11 implementation matrix

The local manual's mnemonic tables 4.11.1(a)–4.11.7 define these block shapes. The parser must consume the declared PRM rows, and the executor must take its ACT/RST/W1 behavior from the named subsection. Chapter 5 supplies the window function-code data layouts; [cnc-function-codes.md](cnc-function-codes.md) inventories 123 base codes and their read/write and response class. Transcribe each code's data layout and option predicate into the registry before marking WINDR/WINDW complete. A test of function 28 alone is insufficient.

| SUB | Control pins | PRM rows and type | Observable fixture/result contract | Manual |
| --- | --- | --- | --- | --- |
| DISPB/41 | ACT | 1 numeric message-display setting, including documented legacy 1..2000 | `%@4` message/A request bit state; display status and invalid option | 4.11.1 pp478–491 |
| EXIN/42 | ACT | 1 PMC byte address for four-byte control area | external data/handshake response, delayed completion W1, error and busy/absent response | 4.11.2 pp492–497 |
| WINDR/51 | ACT | 1 PMC byte address for control area | function code, completion, data length/number/attribute and read data; function 28 coordinate case | 4.11.3 pp498–500; Ch.5 |
| WINDW/52 | ACT | 1 PMC byte address for control area | same window header plus write payload; delayed completion/error and output W1 | 4.11.4 pp501–502; Ch.5 |
| AXCTL/53 | RST, ACT | 2 rows: DI/DO group number, axis-control data byte address | axis request/response, reset priority, buffered-command cancellation and W1 | 4.11.5 pp503–507 |
| PSGN2/63 | ACT | 1 control-data byte address | basic/extended position range, path/axis, ACT=0 W1=0 and match result W1 | 4.11.6 pp508–511 |
| PSGNL/50 | ACT | 2 rows: control-data byte address, output byte address | 29-byte control structure, axis position input, documented output (no separate WRT row) | 4.11.7 pp512–515 |

For every row, acceptance requires valid, missing/late, error and boundary fixtures from manual-derived expected values. Keep CNC response state distinct from PMC memory and record whether the fixture describes data, delay or failure. Existing `HIEN.txt` exercises DISPB/41 and WINDR/51 function 28 only.

The parser, validator, renderer and runtime must share each definition's operand schema and control pins. Source continuation lines belong to the block even when they contain inline symbol/comment annotations; recovery at the next definite block or network must leave later instructions intact. Details and end-to-end gates are in [spec.md](spec.md) FR-049–055 and [contracts/mnemonic.md](contracts/mnemonic.md).

| Entry | Control inputs | PRM count | Output / caveat | Source |
|---|---|---:|---|---|
| END1 / SUB 1 | None | 0 | First-level boundary; exactly once, including empty level 1 | 4.12.12 p532 |
| END2 / SUB 2 | None | 0 | End of level 2 | 4.12.13 p533 |
| END3 / SUB 48 | None | 0 | End of optional level 3; controller period not guaranteed | 4.12.14 p533; 2.1.8 p63 note 3 |
| END / SUB 64 | None | 0 | Must terminate ladder program | 4.12.15 p534 |
| NOP / SUB 70 | None | Verify metadata encoding | No runtime action; comment/form-feed position use | 4.12.16 p534 |
| FBCDB/W/D / SUB 316/317/318 | ACT | 2 | Source, conversion destination; W1 may feed coil or next instruction | 4.9.8 pp438-439 |
| ROTB / SUB 26 | RNO, DIR, POS, INC, ACT in descending ST4 to ST0 order | 5 | Format, indexed-position count, current position, target position, result address; WRT directional W1 | 4.13.2 p544 |

Other non-CNC arities, parameter kinds and output/status rules are intentionally unasserted here. During implementation, fill each registry schema from its chapter 4 mnemonic table and validate manual examples before enabling the opcode. Do not infer arity from memory byte size or suffix similarity. This source-validation work is mandatory US3 implementation work; it does not reduce its coverage.

## Manual errata

- **FBCDB/FBCDW/FBCDD = SUB 316/317/318.** Contents and 4.9.8 heading incorrectly print 313/314/315, already assigned to TBCD. Chapter 2.1.8 p61, 2.1.9 p68 and actual FBCDB SUB 316 diagram/table at pp438-439 establish the correct mapping.
- **RNGD = SUB 220.** Chapter 2.1.9 p66 incorrectly repeats RNGB for the 4-byte row. Chapter 4.7.7 p337 establishes RNGD; RNGB=218 and RNGW=219.
- **SUBSD / SUB 324 is 4 bytes.** Chapter 2 list says 3 bytes; 4.10.12 p462 establishes 4 bytes.
- Chapter 2.1.8 p63 duplicates CE as item 19. There is one CE / SUB 76 entry.

## Release conformance requirements

Every active registry entry must have a source subsection/page, ST control order, typed parameters, byte widths, signed/unsigned/BCD interpretation, W1/status bits, inactive/reset behavior, retained state, and an independent manual-derived fixture. Add family-specific boundary/error fixtures: time base and edge behavior, signed minimum/maximum, BCD validity, division errors, indexed overlap/bounds, nested COM/JMP/call/case legality, missing/duplicate terminators, trailing unreachable program code, and scan-budget exhaustion. CNC fixtures additionally cover option/profile, missing/late/error response and every documented Chapter 5 function code used by WINDR/WINDW. Legacy NOP fixtures prove no runtime writes while preserving accepted source structure. Unknown SUB identifiers receive a distinct compile diagnostic.
