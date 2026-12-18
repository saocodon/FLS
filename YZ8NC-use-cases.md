# YZ8NC — Danh mục use case vận hành

Tài liệu này phân tích chương trình ladder `YZ8NC.txt` (YAMASAKI GIKEN YZ-8NCR, PMC-RA1) theo ngôn ngữ ladder trong `docs/b-64513en-01-fanuc-pmc-programming_compress.pdf`, chương 4. Mục tiêu là liệt kê các use case vận hành và các nút/tín hiệu cần bật, dựa trên symbol/comment và logic ladder thực tế.

> Quy ước:
> - **Nút** = tín hiệu vào `X...` (công tắc, phím, tiếp điểm).
> - **Đèn/van** = tín hiệu ra `Y...`.
> - **Tín hiệu CNC** = `F...` (CNC → PMC) hoặc `G...` (PMC → CNC).
> - Các comment gốc trong file có nhiều chỗ bị mất ký tự tiếng Nhật; tên symbol và logic ladder được dùng để bổ sung.
> - Số dòng ghi theo `YZ8NC.txt`.

## Trả lời nhanh

- **Muốn JOG:** chọn công tắc chế độ ở mã `0001` (`X1007.0=1`, các bit còn lại 0), đợi `F3.2 M.JOG`, đảm bảo E-stop đã nhả (`X1012.4=1`), `G8.0=1`, `G8.4=1`, rồi giữ nút hướng trục (`X1012.2/3/5/6` cho X/Y, `X1008.4/5` cho Z). Chạy nhanh thì giữ thêm `X1012.7` hoặc `X1008.6`.
- **Muốn AUTO/MEM:** chọn mã `0010` (`X1007.1=1`, các bit còn lại 0), đợi `F3.5 M.MEM`, nhả feed hold `X1005.0`, kiểm tra `R200.1/R200.2`, rồi nhấn/nhả START `X1008.3`. Các công tắc phụ: single block `X1004.4`, optional stop `X1004.5`, block delete `X1004.6`, dry run `X1004.7`, machine lock `X1004.2`.

---

## 1. Bảng symbol chính

### 1.1. Công tắc chọn chế độ

| Symbol | Address | Ý nghĩa |
|---|---|---|
| MDI1.M | `X1007.0` | bit 1 của mã chọn chế độ |
| MDI2.M | `X1007.1` | bit 2 |
| MDI4.M | `X1007.2` | bit 4 |
| MDI8.M | `X1007.3` | bit 8 |

Đây là một công tắc chế độ 4 bit (không phải 4 nút bấm rời). Ladder giải mã tại các dòng **4413–4466**.

### 1.2. Ngõ ra chế độ / feedback

| Symbol | Address | Ý nghĩa |
|---|---|---|
| MD1 | `G43.0` | mode code bit 0 |
| MD2 | `G43.1` | mode code bit 1 |
| MD4 | `G43.2` | mode code bit 2 |
| DNCI | `G43.5` | yêu cầu DNC |
| ZRN | `G43.7` | yêu cầu reference return |
| M.INC | `F3.0` | CNC báo INC |
| M.HNDL | `F3.1` | CNC báo HANDLE |
| M.JOG | `F3.2` | CNC báo JOG |
| M.MDI | `F3.3` | CNC báo MDI |
| M.RMT | `F3.4` | CNC báo RMT |
| M.MEM | `F3.5` | CNC báo MEM/AUTO |
| M.EDT | `F3.6` | CNC báo EDIT |
| MTCHIN | `F3.7` | CNC báo TEACH IN JOG |

### 1.3. Bit nội bộ dùng cho chế độ

| Symbol | Address | Suy ra từ |
|---|---|---|
| JOG.M | `R10.0` | `NOT X1007.1 · NOT X1007.2 · NOT X1007.3` |
| MDI.M | `R5.1` | `X1007.0 · X1007.1 · NOT X1007.2 · NOT X1007.3` |
| MEM.M | `R5.2` | `NOT X1007.0 · X1007.1 · NOT X1007.2 · NOT X1007.3` |
| EDIT.M | `R5.0` | `X1007.0 · X1007.1 · X1007.2 · NOT X1007.3` |
| MD.NC | `R157.5` | `EDIT.M + MDI.M + MEM.M + DNCI` |
| AUTO.R | `R2.0` | `F3.3 + F3.5 + G43.5` |
| EDIT.R | `R202.0` | `F3.3 + F3.6` (MDI & EDIT) |
| MDI&MEM&EDIT | `R202.1` | `F3.3 + F3.5 + F3.6` |

---

## 2. Bảng chọn chế độ

Giá trị ghi theo thứ tự `X1007.3 X1007.2 X1007.1 X1007.0`.

