# Feature Specification: Mô phỏng FANUC PMC Ladder từ mnemonic

**Feature Branch**: Không tạo branch; dùng `.specify/feature.json` để xác định feature.

**Created**: 2026-11-08

**Status**: Đặc tả phạm vi toàn bộ chương 4 cập nhật ngày 2026-11-13; triển khai vẫn chưa hoàn tất. `HIEN.txt` đã compile/render và chạy characterization 1.000 scan với oracle provisional; chưa đạt nghiệm thu mô phỏng độc lập.

**Input**: User description: "Dựa theo tài liệu trong docs/, hiện thực phần mềm mô phỏng ngôn ngữ Ladder ở chương 4, đầy đủ chức năng phục vụ mô phỏng như force on, force off; đầu vào là mnemonic. Mở được tệp mnemonic đầy đủ xuất từ FANUC LADDER-III, hiện symbol/comment cùng địa chỉ, cho sửa Ladder và xuất tệp mới nhập lại được vào FANUC LADDER-III mà không làm đổi dữ liệu model; hiện thực mọi functional instruction có trong `HIEN.txt`."

**Scope hiện tại**: US1, US2, US3, US6, US7 và US8 đang hoạt động. US4 và US5 vẫn tạm hoãn. Phải hỗ trợ mọi SUB được liệt kê trong Chương 4 của B-64513EN/01, gồm cả bảy SUB CNC mục 4.11. Nhóm CNC sử dụng dữ liệu/response giả lập xác định, không đòi kết nối CNC thật; phạm vi tạm hoãn còn lại ghi tại [deferred-scope.md](deferred-scope.md).

**Lệnh triển khai đã chốt:** [implementation-mandate.md](implementation-mandate.md) giải quyết các lựa chọn về nguồn manual, profile/option, hành vi sách không bảo đảm, fixture CNC và cổng nghiệm thu. Yêu cầu implement bao trùm toàn bộ 230 ID; không cần xin lại quyết định phạm vi, không được kết luận hoàn thành từ phần nền, nhóm lệnh nhỏ hoặc chỉ từ `HIEN.txt`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Nhập mnemonic và quan sát Ladder chạy (Priority: P1)

Người học/kỹ sư nhập mnemonic FANUC PMC, kiểm tra lỗi, xem Ladder tương ứng và thay đổi đầu vào để quan sát kết quả logic.

**Why this priority**: Đây là luồng chính giúp biến chương trình từ tài liệu thành hành vi quan sát được.

**Independent Test**: Nạp ví dụ tiếp điểm thường mở/thường đóng và nhánh song song; chạy từng scan với các tổ hợp đầu vào và đối chiếu bảng chân trị.

**Acceptance Scenarios**:

1. **Given** nguồn hợp lệ dùng RD, AND.NOT, RD.STK, OR.STK, WRT, **When** kiểm tra và nạp, **Then** Ladder thể hiện đúng nhánh, địa chỉ và liên kết hai chiều tới dòng nguồn.
2. **Given** `RD X0.0` và `WRT Y0.0` trong level 2, có cấu trúc kết thúc hợp lệ, X0.0=1, **When** chạy một scan level 2, **Then** Y0.0=1, tiếp điểm/cuộn dây sáng và có thông tin lệnh đã ghi đầu ra.
3. **Given** opcode lạ, bit `.8`, thiếu tham số SUB hoặc kết thúc level sai, **When** kiểm tra, **Then** báo lỗi theo dòng kèm hướng sửa, chặn nạp bản lỗi và giữ bản chương trình đang nạp.
4. **Given** hai nguồn dùng tên đầy đủ và tên viết tắt tương đương theo bảng 4.1.1, **When** chạy cùng dữ liệu, **Then** kết quả mỗi scan giống nhau.
5. **Given** chương trình có hai tiếp điểm nối tiếp, một nhánh song song và một coil, **When** nạp mạch rồi bật/tắt các đầu vào trong chế độ Simulate, **Then** sơ đồ mạch thể hiện đúng kết nối; chỉ các đoạn dây có dòng điện, tiếp điểm dẫn điện và coil đang có điện sáng lên theo trạng thái mới nhất.
6. **Given** cửa sổ 1366×768, **When** mở chương trình và chạy Simulate, **Then** sơ đồ Ladder là vùng quan sát chính; mạch, địa chỉ và nhãn đọc được ở cỡ lớn bằng phông monospace, không cần đọc bảng lệnh để hiểu đường dẫn đang có điện.

### User Story 2 - Kích thích tín hiệu và force/release (Priority: P1)

Người dùng bật/tắt đầu vào, tạo xung, ép ON/OFF và phân biệt giá trị bị ép với giá trị logic chương trình.

**Why this priority**: Force ON/OFF là yêu cầu trực tiếp và cần thiết khi kiểm tra liên động, tình huống bất thường.

**Independent Test**: Chương trình ghi Y0.0=0 mỗi scan; force ON giữ đầu ra hiệu lực bằng 1 qua 10 scan, release trả quyền điều khiển cho chương trình.

**Acceptance Scenarios**:

1. **Given** chương trình ghi Y0.0=0, **When** force ON và chạy 10 scan, **Then** giá trị hiệu lực luôn bằng 1, giá trị gốc bằng 0, danh sách force hiển thị địa chỉ, giá trị và thời điểm áp dụng.
2. **Given** Y0.0 đang force ON, **When** đổi force OFF, **Then** chỉ có một force ở địa chỉ đó và giá trị hiệu lực bằng 0 trước lệnh thực thi kế tiếp.
3. **Given** tín hiệu bị force, **When** release riêng hoặc release all, **Then** bỏ lớp ép, dùng giá trị gốc hiện tại và tiếp tục theo chương trình; không reset timer/counter ngoài ý muốn.
4. **Given** R10.0 đang force ON, **When** chương trình ghi cả byte R10=0, **Then** byte gốc bằng 0, byte hiệu lực bằng 1; các bit khác không bị force.
5. **Given** đầu vào bằng 0, **When** lập lịch xung tại chu kỳ cơ sở 5 dài 3 chu kỳ, **Then** đầu vào ON ở chu kỳ 5–7, OFF ở chu kỳ 8; chạy lại cho cùng kết quả.
6. **Given** con trỏ ở tiếp điểm hoặc coil có địa chỉ cho phép force, **When** nhấn chuột phải, **Then** menu ngữ cảnh của chính phần tử đó có Force ON, Force OFF và Release force; chọn một mục sẽ cập nhật trạng thái mạch và ký hiệu force sau khi thao tác được áp dụng.
7. **Given** coil đang force ON nhưng điều kiện logic phía trước bằng 0, **When** Simulate chạy, **Then** coil thể hiện giá trị hiệu lực ON và dấu force, còn dây phía trước vẫn thể hiện không có dòng điện; người dùng đọc được sự khác biệt giữa giá trị gốc và giá trị hiệu lực.

### User Story 3 - Chạy đầy đủ các nhóm lệnh nội bộ chương 4 (Priority: P1)

Người dùng thử timer, counter, dữ liệu, bảng, so sánh, bit, chuyển đổi, tính toán và điều khiển chương trình theo tài liệu.

**Why this priority**: Người dùng cần mô phỏng đầy đủ ngôn ngữ Chương 4, gồm các lệnh nội bộ và mọi lệnh giao tiếp CNC mà sách liệt kê.

**Independent Test**: Nạp các ví dụ cho toàn bộ 230 mã SUB trong danh mục Chương 4, chạy với dữ liệu cố định và đối chiếu bộ nhớ, kết quả/cờ theo từng lệnh; 12 mã NOP tương thích phải không ghi trạng thái.

**Acceptance Scenarios**:

1. **Given** timer on-delay 24 ms, chu kỳ cơ sở 8 ms, ACT bật tại thời gian ảo 0 và giữ liên tục, **When** kiểm tra lần thực thi timer tại thời gian ảo 16 ms rồi 24 ms, **Then** W1 lần lượt bằng 0 rồi 1; thời gian chờ thao tác không làm timer tăng.
2. **Given** counter đếm theo cạnh có đầu vào giữ ON nhiều scan, **When** chạy rồi tạo thêm cạnh, **Then** đếm theo đúng điều kiện của loại counter, không tự tăng mỗi scan.
3. **Given** lệnh có RST và ACT, **When** RST=1 và ACT=0, **Then** vẫn thực hiện reset theo mục 4.2.1.
4. **Given** phép tính tràn, chia cho 0 hoặc BCD sai, **When** thực thi, **Then** kết quả/cờ/W1 theo quy tắc riêng của lệnh; ứng dụng không treo.
5. **Given** JMPB/JMPC tạo vòng lặp không kết thúc, **When** vượt giới hạn thực thi, **Then** dừng có chẩn đoán vị trí và giữ trạng thái để kiểm tra; Stop/Reset vẫn dùng được.
6. **Given** bộ ví dụ của mọi lệnh/biến thể trong ma trận, **When** đối chiếu kết quả, **Then** từng lệnh đúng mục tài liệu tương ứng; không coi lệnh hợp lệ là NOP thay cho hiện thực.

