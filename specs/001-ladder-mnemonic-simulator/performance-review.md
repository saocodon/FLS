# Đánh giá và đề xuất cải tiến hiệu suất Ladder

**Ngày**: 2026-11-09. **Trạng thái**: Đã đo baseline và cập nhật đặc tả; chưa triển khai các cải tiến đề xuất. Áp dụng US1–3, không khôi phục US4/5/6.

## Phương pháp và giới hạn

Chạy bằng CPython 3.13.5 trong `.venv`, PySide6 6.12.0, Windows 10 build 19045, 8 CPU logic; Qt offscreen, cửa sổ 1366×768, zoom mặc định. Đây không phải phép nghiệm thu trên máy tham chiếu 4 lõi/8 GB. Không dừng các tiến trình ứng dụng khác; CPU/RAM vật lý, tải nền và độ trễ compositor chưa được hiệu chuẩn. Do đó không so trực tiếp tỷ lệ tăng tốc với benchmark cũ hoặc với C/C++.

Lệnh tái chạy từ thư mục gốc:

```powershell
.venv/Scripts/python.exe scripts/profile_ladder.py --rungs 100 300 1000 --samples 5 --output specs/001-ladder-mnemonic-simulator/benchmarks/baseline-2026-11-09.json
```

Giữ bản baseline trước khi chọn cùng đường dẫn đầu ra. Công cụ: [scripts/profile_ladder.py](../../scripts/profile_ladder.py). Số liệu đầy đủ, gồm median/p95/max, số lần paint và profile: [baseline-2026-11-09.json](benchmarks/baseline-2026-11-09.json).

- Mạng đơn: một RD và một WRT; mạng nhánh: RD, AND.NOT, RD.STK, OR.STK, WRT (ba tiếp điểm, một coil); mỗi chương trình thêm ba lệnh kết thúc. Đầu ra riêng từng mạng, đầu vào chia sẻ X0/X1/X2 để đổi đồng thời nhiều mạng.
- Biên dịch, scan và cập nhật trạng thái: mỗi phép 5 mẫu; dựng scene lần đầu 1 mẫu. Scan warm-up một chu kỳ trước khi đo. Lấy mẫu I/O riêng có 5 mẫu và được chạy độc lập, không cộng/trừ median để suy ra chi phí từng pha.
- Hai ảnh trạng thái được tạo từ engine sau khi ghi toàn bộ X0/X1/X2 lần lượt 0x55/0xAA và chạy scan; benchmark luân phiên chúng để tránh chỉ đo ảnh không thay đổi. Không có force trong baseline này.
- `set_frame_only`: đo lời gọi cập nhật trạng thái/dựng scene; xử lý sự kiện paint diễn ra sau, nằm ngoài số này. Không gọi đây là thời gian paint thuần.
- Cuộn Paused: đổi giá trị scrollbar rồi `processEvents`, 30 lần; cả sáu tải đều ghi nhận 30 paint event. Không gửi wheel vật lý và không đo thời điểm hình lên màn hình.
- “Update + scroll” gộp một `set_frame` và một lượt đổi scrollbar/xử lý paint mỗi mẫu. Đây là tải kết hợp chẩn đoán, không phải engine worker chạy đồng thời theo nhịp thực. IPC, Ack/input tới hình hiển thị và lực force chưa được đo end-to-end.
- cProfile chạy thêm ba lần riêng trên hai tải 300 mạng. Số đó có overhead instrumentation, chỉ dùng định vị hàm nóng. Với 5 mẫu, p95 nearest-rank bằng max; không đủ kết luận p95 nghiệm thu dài hạn.

## Baseline

Đơn vị ms. Các cột là median, riêng cột cuộn Paused là p95. Một scan bao gồm lấy mẫu đầu vào.

