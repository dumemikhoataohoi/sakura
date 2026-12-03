# Hàng chờ cải tiến EA (gom lại, chỉ build khi đủ thành một bản lớn)

Quyết định của người dùng (03/12/2026): cải tiến nhỏ đã kiểm tra thì lưu ở đây, chưa build.
Khi đủ nhiều mục thành một cải tiến lớn thì gộp vào một bản EA mới và kiểm tra lại cả gói
theo `docs/research-protocol.md`. Chỉ ghi số liệu tổng hợp (R, %), không giá, không tên phương pháp.

| # | Ngày | Mục | Luật | Kết quả lịch sử (EA, 2023–11/2026) | Độ tin cậy | Trạng thái |
|---|---|---|---|---|---|---|
| B1 | 2026-12-03 | Tạm dừng khi giá chạy ngược D1 mạnh | Không vào lệnh theo hướng D1 khi giá 24 h chạy ngược D1 ≥ 2 ATR(D1); vào lại khi < 1,5 ATR. Không đảo sang hướng ngược. | Bỏ 113/8.902 lệnh theo D1 (trung bình −0,36 R, thắng 32 %). Tổng +638 → +679 R, DD 177 → 166 R, chuỗi thua dài nhất không đổi (34). Đánh theo cú chạy (ngược D1) n 20: −0,30 R, nên không đảo. | Vừa: 18 ngày, 1 ngày chiếm −20 R; bootstrap theo ngày P ≈ 2 %. Nhóm ≥ 3 ATR (n 9) lại dương. | Chờ gộp |

## Đã thử và loại (không thử lại nếu không có ý mới)

| Ngày | Ý tưởng | Kết quả | Lý do loại |
|---|---|---|---|
| 2026-11-30, 2026-12-03 | Entry tốt hơn: chờ giá hồi 0,25–0,5 R (lệnh limit, 30–60 phút) | Khớp 43–58 % lệnh; R/lệnh +0,061..+0,080 so với +0,052, nhưng tổng R giảm 28–50 %; tỉ lệ thắng giữ nguyên hoặc giảm (27–40 % nếu giữ SL/TP cũ) | Lệnh thắng chạy luôn không hồi nên bị bỏ lỡ, lệnh thua thì hồi nên khớp: ít lệnh hơn, lãi ít hơn |
| 2026-12-03 | Cách vào lệnh của một trader bên ngoài: bán theo xu hướng D1 giảm, SL/TP chặt cố định (~0,15 ATR D1), bán khi giá hồi lên trên EMA50 H1 | 39 lệnh mẫu (21/11–03/12): thắng 48,6 %, bằng bán ngẫu nhiên ở mọi nến M5 cùng giai đoạn (48,9 %). Luật "bán khi giá hồi" trên 2018–2026: thắng 49,6–51,4 %, R/lệnh −0,01..+0,03, năm 2025 −0,2..−0,4 | Không có lợi thế chọn điểm vào; lãi chỉ đến từ may mắn và rủi ro 3 %/lệnh |