### User Story 6 - Mô phỏng mọi lệnh giao tiếp CNC trong Chương 4 (Priority: P1)

Kỹ sư thử logic DISPB, EXIN, WINDR, WINDW, AXCTL, PSGN2 và PSGNL bằng dữ liệu CNC/ngoại vi giả lập được khai báo rõ, có thể kiểm tra cả phản hồi thành công, lỗi và chờ.

**Why this priority**: Bảy lệnh mục 4.11 là một phần của yêu cầu hỗ trợ toàn bộ SUB trong tài liệu; phản hồi giả lập phải tuân theo cấu trúc điều khiển và thời điểm mà sách mô tả.

**Independent Test**: Mỗi SUB 41/42/50/51/52/53/63 có fixture hợp lệ, lỗi và thiếu dữ liệu; chạy các mốc scan rồi đối chiếu ACT/RST, W1, mã hoàn tất, dữ liệu vùng điều khiển/đầu ra với kết quả tính độc lập từ manual.

**Acceptance Scenarios**:

1. **Given** EXIN/42 hoặc WINDW/52 nhận yêu cầu hợp lệ, **When** fixture trả phản hồi sau hai chu kỳ, **Then** W1 và vùng dữ liệu chỉ đổi tại mốc hoàn tất; phản hồi lỗi ghi đúng mã lỗi, không báo thành công.
2. **Given** AXCTL/53 có RST=1 và ACT=1, **When** thực thi, **Then** reset ưu tiên, hủy yêu cầu đang chờ và W1=0 theo mục 4.11.5.
3. **Given** PSGN2/63 hoặc PSGNL/50 có vị trí trục, path và vùng giới hạn được khai báo, **When** ACT=1, **Then** W1 hoặc vùng output phản ánh đúng vùng vị trí và dạng dữ liệu/độ rộng của từng lệnh; ACT=0 theo trạng thái sách quy định.
4. **Given** DISPB/41 hoặc WINDR/51, **When** chạy với message table hoặc fixture tọa độ, **Then** trạng thái message và dữ liệu window/W1 khớp Chương 4–5, gồm function 28 trong `HIEN.txt`.
5. **Given** thiếu fixture, response không hợp lệ, option/profile không hỗ trợ hoặc function code không có schema đã đối chiếu, **When** nạp/chạy, **Then** có chẩn đoán rõ tại SUB và không tự phát sinh phản hồi CNC thành công. Mọi function code được tài liệu mô tả cho các SUB này phải có fixture và phép thử trước khi tuyên bố hỗ trợ toàn bộ.

### User Story 7 - Mở tệp mnemonic đầy đủ và đọc Ladder theo tên máy (Priority: P1)

Kỹ sư mở nguyên tệp mnemonic được FANUC LADDER-III xuất ra, xem Ladder với địa chỉ, symbol, relay comment và net comment mà không phải xóa thủ công phần cấu hình/model.

**Why this priority**: `HIEN.txt` là dữ liệu máy thật và là chuẩn nghiệm thu thực chiến đầu tiên; chỉ đọc riêng khối lệnh sẽ làm mất ngữ cảnh bảo trì và không thể xử lý tệp gốc trực tiếp.

**Independent Test**: Mở `HIEN.txt`, đối chiếu các section, 696 network và một tập địa chỉ có symbol/comment; chuyển qua các chế độ nhãn mà không thay đổi logic hoặc nội dung tệp.

**Acceptance Scenarios**:

1. **Given** `HIEN.txt` chứa `%@A`, `%@0`, `%@1`, `%@2-C2`, `%@3`, `%@4`, `%@5`, `%@E` và ký tự kết thúc Control-Z, **When** mở tệp, **Then** nhận đúng từng section, chọn `%@3` làm Ladder và không báo các dòng cấu hình/title/symbol/message/I/O là opcode lỗi.
2. **Given** phần `%@2-C2` ánh xạ một địa chỉ tới symbol và `$1` comment, còn dòng Ladder có chú thích `;(symbol)` và `"comment"`, **When** vẽ node, **Then** người dùng xem được địa chỉ chuẩn, symbol và comment đầy đủ; dữ liệu trùng khớp được hợp nhất, dữ liệu mâu thuẫn được chỉ rõ nguồn.
3. **Given** người dùng chọn chế độ Address, Symbol, Address + Symbol hoặc Address + Symbol + Comment, **When** đổi chế độ, **Then** mọi node đổi nhãn mà không đổi kích thước logic, trạng thái mô phỏng, force hoặc liên kết tới nguồn; chế độ mặc định là Address + Symbol và comment đầy đủ luôn xem được khi chọn/hover.
4. **Given** dòng comment mạng dạng `;[...]`, **When** hiển thị network tương ứng, **Then** comment mạng nằm cùng network và không bị hiểu là lệnh hay tham số của SUB.
5. **Given** địa chỉ không có symbol/comment hoặc symbol/comment chứa dấu chấm, dấu phẩy, dấu gạch chéo, dấu nháy được escape theo định dạng FANUC, **When** hiển thị, **Then** vẫn giữ và đọc đúng nội dung; node luôn còn địa chỉ để tránh nhầm tín hiệu.

### User Story 8 - Sửa Ladder và xuất lại cho FANUC LADDER-III (Priority: P1)

Kỹ sư sửa network bằng sơ đồ Ladder hoặc mnemonic của riêng section Ladder, kiểm tra thay đổi và xuất thành một tệp mới có thể chuyển đổi ngay về source program trong FANUC LADDER-III.

**Why this priority**: Mục tiêu sử dụng thực tế không dừng ở xem/mô phỏng; tệp xuất phải giữ nguyên cấu hình máy và không làm hỏng dữ liệu ngoài phần người dùng chủ động sửa.

**Independent Test**: Mở `HIEN.txt`, thay một tiếp điểm trong một network, lưu sang tệp mới, so sánh byte các section ngoài `%@3`, rồi nhập tệp mới bằng chức năng Mnemonic to Source của FANUC LADDER-III.

**Acceptance Scenarios**:

1. **Given** tệp vừa mở chưa được sửa, **When** Save As, **Then** tệp mới giống từng byte với tệp vào, gồm CRLF, khoảng trắng, thứ tự section và byte Control-Z cuối tệp.
2. **Given** chỉ một network trong `%@3` được sửa, **When** xuất tệp mới, **Then** `%@0`, `%@1`, `%@2-C2`, `%@4`, `%@5`, marker `%@A/%@E` và mọi section chưa biết giống từng byte với đầu vào; các network không sửa trong `%@3` cũng được giữ nguyên văn bản.
3. **Given** người dùng thêm/xóa/đổi tiếp điểm, coil, nhánh, TMR/DEC, functional block, operand hoặc net comment, **When** xác nhận thay đổi, **Then** sơ đồ và mnemonic cập nhật hai chiều, undo/redo được và chỉ cho xuất khi cấu trúc Ladder hợp lệ.
4. **Given** người dùng sửa địa chỉ sang địa chỉ chưa có trong `%@2-C2`, **When** xuất, **Then** lệnh dùng địa chỉ mới hợp lệ, bảng symbol/comment gốc không bị tự ý thêm/xóa/sửa và giao diện báo node mới chưa có metadata.
5. **Given** tệp xuất có thay đổi Ladder hợp lệ, **When** dùng FANUC LADDER-III chuyển Mnemonic to Source cho profile `0i-F PMC(MEM-B)`, **Then** chuyển đổi hoàn tất không có lỗi cú pháp, operand, network, subprogram, model hoặc section; Ladder được tạo có cùng topology và operand đã sửa.
6. **Given** thay đổi có thể làm khác hành vi máy, **When** xuất, **Then** ứng dụng ghi rõ đây là tệp kỹ thuật cần được compile/verify bằng FANUC LADDER-III và quy trình an toàn của máy; không tự tuyên bố tệp đã an toàn để nạp vào CNC.


### Edge Cases

