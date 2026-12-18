# Phạm vi tạm hoãn — chờ quyết định

**Updated**: 2026-11-13

Theo yêu cầu mới nhất: **US1, US2, US3, US6, US7, US8 đang hoạt động; chỉ US4 và US5 tạm hoãn**. Toàn bộ bảy SUB CNC mục 4.11 thuộc phạm vi triển khai theo [spec.md](spec.md). Phần dưới đây được giữ để xem xét sau, không phải yêu cầu nghiệm thu hay đầu vào tạo task của kế hoạch hiện tại.

## User stories được giữ lại

### User Story 4 - Gỡ lỗi và tìm nguyên nhân đầu ra (Priority: P2)

Người dùng đặt breakpoint, bước từng lệnh/rung/chu kỳ/scan, xem thanh ghi logic, lời gọi, bộ nhớ và lịch sử tín hiệu.

**Why this priority**: Cần giải thích vì sao đầu ra ON/OFF và phát hiện lỗi nhánh, trạng thái hoặc thứ tự lệnh.

**Independent Test**: Dừng trước WRT, xem ST0 rồi bước một lệnh; kiểm tra đầu ra và bản ghi thay đổi, tìm mọi nơi đọc/ghi địa chỉ đó.

**Acceptance Scenarios**:

1. **Given** breakpoint ở WRT, **When** chạy tới, **Then** dừng trước khi ghi, tô sáng vị trí và hiển thị trạng thái trước thực thi; Resume phải tiến qua lệnh trước khi bắt lại cùng breakpoint đó.
2. **Given** SUB có nhiều dòng tham số, **When** bước một lệnh, **Then** thực thi trọn khối SUB cùng tham số, không coi tham số là lệnh riêng.
3. **Given** chương trình có CALL, **When** dùng Step Into/Over/Out, **Then** dừng tương ứng tại đầu chương trình con, sau lời gọi hoặc sau khi trở về; hiển thị đúng chuỗi lời gọi và level.
4. **Given** breakpoint khi Y0.0 đổi, **When** chương trình hoặc force làm đổi giá trị hiệu lực, **Then** dừng sau thay đổi và chỉ rõ nguyên nhân, thời gian ảo, dòng liên quan nếu có.
5. **Given** Pause giữa scan, **When** chờ 10 giây thực rồi Resume, **Then** thời gian ảo, timer và vị trí thực thi không tự tiến trong lúc dừng.

### User Story 5 - Lưu dự án và tái hiện tình huống (Priority: P2)

Người dùng lưu mã, dữ liệu ban đầu, lịch kích thích, kỳ vọng, cấu hình quan sát và dấu vết để chạy lại hoặc chia sẻ bài tập.

**Why this priority**: Mô phỏng phải tái lập, không mất công thiết lập và có kết quả kiểm chứng được.

**Independent Test**: Lưu/mở dự án có timer/counter, chạy kịch bản từ đầu và đối chiếu trace cùng kỳ vọng.

**Acceptance Scenarios**:

1. **Given** dự án có nguồn, watch, breakpoint, kịch bản và cấu hình force, **When** lưu/mở lại, **Then** khôi phục cấu hình ở Stopped; không tự chạy hoặc tự bật force.
2. **Given** cùng nguồn, profile, dữ liệu đầu và sự kiện, **When** chạy lại 3 lần ở các tốc độ khác nhau, **Then** kết quả theo thời gian ảo giống nhau.
3. **Given** kịch bản có kỳ vọng giá trị theo mốc, **When** chạy xong, **Then** báo pass/fail từng kỳ vọng và mốc sai đầu tiên; xuất được báo cáo và trace.
4. **Given** snapshot giữa lời gọi với timer đang chạy, **When** khôi phục với cùng phiên bản chương trình/profile, **Then** tiếp tục đúng vị trí, trạng thái và thời gian ảo; khác phiên bản thì từ chối có lý do.

## Các yêu cầu liên quan cũng tạm hoãn

- US4: bước từng lệnh/rung/scan, Step Into/Over/Out, breakpoint, watch biểu thức, xem stack/lời gọi nâng cao, cross-reference, trace lịch sử, timing diagram, xuất trace. Không hoãn Run/Pause/Stop/Reset, chạy hữu hạn N chu kỳ/scan, trạng thái Ladder trực tiếp và bảng bộ nhớ cần cho US1–3.
- US5: lưu/mở dự án hoàn chỉnh, trình tạo/chạy kịch bản có kỳ vọng pass/fail, snapshot/khôi phục, xuất báo cáo, restart giả lập giữ vùng lưu. Mở/lưu riêng nguồn mnemonic vẫn thuộc US1. Tái lập trong kiểm thử tự động không tạo ra trình chạy kịch bản cho người dùng.
- FR-014, FR-026–031 của đặc tả ban đầu được hoãn toàn bộ; FR-017/020/025 được thu hẹp trong spec hiện hành. Phần bước lệnh, breakpoint, project và trace trong tiêu chí cũ không còn là tiêu chí nghiệm thu đợt này. Không có SUB Chương 4 nào bị hoãn.

## Điều kiện xem xét lại

Chỉ [spec.md](spec.md) là phạm vi đang hoạt động. Không tự tạo task hay hiện thực các story trong tài liệu này. Các seam mở rộng trong kiến trúc không đồng nghĩa với triển khai trước tính năng hoãn.