| Mã | X1007.3 | X1007.2 | X1007.1 | X1007.0 | Chế độ | G43.2/MD4 | G43.1/MD2 | G43.0/MD1 | Ghi chú |
|---:|:---:|:---:|:---:|:---:|---|---:|---:|---:|---|
| 0000 | 0 | 0 | 0 | 0 | **ZRN** (reference return) | 1 | 0 | 1 | `G43.7=1`, `R10.0=1` |
| 0001 | 0 | 0 | 0 | 1 | **JOG** | 1 | 0 | 1 | `R10.0=1` |
| 0010 | 0 | 0 | 1 | 0 | **AUTO / MEM** | 0 | 0 | 1 | `R5.2=1` |
| 0011 | 0 | 0 | 1 | 1 | **MDI** | 0 | 0 | 0 | `R5.1=1` |
| 0110 | 0 | 1 | 1 | 0 | **DNC** | 0 | 0 | 1 | `G43.5=1` |
| 0111 | 0 | 1 | 1 | 1 | **EDIT** | 0 | 1 | 1 | `R5.0=1` |

Các mã còn lại (`0100`, `0101`, `1000`…`1111`) đều cho `G43=101` (manual) nhưng `R10.0=0`; ladder không đặt tên riêng. Theo feedback `F3.0/F3.1`, vùng này dùng cho **HANDLE/INC** hoặc các vị trí manual khác của CNC. Nên xác nhận trên panel thực tế.

> Ladder chỉ **yêu cầu** chế độ; CNC xác nhận lại bằng `F3.x`. Khi vận hành, phải đợi `F3.x` tương ứng = 1.

---

## 3. Use case: JOG

### 3.1. Tóm tắt nhanh

1. Đặt công tắc chế độ ở **JOG** (mã `0001`).
2. Đợi CNC báo `F3.2 M.JOG`.
3. Đảm bảo E-stop đã nhả (`X1012.4=1`), `G8.0=1`, `G8.4=1`.
4. Giữ nút hướng trục cần chạy (`X1012.2/3/5/6` hoặc `X1008.4/5`).
5. Nếu cần chạy nhanh, giữ thêm `X1012.7 RT.M` (X/Y) hoặc `X1008.6 Z:RT.M` (Z).
6. Chỉnh jog override bằng `X1003.3…X1003.7` nếu cần.

### 3.2. Điều kiện chọn chế độ

- Đặt công tắc chế độ ở mã **0001**: `X1007.0=1`, `X1007.1=X1007.2=X1007.3=0`.
- CNC phải báo `F3.2 M.JOG = 1`.
- `R10.0 JOG.M = 1`.

### 3.3. Nút cần bật để di chuyển

| Chức năng | Nút | Điều kiện ladder |
|---|---|---|
| +X | `X1012.2 +X.M` | `G8.0 *IT`, `R236.0 GAI.BB`, `NOT R0.0 EMR1`, `G8.4 *ESP-G` |
| −X | `X1012.3 -X.M` | như trên |
| +Y | `X1012.5 +Y.M` | như trên |
| −Y | `X1012.6 -Y.M` | như trên |
| +Z | `X1008.4 +Z.M` | như trên |
| −Z | `X1008.5 -Z.M` | như trên |
| Rapid X/Y | `X1012.7 RT.M` | bắt buộc trong ZRN; trong JOG dùng để chạy nhanh |
| Rapid Z | `X1008.6 Z:RT.M` | bắt buộc trong ZRN cho trục Z |

Nguồn logic: dòng **2838–2947**.

### 3.4. Điều kiện liên động

- `G8.0 *IT` = interlock chung.
- `G8.4 *ESP-G` = mạch emergency stop đã sẵn sàng.
- `R236.0 GAI.BB` = không bấm đồng thời `GAI.+` và `GAI.-`.
- `NOT R0.0 EMR1` = không có alarm emergency 1.
- `R4.1` = jog feed active; cần `F3.2`, `G8.0`, `R236.0`, `NOT R200.6 TEC-IN`.
- Không bấm đồng thời hai hướng đối nhau (ladder chặn bằng `G100.x`/`G102.x`).
- Không chạy đồng thời XY và Z (ladder chặn bằng `R3.2`/`R3.3`).
- Trong ZRN (`G43.7=1`), phải có nút rapid tương ứng.

### 3.5. Jog override

- `X1003.2 JOVINH` = inhibit/0.
- `X1003.3…X1003.7` = `JOV1.M/JOV2.M/JOV4.M/JOV8.M/JOVF.M`.
- Ladder quy đổi tổ hợp bit tại dòng **4103–4131**.

---

## 4. Use case: Reference return (ZRN)

### 4.1. Chọn chế độ

- Mã **0000**: `X1007.0=X1007.1=X1007.2=X1007.3=0`.
- `G43.7 ZRN = 1`.
- `R10.0 JOG.M = 1` (ZRN dùng nền manual/JOG).

### 4.2. Trình tự

