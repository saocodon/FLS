# Implementation Plan: Mô phỏng FANUC PMC Ladder từ mnemonic

**Branch**: `001-ladder-mnemonic-simulator` (định danh feature do Spec Kit trả về; thư mục hiện chưa phải Git repository, không có branch Git thực tế)

**Date**: 2026-11-12 (đồng bộ cho HIEN.txt) | **Spec**: [spec.md](spec.md)

**Input**: `specs/001-ladder-mnemonic-simulator/spec.md`, FR-001–059/SC-001–020. US1/2/3/6/7/8 hoạt động; chỉ US4/5 trong [deferred-scope.md](deferred-scope.md) vẫn hoãn.

## Summary

Hoàn thiện ứng dụng desktop Windows chạy offline để mở trực tiếp tệp FANUC LADDER-III full-options `HIEN.txt`, đọc symbol/comment, nạp và vẽ 696 network, mô phỏng toàn bộ 26 loại functional instruction thực tế, sửa Ladder và Save As tệp nhập lại được. Đồng thời hoàn thiện toàn bộ 230 mã SUB Chương 4 (218 mã hoạt động, 12 legacy NOP), gồm bảy SUB CNC với fixture xác định và mọi function code Chương 5 liên quan. US1/2/3/6/7/8 hoạt động; không hiện thực debugger, project/snapshot hay trình kịch bản người dùng.

Các quyết định cần thiết để thực thi mà không hỏi lại được chốt ở [implementation-mandate.md](implementation-mandate.md). Thứ tự HIEN trước là ưu tiên tích hợp, không phải điều kiện dừng; T141/SC-001/019/020 là cổng độ phủ cuối cùng. Mâu thuẫn giữa mục sách được giải theo thứ tự nguồn ở tài liệu này và phải có fixture kiểm chứng.

Dùng Python 3.13 và PySide6/Qt Widgets. Engine Python độc lập Qt chạy trong child process Windows spawn, có đồng hồ ảo và lệnh điều khiển được xác nhận tại ranh giới thực thi. Metadata instruction registry dùng chung cho kiểm tra, trình chạy, trợ giúp và sơ đồ. Các quyết định cùng nguồn chính thức ở [research.md](research.md); danh mục đầy đủ ở [instruction-catalog.md](instruction-catalog.md).

## Technical Context

**Language/Version**: CPython 3.13.x; `.venv` hiện là 3.13.5, giữ nguyên. Hệ thống có Python 3.14 nhưng chưa chọn làm runtime nghiệm thu.

**Primary Dependencies**: PySide6 6.12.0 / Qt 6; Python standard library gồm multiprocessing, dataclasses, enum, struct, codecs, unittest. Setuptools cho packaging nguồn/editable install. Baseline 2026-11-09 đã import/chạy PySide6 trong `.venv`; phiên bản và môi trường đo được lưu trong báo cáo hiệu suất.

**Storage**: Bộ nhớ phiên trong RAM; `FanucDocument` giữ raw bytes/section của full-options và Save As chỉ thay network Ladder đã sửa. Nguồn đơn giản dùng UTF-8. Không database, lưu dự án, snapshot, lịch sử trace hoặc định dạng kịch bản người dùng.

**Testing**: unittest cho parser, semantics/conformance, memory/force, timers/scheduler, control-flow, bảy CNC và từng Chapter 5 function code liên quan, protocol và byte-preserving export; QtTest cho liên kết UI và smoke test Windows spawn. `HIEN.txt` gốc là fixture end-to-end: load 696 network, 26 loại, 1.000 scan với điểm đo độc lập, DISPB/WINDR, chỉnh sửa/round-trip; benchmark SC-003/004/009–011/018. Golden expected values độc lập với handler, có dẫn mục/trang sách.

**Target Platform**: Windows 10/11 x86-64, Python 3.13, chạy nguồn qua `.venv/Scripts/python.exe -m fls`; 4 lõi/8 GB RAM cho nghiệm thu. Gói installer/exe không thuộc đợt này.

**Project Type**: Desktop application với simulation engine thuần Python và renderer Ladder vector nội bộ.

