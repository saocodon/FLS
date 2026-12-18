# Desktop UI contract v1

**Audience**: Người học/kỹ sư Ladder, Windows, offline. Giao diện tiếng Việt, giữ nguyên tên mnemonic. US1/2/3/6/7/8 hoạt động; cả bảy SUB CNC dùng dữ liệu giả lập có nhãn rõ.

## Window and visible regions

1. **Thanh điều khiển gọn**: Mở/Lưu/Nạp mạch, Simulate/Pause, 1 scan, Stop, Reset; hiện trạng thái, scan, thời gian ảo và lỗi. Các điều khiển I/O thường dùng ở một hàng phụ; xung và trợ giúp mở khi người dùng yêu cầu.
2. **Nguồn mnemonic**: Bảng soạn nguồn có thể ẩn/hiện để dành diện tích cho Ladder; có số dòng, tìm, undo/redo, lỗi tại dòng. Mở nguồn đơn giản UTF-8 hoặc full-options; với full-options chỉ `%@3` được sửa, Save As tạo tệp mới giữ nguyên các section khác. Không có breakpoint gutter. Chọn phần tử trên sơ đồ để tới dòng nguồn tương ứng.
3. **Ladder là vùng chính**: Sơ đồ vector có thanh nguồn, dây, tiếp điểm/coil/khối/nhánh đúng kết nối; pan/zoom/tìm địa chỉ, chọn ↔ nguồn. Mặc định cửa sổ 1366×768 phải đọc được địa chỉ và nhãn; sơ đồ dùng monospace tối thiểu 16 pt, phần tử không chồng lấn. Chỉ nhánh có đường dẫn điện mới sáng; trạng thái ON/OFF/chưa chạy/bị skip/force có nhãn hoặc ký hiệu ngoài màu. Force có badge riêng; đồ thị đang chạy luôn thuộc bản nạp và có dấu bản nháp khác bản nạp.
4. **I/O và bộ nhớ**: Bảng địa chỉ tìm/lọc/phân trang, kiểu bit/1/2/4 byte và định dạng; cột raw, live effective, force, lần ghi gần nhất. Khi level2 dùng ảnh X/F/M cũ, hiện sampled-effective/sample scan/time riêng thay vì đánh đồng live input với giá trị lệnh đã đọc. Có bật/tắt, nhấn tạm, xung đơn và ghi một lần; không có watch-expression editor.
5. **Force**: Danh sách luôn truy cập được và số force luôn hiện trên thanh trạng thái; ON/OFF/release từng dòng/release all. Chỉ một force mỗi bit; phần bị cấm giải thích. Force thay thế giá trị đọc nhưng không che raw; Reset/Nạp mới ghi rõ sẽ gỡ force.
6. **Timer/counter**: Bảng preset/initial/current/done/ACT/RST/đơn vị/vùng làm việc. Sửa seed/preset theo loại và trạng thái Stopped; khối preset cố định lấy từ nguồn, muốn đổi phải sửa nguồn rồi nạp. Không cung cấp thao tác ghi cưỡng bức vào work state nội bộ.
7. **Chẩn đoán/trợ giúp**: Lỗi/cảnh báo tiếng Việt, nhấp tới nguồn, manual section/page, danh mục/ví dụ đủ 218 SUB hoạt động và 12 NOP tương thích. Mọi CNC cho thấy request, đang chờ/hoàn tất/lỗi và nguyên nhân thiếu option/fixture; không còn nhãn “tạm hoãn” cho SUB Chương 4.

Layout dùng splitters để hoạt động ở màn hình1366×768; mặc định sơ đồ Ladder chiếm phần lớn cửa sổ, nguồn thu gọn được. Chuột phải trên tiếp điểm/coil bit mở menu Force ON, Force OFF, Release force gắn đúng địa chỉ. X/F/M có thêm Đặt input ON/OFF. Nền sơ đồ không mở menu force. Force trên coil chỉ làm sáng coil hiệu lực và badge force; dây dẫn trước coil vẫn theo logic của scan, tránh biểu diễn sai dòng điện. Các nút có nhãn, trạng thái không chỉ dựa vào màu. Không cần internet, đăng nhập hoặc canvas ảnh sinh bởi AI; Ladder là graphics primitives có thể chọn.

## Interaction guarantees

- Trước Run cần bản nạp hợp lệ. Kiểm tra không thay phiên; Nạp chỉ Stopped, khởi tạo seed và gỡ force. Bản lỗi không xóa bản nạp cũ. Khi bản nháp khác, Run vẫn dùng bản nạp và nêu rõ phiên bản.
- Với `HIEN.txt`, Mở… chỉ đọc tài liệu; Nạp mạch phải biên dịch `%@3` cùng profile `%@0`/message `%@4`. Khi nạp lỗi, giữ tệp mở và hiện tổng lỗi, network, dòng, SUB/operand gây lỗi; Simulate bị khóa cho bản nháp chưa hợp lệ. Khi nạp thành công, vẽ 696 network kể cả functional block có đầu vào/ra.
- Gửi lệnh cho worker hiển thị pending; chỉ báo “đã force/đã ghi” sau Ack mốc áp dụng. Không cập nhật bảng như đã thành công chỉ từ click.
- Pause giữ vị trí/time; Stop giữ bộ nhớ/force đã commit, hủy chu kỳ dở/xung và đưa vị trí lượt tiếp về đầu; Reset trở về seed/time0/không force. Hiển thị tác động ở hộp xác nhận Reset hoặc vùng giải thích cạnh nút, không hỏi xác nhận lặp lại cho force/release thông thường.
- Người dùng đặt xung chọn địa chỉ, chu kỳ bắt đầu và số chu kỳ ON; hiện trước thời gian ON/OFF và quy tắc lấy mẫu. Mốc sai lưới/sớm/chồng cùng bit bị từ chối có gợi ý, không tự sửa số.
- Nhấn tạm bắt đầu ở press và kết thúc ở release/focus-lost; không giữ đầu vào ON nếu chuột bị rời cửa sổ.
- Format nhớ chỉ đổi cách nhập/xem, không đổi bytes; số sai miền/BCD sai báo tại ô, không tự cắt. Ghi bit và ghi byte nhìn cùng dữ liệu.
- Tải nguồn chưa lưu hoặc thoát có nhắc lưu riêng nguồn. Mở app luôn Stopped, không tự bật force hoặc khôi phục trạng thái cũ. Không tự lưu phiên dưới danh nghĩa tiện ích.
- Worker mất kết nối hiện lỗi riêng và cho khởi động lại/nạp nguồn; không tuyên bố khôi phục dữ liệu phiên. Đóng ứng dụng phải dọn child, không để tiến trình treo.