1. Chọn ZRN trên công tắc chế độ.
2. Nhả nút feed hold `X1005.0 SP.M` (tiếp điểm thường đóng; phải = 1).
3. Kiểm tra `K1.1 SS.REF = 0` (nếu keep relay này bật, ladder chặn reference).
4. Nhấn `X1008.3 ST.M` (START) để đặt latch `R6.7 ZRN.SR`.
5. Dùng nút hướng trục + rapid:
   - X/Y: `X1012.2/3/5/6` + `X1012.7 RT.M`.
   - Z: `X1008.4/5` + `X1008.6 Z:RT.M`.
6. Đèn `Y1010.3/4/5 ZPX.L/ZPY.L/ZPZ.L` báo từng trục đã về reference.

Nguồn logic: dòng **2408–2437** (`R6.7`, `R7.0`, `R7.1`, `R7.2`) và **2875–2947** (`G100/G102`).

### 4.3. Nút liên quan

| Nút | Chức năng |
|---|---|
| `X1008.3 ST.M` | START / cycle start / reference start |
| `X1005.0 SP.M` | feed hold (thường đóng, phải nhả) |
| `X1012.7 RT.M` | rapid X/Y |
| `X1008.6 Z:RT.M` | rapid Z |
| `X1008.0/1/2 ORG.X/Y/Z` | chỉ ghi trạng thái origin vào `R950.0/1/2`, không phải nút start |

---

## 5. Use case: HANDLE / INC

### 5.1. HANDLE

- Chọn vị trí manual có `G43=101` và `G23.4 HDLF=1` (các mã `0100/0101`; xác nhận bằng `F3.1 M.HNDL`).
- Điều kiện `R2.2 HR2`:
  - Không bấm nút jog nào (`R4.0=1`).
  - `R236.0 GAI.BB=1`.
  - `G8.0 *IT=1`, `G8.4 *ESP-G=1`.
  - `NOT R202.0` (không ở MDI/EDIT).
- Chọn trục bằng `X1013.3 HX.M`, `X1013.4 HY.M`, `X1013.7 HZ.M`.
- `X1013.5 H.MP2` = chọn hệ số handle.
- `X1013.6 CL.HND` = clamp/handle cancel (dùng trong logic `R262.x`, `R959.6/7`).
- Đèn `Y1013.4 HX.L`, `Y1013.5 HY.L`, `Y1013.7 HZ.L`.

Nguồn logic: dòng **2735–2801** và **4710–4762**.

### 5.2. INC / STEP

- CNC báo `F3.0 M.INC`.
- `X1001.4 STEP-1`, `X1001.3 STEP-2` chọn bước.
- Logic bước chạy nằm ở `R9.x` (dòng **2919–2990**) cho trục Z; các trục khác dùng chung nền manual.

---

## 6. Use case: Automatic (AUTO / MEM)

> **Tóm tắt nhanh:** chọn AUTO/MEM (`0010`) → đợi `F3.5` → nhả feed hold `X1005.0` → nhấn/nhả START `X1008.3` → chỉnh SBK/OPS/BDT/DRN/MLK/override nếu cần.

### 6.1. Chọn chế độ

- Mã **0010**: `X1007.1=1`, các bit còn lại = 0.
- `R5.2 MEM.M = 1`, `G43=001`.
- CNC phải báo `F3.5 M.MEM = 1`.
- `R2.0 AUTO.R = 1`.

### 6.2. Điều kiện chạy

| Điều kiện | Ý nghĩa |
|---|---|
| `G8.4 *ESP-G = 1` | emergency stop đã sẵn sàng |
| `R200.1 = 1` | `G8.4 · NOT R0.1` (không có EMR2) |
| `R200.2 = 1` | `(NOT R31.3 + K3.0) · NOT R30.0 · NOT R30.1` — không đang M06/M00/M01 |
| `NOT R59.7 = 1` | start-kill timer chưa tác động |
| `X1005.0 SP.M = 1` | feed hold đã nhả (tiếp điểm thường đóng) |
| `G8.0 *IT = 1` | interlock chung |
| `NOT F1.1` | không reset |

### 6.3. Nút khởi động

- Chọn chương trình cần chạy trên màn hình CNC (không phải nút ladder).
- Nhấn rồi nhả `X1008.3 ST.M` (START).
- Ladder đặt `R207.2 P.STRT` khi nhấn; khi nhả, `G7.2 ST` phát xung cycle start, xem dòng **3045–3112**.
- Đèn `Y1012.6 STRT.L` báo start.

### 6.4. Các công tắc chế độ chạy

| Nút | Symbol | Tác dụng |
|---|---|---|
| `X1004.4` | SBK.M | Single block (`G46.1`, đèn `Y1005.0`) |
| `X1004.5` | OPS.M | Optional stop (đèn `Y1005.1`) |
| `X1004.6` | BDT1.M | Block delete (`G44.0`, đèn `Y1005.2`) |
| `X1004.7` | DRN.M | Dry run (`G46.7`, đèn `Y1005.3`) |
| `X1004.2` | MLK.M | Machine lock (`G44.1`, đèn `Y1004.2`) |
| `X1004.1` | AFL.M | AFL (`G5.6`, đèn `Y1004.1`) |
| `X1004.3` | ZNG.M | ZNG (`G108.2`, đèn `Y1004.3`) |
| `X1004.0` | HIS.M | HIS (`R2.5`, đèn `Y1004.0`) |