**Performance Goals**: 10.000 lệnh hoàn thành/chu kỳ, 200 hàng I/O/bộ nhớ hiển thị; p95 Pause/Stop/force <=200 ms, p95 cập nhật tín hiệu <=250 ms; Stop khi lặp <=1 giây. Snapshot vẽ tối đa 20 lần/giây, engine không phụ thuộc tốc độ vẽ. Không cam kết mọi chương trình lớn chạy đúng nhịp 4 ms trên CPU thật.

**Performance review 2026-11-09**: Bổ sung FR-037–040 và SC-009–011 cho 100/300/1.000 mạng. Xem [performance-review.md](performance-review.md) và baseline JSON; các thay đổi kiến trúc bên dưới là đề xuất cần triển khai/đo lại, chưa được đánh dấu hoàn thành. Mục tiêu cuộn p95 <=33 ms khi Paused, <=50 ms khi Running; cập nhật model UI p95 <=10 ms, vẫn giữ SC-003/004.

**Constraints**: Offline khi sử dụng, giao diện tiếng Việt; 4/8 ms thời gian ảo; worker sở hữu dữ liệu; không GUI từ child; lệnh dài có checkpoint và commit nguyên tử; không chạy opcode lạ hoặc CNC không đủ option/fixture. Tài liệu cục bộ B-64513EN/01 là chuẩn, không lấy semantics IEC thay thế.

**Scale/Scope**: Một cửa sổ/phiên/PMC tại một thời điểm; Memory A/B/C/D và profile `0i-F PMC(MEM-B)` đọc từ `%@0`. Có 24 lệnh cơ bản, 218 SUB hoạt động (gồm 7 CNC), 12 NOP tương thích, không còn SUB hoãn. `HIEN.txt` có 696 network và 26 loại functional instruction, ưu tiên làm chuẩn tích hợp; cổng độ phủ toàn chương riêng theo FR-059/SC-019–020.

## Lộ trình tích hợp HIEN.txt (FR-041–055)

1. **Tài liệu và nguồn**: Giữ `FanucDocument` raw/section; truyền profile `%@0`, symbol/comment `%@2-C2`, message `%@4` tới compiler/renderer/worker qua cấu trúc có phiên bản. Cố định quy tắc mã hóa và Save As theo [contracts/mnemonic.md](contracts/mnemonic.md); không sửa section khác, không dùng `latin-1` fallback như bằng chứng đã xác định code page.
2. **Compiler**: Xây AST hai tầng `Network → Instruction/FunctionalBlock` với `SourceSpan` đủ header/PRM/inline/net comment. Parse 696 network theo tiền tố `Nxxxxx:`, TMR/SUB 3, DEC/SUB 4 và mọi SUB trong tệp bằng schema có arity/kiểu/miền/điều kiện. Recovery tại ranh giới network/block; không nuốt lệnh sau lỗi. Validate stack riêng network và kiểm tra END1/END2/CALL/SP/SPE sau khi AST đầy đủ. Chỉ phát `CompiledProgram` khi không lỗi.
3. **Runtime**: Gắn profile `0i-F PMC(MEM-B)` với memory/option/timer/counter và scheduler level; triển khai 26 loại HIEN rồi đủ 218 mã hoạt động, dùng chung R/Z/W1/cờ theo manual. CALL/SP/SPE có call frame và watchdog; các khối dữ liệu commit nguyên tử. DISPB dùng `%@4` + A bits; sáu CNC còn lại dùng fixture request/response theo function, option và virtual-time, gồm WINDR/51 function 28 machine-coordinate. Không có fixture bắt buộc thì pending/fault/chẩn đoán theo sách, không sinh giá trị CNC tùy ý.
4. **UI và xuất**: Sau LOAD hợp lệ, dựng đồ thị có chân vào/ra cho SUB, nhánh, net comment và liên kết source. Khi thất bại báo mã/dòng/nguyên nhân, giữ tệp mở và bản nạp cũ. Cung cấp bốn chế độ nhãn, force theo node. Sửa sơ đồ ↔ mnemonic theo network, diff/undo/redo, Save As giữ nguyên mọi byte metadata/section ngoài network Ladder được sửa; phân biệt kiểm tra nội bộ với import bên ngoài nếu người dùng cung cấp bằng chứng.
5. **Cổng nghiệm thu**: Kiểm kê `HIEN.txt` nguyên gốc, so sánh expected states độc lập qua ít nhất 1.000 scan và các điểm đo DISPB/WINDR/CALL/timer/counter; kiểm tra UI 696 network và hiệu năng; kiểm tra Save As byte-identical/edited diff và metadata nguyên vẹn. Import bằng LADDER-III là kiểm tra bổ sung do người dùng thực hiện, không phải cổng implement.