- Nguồn rỗng; chữ hoa/thường, khoảng trắng, số 0 đầu địa chỉ, comment và xuống dòng khác nhau không làm đổi ngữ nghĩa.
- Tệp đầy đủ có section đúng nhưng khác thứ tự, section rỗng, section chưa biết, encoding legacy, CRLF/LF hỗn hợp, thiếu Control-Z hoặc có byte sau `%@E` phải được nhận diện mà không âm thầm chuẩn hóa khi Save As.
- Marker `%@...` xuất hiện bên trong nội dung comment/chuỗi message không được coi là đầu section mới; chỉ marker hợp lệ ở vị trí dòng điều khiển mới phân section.
- Symbol/comment có escape dấu nháy, `$`, nhiều ngôn ngữ hoặc hai nguồn inline và `%@2-C2` không khớp phải vẫn round-trip; giao diện nêu nguồn được ưu tiên, không tự ghi đè một nguồn bằng nguồn kia.
- SUB thiếu/thừa tham số, opcode lạ, nhãn thiếu/trùng, chương trình con không tồn tại, khối COM/JMP/CS và lệnh kết thúc sai phải báo dòng/nguyên nhân.
- Dòng thực tế có tiền tố `Nxxxxx:`, operand thụt lề, `RD.STK.NOT`, TMR/SUB 3 và DEC/SUB 4 dạng rút gọn phải được đọc đúng; ký tự trước dấu `:` và chú thích sau `;` không được làm sai opcode/operand.
- Stack ST0–ST8 có giới hạn; không giả định stack vô hạn. Nhiều WRT/SET/RST cùng địa chỉ giữ thứ tự đọc/ghi theo PMC.
- Cạnh đầu phiên khi đầu vào đã ON, nhiều bộ dò cùng địa chỉ và lệnh bị skip phải theo ghi chú 4.1.16/4.1.20.
- Timer/counter trùng số hoặc ngoài miền, preset biên, vùng truyền chồng lấn, chỉ mục/độ dài vượt vùng phải kiểm tra theo lệnh.
- Xung giữa hai lần lấy mẫu có thể bị bỏ lỡ; giao diện nêu quy tắc lấy mẫu và mốc áp dụng kích thích.
- Force bit phải thắng cả ghi khối chứa bit đó; release dùng giá trị gốc hiện tại. Đổi force không chạy lại các lệnh đã thực thi.
- Vòng nhảy vô hạn, quá sâu lời gọi hoặc một lệnh xử lý khối quá lớn vẫn phải cho Pause/Stop/Reset, có chẩn đoán.
- Mọi lệnh CNC mục 4.11 phải có schema và mô phỏng bằng fixture/response xác định; thiếu option hoặc dữ liệu phải báo lỗi rõ, không tự báo thành công hoặc coi là NOP. NOP tương thích mục 4.14 vẫn theo đúng sách.
- Sửa nguồn trong khi chạy chỉ đổi bản nháp. Tệp nguồn lỗi không làm mất bản đang nạp; nhắc lưu nguồn trước khi mở tệp khác hoặc thoát.
- Mạch nhiều nhánh, nhiều coil hoặc dài hơn cửa sổ phải cuộn/phóng to/di chuyển được mà không làm chồng chữ, đứt kết nối hoặc mất địa chỉ; màu sáng không phải dấu hiệu trạng thái duy nhất.
- Menu force trên phần tử không có địa chỉ bit hoặc thuộc vùng cấm phải ẩn lệnh không áp dụng hoặc giải thích rõ lý do bị từ chối.
- Khi đồ thị đã sửa nhưng mnemonic chưa hợp lệ, đóng/mở tệp khác hoặc thoát phải cảnh báo thay đổi chưa lưu; không được xuất nửa network hay làm đổi các section được bảo vệ.
- DISPB legacy có operand `1..2000` như giá trị `100` trong `HIEN.txt` vẫn hợp lệ theo quy tắc tương thích; mọi function code 4.11 phải đối chiếu Chương 5 và kiểm tra profile/fixture trước khi thực thi, không bịa dữ liệu CNC.

## Requirements *(mandatory)*

### Functional Requirements

ID được giữ theo đặc tả ban đầu để truy vết; ID hoãn không được tái sử dụng. FR-014 và FR-026–031 chưa phải yêu cầu hiện tại.

#### Nhập, kiểm tra và hiển thị

- **FR-001**: MUST cho nhập/dán, sửa, mở/lưu nguồn mnemonic đơn giản dạng UTF-8 và mở/lưu tệp mnemonic đầy đủ của FANUC LADDER-III; có số dòng, tìm kiếm, undo/redo, comment từ `;` đến cuối dòng. Với tệp đầy đủ, MUST giữ nguyên encoding, byte xuống dòng, khoảng trắng và ký tự kết thúc của đầu vào khi xuất; không ép chuyển sang UTF-8.
- **FR-002**: MUST nhận 24 lệnh cơ bản và tên viết tắt bảng 4.1.1: RD/R, RD.NOT/RN, WRT/W, WRT.NOT/WN, AND/A, AND.NOT/AN, OR/O, OR.NOT/ON, RD.STK/RS, RD.NOT.STK/RNS, AND.STK/AS, OR.STK/OS, SET, RST, RDPT/RPT, ANDPT/APT, ORPT/OPT, RDPT.STK/RPTS, RDNT/RNT, ANDNT/ANT, ORNT/ONT, RDNT.STK/RNTS, PUSH/PS, POP/PP. MUST nhận cả cách viết xuất bởi file thật `RD.STK.NOT` như alias của `RD.NOT.STK`. Không phân biệt hoa/thường; chuẩn hóa số 0 đầu địa chỉ trong model ngữ nghĩa nhưng giữ nguyên cách viết ở network chưa sửa.
- **FR-003**: MUST nhận `SUB <số>` và tham số trên các dòng tiếp theo theo bảng 4.2.1(a), không cần `(PRM)`; nhận `X10.1` và `X10 .1`. Mỗi dòng một lệnh hoặc tham số; số bước trong bảng không phải đầu vào bắt buộc. MUST bỏ qua tiền tố network trước `:`, tách chú thích sau `;`, và nhận TMR/SUB 3 cùng DEC/SUB 4 ở dạng mnemonic rút gọn của FANUC LADDER-III.
- **FR-004**: MUST kiểm tra opcode, số/loại/miền tham số, quyền địa chỉ, stack, nhãn/subprogram, khối điều khiển, level/kết thúc và giới hạn riêng từng lệnh. Lỗi chỉ section/dòng/network/nguyên nhân/mục tài liệu, phân biệt cảnh báo với lỗi chặn nạp. Bản lỗi không thay bản đã nạp. CNC thiếu option/profile hoặc fixture báo đúng nguyên nhân; section ngoài Ladder hoặc section chưa biết không bị coi là opcode.
- **FR-005**: MUST suy ra và vẽ Ladder có tiếp điểm/đảo/cạnh/cuộn dây/nhánh/khối chức năng, đúng chân, dây nối và tham số; có zoom/pan/tìm địa chỉ/symbol/comment/chọn dòng ↔ phần tử. Hiện trạng thái lần thực thi gần nhất, phân biệt bị skip với FALSE và chỉ rõ lệnh ghi đầu ra gần nhất. MUST cho chỉnh sửa đồ thị trong phạm vi US8 và đồng bộ với mnemonic của section Ladder.
- **FR-006**: MUST có trợ giúp cho mọi SUB Chương 4: tên/SUB, cú pháp, điều kiện, tham số, W1/cờ, giới hạn, option/fixture CNC, ví dụ và kết quả mong đợi, mục/trang nguồn. Mười hai NOP tương thích được ghi đúng trạng thái sách quy định.

#### Độ phủ và ngữ nghĩa

- **FR-007**: MUST thực thi đủ mọi SUB/biến thể Chương 4 được liệt kê trong danh mục: 218 mã có ngữ nghĩa hoạt động, gồm cả 7 CNC, và 12 mã NOP tương thích đúng tài liệu. Đối chiếu từng tên–SUB–điều kiện–tham số–kết quả; không công bố hỗ trợ toàn chương khi còn một mã/biến thể thiếu schema, handler hoặc test độc lập.
- **FR-008**: MUST giữ đúng ST0–ST8, dịch stack, SET/RST/WRT.NOT/PUSH/POP và phát hiện cạnh theo mục 4.1; trạng thái dò cạnh theo từng vị trí lệnh, bao gồm khởi động và bị skip.
- **FR-009**: MUST giữ thứ tự điều kiện/tham số, ưu tiên RST kể cả ACT=0, W1 và thanh ghi dùng chung R9000–R9005 hoặc Z0–Z5 theo profile/4.2.1; không cho mỗi khối một bản sao cờ riêng sai semantics.
- **FR-010**: MUST nhất quán bit/byte/word/dword, byte thấp ở địa chỉ nhỏ, số bù hai/BCD, hằng/chỉ mục/gián tiếp theo đúng lệnh. Tràn, chia 0, BCD sai và chồng vùng theo từng lệnh; hành vi tài liệu không xác định phải dừng chẩn đoán thay vì tạo kết quả tùy ý.
- **FR-011**: MUST mô phỏng đủ timer/counter theo preset, giá trị hiện tại, cạnh/reset/đơn vị riêng và thời gian ảo. Cho khai báo dữ liệu đầu và vùng làm việc trong phiên; kiểm tra số trùng/ngoài miền; không cần lưu thành dự án.
- **FR-012**: MUST mô phỏng COM/COME, JMP/JMPE, JMPB/JMPC/LBL, CALL/CALLU/SP/SPE, CS/CM/CE và END1/2/3/END theo phạm vi/điều kiện/giới hạn. Không gộp semantics COM/JMP hay JMPB/JMPC. Watchdog mặc định 100.000 lệnh mỗi chu kỳ cơ sở, cho chỉnh; vượt giới hạn dừng và chỉ vị trí/nguyên nhân.
- **FR-013**: MUST thực thi đúng NOP tương thích mục 4.14: SPCNT/46, DISP/49, MMCWR/98, MMCWW/99, FNC90–FNC97/90–97; cảnh báo khi nạp và hiển thị trạng thái tương thích. SUB/opcode lạ là lỗi. Không nhầm DISP/49 với DISPB/41 có ngữ nghĩa hoạt động.
- **FR-015**: MUST có profile FANUC 30i/31i/32i/35i-MODEL B với memory A/B/C/D và profile `0i-F PMC(MEM-B)` đọc từ `%@0`; miền địa chỉ/timer/counter, quyền đọc/ghi/force dựa trên chương 2 được tham chiếu. Với nguồn đơn giản không có `%@0`, mặc định PMC thông thường, Memory-D, bật lệnh mở rộng. MUST tách option cho phép lệnh mở rộng khỏi option mở rộng vùng D lưu không mất điện: §2.1.3 tr. 51 không biến D10000+ thành địa chỉ runtime bất hợp lệ khi thiếu option lưu. Profile/model hoặc option không xác định phải có chẩn đoán riêng; không tự đổi sang cấu hình khác. Không bao gồm DCS an toàn hay liên kết CNC thật.