Nguồn logic: dòng **4552–4709**.

### 6.5. Feed override

- `X1006.2 OV.INH` = inhibit/0.
- `X1006.3…X1006.7` = `OV1.M/OV2.M/OV4.M/OV8.M/OVF.M`.
- Ladder quy đổi tại dòng **3983–4133**.

### 6.6. Kết thúc / reset

- `X1005.1 M30.M` → `R262.6` → đèn `Y1006.1 M30.L`, dòng **4495–4515**.
- `X1012.0 ERS.M` = reset (xóa latch alarm/M30).
- `X1012.4 *ESP` = emergency stop (tiếp điểm thường đóng).

---

## 7. Use case: MDI

- Mã **0011**: `X1007.0=1`, `X1007.1=1`, `X1007.2=X1007.3=0`.
- `R5.1 MDI.M=1`, `G43=000`.
- CNC báo `F3.3 M.MDI=1`.
- `R202.0 EDIT.R=1` (MDI & EDIT).
- Nhập chương trình trên bàn phím MDI của CNC, sau đó nhấn `X1008.3 ST.M` để chạy.
- Điều kiện an toàn/start giống AUTO: `R200.1`, `R200.2`, `X1005.0` feed hold, `G8.0`, `G8.4`.
- MDI không dùng các nút jog/handle.

---

## 8. Use case: EDIT

- Mã **0111**: `X1007.0=X1007.1=X1007.2=1`, `X1007.3=0`.
- `R5.0 EDIT.M=1`, `G43=011`.
- CNC báo `F3.6 M.EDT=1`.
- `R157.5 MD.NC=1`, `R202.0 EDIT.R=1`.
- Dùng bàn phím MDI/CNC để soạn, sửa, nhập/xuất chương trình.
- Cycle start không có tác dụng trong EDIT (CNC không chạy).
- Các keep relay liên quan: `K1.0 MDI-B`, `K1.1 SS.REF`, `K1.2`, `K1.3`, `K1.4`.

---

## 9. Use case: DNC / RMT

- Mã **0110**: `X1007.1=1`, `X1007.2=1`, `X1007.0=X1007.3=0`.
- `G43.5 DNCI=1`, `G43=001` (MEM + DNCI).
- `R157.5 MD.NC=1`, `R2.0 AUTO.R=1`.
- CNC báo `F3.4 M.RMT=1` (RMT/DNC).
- Trình tự:
  1. Chọn DNC trên công tắc chế độ.
  2. Đảm bảo chương trình nguồn DNC đã sẵn sàng.
  3. Nhả feed hold `X1005.0`.
  4. Nhấn START `X1008.3`.
- Các điều kiện `R200.1`, `R200.2`, `G8.0`, `G8.4` giống AUTO.
- `R955.2 RMT.ST` là tín hiệu macro “DNC START” (dòng **1975**).

---

## 10. Use case: Spindle

### 10.1. Nút điều khiển

| Nút | Symbol | Chức năng |
|---|---|---|
| `X1009.0` | PB.CW | Spindle forward (CW) |
| `X1009.1` | PB.CCW | Spindle reverse (CCW) |
| `X1009.2` | PB.STP | Spindle stop |
| `X1009.3` | PB.BRK | Spindle brake |
| `X1009.4` | SP.SPJ | Spindle jog / orientation pulse |
| `X1009.7` | G-LOW | Gear low (không bấm = gear high) |

### 10.2. Điều kiện

- `R215.4` = spindle ready.
- `R15.4` = đang tool change / spindle interlock.
- `R17.5` = low/high gear transition.
- `G8.4 *ESP-G`, `NOT F1.1`.
- Spindle forward/reverse bị chặn khi `Y1008.0`/`Y1008.1` đang chạy hoặc `Y1009.4` brake.
- Nguồn logic: dòng **3686–3772**.

### 10.3. Mã lệnh

- `M03` (R31.0) = spindle forward.
- `M04` (R31.1) = spindle reverse.
- `M05` (R31.2) = spindle stop.
- `M19` (R33.0) = spindle orientation.
- `M43…M50` (R36.0…R36.7) = dải/gear tốc độ trục chính (theo ladder dùng `R36.1/2/5/6`).

### 10.4. Lưu ý

- Các input `X1005.2…X1005.7` (`SP.MVH/1/2/4/8/F`) và `X1007.4…X1007.7` (`SP.OVH/1/2/4`) **có trong symbol nhưng không được ladder đọc**. Trên máy này phần spindle override có thể do CNC xử lý trực tiếp; không dùng ladder để kiểm tra.

---

## 11. Use case: Tool change / ATC