**Phụ thuộc**: Parser/schema → validator/graph/profile → runtime/worker → UI/editor/export → hồi quy. US7 đọc tệp đạt độc lập sau parser/metadata; US3 hoàn tất khi runtime và 26 loại đạt; US8 hoàn tất sau validator/network serializer và kiểm thử byte-preservation. FANUC import ngoài là nghiệm thu tùy chọn của người dùng. Không đánh dấu SC-018 dựa vào mở tệp hoặc render tĩnh.

## Đề xuất cải tiến hiệu suất sau baseline 2026-11-09

1. **Bố cục và chỉ mục ổn định**: Compile/build_rungs/layout một lần khi nạp nguồn; tạo ID phần tử, địa chỉ đã parse, kích thước từ font metrics và mỗi mạng có hình học/hitbox cục bộ. Dùng scene spatial index Qt để chỉ tìm phần tử gần vị trí nhấn; tra menu bằng chỉ mục địa chỉ O(1). Tạo trace/marks/forces lookup đúng một lần cho mỗi ảnh quan sát, không dựng dict cho mỗi tiếp điểm. Chỉ invalidation bố cục khi nguồn/font/DPI thay đổi. Bảo toàn trạng thái cuộn, zoom, chọn và menu force khi nhận ảnh mới.
2. **Canvas theo viewport**: Renderer dùng một QGraphicsItem QPainter cho mỗi mạng (không item riêng từng primitive); Qt clip paint theo viewport và scene index hỗ trợ hit-test cục bộ. Hình học logic giữ vector, tiếp điểm/coils hit-test theo ID/address. Chỉ paint mạng được viewport lộ ra; clip phần dây/rail ngoài viewport. Cache phần tĩnh theo ID/layout và cập nhật vùng mạng có trạng thái đổi. Dùng MinimalViewportUpdate thay FullViewportUpdate cho mọi frame. Nếu đổi sang QAbstractScrollArea trong tương lai, giữ cùng kết quả hình học/trạng thái. Khung cuộn/pan không bị giới hạn bởi 20 Hz xuất bản trạng thái.
3. **Engine và lấy mẫu I/O**: Profile-D hiện lấy mẫu 8.960 byte X/F/M mỗi scan bằng vòng lặp tạo Address/kiểm tra miền/read/dict. Đề xuất giữ ảnh snapshot bất biến theo các khoảng byte hợp lệ, sao chép theo khối bằng bytes/bytearray và tái dùng metadata offset/mask đã kiểm tra khi compile. Không chỉ lấy mẫu địa chỉ đang thấy: địa chỉ gián tiếp, force/release và các scan level phải dùng cùng ảnh nhất quán. Truy cập nội bộ nhanh chỉ bỏ kiểm tra lặp với toán hạng tĩnh đã xác thực; địa chỉ động vẫn kiểm tra miền/profile. Đối chiếu raw/live-effective/sampled-effective, cạnh và xung trước khi nhận backend tối ưu.
4. **Lịch chạy và kênh quan sát**: Engine tiến scan độc lập với QTimer UI hiện đang gửi RUN một scan sau Ack rồi chờ 110 ms. Giữ checkpoint xử lý command và watchdog; phát ảnh quan sát tối đa 20 Hz qua mailbox hữu hạn, Ack tách riêng. Cache tập địa chỉ quan sát theo chương trình/subscription, không quét lại mọi instruction cho mỗi ảnh. Có thể dùng ảnh đầy đủ mới nhất; nếu dùng delta phải kèm session/base/sequence và đồng bộ lại khi thiếu base, không bỏ delta gây mất force hoặc giá trị. Ảnh Pause/Stop/Fault cuối phải được chuyển tới UI; bỏ ảnh trung gian không được bỏ việc thực thi scan hay checkpoint.
5. **Native chỉ khi còn điểm nghẽn**: Sau các bước trên, profile lại trên cùng ma trận tải và đo end-to-end Windows. Chỉ đưa vòng lặp còn nóng sang Cython/Rust/C++ nếu có bằng chứng, giữ contract giao tiếp và dùng reference Python/expected fixtures độc lập để kiểm chứng. Mọi khẳng định “gần C” phải có chương trình native tương đương, cùng semantics/tải/máy và tỷ lệ đo được; hiện chưa có so sánh đó.