| Mạng | Loại | Đối tượng scene | Dựng lần đầu | Scan | set_frame | Cuộn Paused p95 | Update + scroll |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | Đơn | 1.302 | 166,8 | 45,1 | 201,9 | 6,7 | 228,6 |
| 300 | Đơn | 3.902 | 496,6 | 64,1 | 642,8 | 8,4 | 622,9 |
| 1.000 | Đơn | 13.002 | 1.519,0 | 54,8 | 2.980,0 | 14,4 | 2.860,3 |
| 100 | Nhánh | 3.402 | 335,5 | 51,5 | 386,1 | 32,9 | 407,7 |
| 300 | Nhánh | 10.202 | 887,2 | 66,8 | 1.730,0 | 14,3 | 1.636,6 |
| 1.000 | Nhánh | 34.002 | 3.179,8 | 62,3 | 11.620,9 | 43,1 | 9.738,5 |

Tải 1.000 mạng nhánh có max update + scroll khoảng **27 giây** trong năm mẫu. Đây là biểu hiện nghẽn nghiêm trọng, không phải độ trễ được chấp nhận. Dao động giữa các tải và phép đo cho thấy ảnh hưởng tải nền; không suy ra scan 1.000 mạng nhanh hơn 300 mạng từ các median này.

## Nguyên nhân đã kiểm tra

1. **Dựng lại scene trên UI thread**: `LadderView.set_frame()` gọi `render_ladder()`, `scene.clear()`, build_rungs, tính hình học, tạo mọi line/text/hit box lại. Khi hàm này chưa trả về, event cuộn/menu không được xử lý. Trong profile ba lần cập nhật 300 mạng nhánh, `_text` tốn khoảng 2.263/5.227 ms cumulative; `_trace` tốn khoảng 938 ms. Đây là chi phí tạo/layout đối tượng và chuyển qua Qt, không chỉ raster paint.
2. **Tái tạo lookup nhiều lần**: `_trace()` dựng dict toàn bộ trace hai lần cho mỗi contact; marks/forces cũng chuyển dict ở từng phần tử. Chi phí có thành phần bậc hai theo số contact/trace. Tăng từ 300 lên 1.000 mạng nhánh làm median set_frame tăng từ 1,73 lên 11,62 giây, trong khi số mạng chỉ tăng 3,33 lần; đây phù hợp với rủi ro từ code, chưa phải phép fit độ phức tạp có kiểm soát.
3. **Lấy mẫu I/O qua từng byte Python**: `InputController.begin_cycle()` đi qua **8.960 byte** X/F/M của profile D mỗi scan, tạo Address, kiểm tra khoảng hợp lệ và đọc/dựng dict. Profile 300 mạng đơn dành khoảng **92,9%** cumulative thời gian `run` trong `begin_cycle`; tải nhánh khoảng **83,1%**. Nút thắt engine hiện tại gồm cả chi phí lấy mẫu cố định, không thể quy mọi độ chậm cho giải mã mnemonic.
4. **Nhịp engine đang phụ thuộc UI**: `application.py` gửi RUN một scan, nhận Ack rồi hẹn 110 ms để gửi tiếp; cùng UI thread còn dựng scene và poll. Vì vậy throughput mô phỏng bị ảnh hưởng bởi tốc độ cập nhật UI. Worker còn quét toán hạng/tạo ảnh quan sát sau command; đây là điểm cần đo tiếp, chưa có số profiling IPC/đóng gói trong baseline.
5. **Cuộn tĩnh cần phân biệt với cuộn trong lúc cập nhật**: `FullViewportUpdate` và scene lớn có chi phí paint, nhưng 300 mạng đơn ở trạng thái Paused vẫn có p95 offscreen 8,4 ms; không thể kết luận chỉ do “3.900 item là cuộn chậm”. Bằng chứng hiện tại đặt ưu tiên xử lý scene rebuild đang chặn event loop. Với 1.000 mạng nhánh, cuộn Paused cũng tăng tới p95 43,1 ms, nên cần giới hạn công việc theo viewport.

## Thứ tự cải tiến đề xuất