- `M06` (`R31.3`) = tool change.
- `K3.0 SS.ATC` = chọn ATC (`1`) hay thay dao tay (`0`).
- `K1.1 SS.REF` = option reference.
- Nút `X1009.5 T-IN` / `X1009.6 T-OUT` = tool clamp/unclamp.
- Điều kiện tool in/out:
  - `R215.4` spindle ready.
  - `X1009.7 G-LOW=1` (phải ở gear low).
  - `G8.4 *ESP-G=1`.
  - `NOT Y1012.6` (không có start lamp?).
  - `NOT X1010.2 OL-TOL` (không quá tải tool).
- Ngõ ra: `Y1008.6 Y.TDC`, `Y1008.5 Y.TDS`, `Y1008.4 Y.TCS`, `Y1008.3 Y.CL`.
- Nguồn logic: dòng **3917–3936**.

### M21 / M22 / M23

- `M21` (`R33.2`) — comment “M21 FIN START”.
- `M22` (`R33.3`) — comment “M22 FIN START”.
- `M23` (`R33.4`) — comment “M23 FIN STOP”.
- Ngõ ra `Y1011.0 M21-ST`, `Y1011.1 M22-ST`.
- Đây là các lệnh phụ trợ tool/turret theo tên symbol; cần đối chiếu tài liệu máy để biết chính xác cơ cấu.

---

## 12. Use case: Coolant / lube / air

### 12.1. Coolant

- Điều khiển bằng M-code:
  - `M07` (`R31.4`) — air blow / coolant phụ (ladder dùng `R31.4` cho `Y1011.2 SV.AIR`).
  - `M08` (`R31.5`) — coolant.
  - `M09` (`R31.6`) — coolant off.
- Ngõ ra `Y1006.0 CL.H-L`, `Y1008.3 Y.CL`.
- Input `X1006.0 CL.X` có trong symbol nhưng **không được ladder đọc**; coolant trên máy này chủ yếu do M-code/CNC điều khiển.

### 12.2. Lube

- `Y1010.0 Y.LUB` = bơm bôi trơn.
- Logic: `R0.3` (machine ready) AND `NOT R20.2` (lube timer) AND `NOT X1010.4 OL-LO`, xem dòng **4774–4795**.
- `X1010.4 OL-LO` = quá tải bơm lube.
- `X1011.2 AL-LO` = alarm lube.

### 12.3. Air

- `Y1011.2 SV.AIR` = servo air / air blow.
- Điều khiển bởi `R31.4` (M07) và các điều kiện `R45.4`, `NOT R0.4`, `NOT R0.0`, `NOT R0.1`, `NOT F1.1`, xem dòng **3966–3975**.

### 12.4. M85

- `M85` (`R41.2`) là lệnh phụ trợ đặc biệt (header file ghi “NCR-10+COOLANT+M85&M85.GT”).
- Ngõ ra `Y1010.1 M85.ST`, `Y1011.3 M85.AR`.
- Feedback hoàn tất: `X1012.1 M85-FN`, `X1006.1 GT.M85`.
- Nguồn logic: dòng **3957–3965** và **4268–4274**.

---

## 13. Use case: Override

### 13.1. Feed override

- `X1006.2 OV.INH` = inhibit/0.
- `X1006.3…X1006.7` = `OV1.M/OV2.M/OV4.M/OV8.M/OVF.M`.
- Ladder quy đổi thành `R340.x` và `R92.6`, dòng **3983–4056**.

### 13.2. Jog override

- `X1003.2 JOVINH` = inhibit/0.
- `X1003.3…X1003.7` = `JOV1.M/JOV2.M/JOV4.M/JOV8.M/JOVF.M`.
- Ladder quy đổi thành `R360.x`, `R180.1`, dòng **4065–4131**.

### 13.3. Spindle override

- Các input `X1005.2…X1005.7` và `X1007.4…X1007.7` có trong symbol nhưng không được ladder đọc.
- Nếu máy có công tắc spindle override, nó đi trực tiếp vào CNC hoặc qua ladder khác, không qua `YZ8NC.txt`.

---

## 14. Use case: Alarm / reset / emergency

### 14.1. Emergency stop

- `X1012.4 *ESP` là tiếp điểm thường đóng của emergency stop.
- `G8.4 *ESP-G` là ngõ ra trạng thái E-stop đã sẵn sàng.
- `R200.1 ESP.R2 = G8.4 · NOT R0.1`.
- `R0.0 EMR1`, `R0.1 EMR2` là các latch emergency.

### 14.2. Reset

- `X1012.0 ERS.M` = reset.
- Reset xóa `R0.0/R1.0/R1.2/R262.6` và các latch alarm.
- `F1.1 RST` là reset từ CNC.
- `G8.6 RRW` là ngõ ra “RESET & REWIND” xuống CNC.

### 14.3. Overload / alarm inputs