Nghiệm thu theo SC-009–011 và SC-003/004, không chỉ theo FPS trung bình. Đo riêng thời gian nhận/cập nhật model, paint, IPC và từ input/Ack đến khung hiển thị; dùng ít nhất 100 sự kiện/30 giây sau warm-up. Kiểm tra phần tử ra/vào viewport, đổi nguồn, font/DPI/zoom, giữ menu đang mở, lực ON/OFF và I/O sampled khi canvas không hiện phần tử. Bộ benchmark là công cụ phát triển, không mở lại trình kịch bản/trace history của US4/US5.

## Constitution Check

*GATE trước Phase 0 và sau Phase 1.*

| Kiểm tra | Trước nghiên cứu | Sau thiết kế |
| --- | --- | --- |
| Đọc constitution | Đã đọc `.specify/memory/constitution.md`; còn placeholder | Không thêm/suy diễn nguyên tắc từ ví dụ template |
| Phạm vi theo yêu cầu mới | US1/2/3/6/7/8 active; chỉ US4/5 deferred | Bảy CNC có task/fixture; 218 active + 12 legacy NOP |
| Quyết định kiến trúc còn thiếu | Đưa runtime, scheduling, force, boundary vào nghiên cứu | Đã giải quyết trong research và contracts; không blocker cần hỏi người dùng |
| Độ đúng nguồn | Cần dẫn chiếu semantics và lỗi in | Có catalog, errata, quy tắc registry và conformance gates |

**Kết quả**: PASS ở cả hai lần kiểm tra đối với workflow hiện tại. Constitution chưa phê chuẩn nên không có project-specific constitutional rules để chứng nhận; việc giữ template không phải lỗi chặn tự suy diễn. Không có `.specify/extensions.yml`, không có before/after hook.

## Project Structure

### Documentation (this feature)

```text
specs/001-ladder-mnemonic-simulator/
├── spec.md
├── deferred-scope.md
├── plan.md
├── research.md
├── instruction-catalog.md
├── cnc-function-codes.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── mnemonic.md
│   ├── engine-protocol.md
│   └── ui.md
├── checklists/requirements.md
└── tasks.md                  # checklist hiện có và increment HIEN
```

### Source Code (repository root)

Cấu trúc dưới đây là đích thiết kế; một phần đã có mã, các module còn thiếu được đánh task riêng.

```text
pyproject.toml
requirements.lock
src/fls/
├── __init__.py
├── __main__.py               # guarded entry, spawn-safe
├── application.py            # Qt + worker lifecycle
├── domain/
│   ├── addresses.py
│   ├── program.py
│   ├── memory.py
│   ├── profile.py
│   └── diagnostics.py
├── compiler/
│   ├── lexer.py
│   ├── parser.py
│   ├── validator.py
│   └── ladder_graph.py
├── instructions/
│   ├── registry.py
│   ├── basic.py
│   ├── timers.py
│   ├── counters.py
│   ├── transfer.py
│   ├── tables.py
│   ├── comparison.py
│   ├── bitwise.py
│   ├── conversion.py
│   ├── arithmetic.py
│   ├── control.py
│   └── rotation.py
├── engine/
│   ├── session.py
│   ├── scheduler.py
│   ├── inputs.py
│   ├── force.py
│   ├── worker.py
│   └── protocol.py
├── ui/
│   ├── main_window.py
│   ├── source_editor.py
│   ├── ladder_scene.py
│   ├── io_model.py
│   ├── memory_model.py
│   ├── force_model.py
│   ├── timer_counter_model.py
│   └── diagnostics_model.py
└── resources/
    ├── profiles/             # source-audited A/B/C/D metadata
    └── help/                 # Vietnamese instruction help + manual references
examples/
├── basic.mnemonic
├── branching.mnemonic
├── timers.mnemonic
├── counters.mnemonic
└── control_flow.mnemonic
tests/
├── unit/
├── conformance/              # per-opcode/SUB fixtures + coverage manifest
├── integration/
├── ui/
└── performance/
```