#### Điều khiển và thời gian

- **FR-016**: MUST có Stopped/Running/Paused/Faulted kèm lý do. Run/Resume tiếp tục; Pause trước lệnh kế tiếp. Stop chấm dứt lượt, giữ bộ nhớ/thời gian và đặt con trỏ về đầu lượt kế tiếp; scan dở đánh dấu chưa hoàn tất. Faulted chặn Run cho tới Reset/nạp bản sửa.
- **FR-017**: MUST cho chạy liên tục hoặc hữu hạn N chu kỳ cơ sở/N scan level 2/tới mốc ảo rồi Pause, để kiểm tra US1–3. Đây là điều khiển lượt chạy, không gồm bước từng lệnh/rung, breakpoint hay Step Into/Over/Out của US4.
- **FR-018**: MUST hỗ trợ chu kỳ cơ sở 4/8 ms, mặc định 8 ms; phân biệt scan level 2. Level 1 mỗi chu kỳ, level 2 theo phần chia, level 3 ở phần trống sau phần chia level 2 cuối, ảnh I/O theo mục 1.4.3–1.4.5. Lịch mô phỏng phải được công bố và xác định; không hứa thời gian CPU PMC thật.
- **FR-019**: MUST có nhịp thực/chậm/nhanh; tốc độ hiển thị không đổi kết quả ảo. Pause không tiến thời gian; hoàn tất chu kỳ mới cộng 4/8 ms. Hiển thị phân biệt thời gian phiên với mốc xử lý lệnh gần nhất để tránh hiểu sai timer ở biên chu kỳ. Kích thích định thời ở ranh giới chu kỳ; mốc không khớp lưới bị từ chối kèm gợi ý, không tự làm tròn.
- **FR-020**: MUST có Reset phiên về dữ liệu đầu do người dùng khai báo, xóa trạng thái tạm/cạnh/timer/counter đang chạy, force hoạt động và thời gian ảo; trở về Stopped, hiển thị tác động trước thao tác. Restart giữ vùng lưu và snapshot đang hoãn.
- **FR-021**: MUST tách bản nháp với bản nạp, đánh dấu khác biệt; chỉ nạp nguồn hợp lệ khi Stopped, tạo phiên mới. Không thay mã đang chạy.

#### Kích thích, force và quan sát tối thiểu

- **FR-022**: MUST có bảng I/O máy/CNC theo miền profile, bật/tắt/nhấn tạm/xung; đây là giá trị tín hiệu người dùng nhập, không phải CNC giả lập. Phân biệt ghi một lần với force liên tục. Bảng bộ nhớ cho xem/sửa bit và số 1/2/4 byte dạng nhị phân/hex/thập phân có/không dấu/BCD; từ chối ngoài miền.
- **FR-023**: MUST có force ON/OFF, release riêng/all cho bit thường X/Y/F/G/R/K/D trong miền profile cho phép; không force con trỏ/ST/cờ hệ thống/vùng làm việc nội bộ timer/counter. Giải thích phần bị cấm; force luôn thấy ở Ladder, I/O và danh sách force.
- **FR-024**: MUST tách giá trị gốc/hiệu lực. Đầu vào/chương trình ghi gốc, đọc thông thường/đầu ra quan sát dùng hiệu lực sau force; force thắng ghi khối chứa bit đó. Release dùng nền đọc hiện tại: raw sống với tín hiệu thường, ảnh đầu vào đang giữ với level 2 cho tới scan tiếp theo; giao diện phân biệt hai giá trị này. Quy ước công cụ này không cam kết giống chức năng force trên CNC thật.
- **FR-025**: MUST áp dụng thao tác thủ công trước lệnh kế tiếp khi Running/Paused, ngay khi Stopped; thông báo mốc áp dụng. Cho đặt xung đơn với chu kỳ bắt đầu/độ dài dương. Tại cùng mốc: kích thích theo thứ tự gửi → force/release theo thứ tự gửi → chụp I/O theo level → thực thi. Không gồm trình tạo/chạy kịch bản có kỳ vọng của US5.
- **FR-032**: MUST có hướng dẫn/lỗi tiếng Việt, giữ tên mnemonic và dẫn nguồn; lỗi vận hành chỉ vị trí/nguyên nhân, giữ trạng thái để xem và cho Reset/nạp sửa. Pause/Stop/Reset còn phản hồi khi lặp vô hạn hoặc phép xử lý khối quá lớn.

#### Giao diện mô phỏng Ladder

- **FR-033**: MUST lấy sơ đồ Ladder làm vùng chính khi quan sát Simulate. Các lệnh thường dùng để mở/lưu/nạp nguồn, Simulate/Pause/Stop/Reset và kích thích đầu vào phải dễ tìm; biên tập mnemonic, bảng I/O/bộ nhớ, danh sách force và trợ giúp vẫn truy cập được nhưng không che hoặc thu nhỏ mạch khi không dùng. Không dùng bảng lệnh thay cho sơ đồ mạch.
- **FR-034**: MUST vẽ mạch, địa chỉ và nhãn lệnh bằng phông monospace cỡ lớn; ở mức phóng mặc định trên cửa sổ 1366×768, chữ chính trên sơ đồ tối thiểu 16 pt, phần tử không chồng lấn, dây nối rõ và có thể cuộn/phóng to/di chuyển mạch. Giữ kích thước chữ đọc được khi thay đổi kích thước cửa sổ.
- **FR-035**: MUST làm sáng theo trạng thái thực thi mới nhất các đoạn dây đang có dòng điện, tiếp điểm đang dẫn và coil đang có điện trong khi Simulate hoặc sau một scan; nhánh song song chỉ sáng trên đường thực sự dẫn. Tiếp điểm đóng nhưng không có nguồn phía trước không được biểu diễn như dây có điện. Cập nhật khi input/force/scan thay đổi; thể hiện trạng thái OFF, chưa thực thi, bị skip và force bằng chữ/ký hiệu riêng ngoài màu sắc.
- **FR-036**: MUST có menu ngữ cảnh bằng chuột phải trên tiếp điểm/coil có địa chỉ bit để Force ON, Force OFF, Release force; thao tác gắn đúng địa chỉ phần tử được nhấn, theo quyền force của profile, hiện dấu force và giá trị gốc/hiệu lực sau khi áp dụng. Không thực thi lệnh force trên nền sơ đồ hoặc phần tử không hợp lệ.

#### Hiệu suất Ladder lớn

- **FR-037**: MUST hỗ trợ quan sát, cuộn, pan, zoom, tìm địa chỉ và menu force với 100, 300 và 1.000 mạng trong cùng chương trình; cả mạng đơn lẫn mạng có nhánh nối tiếp/song song. Nạp/cập nhật/đổi vùng nhìn không làm mất bản nạp, trạng thái force, liên kết nguồn hoặc giá trị hiệu lực. Khi phần tử ngoài màn hình xuất hiện trở lại, phải thể hiện trạng thái mới nhất của phiên, không dùng màu/trạng thái cache đã hết hạn.
- **FR-038**: MUST giữ bố cục và liên kết phần tử ổn định giữa các scan; cập nhật trạng thái không dựng lại toàn bộ sơ đồ hoặc đặt lại thanh cuộn/zoom/lựa chọn/menu đang mở. Chi phí vẽ và hit-test trên UI phải chủ yếu theo số phần tử đang nhìn thấy và phần bị thay đổi, không duyệt/dựng lại mọi phần tử trong chương trình cho mỗi khung hình. Cache phải có giới hạn, giải phóng khi nạp phiên mới; không được giảm cỡ chữ/ẩn nhãn trạng thái/force để đạt tốc độ.
- **FR-039**: MUST tách nhịp chạy engine, nhận lệnh điều khiển và nhịp hiển thị. Giới hạn cập nhật trạng thái giao diện tối đa 20 lần/giây khi Running; có thể gộp ảnh quan sát trung gian, nhưng không bỏ scan, kích thích, force/release, phát hiện cạnh hay mốc thời gian ảo. Cuộn/pan được vẽ độc lập với nhịp 20 Hz này. Kênh quan sát có dung lượng hữu hạn, ưu tiên trạng thái mới nhất và không cản Ack/lệnh điều khiển; ảnh cuối sau Pause/Stop/Fault phải được phát và hiển thị. Ảnh/delta phải đủ revision để không áp dụng sai phiên hoặc mất thay đổi khi bỏ ảnh trung gian.
- **FR-040**: MUST có bộ benchmark tái chạy offline để tách thời gian biên dịch/bố cục, lấy mẫu I/O, thực thi scan, tạo/vận chuyển ảnh quan sát, cập nhật model UI và vẽ. Kết quả ghi rõ môi trường, kích thước chương trình, mức zoom/cửa sổ, tải thay đổi tín hiệu/force, số mẫu và median/p95/max. Số đo offscreen là chẩn đoán, không thay cho đo độ trễ tương tác trên cửa sổ Windows thực. Tối ưu truy cập bộ nhớ/lấy mẫu hay backend native vẫn phải giữ đúng miền profile, ảnh I/O, raw/effective, cạnh, lịch xung và thứ tự lệnh.

