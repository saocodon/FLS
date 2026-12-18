# CNC window function-code inventory

Source: [FANUC B-64513EN/01](../../docs/b-64513en-01-fanuc-pmc-programming_compress.pdf), section 5.3.2, printed pages 557-559 (PDF pages 579-581). The catalog contains 123 base codes: 72 WINDR reads and 51 WINDW writes. Section 5.2 distinguishes high-speed (one scan) and low-speed (CNC response timing); low-speed responses are fixture-timed and are not assumed to complete after a fixed number of scans.

The machine-readable inventory is [`src/fls/resources/help/cnc_function_codes.json`](../../src/fls/resources/help/cnc_function_codes.json). It transcribes each code's manual description, direction and response speed. Common header offsets and completion codes are recorded from section 5.1 (printed page 550). Operation schemas are transcribed for WINDR function codes (0, 13, 15, 17, 19, 21, 23-34, 38-50, 59, 74-76, 90-91, 138, 151, 153-156, 160, 200-201, 206-207, 211, 226-228, 232, 321, 330, 334, 366, 395, 397, 409, 413, 421, 424, 426-429, 433-434, 437, 440, 442) and WINDW function codes (14, 16, 18, 20, 22, 60, 139, 150, 152, 163-173, 202, 229-231, 249, 323-329, 331-333, 335, 367, 396, 414, 419-420, 422-423, 425, 430-432, 436, 438-439, 441); together these cover 123 of 123 base entries. All function codes have explicit dispatch paths. Exhaustive independent result/cause fixtures, option behavior and cross-profile coverage remain open under T132/T133/T140.

The CNC data-window section adds these schemas from §§5.4.1-5.4.11. Code 0 reads a fixed 14-byte ASCII CNC identity block (§5.4.1, pp. 562-563). Codes 13/14 read and write signed four-byte tool offsets indexed by controller-specific type codes (§§5.4.2-5.4.3, pp. 564-567), including offset-number/type options and write errors 2/3/4/5/6/116. Codes 15/16 read and write signed four-byte workpiece-origin offsets (§§5.4.4-5.4.5, pp. 568-571), with groups N=0 external, N=1..6 G54..G59, and N=7..306 G54.1 P1..P300; M selects one axis or all axes and write completion includes option/range errors. Codes 17/154 read integer or bit CNC parameters and codes 18 write them (§§5.4.6-5.4.7, pp. 572-575); widths depend on parameter type (1/2/4 bytes), and the common axis selector is M=0, 1..n or -1. Codes 321/323 read/write real-type parameters (§§5.4.8-5.4.9, pp. 576-583), using a four-byte parameter number and six bytes per axis: signed 16-bit decimal position plus signed 32-bit value. Codes 19/155 read and code 20 writes setting data (§§5.4.10-5.4.11, pp. 584-587), with parameter-dependent 1/2/4-byte widths and the same axis selector. These schemas preserve parameter/setting-specific widths as unresolved fixture data; the manual does not define one universal width or byte order for them.

WINDW/18 and WINDW/20 accept the catalogued fixture-selected completion results 5, 6 and 113 where documented (§§5.4.7 and 5.4.11). The fixture represents parameter/setting range, option and CNC-state outcomes the simulator cannot derive from the local PMC manual alone. Their delayed responses set completion/error state without changing the input value bytes; tests cover those outcomes on profiles A-D. This implements the documented completion mapping but does not close the remaining per-code T132/T140 matrices.

Additional §5.4 schemas cover custom macro common-variable read/write (21/22, signed 32-bit mantissa and signed 16-bit decimal scale; read high-speed, write low-speed, §§5.4.12-13, pp. 587-590), alarm status (23, four-byte bit field), current program number (24, two unsigned 16-bit values; completion 5 directs callers to code 90), current sequence number (25, four-byte unsigned value), seven-word CNC status (76), eight-digit current/main program numbers (90, two unsigned 32-bit values), and clock date/time (151, unsigned 16-bit components selected by N=-1/0/1; invalid N gives completion 3). These are §§5.4.16-18 and 5.4.24-25, 27 (printed pp. 595-599, 620-623, 625-626). Runtime handlers consume exact same-scan fixture payloads and reject wrong widths or undocumented completions; code 151 creates its documented completion 3 for invalid N.