## Full-options, metadata and editing

- Bốn chế độ nhãn Address, Symbol, Address + Symbol, Address + Symbol + Comment; mặc định Address + Symbol, luôn truy cập được địa chỉ và comment đầy đủ bằng chọn/hover. Chỉ rõ inline và `%@2-C2` khi mâu thuẫn. Gắn đủ 44 net comment thực tế của `HIEN.txt` vào đúng network. Tìm kiếm nhận địa chỉ, symbol, relay/net comment và message.
- Chỉnh sửa sơ đồ và mnemonic cùng một network: thêm/xóa/đổi tiếp điểm, coil, nhánh, functional block và operand, net comment; preview diff, undo/redo, copy/paste network. Mỗi thao tác kiểm tra topology/schema và giữ source map; bản nháp lỗi không được xuất. Section ngoài Ladder chỉ xem.
- Save As full-options dùng đường dẫn mới, giữ byte ngoài network đã sửa; hiển thị “kiểm tra nội bộ” riêng với “đã kiểm chứng import bằng FANUC LADDER-III” và chỉ dùng nhãn thứ hai khi có bằng chứng từ phần mềm thật.
- DISPB hiển thị bảng message đang được A bits yêu cầu với nhãn CNC giả lập. Bảng fixture/response cho EXIN, WINDR, WINDW, AXCTL, PSGN2, PSGNL cho nhập dữ liệu/option/thời điểm và xem request đang chờ, completion/error, data length, W1/output; WINDR function 28 có trục, tọa độ signed và `M`. Không hiển thị cơ cấu trục vật lý.

## Large Ladder performance contract (proposed, 2026-11-09)

- FR-037–040/SC-009–011 bổ sung tải 100/300/1.000 mạng đơn/nhánh. Vùng nhìn/zoom/lựa chọn/menu phải giữ nguyên khi nhận trạng thái; phần tử vừa cuộn vào dùng trạng thái mới nhất, kể cả force/release xảy ra khi nó ngoài màn hình.
- Layout/ID và chỉ mục hit-test ổn định sau nạp. Renderer chỉ kích hoạt mạng giao viewport và vùng đệm có giới hạn; cache tĩnh có ngân sách 64 MiB, invalidation theo nguồn/font/DPI. Không bỏ chữ/ký hiệu trạng thái hoặc giảm kích thước đọc được để đạt tốc độ.
- Nhịp cập nhật trạng thái <=20 Hz độc lập nhịp cuộn/pan; UI nhận ảnh mới nhất có revision hợp lệ, bỏ ảnh trung gian không ảnh hưởng engine. Ảnh cuối khi Pause/Stop/Fault vẫn được chuyển và hiển thị. Dùng delta phải phát hiện thiếu base và yêu cầu ảnh đầy đủ.
- Mục tiêu Windows thực: cuộn p95 <=33 ms khi Paused/<=50 ms khi Running; model UI p95 <=10 ms; phản hồi command p95 <=200 ms và từ Ack tới hiển thị tín hiệu <=250 ms. Đo tối thiểu 30 giây/100 sự kiện sau warm-up; tách thời gian paint, event delivery và hiển thị. Offscreen chỉ là số liệu chẩn đoán.
- Đề xuất renderer Qt QPainter theo viewport, tra mạng bằng chỉ mục Y, cache text/geometry và repaint vùng thay đổi; chưa được hiện thực trong đợt cập nhật đặc tả này. Bằng chứng và giới hạn nằm ở [performance-review.md](../performance-review.md).

## No deferred functionality

Không có step instruction/rung/call, breakpoint, stack inspector/cross-reference nâng cao, trace/timing diagram/history export, Save/Open Project, snapshot, trình kịch bản/kỳ vọng/báo cáo hoặc mô phỏng động lực học trục. Fixture/response CNC thuộc US6; Run hữu hạn, bảng nhớ hiện tại và nhận biết lệnh ghi gần nhất là quan sát tối thiểu.

## Acceptance anchors

- UI tests: hai chiều source↔Ladder cho nhánh và SUB; TRUE/FALSE/skip/force phân biệt; lỗi không mất nguồn/bản nạp; alias cùng đồ thị logic.
- Force: đầu ra raw0/effective1 qua10scan; forceOFF; release; byte raw0 chứa bitforceON hiệulực1.
- Timing: Pause không tiến ảo; counter giữON không đếm lặp; timer hiển thị cả clock và thời điểm lần xử lý cuối, tránh lệch một chu kỳ.
- Responsiveness: p95 command<=200ms, view<=250ms với200hàng; lặp/vùng dữ liệu lớn vẫn Stop<=1giây. Kết quả phải đo thật khi hiện thực, không được đánh dấu đạt từ mock UI.