#### Tệp FANUC LADDER-III đầy đủ, comment và round-trip

- **FR-041**: MUST nhận dạng và giữ ranh giới section của định dạng full-options gặp trong `HIEN.txt`: `%@A` bao ngoài, `%@0` system parameter/model, `%@1` title, `%@2-C2` symbol/comment, `%@3` Ladder, `%@4` message, `%@5` I/O module và `%@E` kết thúc. Section chưa biết phải được giữ nguyên và cảnh báo; không được bỏ hoặc tự diễn giải thành Ladder.
- **FR-042**: MUST lưu bản raw theo byte của toàn tệp và từng section, gồm thứ tự, spacing, CRLF/LF, encoding/BOM nếu có và byte Control-Z. Save As khi không sửa phải giống từng byte; khi chỉ sửa Ladder, mọi byte ngoài nội dung `%@3` và mọi network `%@3` không sửa phải giống đầu vào.
- **FR-043**: MUST phân tích `%@2-C2` thành địa chỉ, symbol và các comment `$1/$2` nếu có; phân tích chú thích inline `;(symbol)`, `"comment"` và net comment `;[...]` trong `%@3`. Metadata hiển thị gắn với địa chỉ/network nhưng không tham gia thực thi. Nếu hai nguồn khác nhau, MUST giữ cả hai, chỉ rõ nguồn và không âm thầm chọn dữ liệu rồi ghi ngược.
- **FR-044**: MUST có bốn chế độ nhãn node: Address, Symbol, Address + Symbol, Address + Symbol + Comment. Mặc định Address + Symbol; comment đầy đủ phải truy cập được bằng chọn/hover ở mọi chế độ. Node không symbol/comment vẫn hiện địa chỉ. Net comment hiển thị cùng network. Tìm kiếm phải nhận địa chỉ, symbol, relay comment, net comment và message.
- **FR-045**: MUST bảo vệ mọi section ngoài `%@3` khỏi chỉnh sửa trong luồng sửa Ladder. Người dùng có thể xem raw và metadata đã phân tích nhưng thay đổi topology, opcode, operand hoặc địa chỉ không được tự sửa system parameter, title, symbol/comment, message, I/O module hay section chưa biết. Địa chỉ mới chưa có metadata được phép nếu hợp lệ và phải được đánh dấu.
- **FR-046**: MUST cho sửa Ladder bằng sơ đồ và mnemonic section `%@3`: thêm/xóa/đổi tiếp điểm, coil, nhánh, TMR, DEC, functional block/operand và net comment; hỗ trợ chọn nhiều, undo/redo, copy/paste network và kiểm tra trước khi áp dụng. Mỗi thao tác phải giữ ánh xạ hai chiều; network lỗi không được commit vào bản có thể xuất.
- **FR-047**: MUST xuất bằng Save As sang tệp mới theo mặc định. Serializer chỉ tạo lại network đã sửa theo cú pháp FANUC LADDER-III, duy trì thứ tự level/subprogram END1/END2/SP/SPE/END, tạo tiền tố network hợp lệ và không thay đổi network khác. Trước xuất phải kiểm tra topology, stack, số operand, miền địa chỉ, timer/counter, CALL/SP/SPE và kết thúc chương trình.
- **FR-048**: MUST cung cấp kiểm tra nội bộ cho artifact đã xuất, gồm cú pháp/profile và byte diff chứng minh chỉ Ladder đã sửa thay đổi, mọi metadata/model section và byte ngoài network mục tiêu được giữ nguyên. Trạng thái nghiệm thu ngoài bằng FANUC LADDER-III (nếu người dùng thực hiện) phải được phân biệt riêng; kiểm tra nội bộ không được tự gắn nhãn “đã kiểm chứng import”. Import thực tế không phải điều kiện hoàn thành phần implement.
- **FR-049**: MUST nhận và thực thi toàn bộ tập functional instruction xuất hiện trong `HIEN.txt`: TMR/SUB 3, DEC/SUB 4 và 24 SUB số `1, 2, 5, 6, 8, 14, 15, 16, 23, 24, 25, 27, 31, 32, 36, 37, 40, 41, 51, 58, 64, 65, 71, 72`, đúng tên/operand là END1, END2, CTR, ROT, MOVE, DCNV, COMP, COIN, NUME, TMRB, DECB, CODB, DCNVB, COMPB, ADDB, SUBB, NUMEB, DISPB, WINDR, DIFD, END, CALL, SP, SPE. Không được nạp thành công nếu bất kỳ lệnh nào trong tập này chỉ là NOP giả.
- **FR-050**: MUST mô phỏng DISPB/SUB 41 bằng message table `%@4` và bit yêu cầu A: khi ACT=1, danh sách message/alarm giả lập phản ánh các bit A đang bật; ACT=0 không xử lý display. Operand 0 và giá trị legacy 1..2000 đều được chấp nhận, gồm `100` trong `HIEN.txt`; giao diện ghi rõ đây là màn hình CNC giả lập.
- **FR-051**: MUST mô phỏng WINDR/SUB 51 cho mọi function code mà Chương 5 định nghĩa cho lệnh này. Riêng function code 28 mà `HIEN.txt` thiết lập ở R700 phải đọc machine coordinates từ fixture trục ngoại vi, hỗ trợ chọn một trục hoặc `M=-1` cho mọi trục, ghi completion code/data length/data signed 4-byte đúng cấu trúc Chương 5 và đặt W1 theo high-speed response. Thiếu fixture, axis/M sai hoặc function code chưa được tài liệu định nghĩa phải trả lỗi xác định và trạng thái quan sát được, không tự thành công hay tạo tọa độ ngẫu nhiên.
- **FR-052**: MUST phân tích `%@3` của `HIEN.txt` thành đúng 696 network với tiền tố `Nxxxxx:`, lệnh cơ bản, TMR/SUB 3, DEC/SUB 4 và toàn bộ SUB của FR-049. Mỗi functional block phải có schema operand theo đúng dạng thực tế (kể cả dòng tham số rút gọn và chú thích); parser không được nuốt lệnh/network tiếp theo khi gặp khối lỗi. Chẩn đoán phải trỏ đúng dòng nguồn, SUB và operand; chỉ kiểm tra stack/topology sau khi có biểu diễn network đầy đủ để tránh lỗi dây chuyền giả.
- **FR-053**: MUST truyền profile `0i-F PMC(MEM-B)` từ `%@0` và dữ liệu `%@4` vào bản nạp/phiên, rồi mô phỏng đúng các level, chu kỳ scan, CALL/SP/SPE và đường đi/điều kiện thực thi trong `HIEN.txt`. Runtime phải có bộ thực thi thật cho các SUB của FR-049, trạng thái timer/counter và bộ nhớ dùng chung theo FR-009–011; lệnh chưa có semantics không được âm thầm bỏ qua hoặc coi là thành công.
- **FR-054**: MUST cho người dùng nạp `HIEN.txt` trực tiếp sau khi mở, vẽ đủ network/functional block và khởi tạo phiên mô phỏng. Khi nạp thất bại, giao diện phải giữ tệp mở, hiển thị số lỗi, dòng, nguyên nhân gốc và phân biệt lỗi cú pháp/operand, lệnh chưa hỗ trợ, cấu hình fixture CNC còn thiếu; không được báo “đã nạp” hoặc bật Simulate khi chưa có `CompiledProgram` hợp lệ.
- **FR-055**: MUST dùng `HIEN.txt` nguyên gốc làm fixture hồi quy end-to-end: kiểm kê network/lệnh, biên dịch không lỗi, vẽ mạng đầu/giữa/cuối, chạy nhiều scan với dữ liệu đầu xác định và kiểm tra các điểm đo bit/word, timer/counter, nhánh CALL, DISPB và WINDR. Ghi rõ fixture đầu vào và kết quả mong đợi; chạy chậm/nhanh hoặc đổi viewport không được đổi kết quả logic. Không dùng việc mở tệp hoặc Save As byte-identical làm bằng chứng đã mô phỏng được.
- **FR-056**: MUST nhận và mô phỏng EXIN/42, WINDW/52, AXCTL/53, PSGN2/63 và PSGNL/50 bên cạnh DISPB/41 và WINDR/51. Mỗi lệnh có số/kiểu tham số, chân ACT/RST/W1, trạng thái chờ/hoàn tất/lỗi, vùng dữ liệu và điều kiện option/profile riêng theo mục 4.11.1–4.11.7; không được dùng NOP hoặc phản hồi thành công cố định.
- **FR-057**: MUST cho khai báo fixture CNC/ngoại vi có phiên bản và nguồn gốc: message/request, external input, CNC window read/write theo từng function code Chương 5, phản hồi điều khiển trục và vị trí trục/path theo thời gian ảo. Fixture phải kiểm tra độ rộng, miền, thứ tự byte, số trục/path và thời điểm phản hồi trước khi chạy; thiếu dữ liệu cần thiết phải tạo trạng thái chờ hoặc lỗi đúng quy tắc lệnh và luôn nhìn thấy được.
- **FR-058**: MUST giữ thứ tự lệnh và tính nguyên tử của tác động CNC. ACT/RST, W1, completion/error code, data length, output memory và trạng thái yêu cầu chỉ đổi tại mốc xử lý được định nghĩa; Pause/Stop/Reset và force không được tạo phản hồi hoặc ghi dở. Dữ liệu CNC giả lập phải được phân biệt trên giao diện với dữ liệu PMC thực và không mô phỏng động lực học máy.
- **FR-059**: MUST kiểm kê đủ 230 mã SUB trong [instruction-catalog.md](instruction-catalog.md): 218 mã hoạt động, gồm bảy mã CNC, và 12 mã NOP tương thích. Mỗi mã hoạt động và mỗi biến thể/function code được sách mô tả phải có schema, handler, nguồn trang, fixture ngữ nghĩa độc lập và ca biên/lỗi; WINDR/WINDW bao gồm 123 function code cơ sở đã kiểm kê ở [cnc-function-codes.md](cnc-function-codes.md) và offset path áp dụng. Thiếu một mục là lỗi độ phủ chặn tuyên bố hoàn thành. TMR/DEC dạng rút gọn vẫn ánh xạ đúng SUB 3/4.