Runtime support also covers function 13's signed four-byte tool-offset reads and function 14's fixture-timed low-speed writes (§§5.4.2-3, pp. 564-567). Fixtures must declare the controller family (`machining-center`, `lathe`, or `milling-turning`) and maximum offset number; offset-type selectors are checked against the corresponding manual table, and lathe virtual-tool-tip results enforce zero upper three bytes. Function 14 validates the fixed four-byte input and echoed success payload, binds its delayed response to the exact request and fixture revision, and accepts only documented completion codes. Custom macro read 21 validates the option and common-variable ranges before returning its fixed six-byte D1/D2 payload; write 22 uses a delayed exact-request fixture and requires successful echo of the six-byte value.

Functions 17 and 154 read integer/bit CNC parameters using the manual's 1-, 2-, or 4-byte width (§5.4.6, pp. 572-573). A fixture declares each supported parameter's width; a successful payload must equal that width times the selected axis count, including M=-1. Axis errors produce documented completion 4; invalid parameter numbers remain explicit completion-3 fixture outcomes because the local PMC manual delegates the valid parameter set to the separate CNC Parameter Manual.

Function 323 writes real-type CNC parameters using six bytes per selected axis: signed 16-bit decimal position followed by signed 32-bit value (§5.4.9, pp. 580-583). The low-speed handler validates selected-axis count and expected input length, waits for a response bound to the request and fixture revision, requires an exact payload echo on success, and applies documented completion/W1 behavior. Parameter existence and decimal-range errors remain fixture-selected because the corresponding CNC Parameter Manual is not in this repository.

Function 321 reads the same real-parameter representation at high speed (§5.4.8, pp. 576-579): request decimal positions are carried per selected axis, and each six-byte result must echo that position before its signed 32-bit value is accepted. It validates axis selection, fixed per-axis result width and same-scan fixture timing; CNC parameter existence and decimal-position errors use documented fixture outcomes.

Function 26, "Reading the actual velocity of controlled axes," is described in section 5.5.1 (printed pages 642-643). It reads composite velocity as one unsigned four-byte value; input data number and attribute are both zero, output length is four, and the only documented completion is 0. Runtime reads require an explicit current-cycle response fixture.

Function 32, "Reading modal data," is high-speed (§5.4.19, printed pages 600-609). N=0..33 selects one modal type; N=-1 reads groups 0..31 collectively. M=0 selects current block and M=1 next block; M=2 is reserved. One group returns two bytes; collective mode returns 2*n bytes for 1..32 effective groups. Completion 0/3/4 reports success/invalid data number/invalid block selector. The modal-code mapping varies by CNC series, so response bytes come from an exact fixture and are not reinterpreted.

Function 33, "Reading diagnosis data," is a low-speed response (§5.4.20, printed pages 610-611). N is the diagnosis number; M=0 selects no axis, 1..n selects one axis, and -1 selects all axes. Output width depends on the diagnosis type: 1/2/4 bytes for bit-or-byte/word/double-word, or 6 bytes for floating data (2-byte decimal point plus 4-byte value), multiplied by selected axes for M=-1. Completion 0/3/4 means success/invalid diagnosis number/invalid axis. The supported diagnostic list and payload byte order are not specified here, so the fixture declares each diagnosis width and supplies exact response bytes; the runtime preserves those bytes without interpreting them.

Function 156, "Reading diagnosis data (specific number only)," is high-speed (§5.4.21, printed pages 612-613). This manual documents only diagnosis number 445 (spindle position), data type two-word spindle, valid range 0..4095. M selects no axis, one axis, or all configured axes as documented for diagnosis reads. Output is four bytes per selected spindle. Completion 0/3/4 indicates success/invalid diagnosis number/invalid axis. The manual does not specify byte order, so the handler preserves the exact four-byte fixture payload without inferring a representation.