**Structure Decision**: Một package có engine/domain/compiler độc lập UI, tránh backend hoặc IPC qua mạng. Các nhóm instruction là module nội bộ dùng chung memory/registry. Thêm `domain/fanuc_document.py`, metadata/network model và `engine/cnc_fixture.py` cùng các handler `cnc_display/external/window/axis/position.py` cho bảy lệnh; không tạo dịch vụ CNC thật, debugger hay project.

## Phase 0 — Research complete

[research.md](research.md) chốt stack, process boundary, input images, scheduler xác định, timer precision, force, testing và storage. Hai tác vụ nghiên cứu được tách theo workflow skill: stack/runtime và nguồn instruction/manual. Không cài package hoặc thay runtime trong bước nghiên cứu.

Điểm rủi ro đã giải quyết ở mức thiết kế:

- Level-2 X/F/M input image giữ qua các phần chia; force nằm trên ảnh đọc, không bị chậm tới scan sau.
- Level 3 chỉ nhận budget sau phần chia level 2 cuối, không sau mọi chu kỳ.
- Số phần chia scan level 2 được đo từ quota xác định, không hứa cố định khi chương trình có jump/call.
- Timer theo từng loại và thời gian ảo; không nhầm preset rounding với lưới sự kiện đầu vào.
- Đúng các lỗi in RNGD/220, FBCD/316–318 và SUBSD/324 theo bảng chi tiết; không dùng header sai.

## Phase 1 — Design complete

### Compiler and instruction metadata

Pipeline: simple UTF-8 source hoặc full-options raw sections → document/profile/message context → network/block AST có spans → basic, direct TMR/DEC hoặc SUB+typed continuation → control-flow/stack validation → immutable compiled instructions + level/subprogram map + source-to-Ladder graph. Validate all code even nếu một nhánh chưa được chạy. Nạp chỉ tại Stopped, bằng giao dịch: lỗi giữ bản nạp cũ.

Mỗi registry entry bắt buộc có source reference, arity/ordered pins, param constraints, profile compatibility, read/write/effect specification, state/reset policy và conformance case IDs. Catalog hiện chốt tên/SUB/phạm vi; việc chép đủ bảng tham số/giới hạn từng lệnh từ sách là công việc hiện thực trước khi bật handler. Thiếu metadata hoặc case là lỗi build/coverage, không kích hoạt một phần rồi ghi “supported”.

Ladder graph được dựng bằng các network AST có source spans và điểm tách nhánh PUSH/POP/STK; giữ thứ tự đầu ra và SUB với chân ACT/RST/W1/operand. Không dùng cách tách đơn giản mỗi WRT thành rung độc lập nếu làm mất nhánh chung. Các edge/element có ID ổn định trong một bản nạp; cập nhật energized/skipped/unknown theo lần chạy. Sửa đồ họa qua giao dịch network đồng bộ với mnemonic.

### Runtime, memory and determinism

Chi tiết entity ở [data-model.md](data-model.md); state/transport ở [contracts/engine-protocol.md](contracts/engine-protocol.md). Một worker giữ raw memory bytes, input images, force masks, stacks, per-site edge/timer state, PCs, virtual time, schedule và pulse queue. Scalar/chunk writes đi qua một memory abstraction để bit/byte/word/dword không lệch dữ liệu. System flags dùng đúng vùng profile, được bảo vệ khỏi ghi/force thủ công.

Chạy liên tục hoặc hữu hạn. Số chu kỳ/scan hữu hạn đếm các đơn vị hoàn thành từ trạng thái hiện tại, tự Pause khi đạt; không có single-instruction stepping. Một SUB và operand là một đơn vị commit; chuẩn bị kết quả lớn vào vùng tạm và kiểm tra điều khiển giữa chunk để hủy/retry an toàn. Force tới trước commit làm hủy chuẩn bị và đọc lại sau áp dụng force. Pause không cộng thời gian; chu kỳ lỗi/Stop dở không được đánh dấu hoàn tất.

### User interface