### Ma trận phạm vi và nguồn đối chiếu

Nguồn chuẩn: [FANUC B-64513EN/01](../../docs/b-64513en-01-fanuc-pmc-programming_compress.pdf), chương 4, trang in 206–548 (PDF 228–570, đếm từ 1). Chương 1.4.3–1.4.5 và 2.1/2.2 bổ sung phụ thuộc semantics. B/W/D/N là các biến thể thực tế liệt kê trong sách, không tự suy ra tên mới.

| Mục / trang in | Phạm vi hiện tại | Đối chiếu nghiệm thu |
| --- | --- | --- |
| 4.1 / 206–235 | 24 lệnh cơ bản + aliases FR-002 | Chân trị, stack, nhánh, nhiều coil, cạnh đầu/skip |
| 4.2 / 236–240 | SUB/điều kiện/PRM/W1/cờ/kiểu dữ liệu | Bảng 4.2.1(a), RST ưu tiên, chung bộ nhớ |
| 4.3 / 241–254 | TMR/TMRB/TMRBF/TMRC/TMRST/TMRSS | On/off delay, reset, preset biên, độ phân giải |
| 4.4 / 255–267 | CTR/CTRB/CTRC/CTRD | Cạnh, chiều, reset, biên |
| 4.5 / 268–300 | MOVB/W/D/N, MOVE/MOVOR/XMOVB/XMOV/MOVBT, SETNB/W/D, XCHGB/W/D, SWAPW/D, DSCHB/DSCH | Độ rộng/mặt nạ/chỉ mục/chồng vùng |
| 4.6 / 301–323 | TBLRB/W/D/N, TBLWB/W/D/N; DSEQ/DSNE/DSGT/DSLT/DSGE/DSLE+B/W/D; DMAX/DMIN+B/W/D | Bảng/tìm kiếm/không thấy/biên |
| 4.7 / 324–345 | EQ/NE/GT/LT/GE/LE/RNG+B/W/D; COMPB/COMP/COIN | Có dấu, khoảng, W1/cờ |
| 4.8 / 346–419 | DIFU/DIFD/EOR/AND/OR/NOT/PARI/SFT; EOR/AND/OR/NOT+B/W/D; SHL/SHR/ROL/ROR/BSET/BRST/BTST/BPOS/BCNT+B/W/D/N | Xung, bit biên, shift/rotate, độ rộng |
| 4.9 / 420–439 | COD/CODB/DCNV/DCNVB/DEC/DECB; TBCD/FBCD+B/W/D | BCD/nhị phân, âm/biên/BCD sai |
| 4.10 / 440–477 | ADDB/SUBB/MULB/DIVB; ADD/SUB/MUL/DIV; NUMEB/NUME; ADDS/SUBS/MULS/DIVS/MODS/INCS/DECS/ABSS/NEGS+B/W/D | Tràn/chia 0/âm nhỏ nhất/cờ |
| 4.11 / 478–515 | Cả bảy mã DISPB/41, EXIN/42, PSGNL/50, WINDR/51, WINDW/52, AXCTL/53, PSGN2/63 và mọi function code Chương 5 tương ứng | Fixture message, external input, window read/write, điều khiển/vị trí trục; ACT/RST/W1, completion/error và thời điểm phản hồi |
| 4.12 / 516–539 | COM/COME/JMP/JMPE/JMPB/JMPC/LBL/CALL/CALLU/SP/SPE/END1/2/3/END/NOP/CS/CM/CE | Đường đi, skip, call, level, watchdog |
| 4.13 / 540–546 | ROT/ROTB | Chiều/đường quay/đích/biên |
| 4.14 / 547 | NOP tương thích FR-013 | Không tác động, có cảnh báo |
| 4.15 / 548 | Vòng nhảy không dừng và điều kiện lệnh nội bộ | Dừng và chẩn đoán; trường hợp CNC thiếu option/fixture |

**Lỗi in đã xác nhận**: 4.9.8 trang 438 ghi FBCDB/W/D là SUB 313/314/315 ở tiêu đề nhưng bảng 4.9.8(a), sơ đồ và mnemonic trang 439 dùng **316/317/318**. Dùng 316/317/318 cho FBCDB/W/D, 313/314/315 cho TBCDB/W/D. Mâu thuẫn khác ghi trong bảng đối chiếu, không tự đoán rồi công bố tương thích.

### Căn cứ thực chiến: `HIEN.txt`

Kết quả kiểm kê ngày 2026-11-12; tệp này là fixture nghiệm thu bắt buộc, không phải ví dụ tối giản:

| Dữ liệu quan sát | Giá trị |
| --- | --- |
| Kích thước / số dòng | 264.460 byte / 7.443 dòng |
| Bao và section | `%@A`, `%@0`, `%@1`, `%@2-C2`, `%@3`, `%@4`, `%@5`, `%@E`, sau cùng có Control-Z |
| Profile ghi trong tệp | `0i-F PMC(MEM-B)`, counter data type BCD |
| Ladder | 696 network, từ `N00001` đến `N00696` |
| Metadata Ladder | 3.605 inline symbol, 1.754 inline quoted comment, 44 net comment |
| Symbol/comment table | 2.196 entry địa chỉ/symbol, 554 dòng `$1` comment |
| Cú pháp cơ bản thực tế | RD, RD.NOT, RD.STK, RD.STK.NOT, AND, AND.NOT, AND.STK, OR, OR.NOT, OR.STK, WRT |
| Functional instruction | 121 dòng `SUB`, 51 TMR, 55 DEC; 26 loại khác nhau theo FR-049 |
| CNC instruction đang dùng | DISPB/SUB 41 với operand legacy `100`; WINDR/SUB 51, vùng R700 được chuẩn bị cho function code 28 và `M=-1` |
| Message/I-O | `%@4` ánh xạ A-address tới mã/message; `%@5` chứa cấu hình channel X/Y |

### Vì sao `HIEN.txt` chưa mô phỏng được — việc cần hoàn thành

Kiểm tra lại ngày 2026-11-13: **Mở…** đọc full-options và đưa `%@3` vào ô mnemonic; **Nạp mạch** vẫn gửi riêng chuỗi đó đến compiler. Parser đã nhận 51 TMR và 55 DEC, nhưng `compile_source(FanucDocument(HIEN.txt).editor_text)` vẫn `valid=False` với 173 chẩn đoán (85 `UNSUPPORTED_SUB`, 2 `FEATURE_DEFERRED_CNC`, 85 `STACK_OVERFLOW`, 1 `STACK_UNBALANCED`). Stack errors có thể là dây chuyền do validator chưa có AST/block đầy đủ; không coi đây là lỗi của tệp gốc.