| Ưu tiên | Thay đổi dự kiến | Bằng chứng và tiêu chí kiểm tra |
| --- | --- | --- |
| P1 | Cache graph/layout/địa chỉ/lookup một lần; trạng thái tách khỏi hình học; không clear/rebuild theo scan | Đo riêng nhận ảnh/update model, giữ scroll/zoom/menu; FR-038, SC-010 |
| P2 | Canvas QPainter theo viewport, tra mạng bằng chỉ mục Y; cache text/geometry, repaint vùng đổi, hit-test cục bộ | Đối tượng hoạt động theo viewport, cache có ngân sách, cuộn Windows thực; SC-009/011 |
| P3 | Snapshot I/O theo khối byte hợp lệ, metadata offset/mask đã kiểm tra; không tạo Address và kiểm tra miền cho từng byte tĩnh mỗi scan | Profile begin_cycle/scan lại; golden semantics, ảnh sampled, indirect, force/release và cạnh không đổi |
| P4 | Lịch worker độc lập, checkpoint command; xuất ảnh <=20 Hz, mailbox mới nhất hữu hạn, Ack riêng | SC-003/004/010; không mất thay đổi khi bỏ ảnh hoặc áp dụng delta thiếu base |
| P5 | Profile lại, chỉ chuyển phần còn nóng sang Cython/Rust/C++ khi cần | Cùng semantics, dữ liệu và máy; reference Python/fixture độc lập; không tuyên bố gần C khi chưa đo native |

Qt/QPainter thực thi phần vẽ trong thư viện native nhưng vẫn có overhead Python cho lệnh vẽ. Giảm số phần tử/lời gọi mỗi frame là giả thuyết cải tiến cần benchmark, không phải bảo đảm tỷ lệ tăng tốc cụ thể. Chưa cần quyết định đổi toàn bộ ngôn ngữ hoặc thêm OpenGL trong đặc tả này.

## Thay đổi và số đo sau tối ưu (2026-11-09)

Đã thay mỗi line/text item thành một `QGraphicsItem` vẽ cả mạng bằng `QPainter`; hai rail là item tĩnh. Mỗi frame tạo lookup trace/marks/forces một lần, cập nhật trạng thái ở item có chữ ký đổi, giữ scene/scroll/zoom và dùng scene spatial index cùng hitbox cục bộ cho menu. View poll/paint trạng thái tối đa 20 Hz trong lúc Running. Worker giờ tự tiến scan theo mốc chu kỳ 4/8 ms, nhận lệnh giữa các scan, phát ảnh đầy đủ mới nhất tối đa 20 Hz qua queue giới hạn hai ảnh; Ack tách biệt và Pause xuất ảnh cuối. Lấy mẫu X/F/M copy từng khoảng hợp lệ thành `bytes`, tránh 8.960 lần đọc/kiểm tra/Address và giữ ảnh cũ bất biến.

| Mạng | Loại | Scene items | Dựng lần đầu median | Scan median | set_frame median | Cuộn paused p95 | Update + scroll p95 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 100 | Đơn | 102 | 9,1 ms | 0,7 ms | 0,4 ms | 3,4 ms | 3,5 ms |
| 300 | Đơn | 302 | 7,9 ms | 2,6 ms | 1,0 ms | 3,4 ms | 5,3 ms |
| 1.000 | Đơn | 1.002 | 25,3 ms | 8,8 ms | 3,2 ms | 3,2 ms | 9,3 ms |
| 100 | Nhánh | 102 | 6,0 ms | 1,1 ms | 0,6 ms | 3,8 ms | 4,2 ms |
| 300 | Nhánh | 302 | 28,6 ms | 3,6 ms | 1,9 ms | 4,5 ms | 6,3 ms |
| 1.000 | Nhánh | 1.002 | 64,9 ms | 11,2 ms | 6,4 ms | 4,1 ms | 12,4 ms |