Functions 59 and 60 read/write P-code macro variables (§§5.4.22-23, printed pages 614-618). N is signed 32-bit and selects 10000..19999 or 20000..89999; code 59 uses M for decimal places 0 or 1..8 and returns six bytes at offset 12: signed 32-bit mantissa plus signed 16-bit decimal-place result. Completion 3 means invalid N and 4 means mantissa out of range; the manual gives no completion for invalid M, so it is rejected without a simulated response. Code 60 requires M=0, input length six and the same six-byte data layout at offset 12. WINDR/59 is high-speed and accepts only same-cycle fixtures; WINDW/60 is low-speed, waits for a matching delayed fixture and echoes the six input bytes on success. Missing macro-executor option produces documented completion 6 on code 60. Error responses are empty and commits are atomic. Unsupported completion precedence for multiple simultaneous invalid conditions is rejected rather than guessed.

Function 139 writes the CNC clock date, time or both (§5.4.28, printed pages 627-629). N=0/1 uses L=6 for signed 16-bit year/month/day or hour/minute/second, and N=-1 uses L=12 for both; M must be zero. The handler checks documented component ranges, waits for a matching low-speed response fixture, echoes the input fields on success and exposes completions 0/2/3/5. Invalid date combinations that the manual does not specify beyond component ranges are not further inferred.

Function 150 enters a 4-byte unsigned spindle or next tool number on the CNC program-check screen (§5.4.26, printed page 624). N=0 selects the spindle tool number and N=1 the next tool number; M=0 and L=4 are required. CNC parameters 3108#2 and 13200#1 must both be enabled, represented by the explicit `program-check-screen-input` fixture option. The handler uses a delayed response fixture, echoes the four input bytes on success and supports documented completions 0/2/3; absent option settings fail explicitly because the manual specifies no completion for that case.

Function 33, "Reading diagnosis data," is a low-speed response (§5.4.20, printed pages 610-611). N is the diagnosis number; M=0 selects no axis, 1..n selects one axis, and -1 selects all axes. The output width depends on the diagnosis type: 1/2/4 bytes for bit-or-byte/word/double-word, or 6 bytes for floating data (2-byte decimal point plus 4-byte value), multiplied by the selected axes for M=-1. Completion 0/3/4 means success/invalid diagnosis number/invalid axis. Since the supported diagnostic list and payload byte order are not specified here, the fixture explicitly declares each diagnosis width and supplies exact response bytes; the runtime preserves those bytes without interpreting them.

Function 27, "Reading the absolute position (absolute coordinates) of controlled axes," is described in section 5.5.2 (printed pages 643-644). Data number is zero; attribute 1..n selects an axis and -1 selects all axes. Output is signed binary, four bytes per axis, up to 32 bytes, with completion 0 or 4. Absolute positions are supplied only by exact response fixtures and are never inferred from machine coordinates.

Function 28, "Reading the machine position (machine coordinates) of controlled axes," is described in section 5.5.3 (printed pages 644-646) and remains the HIEN R700 regression. Data number is zero; attribute 1..n selects an axis and -1 selects all axes. Output is signed binary, four bytes per selected axis, with completion 0 or 4. The manual does not state byte order explicitly; do not generalize a byte-order assumption to other codes.

Function 29, "Reading a skip position (stop coordinates of skip operation (G31)) of controlled axes," is described in section 5.5.4 (printed pages 647-648). It uses the same axis selection and signed output length as function 27, but requires independent skip-position fixture values because they cannot be derived from current coordinates.

Functions 30 and 31 read servo delay and acceleration/deceleration delay in sections 5.5.5-5.5.6 (printed pages 649-652). Both accept data number 0 (input unit) or 1 (detection unit), and attribute 1..n or -1 for all axes. Results are signed four-byte values per axis, with completion 0, 3 for invalid data number, or 4 for invalid axis selection. Fixture keys include both data number and axis attribute.

Function 34 reads feed-motor load-current A/D conversion data under section 5.5.7 (printed pages 653-654): data number 2, one axis selected by attribute, two-byte signed value in the documented -6554..6554 range, and completion 0/3/4. The manual states that Cs-axis data is unavailable; response data remains fixture-supplied and is never inferred from another sensor value.

Function 50 reads actual spindle speed under section 5.5.8 (printed page 655): data number and attribute are zero, output is one unsigned four-byte value in 1/min, and completion 0. The value comes only from an exact current-cycle fixture response.

Functions 74, 75 and 91 now also have individual schema entries: relative coordinates (section 5.5.9, pp. 656-657), remaining travel (section 5.5.10, pp. 657-659), and per-axis actual velocity (section 5.5.11, pp. 660-661). Each selects one axis or all axes and returns signed four-byte values; their controller-setting-dependent units remain fixture supplied. Completion 0/4 is documented for each.