| Input | Ý nghĩa | Tác động |
|---|---|---|
| `X1010.0 OL-SP` | quá tải trục chính | EMR1 |
| `X1010.1 OL-COL` | quá tải coolant | EMR1 |
| `X1010.2 OL-TOL` | quá tải tool | EMR1/EMR2, chặn tool in/out |
| `X1010.3 OL-CON` | quá tải conveyor | EMR2 |
| `X1010.4 OL-LO` | quá tải lube | alarm lube |
| `X1011.2 AL-LO` | alarm lube | alarm lube |
| `X1010.5 C-SRV` | servo ready | điều kiện spindle |
| `X1010.6 C-SFR` | spindle ready | điều kiện spindle |

Nguồn logic: dòng **3862–3916**.

### 14.4. Keep relay bypass

- `K9.1`, `K9.2`, `K9.3` là các bit cho phép bỏ qua một số alarm/overload (theo ladder). Chỉ dùng khi có quy trình an toàn.

---

## 15. Use case: Guidance / teaching

Các phím guidance/teaching trên panel:

| Nút | Symbol | Chức năng theo tên |
|---|---|---|
| `X1000.0` | G.PATN | Pattern |
| `X1000.1` | G.ANGL | Angle |
| `X1000.2` | G.CIRC | Circle |
| `X1000.3` | G.CORN | Corner |
| `X1000.4` | G.POKT | Pocket |
| `X1000.5` | G.POS | Position |
| `X1000.6` | G.PLAY | Playback |
| `X1000.7` | G.MEN | Menu |
| `X1001.1` | G.END | End |
| `X1001.3` | STEP-2 | Step 2 |
| `X1001.4` | STEP-1 | Step 1 |
| `X1002.0` | G.SAID | Said |
| `X1002.1` | G.LIMT | Limit |
| `X1002.2` | G.ARA | Area |
| `X1002.3` | G.ANA | Angle analysis |
| `X1002.4` | GT.IN | Guidance input |
| `X1002.5` | GT.M00 | Guidance M00 |
| `X1002.6` | GT.RT | Guidance return |
| `X1002.7` | G.POSI | Position |

Các nút guidance jog/cut:

| Nút | Symbol |
|---|---|
| `X1011.4` | GAICUT |
| `X1011.5` | GAI-IN |
| `X1011.6` | GAI.+ |
| `X1011.7` | GAI.- |

- `R236.0 GAI.BB = NOT X1011.6 · NOT X1011.7`; dùng làm điều kiện cho JOG/HANDLE và các lệnh guidance.
- `X1011.6/X1011.7` còn điều khiển `G86.0/G86.1` và `G86.2/G86.3` (guidance jog +/-).
- Nguồn logic: dòng **3004–3028**, **2709–2712**.

---

## 16. Bảng M-code

Các M-code được giải mã bởi `DECB` tại dòng **3332–3361**:

| M-code | Bit | Chức năng theo ladder/comment |
|---|---|---|
| M00 | `R30.0` | Program stop |
| M01 | `R30.1` | Optional stop |
| M02 | `R30.2` | Program end |
| M30 | `R30.3` | Program end/rewind; nút `X1005.1` |
| M03 | `R31.0` | Spindle forward |
| M04 | `R31.1` | Spindle reverse |
| M05 | `R31.2` | Spindle stop |
| M06 | `R31.3` | Tool change |
| M07 | `R31.4` | Air blow / coolant phụ (`Y1011.2 SV.AIR`) |
| M08 | `R31.5` | Coolant |
| M09 | `R31.6` | Coolant off |
| M10 | `R31.7` | Phụ trợ (theo ladder) |
| M19 | `R33.0` | Spindle orientation |
| M21 | `R33.2` | “M21 FIN START” |
| M22 | `R33.3` | “M22 FIN START” |
| M23 | `R33.4` | “M23 FIN STOP” |
| M43…M50 | `R36.0…R36.7` | Gear/dải tốc độ trục chính |
| M67…M74 | `R39.0…R39.7` | Nhóm lệnh phụ (M70 = “M70 FIN START”) |
| M75…M82 | `R40.0…R40.7` | Nhóm lệnh phụ |
| M83…M90 | `R41.0…R41.7` | M85 = lệnh phụ đặc biệt; M87/M88 đi vào logic `R241.x` (theo ladder) |

> Các M-code không có comment rõ ràng nên được ghi theo vị trí bit và tên symbol; cần đối chiếu tài liệu máy để xác nhận chức năng cơ cấu.

---

## 17. Các input có symbol nhưng không được ladder đọc

Các nút/bit sau có trong bảng symbol nhưng không xuất hiện trong logic ladder:

- `X1001.0 G.INPT`
- `X1001.2 PB-DRN`
- `X1001.6 G.ETC1`, `X1001.7 G.ETC2`
- `X1005.2…X1005.7 SP.MVH/1/2/4/8/F`
- `X1006.0 CL.X`
- `X1007.4…X1007.7 SP.OVH/1/2/4`
- `X1008.7` (M85)
- `X1010.7 M22FIN`
- `X1011.1 OL-SPL`, `X1011.3 AL-OLC`
- `X1013.0…X1013.2 *DEC1/*DEC2/*DEC3`