| Trở ngại đã quan sát | Bằng chứng hiện tại | Việc cần làm và điều kiện đóng |
| --- | --- | --- |
| Functional block chưa được đọc đủ | 85 `UNSUPPORTED_SUB`; parser nhận TMR/DEC nhưng chưa đủ schema và handler của 26 loại trong tệp | Xây schema cho đủ 26 loại trong FR-049, kiểm tra số/kiểu/miền operand từng khối, giữ source span và network; không còn `UNSUPPORTED_SUB` với `HIEN.txt` (FR-049, FR-052). |
| Hai lệnh CNC cần cho tệp chưa có handler | Một `SUB 41` DISPB và một `SUB 51` WINDR còn tạo 2 `FEATURE_DEFERRED_CNC` trong mã hiện tại | Chuyển cả bảy mã CNC mục 4.11 thành phạm vi triển khai; cấp fixture xác định, kiểm chứng thành công/lỗi/chờ. Ưu tiên DISPB/WINDR để nạp HIEN (FR-050–053, FR-056–059). |
| Dạng TMR/DEC rút gọn đã được nhận ở parser | Parser nhận đủ 51 TMR và 55 DEC, DEC giữ hai dòng nguồn; chưa có schema/handler hoàn chỉnh | Hoàn thiện kiểm tra operand, semantic và ánh xạ graph cho TMR/SUB 3, DEC/SUB 4 (FR-052). |
| Kiểm tra stack đang chạy trên chương trình thiếu block | 85 `STACK_OVERFLOW`, 1 `STACK_UNBALANCED` sau các lỗi trên; validator chưa kiểm tra theo AST network đầy đủ | Kiểm tra stack theo từng network sau parse hoàn chỉnh; triệt lỗi dây chuyền trước khi kết luận nguồn có lỗi thật (FR-008, FR-012, FR-052). |
| Engine và bản nạp chưa mang ngữ cảnh máy | Runtime hiện duyệt lệnh tuần tự, chỉ thực thi lệnh cơ bản và TMRB/TMRBF; lệnh khác sẽ fault. UI gửi `%@3` mà chưa truyền profile `%@0`/message `%@4` | Hiện thực các SUB, điều khiển CALL/SP/SPE/level, bộ nhớ và thời gian scan theo profile; nạp metadata/fixture CNC vào phiên; có ca đo trạng thái qua nhiều scan (FR-009–012, FR-015, FR-053). |
| Chưa có đường nghiệm thu tệp thật | UI chỉ tạo sơ đồ khi biên dịch thành công; kiểm thử hiện có chứng minh một phần mở/lưu tệp, chưa chứng minh nạp/chạy `HIEN.txt` | Tự động kiểm tra tải → nạp → vẽ 696 network → chạy/force/pause với kết quả kỳ vọng, rồi đo hiệu năng trên tệp thật; báo rõ trạng thái hỗ trợ ở UI (FR-054–055, SC-018). |

Thứ tự xử lý: (1) parser và schema + chẩn đoán không dây chuyền, (2) validator/profile/đồ thị và nạp, (3) runtime/control flow và 26 loại lệnh của HIEN, (4) hồi quy `HIEN.txt` và đo UI, (5) hoàn thiện 218 mã hoạt động cùng 12 NOP tương thích và toàn bộ function code CNC theo SC-019–020. Không đánh dấu “mô phỏng được `HIEN.txt`” khi mới mở được file hoặc chỉ render tĩnh; không đánh dấu “đầy đủ Chương 4” khi mới đạt HIEN.

Nguồn định dạng đối chiếu là *FANUC LADDER-III Operator's Manual* B-66234EN/08, Chương 6 và 10.4.5–10.4.6: full-options mnemonic có các section system parameter/title/symbol-comment/Ladder/message/I/O, và `MnemonicToSrc` là đường chuyển ngược về source. Bản manual công khai dùng để nghiên cứu: [B-66234EN/08 mirror](https://pdfcoffee.com/manual-fanuc-ladder-iii-pdf-free.html). Ngữ nghĩa lệnh lấy từ [FANUC B-64513EN/01](../../docs/b-64513en-01-fanuc-pmc-programming_compress.pdf), đặc biệt 4.11.1 DISPB, 4.11.3 WINDR và 5.5.3 function code 28. Khi nguồn online và manual lập trình cục bộ khác nhau, không tự suy diễn; ghi mâu thuẫn và yêu cầu nghiệm thu trên FANUC LADDER-III.

### Key Entities *(include if feature involves data)*

- **Nguồn/bản nạp**: Văn bản, phiên bản, chẩn đoán; lệnh/tham số, dòng/rung, nhãn/subprogram/level và liên kết sơ đồ.
- **Tài liệu mnemonic đầy đủ**: Raw bytes, encoding/xuống dòng/terminator, thứ tự section, vùng được bảo vệ, tập network đã sửa và trạng thái tương thích import.
- **Section FANUC**: Marker, loại đã biết/chưa biết, raw span và dữ liệu đã phân tích; section ngoài Ladder mặc định chỉ đọc.
- **Symbol/comment**: Địa chỉ, symbol, `$1/$2` comment, inline annotation, net comment, nguồn và trạng thái xung đột.
- **Profile PMC**: Miền bộ nhớ, option lệnh, quyền, số timer/counter và lịch mô phỏng.
- **Phiên**: Trạng thái, con trỏ, logic stack/lời gọi nội bộ, bộ nhớ, trạng thái riêng lệnh, chu kỳ/scan/thời gian ảo.
- **Tín hiệu/vùng nhớ**: Địa chỉ, độ rộng, kiểu, quyền, giá trị gốc/hiệu lực và lệnh ghi gần nhất.
- **Force**: Địa chỉ bit, giá trị ép, mốc áp dụng/gỡ.
- **Xung đơn**: Địa chỉ đầu vào, chu kỳ bắt đầu, độ dài và trạng thái đã áp dụng; dữ liệu tạm của phiên.
- **Cấu hình timer/counter**: Số, preset, giá trị đầu/vùng làm việc, đơn vị và trạng thái vận hành hiển thị.
- **Message CNC giả lập**: A-address, số/type message, nội dung `%@4`, trạng thái request/display và dấu dữ liệu giả lập.
- **Fixture CNC window**: Function code, số trục, machine coordinate theo trục, completion/error, thời điểm phản hồi và provenance giả lập.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% của 218 SUB hoạt động và mọi biến thể/function code được Chương 4–5 mô tả có ví dụ hợp lệ, kết quả mong đợi độc lập và ca biên/lỗi; 12 NOP tương thích có ca chứng minh không ghi trạng thái. Cả bảy SUB CNC có nghiệm thu riêng; thiếu schema, handler hoặc fixture là chưa đạt.
- **SC-002**: Tất cả tình huống chấp nhận US1–3, force/ghi khối/release, cạnh, timer/counter, RST ưu tiên và đường đi cho kết quả đúng; không có force hoạt động bị ẩn.
- **SC-003**: Với 10.000 lệnh thực thi/chu kỳ, 200 hàng bộ nhớ/I/O đang hiển thị, Windows 4 lõi/8 GB RAM: 95% Pause/Stop/force phản hồi trong 200 ms; vòng lặp vô hạn vẫn Stop được trong 1 giây.
- **SC-004**: Cùng tải SC-003, thay đổi tín hiệu hiển thị trong 250 ms ở ít nhất 95% lần đo khi chạy nhịp thực. Có thể gộp lần vẽ khi chạy nhanh nhưng kết quả logic không thay đổi.
- **SC-005**: Cùng dữ liệu đầu và lịch xung đơn, ba lượt 1.000 chu kỳ ở các tốc độ khác nhau có cùng bộ nhớ/cờ tại các mốc ảo; kiểm chứng bằng bộ thử, không yêu cầu trình kịch bản người dùng.
- **SC-007**: Ít nhất 4/5 người biết Ladder cơ bản hoàn thành trong 10 phút với hướng dẫn: nhập ví dụ, xem Ladder, bật đầu vào, force/release, chạy hữu hạn và đọc kết quả timer/counter; không cần sửa mã ứng dụng.
- **SC-008**: Trên cửa sổ 1366×768 với ví dụ nối tiếp/song song, 5/5 người thử nghiệm nhìn được địa chỉ và đường có điện ở mức phóng mặc định; mọi trạng thái ON/OFF/force trong bộ tình huống US1–2 có thể xác định đúng từ sơ đồ mà không cần bảng lệnh. Menu chuột phải force/release áp dụng đúng phần tử trong 100% tình huống nghiệm thu.