[contracts/ui.md](contracts/ui.md) định nghĩa màn hình và phản hồi. Ladder vector là vùng quan sát chính, sơ đồ dễ đọc ở 1366×768 với chữ monospace từ 16 pt; nguồn có thể ẩn/hiện, thanh điều khiển ngắn và I/O thường dùng nằm riêng. Renderer nhận AST network cùng trace điều kiện từng tiếp điểm từ scan cuối. Force menu chuột phải gửi địa chỉ của phần tử đã chọn qua worker; trạng thái màu đi cùng nhãn ON/OFF/chưa chạy/force. Coil force không làm sáng dây logic phía trước. Bốn chế độ nhãn, net comments, sửa sơ đồ và Save As full-options thuộc US7/8; bảng fixture/trạng thái của cả bảy CNC có nhãn dữ liệu giả lập. Không có breakpoint gutter, debugger toolbar, watch expression, trace pane hay menu lưu project.

### Verification design and traceability

| Phạm vi | Thiết kế/contract | Kiểm chứng bắt buộc |
| --- | --- | --- |
| FR-001–006 / US1 | compiler, registry, Ladder graph, mnemonic/UI contracts | aliases/UTF-8/diagnostics, nhánh + source mapping, không mất bản nạp khi lỗi |
| FR-007–013 / US3 | catalog + tất cả instruction modules, memory, per-site state | 24 basics + 218 active SUB + 12 NOP, biên/error, errata, controls/params/cờ |
| FR-015 / US3 | profile metadata + validator | Miền A/B/C/D và 0i-F PMC(MEM-B), option mở rộng, từ chối DCS hoặc CNC thiếu option |
| FR-016–021 / US1/3 | session/scheduler + engine contract | trạng thái, hữu hạn, X/F/M image, level priorities, pause/stop/reset |
| FR-022–025 / US2 | inputs/force/memory + UI | force/read/write overlap, release, pulse grid/order, dữ liệu gốc/hiệu lực |
| FR-032 / US1–3 | diagnostics + worker lifecycle | tiếng Việt, source refs, lỗi runtime/worker, stop responsiveness |
| FR-041–044 / US7 | FanucDocument + metadata + renderer | raw sections, symbol/inline/net comment, 4 label modes, 696 network |
| FR-045–048 / US8 | network edit model + serializer | sửa hai chiều, diff đúng network, Save As byte preservation; import LADDER-III là nghiệm thu tùy chọn của người dùng |
| FR-049–055 / US3/US7 | schema/parser/validator + runtime/worker + fixture CNC | 26 loại của HIEN, profile/message, CALL/SP/SPE, DISPB/41, WINDR/51-28, SC-018 |
| FR-056–059 / US6 và US3 | schema CNC mục 4.11 + function code Ch.5, fixture/response engine, UI và coverage manifest | đủ 7 CNC, mọi function code được sách mô tả, 218 active + 12 legacy NOP, SC-019–020 |
| SC-001/002/005 | conformance + integration | Case độc lập, registry coverage, ba tốc độ/1.000 chu kỳ cùng kết quả |
| SC-003/004/007 | performance + UI/use test | p95 có tải, lặp/jumbo instruction, thử 5 người theo quickstart |

Conformance manifest phải phân biệt `active`, `legacy-nop`, `unsupported-profile` và `unknown`; các NOP phải dùng số operand nguồn đúng. Cả bảy CNC phải có fixture/handler thật; function code không được sách định nghĩa hoặc profile/option không hợp lệ phải bị chẩn đoán theo nguyên nhân. Bộ thử không tự lấy handler làm oracle. Clock giả lập được điều khiển trực tiếp để chứng minh timer/pause/scheduling, không sleep để dự đoán kết quả logic.

## Handoff to task generation

Thứ tự phụ thuộc cho phần còn thiếu: raw document/profile/message → network AST + schema → parser/validator → handler/scheduler/fixture → worker/graph/UI → edit/serializer → `HIEN.txt` end-to-end với byte-preservation → độ phủ đủ 230 mã SUB và bảy CNC. FANUC LADDER-III import do người dùng tự nghiệm thu, không nằm trên đường găng implement. [tasks.md](tasks.md) T093–T126 chia cổng HIEN, T127 trở đi chia cổng toàn Chương 4/CNC. Không tạo task cho US4/5.

## Complexity Tracking

Không có vi phạm constitution cần biện minh. Child process và instruction registry cần thiết để đáp ứng khả năng dừng cùng độ phủ semantics; không thêm dịch vụ, database hoặc lớp lưu trữ cho tính năng hoãn.