Điều này có nghĩa các chức năng đó (nếu có trên máy) không được điều khiển bởi chương trình `YZ8NC.txt` hiện tại.

---

## 18. Bảng tra nhanh theo use case

| Use case | Chế độ | Nút chính | Điều kiện quan trọng |
|---|---|---|---|
| JOG X/Y | 0001 | `X1012.2/3/5/6` | `F3.2`, `G8.0`, `G8.4`, `R236.0`, `NOT R0.0` |
| JOG Z | 0001 | `X1008.4/5` | như trên |
| JOG rapid | 0001 | `X1012.7` / `X1008.6` | trong ZRN bắt buộc |
| Reference return | 0000 | `X1008.3` + hướng + rapid | `G43.7`, `NOT K1.1`, `X1005.0=1` |
| HANDLE | 0100/0101 | `X1013.3/4/7`, `X1013.5`, `X1013.6` | `R2.2`, không ở MDI/EDIT |
| AUTO/MEM | 0010 | `X1008.3` | `F3.5`, `R200.1`, `R200.2`, `X1005.0=1` |
| MDI | 0011 | `X1008.3` + bàn phím MDI | `F3.3`, `R200.1`, `R200.2` |
| EDIT | 0111 | bàn phím MDI/CNC | `F3.6`, không cycle start |
| DNC | 0110 | `X1008.3` | `G43.5`, `F3.4`, `R200.1`, `R200.2` |
| Spindle forward | — | `X1009.0` | `R215.4`, `G8.4`, không tool change |
| Spindle reverse | — | `X1009.1` | như trên |
| Spindle stop | — | `X1009.2` | — |
| Spindle brake | — | `X1009.3` | — |
| Tool in/out | — | `X1009.5/6` | `X1009.7=1`, `R215.4`, `NOT X1010.2` |
| Coolant | — | M07/M08/M09 | `R31.4/5/6` |
| Lube | — | tự động | `R0.3`, `NOT X1010.4` |
| Feed override | — | `X1006.3…7` | `X1006.2` inhibit |
| Jog override | — | `X1003.3…7` | `X1003.2` inhibit |
| Alarm reset | — | `X1012.0` | xóa latch alarm |
| E-stop | — | `X1012.4` (NC) | mở ra → dừng |

---

## 19. Ghi chú về độ tin cậy

- Các phần **chế độ, JOG, AUTO, MDI, EDIT, DNC, ZRN, spindle, tool in/out, alarm, panel switch** được xác nhận trực tiếp bằng logic ladder và tên symbol.
- Các phần **HANDLE/INC, M21/M22/M23, M43…M90, guidance** một phần dựa trên tên symbol/comment; nên đối chiếu thêm tài liệu vận hành của máy YZ-8NCR trước khi vận hành thực tế.
- Các input ở mục 17 không được ladder sử dụng; nếu panel có nút đó, nó có thể đi thẳng vào CNC hoặc thuộc option không dùng trong chương trình này.

---

## 20. Use case: Guidance circle (`G.CIRC`) và lỗi Cycle Start không chạy

### 20.1. Chuỗi tín hiệu của chức năng hình tròn

| Tín hiệu | Address | Vai trò |
|---|---|---|
| G.CIRC | `X1000.2` | nút chọn pattern hình tròn |
| CIRC.R | `R58.2` | latch pattern hình tròn |
| GMN0…GMN3 | `R952.0…R952.3` | mã guidance mode gửi CNC/macro |
| GMD0…GMD4 | `R954.0…R954.4` | feedback guidance mode từ CNC/macro |
| CIRC.L | `Y1000.2` | đèn báo đã chọn guidance circle |
| GT.IN | `X1002.4` | xác nhận nhập dữ liệu guidance |
| G.POSI | `X1002.7` | data set / nhập vị trí |
| GT.RT | `X1002.6` | guidance return |
| GAI-IN | `X1011.5` | guidance in |
| GAICUT | `X1011.4` | guidance cut |
| GAI.+ / GAI.- | `X1011.6` / `X1011.7` | guidance jog + / − |
| GAIJST | `R292.0` | guidance jog start |
| GAI.MD | `R291.0` | guidance mode active |
| GAI.BB | `R236.0` | không bấm GAI.+ và GAI.- |
| JOG.ON | `R236.2` | guidance jog enable latch |

### 20.2. Vì sao bấm `G.CIRC` có thể không có tác dụng

Khối phím pattern nằm trong `COM` từ dòng **2445** đến **2709**, và `COM` này được điều khiển bởi:

```text
R157.4 = R10.0 JOG.M · NOT G43.7 ZRN
```

Nghĩa là:

- Phải ở **JOG/manual** (`R10.0=1`).
- **Không** được ở **ZRN** (`G43.7=0`).
- Nếu đang ở **AUTO/MEM, MDI, EDIT, DNC** thì `R157.4=0`; toàn bộ khối `G.*` bị skip, bấm `G.CIRC` không latch `R58.2`.

Sau khi latch, ladder ghi guidance mode vào `R952`; CNC/macro trả feedback `R954`; nếu CNC chấp nhận hình tròn thì đèn `Y1000.2 CIRC.L` sáng. Nếu đèn này không sáng, chưa vào đúng guidance circle.

### 20.3. Vì sao `Cycle Start` không chạy hình tròn

`Cycle Start` là `X1008.3 ST.M`. Ladder dùng nó cho `G7.2 ST` (cycle start) trong chế độ automatic. Trong JOG/guidance:

- `G7.2` không phải đường start của guidance.
- Guidance cut dùng `GAI CUT`/`GAI IN` + `GAI.+`/`GAI.-`.
- `G20.0` (guidance in) còn bị chặn khi `F3.5 M.MEM=1`; tức guidance cut/in là chức năng JOG/manual, không chạy trong MEM.

Vì vậy nếu bạn đang ở JOG, nhập X/Y/R/phi rồi bấm `Cycle Start` thì ladder không phát lệnh guidance cut. Cần dùng các nút guidance.

### 20.4. Điều kiện cần để guidance circle chạy

| Điều kiện | Tín hiệu | Ghi chú |
|---|---|---|
| Mode JOG | `R10.0=1`, `G43.7=0` | `R157.4=1` |
| Đã chọn circle | `R58.2=1`, `Y1000.2=1` | đèn CIRC.L phải sáng |
| CNC đã nhận guidance mode | `R954.x`, `R961.1 GI-CRC=1` | `R961.1` là circle feedback |
| Đã xác nhận dữ liệu | `R201.3=1` / `R958.0=1` | nhấn `GT.IN X1002.4` |
| Guidance jog start | `R292.0=1` | cần `R258.x` và `R961.0/1` |
| Guidance jog enable | `R236.2=1` | cần `R292.0`, `NOT R200.6`, `NOT F1.1` |
| Không có lỗi guidance | `R211.4=0` | nếu =1, nhả cả `GAI.+` và `GAI.-` để reset |
| E-stop/interlock | `G8.0=1`, `G8.4=1` | `X1012.4=1` |
| Không TEC-IN | `R200.6=0` | — |
| Không reset | `F1.1=0` | — |
| Nút cut/in | `X1011.4=1` hoặc `X1011.5=1` | `GAICUT` / `GAI-IN` |
| Hướng guidance | `X1011.6=1` hoặc `X1011.7=1` | `GAI.+` / `GAI.-` |

### 20.5. Trình tự đề xuất

1. Chọn **JOG** trên công tắc chế độ (mã `0001`), đợi `F3.2 M.JOG`.
2. Nhấn `G.CIRC` (`X1000.2`), kiểm tra đèn `Y1000.2 CIRC.L` sáng.
3. Nhập X, Y, R, phi trên màn hình CNC.
4. Nhấn `GT.IN` (`X1002.4`) để xác nhận dữ liệu; kiểm tra `R201.3`/`R958.0`.
5. Nếu cần đặt vị trí, nhấn `G.POSI` (`X1002.7`); kiểm tra `R201.2`/`R951.0`.
6. Đảm bảo `R211.4=0`; nếu đang 1, nhả cả `GAI.+` và `GAI.-`.
7. Nhấn `GAI CUT` (`X1011.4`) hoặc `GAI IN` (`X1011.5`).
8. Nhấn/giữ `GAI.+` (`X1011.6`) hoặc `GAI.-` (`X1011.7`) để chạy guidance.
9. Kiểm tra `R292.0=1`, `R236.2=1`, `G8.0=1`, `G8.4=1`, `R200.6=0`, `F1.1=0`.

### 20.6. Nếu vẫn không chạy

Kiểm tra theo thứ tự:

1. `Y1000.2 CIRC.L` có sáng không? Không sáng → chưa chọn được circle (thường do không ở JOG hoặc `GT.IN` đang bị giữ).
2. `R961.1 GI-CRC` có =1 không? Đây là feedback từ CNC/macro báo đang ở guidance circle.
3. `R292.0 GAIJST` có =1 không? Nếu 0, kiểm tra `R258.x` và `R961.x`.
4. `R236.2 JOG.ON` có =1 không? Nếu 0, kiểm tra `R292.0`, `R200.6`, `F1.1`.
5. `R211.4` có =1 không? Nếu 1, nhả `GAI.+`/`GAI.-` để reset.
6. `F3.5 M.MEM` có =1 không? Nếu đang ở MEM, guidance cut bị chặn; phải về JOG.
7. `X1012.4 *ESP` có =1 không? E-stop phải nhả.
8. `G8.0 *IT` và `G8.4 *ESP-G` có =1 không?