- **SC-009**: Với bộ tải 100/300/1.000 mạng đơn và mạng nhánh (mỗi mạng nhánh có ba tiếp điểm và một coil), Windows 4 lõi/8 GB RAM, cửa sổ 1366×768, màn hình 60 Hz, zoom 100%: p95 từ sự kiện cuộn tới khung hiển thị cập nhật <=33 ms khi Paused và <=50 ms khi Running; không có lượt cuộn vượt 100 ms. Mục tiêu cải thiện thêm là 16,7 ms khi Paused. Với từng tải/trạng thái, warm-up 5 giây rồi đo ít nhất 30 giây và 100 sự kiện; ghi rõ cách đo khung hiển thị. Benchmark offscreen không đủ để kết luận đạt tiêu chí này.
- **SC-010**: Cùng bộ tải SC-009, khi 50% bit đầu vào đổi mỗi lần xuất bản trạng thái, cập nhật model trạng thái trên UI có p95 <=10 ms và không thay số lượng đối tượng bố cục theo từng scan. p95 từ Ack áp dụng input/force tới hiển thị đúng <=250 ms; p95 Pause/Stop/force phản hồi <=200 ms, đồng thời cuộn được. Các ngưỡng này áp dụng riêng cho bộ tải Ladder lớn; tải 10.000 lệnh và 200 hàng bảng của SC-003/004 vẫn phải nghiệm thu riêng. Không cộng thời gian ảo dựa trên số khung đã vẽ.
- **SC-011**: Khi giữ nguyên viewport và tăng chương trình từ 300 lên 1.000 mạng cùng loại, số phần tử được vẽ/hit-test hoạt động phải bị giới hạn bởi viewport và vùng đệm tối đa hai viewport mỗi phía; cache hình ảnh/lệnh vẽ tối đa 64 MiB, bộ nhớ model có thể tăng theo kích thước nguồn. Sau warm-up, 10 lượt cuộn đầu-cuối và quay lại không tăng bộ nhớ giữ lại quá 10% so với sau lượt đầu. Bộ thử phải kiểm tra trạng thái/force khi phần tử trở lại màn hình và ở zoom 50%/100%/200%; zoom nhỏ được tính tải theo số phần tử thực sự thấy. Đối chiếu cùng nguồn/dữ liệu/lịch kích thích ít nhất 1.000 scan để bảo đảm renderer/tối ưu engine không đổi kết quả logic.
- **SC-012**: `HIEN.txt` mở thành công với đủ 696 network; kiểm kê tự động khớp 24 SUB số khác nhau, TMR/SUB 3 và DEC/SUB 4, không có dòng hợp lệ nào bị báo opcode/operand lạ và không có section ngoài Ladder bị đưa vào chương trình thực thi.
- **SC-013**: Với mẫu ít nhất 100 node có metadata, 100% địa chỉ, symbol và comment hiển thị khớp `%@2-C2`/inline source; bốn chế độ nhãn đổi qua lại mà không mất metadata, force hoặc trạng thái điện. Cả 44 net comment của fixture gắn đúng network.
- **SC-014**: Save As `HIEN.txt` không sửa tạo tệp giống từng byte. Sau khi sửa một network, 100% byte ngoài nội dung `%@3` và 100% network không sửa giống đầu vào; diff chỉ chứa network đã sửa và metadata đánh dấu dự kiến.
- **SC-015**: Tệp full-options đã sửa tối thiểu một tiếp điểm, một nhánh và một functional block vẫn giữ nguyên từng byte ở mọi section/metadata ngoài network Ladder được sửa; profile/model, symbol/comment, message, I/O, section chưa biết, encoding/newline và Control-Z đều không đổi. Từng artifact biên dịch hợp lệ, diff chỉ nêu đúng network dự kiến và hash được ghi lại. Người dùng tự kiểm tra import FANUC khi thuận tiện; việc đó không chặn implement.
- **SC-016**: Toàn bộ 26 loại functional instruction của FR-049 có test ngữ nghĩa hợp lệ/lỗi; chạy `HIEN.txt` không dùng NOP giả. DISPB phản ánh đúng 100% message request trong bộ tình huống; WINDR function 28 trả đúng tọa độ/completion/data length/W1 cho một trục, mọi trục, fixture thiếu và axis sai.
- **SC-017**: Trong thử nghiệm với ít nhất 5 người biết Ladder, 5/5 người tìm được node bằng địa chỉ hoặc comment, đọc được cả address và symbol, sửa một network, xem diff vùng thay đổi và xuất Save As trong 10 phút mà không chạm vào system parameter/model/I/O section.
- **SC-018**: Trên `HIEN.txt` nguyên gốc, nhấn Mở… → Nạp mạch → Simulate tạo phiên hợp lệ, vẽ đủ 696 network và chạy ít nhất 1.000 scan không có lỗi parser/unsupported/stack giả hoặc runtime fault. Bộ fixture cố định phải kiểm tra đầu ra/word, timer/counter, CALL/SP/SPE, message DISPB và phản hồi WINDR ở các mốc xác định; kết quả logic giống nhau khi chạy từng scan, chạy liên tục và khi cuộn/zoom. Nếu fixture CNC bắt buộc chưa được cấp, UI phải chẩn đoán rõ và không tuyên bố đạt tiêu chí này.
- **SC-019**: Báo cáo độ phủ liệt kê đúng 230 mã SUB từ tài liệu: 218 mã hoạt động và 12 NOP tương thích; không có mã CNC ở trạng thái “deferred”. Mọi mã hoạt động và mọi function code Chương 5 liên quan đều có schema/handler/test nguồn độc lập; chạy từng fixture thành công, kiểm tra lỗi và profile/option không phù hợp. Chạy được `HIEN.txt` chỉ chứng minh SC-018, không thay thế tiêu chí này.
- **SC-020**: Với từng SUB 41/42/50/51/52/53/63, chạy ít nhất một ca hoàn tất, một ca phản hồi lỗi hoặc thiếu fixture và một ca ACT=0; AXCTL có thêm ca RST ưu tiên, WINDR/WINDW có ca data length/completion, PSGN2/PSGNL có ca biên vị trí và EXIN có ca chờ phản hồi. Tất cả bộ nhớ, W1 và mốc thời gian ảo khớp kết quả tính độc lập; không có phản hồi thành công tự phát.

### Căn cứ và hướng cải tiến hiệu suất (2026-11-09)

Kết quả chẩn đoán hiện trạng, giới hạn phép đo và đề xuất kiến trúc nằm trong [performance-review.md](performance-review.md); số liệu thô ở [benchmarks/baseline-2026-11-09.json](benchmarks/baseline-2026-11-09.json). Đây là baseline trước cải tiến, **chưa phải bằng chứng đạt SC-009–011**. Hướng đề xuất: lưu bố cục ổn định và chỉ vẽ phần đang nhìn thấy bằng Qt, cập nhật trạng thái theo phần thay đổi, tách nhịp chạy/hiển thị, lấy mẫu I/O theo khối hợp lệ và tối ưu dữ liệu thực thi đã được kiểm tra. Chỉ cân nhắc Cython/Rust/C++ sau profiling lại; chưa có phép so sánh native tương đương để tuyên bố “gần C”.

## Assumptions

- Phạm vi theo yêu cầu cuối: US1/2/3/6/7/8 hoạt động; US4/5 hoãn. Toàn bộ bảy SUB CNC mục 4.11 thuộc US6; giữ nguyên ID để truy vết, SC-006 cũ liên quan kịch bản vẫn hoãn.
- Windows là môi trường mặc định; chạy mô phỏng cốt lõi offline, không cần tài khoản. Giao diện/hướng dẫn tiếng Việt, mnemonic giữ tiếng Anh.
- Cần đầy đủ 230 mã SUB Chương 4 theo sách, gồm 218 mã hoạt động và 12 mã NOP tương thích. `HIEN.txt` là fixture tích hợp bắt buộc nhưng không bao trùm mọi mã; chỉ hoàn thành khi cả SC-018 và SC-019–020 đạt.
- Ngoài phạm vi: kết nối CNC thật, chứng nhận DCS, động lực học máy/trục, chỉnh sửa system parameter/title/symbol table/message/I/O module, debugger/trace/snapshot/lưu dự án/trình kịch bản. Sửa bằng sơ đồ Ladder và xuất mnemonic full-options thuộc phạm vi hiện tại; không tạo hoặc sửa định dạng nhị phân `.LAD`.
- Nguồn phải có cấu trúc END theo sách; trợ giúp được sinh khung nhưng phải hiển thị mã, không chèn ngầm lúc thực thi.
- Lịch mô phỏng xác định không dự đoán CPU PMC thật. Tài liệu B-64513EN/01 cục bộ là nguồn chuẩn; chương 1/2 chỉ bổ sung ngữ nghĩa được tham chiếu.
- B-66234EN/08 công khai trên web là nguồn mô tả định dạng full-options và luồng Mnemonic to Source. Khả năng import thực tế có thể được người dùng nghiệm thu riêng bằng FANUC LADDER-III; không yêu cầu phần mềm đó để implement hay hoàn thành task. `HIEN.txt` là fixture profile `0i-F PMC(MEM-B)` và không được chỉnh sửa trực tiếp trong kiểm thử; mọi output dùng đường dẫn mới.
- Constitution hiện là template chưa phê chuẩn; ví dụ bên trong không phải nguyên tắc dự án đã áp dụng.