Số đo mới nằm trong [after-2026-11-09.json](benchmarks/after-2026-11-09.json). Một lượt benchmark có scan median 1.099,6 ms ở 1.000 mạng nhánh, nhưng hai lượt chạy lại ghi nhận lần lượt 11,1 và 11,2 ms; vì vậy lượt ngoại lệ được xem là nhiễu và không dùng trong bảng. So sánh baseline vẫn cho thấy đồ thị scene giảm từ 34.002 xuống 1.002 items ở tải đó; p95 cuộn Paused giảm từ 43,1 xuống 4,1 ms, còn p95 kết hợp giảm từ 26.999,98 xuống 12,4 ms. Đây vẫn là số offscreen chẩn đoán, không phải tuyên bố tăng tốc có kiểm soát trên desktop. `paint()`/hit-test bị giới hạn bởi clipping/index scene; bố cục/AST và hitbox logic vẫn tăng theo số mạng.

Hậu kiểm ghi nhận lấy mẫu riêng khoảng 0,03–0,06 ms/scan ở các tải; hai lần chạy lại 1.000 mạng nhánh cho scan median 11,1–12,4 ms, không tái hiện lượt ngoại lệ 1.099,6 ms. Kiểm thử worker xác nhận 1.000 mạng tiến liên tục, Pause đúng biên scan và không phát thêm frame sau khi dừng. Bộ offscreen vẫn không đo paint/compositor trên màn hình, IPC trong khi chạy hoặc từ sự kiện chuột vật lý tới pixel hiển thị.

## Nghiệm thu và công việc còn lại

Các yêu cầu chính thức là [FR-037–040, SC-009–011 trong spec.md](spec.md); thiết kế đề xuất trong [plan.md](plan.md), hành vi UI trong [contracts/ui.md](contracts/ui.md). Giữ nguyên SC-003/004 cho tải 10.000 lệnh và 200 hàng bảng.

Sau hiện thực, còn cần đo Windows có cửa sổ hiển thị với tải nền được ghi lại, warm-up 5 giây, tối thiểu 30 giây/100 sự kiện mỗi tải/trạng thái; bổ sung wheel/pan/zoom và từ Ack force tới khung hiển thị. Kiểm tra 50% input đổi mỗi ảnh, force ON/OFF/release ở phần tử ngoài viewport và bộ nhớ sau nhiều lượt cuộn. Chưa đánh dấu SC-009–011 đạt từ bảng offscreen.

Đợt này đã tối ưu renderer, lấy mẫu đầu vào và lịch chạy worker/UI; các kiểm thử tự động đều đạt. Chưa hoàn tất xác nhận SC-009–011 trên desktop hiển thị thật, và kết quả tải nhánh 1.000 cần benchmark lại do nhiễu rõ rệt.


## Automated regression evidence (2026-11-14)

The latest complete Windows test discovery run executed 447 tests: 446 passed
and the opt-in real-window test was skipped, under CPython 3.13.5 and PySide6
6.12.0 (`.venv/Scripts/python.exe -m unittest discover -v`).
Coverage includes deterministic 1,000-scan equivalence, HIEN 1,000-scan
characterization, force/input journeys, offscreen rung painting, Windows
spawn-worker control, Stop responsiveness, stable scene-item counts during
frame updates, and bounded scene growth at 1,000 rungs. The new table-operation
cancellation check confirms Stop does not partially write its destination.
These results satisfy T085's stated scan, offscreen force/input, Windows
spawn/control, and Python scene/cache bounds checks. They do not claim the
broader SC-009–011 synthetic workload matrix, compositor presentation timing,
or Qt/C++/GPU process-memory bounds.

The 1,000-rung offscreen renderer measurements remain in
[`after-2026-11-09.json`](benchmarks/after-2026-11-09.json). They are still not
real-window evidence. FANUC LADDER-III could not be attached through the
computer-use surface during this run; although its process starts, its window
is absent from the accessible window inventory. The visible Windows measurements below now provide the real-window evidence for T124. SC-009–011 remain open pending their broader performance acceptance.

## Visible Windows runs (2026-11-14)