Function 138 reads serial-spindle speeds (section 5.5.12, printed pages 661-664). It returns signed four-byte values per selected spindle and supports the documented ordinary spindle selectors and position-coder-less selectors. The fixture declares the spindle count (1-4); invalid selections produce completion 4. Results remain exact fixture data.

WINDW function 152 writes the torque limit of a controlled axis (§5.5.13, printed pages 665-666). It requires data number 0, a valid axis in the data attribute, a two-byte value from 0 through 255 with high byte zero, and CNC parameter 6286#0 enabled. Completion 0 means success, 4 means invalid axis, and 113 means the CNC state prohibits writing. This code is one of the explicit WINDW dispatch paths; the 123-code inventory and current test evidence are tracked separately in the conformance manifest. Its presence does not imply complete independent coverage of the other WINDW entries.

Functions 153, 206 and 207 now have individual manual schemas. Function 153 reads serial-spindle load information (§5.5.14, pp. 667-668): data number N selects spindle 1-4 or a documented spindle group, M is zero, and the result is unsigned two-byte data per selected spindle. The runtime handler uses an explicit spindle-count fixture and exact high-speed response bytes. Function 206 reads or resets chopping data (§5.5.15, pp. 669-671): N=0 resets stroke count, N=1 reads a signed two-byte count, and N=2..4 read signed four-byte positions; it requires the chopping option and documents completion 0/1/3/6. Function 207 reads servo actual speed (N=11, signed four-byte), OVC thermal simulation (N=14, signed two-byte) or torque command (N=15, signed two-byte normalized -6554..6554), for one or all axes (§5.5.16, pp. 672-676); completion is 0/3/4. The runtime handler uses axis-count metadata and exact fixtures for successful values, with manual-defined invalid-number/axis completions. Function 211 reads estimated disturbance torque for servo axes (N=0) or serial spindles (N=1), signed two-byte per selected axis/spindle; it requires the abnormal-load-detection option and completion is 0/4 (§5.5.17, pp. 677-681). Its runtime handler requires exact response fixtures and explicit axis/spindle counts. The manual does not specify byte order for these data layouts. Function 206 has a fixture-timed low-speed handler; completion and result bytes are committed atomically when the declared response arrives.

Function 226 reads fine-torque statistical results (§5.5.18, pp. 682-683): target axes are selected by N or N=-1 for all, M=0, and each axis returns signed two-byte average, maximum and distribution values. Function 232 reads fine-torque store counters, latest values, and bounded stored/sample ranges (§5.5.19, pp. 684-689). The latter uses N for the operation/target axis, M for stored versus sampled data, and an input length of six bytes for signed 32-bit start index plus signed 16-bit count (1..120); returned range data is signed 16-bit and output length varies with actual returned items. Both require the Fine torque sensing option and CNC parameters 6360..6363 for target axes. Function 226 has a fixture-backed high-speed handler that reads exact statistical payloads using configured target-axis metadata. Function 232 also has a fixture-backed high-speed handler for store counters, latest values and variable stored/sample ranges. The range handler validates target axes, M, the six-byte input length, start-index bounds, item count 1..120 and even response width, then atomically returns the echoed start/count and exact fixture values.

Functions 249, 413, 414 and 428 have schemas transcribed from §§5.5.20-5.5.23 (pp. 690-698). Function 249 writes relative-coordinate presets (N=0, M=one axis or -1, signed four-byte values, low-speed, completion 0/4/5). Function 413 reads three-dimensional error-compensation values by point and compensation axis, signed two-byte values in -128..127, low-speed, completion 0/1/3/4/6. Function 414 writes the same values, with input length two bytes per selected axis and completion 0/1/2/3/4/5/6. Both 413/414 require the corresponding option. Function 428 reads machine position without or with servo-delay compensation (N=0/1), for one or all axes, signed four-byte values, high-speed, completion 0/3/4/13. Its runtime handler requires an explicit axis-count and response fixture, including CNC-busy completion 13.

For supported multi-path CNCs, section 5.3.1 (printed page 556) specifies offsets +1000 through +9000 for paths 2-10. Controller support is a required predicate.