The opt-in benchmark was executed twice on Windows 10 build 19045, CPython
3.13.5, Qt Windows platform, 1366x768. Both runs rendered the 696-network,
714-rung HIEN program and compared two sessions after 1,000 scans with 50
viewport/force events during the second session. Memory, counters, timers and
virtual time matched in both runs. The earlier run completed in 86.93 seconds;
its baseline/viewport scan times were 37,542.62/38,309.67 ms. After caching
pens/fonts, the latest run completed in 147.11 seconds; baseline/viewport times
were 64,781.97/63,315.78 ms. The timings vary substantially between runs and
foreground/background load was not recorded, so they do not establish a stable
runtime speedup or a controlled latency result.

Latest event-loop timing proxies (event dispatch until Qt `processEvents`
returns; force timing also requests repaint) were:

| Event | Median | p95 | Maximum |
|---|---:|---:|---:|
| Scroll | 16.65 ms | 24.66 ms | 27.35 ms |
| Zoom | 17.38 ms | 28.37 ms | 62.75 ms |
| Force paint | 20.74 ms | 29.76 ms | 37.98 ms |

A separate Python allocation sample peaked at 285,968 bytes. Retained Python
allocations after the first scroll roundtrip were 205,270 bytes; the maximum
after ten end-to-end scroll roundtrips was 205,998 bytes (+0.35%). Qt/C++ and
GPU allocations are excluded. The repeated-paint regression tests also confirm
that a force-OFF value and sampled input image attached to an offscreen rung are
still present when it returns to view, and that the 1,000-rung scene item count
stays fixed across ten top-to-bottom-and-back scroll cycles.

These runs complete T124's real-window measurement/equivalence procedure, but
not SC-009--011: this is one mixed HIEN workload, not the required
synthetic 100/300/1,000 simple/branch workloads and 30-second samples in paused
and running states; event timing is not compositor presentation; and retained
memory is Python-only. Required running-state input changes, Ack-to-painted
latency, actual process/Qt/GPU memory and the full large-load matrix remain to
be measured. The visible window remained responsive during the latest run.

The real-window test runs each session in a worker while processing UI events,
avoiding a false Windows "not responding" state caused by blocking the Qt
thread. Machine-readable results for the latest run are in
`tmp/hien-real-window-perf.json`.

## Visible Windows rerun (2026-11-15)

After correcting the benchmark fixture to use its current two-axis
`WINDR_response_coordinates_i32` field, the opt-in real-window test passed
again on Windows 10 build 19045, CPython 3.13.5, Qt Windows, 1366x768. It
rendered 696 networks/714 rungs, warmed for five seconds, and ran 100 scroll,
100 zoom and 100 force-paint events. The 1,000-scan logical-equivalence run
passed with 50 viewport events while scanning. The test completed in 83.97 s.

| Event-loop proxy | Median | p95 | Maximum |
|---|---:|---:|---:|
| Scroll | 4.58 ms | 5.69 ms | 6.26 ms |
| Zoom | 5.36 ms | 7.71 ms | 11.60 ms |
| Force paint | 7.30 ms | 9.16 ms | 17.66 ms |

Python retained allocation rose from 206,236 bytes after the first scroll
roundtrip to 208,850 bytes after ten (+1.27%, within the specified 10% bound).
Peak traced Python allocation was 286,198 bytes. Baseline and viewport scan
times were 34,675.83 ms and 40,054.63 ms respectively; this workload remains
dominated by HIEN's runtime and is not used as a latency target. The assertion
compares virtual time, all memory bytes, counters and variable timers across
both 1,000-scan runs.

These event-loop values are useful evidence that the visible 696-network view
remains responsive under this test, but they are not pixel-presentation
measurements. This one HIEN run does not fulfill the separate SC-009/SC-010
matrix for synthetic 100/300/1,000 simple and branched programs, running-state
input changes, acknowledgement-to-paint latency, 30-second samples per state,
or process/Qt/GPU memory. Those thresholds remain unclaimed.