Common window header (section 5.1): function code at +0, completion at +2, data length at +4, data number at +6, data attribute at +8, data at +10. Common completion values catalogued here are 0 normal, 1 invalid function code, 2 invalid length, 3 invalid number, 4 invalid attribute, 5 invalid data, 6 missing option, 7 write protected, and 113 CNC state prohibits writing. The manual does not state that every code uses every completion value.

| Code | Description | Response | Direction |
| ---: | --- | --- | --- |
| 0 | Reading CNC system information | high | read |
| 13 | Reading a tool offset | high | read |
| 14 | Writing a tool offset | low | write |
| 15 | Reading a work piece origin offset value | high | read |
| 16 | Writing a work piece origin offset value | low | write |
| 17 | Reading a parameter | high | read |
| 18 | Writing a parameter | low | write |
| 19 | Reading setting data | high | read |
| 20 | Writing setting data | low | write |
| 21 | Reading a custom macro variable | high | read |
| 22 | Writing a custom macro variable | low | write |
| 23 | Reading the CNC alarm status | high | read |
| 24 | Reading the current program number | high | read |
| 25 | Reading the current sequence number | high | read |
| 26 | Reading the actual velocity of controlled axes | high | read |
| 27 | Reading the absolute position (absolute coordinates) of controlled axes | high | read |
| 28 | Reading the machine position (machine coordinates) of controlled axes | high | read |
| 29 | Reading a skip position (stop coordinates of skip operation (G31)) of controlled axes | high | read |
| 30 | Reading the servo delay for controlled axes | high | read |
| 31 | Reading the acceleration/deceleration delay on controlled axes | high | read |
| 32 | Reading modal data | high | read |
| 33 | Reading diagnosis data | low | read |
| 34 | Reading the feed motor load current value (A/D conversion data) | high | read |
| 38 | Reading the tool life management data (tool group number) | high | read |
| 39 | Reading tool life management data (number of tool groups) | high | read |
| 40 | Reading tool life management data (number of tools) | high | read |
| 41 | Reading tool life management data (tool life) | high | read |
| 42 | Reading tool life management data (tool life counter) | high | read |
| 43 | Reading tool life management data (tool length compensation number (1): Tool number) | high | read |
| 44 | Reading tool life management data (tool length compensation number (2): Tool order number) | high | read |
| 45 | Reading tool life management data (cutter radius compensation number (1): Tool number) | high | read |
| 46 | Reading tool life management data (cutter radius compensation number (2): Tool order number) | high | read |
| 47 | Reading tool life management data (tool information (1): Tool number) | high | read |
| 48 | Reading tool life management data (tool information (2): Tool order number) | high | read |
| 49 | Reading tool life management data (tool number) | high | read |
| 50 | Reading the actual spindle speed | high | read |
| 59 | Reading the P-code macro variable | high | read |
| 60 | Writing the P-code macro variable | low | write |
| 74 | Reading the relative position on a controlled axis | high | read |
| 75 | Reading the remaining travel | high | read |
| 76 | Reading CNC status information | high | read |
| 90 | Reading the current program number (8-digit program numbers) | high | read |
| 91 | Reading the actual velocity of each controlled axes | high | read |
| 138 | Reading actual spindle speeds | high | read |
| 139 | Writing clock data (date and time) | low | write |
| 150 | Entering data on the program check screen | low | write |
| 151 | Reading clock data (date and time) | high | read |
| 152 | Entering torque limit data for the digital servo motor | low | write |
| 153 | Reading load information of the spindle motor (serial interface) | high | read |
| 154 | Reading a parameter | high | read |
| 155 | Reading setting data | high | read |
| 156 | Reading diagnosis data (specific number only) | high | read |
| 160 | Reading the tool life management data (tool life counter type) | high | read |
| 163 | Registering the tool life management data (tool group) | low | write |
| 164 | Writing the tool life management data (tool life) | low | write |
| 165 | Writing the tool life management data (tool life counter) | low | write |
| 166 | Writing the tool life management data (tool life counter type) | low | write |
| 167 | Writing tool life management data (tool length compensation number (1): Tool number) | low | write |
| 168 | Writing tool life management data (tool length compensation number (2): Tool order number) | low | write |
| 169 | Writing tool life management data (cutter radius compensation number (1): Tool number) | low | write |
| 170 | Writing tool life management data (cutter radius compensation number (2): Tool order number) | low | write |
| 171 | Writing the tool life management data (tool information (1): Tool number) | low | write |
| 172 | Writing the tool management data (tool condition (2): Tool order number) | low | write |
| 173 | Writing the tool life management data (tool number) | low | write |
| 200 | Reading the tool life management data (tool group number) (8-digit tool number) | high | read |
| 201 | Reading tool life management data (tool information (1): Tool number) (8-digit tool number) | high | read |
| 202 | Registering tool life management data (tool group number) (8-digit tool number) | low | write |
| 206 | Reading a chopping data | low | read |
| 207 | Reading the actual speed of servo motor | high | read |
| 211 | Reading the estimate disturbance torque data | high | read |
| 226 | Reading a fine torque sensing data (statistical calculation results) | high | read |
| 227 | Reading tool life management data (tool length compensation number (1): Tool number) (8-digit tool number) | high | read |
| 228 | Reading tool life management data (cutter radius compensation number (1): Tool number) (8-digit tool number) | high | read |
| 229 | Writing tool life management data (tool length compensation number (1): Tool number) (8-digit tool number) | low | write |
| 230 | Writing tool life management data (cutter radius compensation number (1): Tool number) (8-digit tool number) | low | write |
| 231 | Writing tool life management data (tool information (1): Tool number) (8-digit tool number) | low | write |
| 232 | Reading a fine torque sensing data (store data) | high | read |
| 249 | Presetting the relative coordinate | low | write |
| 321 | Reading a real type parameter | high | read |
| 323 | Writing a real type parameter | low | write |
| 324 | Deleting the tool life management data (tool group) | low | write |
| 325 | Deleting the tool life management data (tool data) | low | write |
| 326 | Deleting the tool life management data (tool life counter and tool information) | low | write |
| 327 | Writing the tool life management data (arbitrary group number) | low | write |
| 328 | Writing the tool life management data (remaining tool life) | low | write |
| 329 | Exchanging tool management data numbers in a magazine management table | low | write |
| 330 | Searching for a free pot | low | read |
| 331 | Registering new tool management data | low | write |
| 332 | Writing tool management data | low | write |
| 333 | Deleting tool management data | low | write |
| 334 | Reading tool management data | low | read |
| 335 | Writing a specified type of tool management data | low | write |
| 366 | Searching for tool management data | low | read |
| 367 | Shifting tool management data | low | write |
| 395 | Reading the pitch error compensation data | high | read |
| 396 | Writing the pitch error compensation data | low | write |
| 397 | Searching for a free pot (oversize tools supported) | low | read |
| 409 | Reading the total tool life data | low | read |
| 413 | Reading the three-dimensional error compensation data | low | read |
| 414 | Writing the three-dimensional error compensation data | low | write |
| 419 | Writing tool management data by specified data | low | write |
| 420 | Deleting tool management data by specified data | low | write |
| 421 | Reading tool management data by specified data | low | read |
| 422 | Writing each tool management data by specified data | low | write |
| 423 | Writing magazine property data | low | write |
| 424 | Reading magazine property data | low | read |
| 425 | Writing pot property data | low | write |
| 426 | Reading pot property data | low | read |
| 427 | Searching for a free pot by specified data | low | read |
| 428 | Reading the actual machine position of controlled axes | high | read |
| 429 | Reading a tool geometry data | low | read |
| 430 | Writing a tool geometry data | low | write |
| 431 | Tool figure making instruction for 3D interference check function | low | write |
| 432 | Moving tool management data numbers in a magazine management table | low | write |
| 433 | Reading detailed information of CNC alarm | low | read |
| 434 | Reading free number of Multi edge group / Tool offset | high | read |
| 436 | Command for changing the interference object for 3D interference check function | low | write |
| 437 | Reading a custom macro variable (variable number extension) | low | read |
| 438 | Writing a custom macro variable (variable number extension) | low | write |
| 439 | Writing edge data | low | write |
| 440 | Reading edge data | low | read |
| 441 | Writing each edge data | low | write |
| 442 | Reading the total tool life data of an edge | low | read |
