# Hàng chờ cải tiến EA (gom lại, chỉ build khi đủ thành một bản lớn)

Quyết định của người dùng (03/12/2026): cải tiến nhỏ đã kiểm tra thì lưu ở đây, chưa build.
Khi đủ nhiều mục thành một cải tiến lớn thì gộp vào một bản EA mới và kiểm tra lại cả gói
theo `docs/research-protocol.md`. Chỉ ghi số liệu tổng hợp (R, %), không giá, không tên phương pháp.

| # | Ngày | Mục | Luật | Kết quả lịch sử (EA, 2023–11/2026) | Độ tin cậy | Trạng thái |
|---|---|---|---|---|---|---|
| B1 | 2026-12-03 | Tạm dừng khi giá chạy ngược D1 mạnh | Không vào lệnh theo hướng D1 khi giá 24 h chạy ngược D1 ≥ 2 ATR(D1); vào lại khi < 1,5 ATR. Không đảo sang hướng ngược. | Bỏ 113/8.902 lệnh theo D1 (trung bình −0,36 R, thắng 32 %). Tổng +638 → +679 R, DD 177 → 166 R, chuỗi thua dài nhất không đổi (34). Đánh theo cú chạy (ngược D1) n 20: −0,30 R, nên không đảo. | Vừa: 18 ngày, 1 ngày chiếm −20 R; bootstrap theo ngày P ≈ 2 %. Nhóm ≥ 3 ATR (n 9) lại dương. | Đã gộp vào EA162 v1.61 (chờ biên dịch + Strategy Tester) |
| B2 | 2026-12-03 | SL xa hơn, TP giữ nguyên (nâng tỉ lệ thắng ≥ 70 %) | Giữ điểm vào lệnh theo D1. SL = 2 × khoảng SL hiện tại, TP = 1 × khoảng cũ (RR 0,5). Rủi ro %/lệnh giữ nguyên, nên lot tự giảm một nửa. | 8.626 lệnh theo D1: thắng 54,4 → 71,0 %, R/lệnh (theo rủi ro) +0,063 → +0,052, tổng +542 → +448 R, DD 124 → 78 R (lãi/DD 4,4 → 5,7). 4/4 năm dương. SL 3 / TP 1: thắng 78 % nhưng 2024 âm, R/lệnh +0,035. | Vừa–cao trên lệnh 1R, nhưng SAI mốc so sánh: bản đang chạy dùng thoát X3, không phải 1R. | Loại (Strategy Tester 11/2026: thua X3 rõ) |


### Gói EA162 v1.61 = B1 + B2 + điều phối (thang rủi ro theo DD, chặn giờ tin), 2023-01..2026-11
Mô phỏng trên tập lệnh theo D1 (lệnh chồng nhau nên % DD cao hơn thực tế; chỉ để so sánh):
thắng 54,3 → 71,1 %, DD lớn nhất 37,1 → 26,9 %, lãi 542 → 669 %, lãi/DD 14,6 → 24,8; tháng ≥ 70 %: 24/47.
Ba cổng của người dùng đạt. Lưu ý khi chạy: báo cáo tính R theo SL thật nên lệnh thắng = +0,5 R, thua = −1 R
(hòa vốn cần ~67 % thắng); ngưỡng R02/R08 của bộ điều phối được hiệu chỉnh cho lệnh 1:1, phải hiệu chỉnh lại trước khi dùng cho EA162.
Strategy Tester 11/2026 (vốn 100k, cùng thông số khác): bản đang chạy (X3) +130 %, PF 1,88, DD 4,84 %;
EA162 (B1+B2) +49 %, PF 1,77, DD 4,70 %. B2 cắt lot một nửa và chặn TP ở 1R nên mất các lệnh chạy xa của X3 → loại B2.
B1 cần thử riêng (b1=1;b2=0, giữ X3) trước khi quyết.
B1 riêng (b1=1;b2=0, X3, tester 11/2026): +139 %, PF 1,94, DD 5,14 %, ngày lỗ nặng nhất xấu hơn bản hiện tại (+130 %, PF 1,88, DD 4,84 %).
Lời +7 % nhưng DD và ngày lỗ nặng nhất tệ hơn → chưa đạt tiêu chí; 1 tháng là bằng chứng yếu. Giữ bản hiện tại; thử lại B1 trên 2025-01..2026-11.
Trên 80 % thắng (SL 3–4 × R) thì R/lệnh còn +0,018..+0,035 và năm 2024 âm: không chọn.

## Đã thử và loại (không thử lại nếu không có ý mới)

| Ngày | Ý tưởng | Kết quả | Lý do loại |
|---|---|---|---|
| 2026-11-30, 2026-12-03 | Entry tốt hơn: chờ giá hồi 0,25–0,5 R (lệnh limit, 30–60 phút) | Khớp 43–58 % lệnh; R/lệnh +0,061..+0,080 so với +0,052, nhưng tổng R giảm 28–50 %; tỉ lệ thắng giữ nguyên hoặc giảm (27–40 % nếu giữ SL/TP cũ) | Lệnh thắng chạy luôn không hồi nên bị bỏ lỡ, lệnh thua thì hồi nên khớp: ít lệnh hơn, lãi ít hơn |
| 2026-12-03 | Cách vào lệnh của một trader bên ngoài: bán theo xu hướng D1 giảm, SL/TP chặt cố định (~0,15 ATR D1), bán khi giá hồi lên trên EMA50 H1 | 39 lệnh mẫu (21/11–03/12): thắng 48,6 %, bằng bán ngẫu nhiên ở mọi nến M5 cùng giai đoạn (48,9 %). Luật "bán khi giá hồi" trên 2018–2026: thắng 49,6–51,4 %, R/lệnh −0,01..+0,03, năm 2025 −0,2..−0,4 | Không có lợi thế chọn điểm vào; lãi chỉ đến từ may mắn và rủi ro 3 %/lệnh |
| 2026-12-03 | Chép EA bên ngoài từ nến + DCA sau SL (3 lệnh × 1/3 lot, cách 2 phút, SL = TP = 1,5×) | Không chỉ báo nào phân biệt giờ vào (AUC ≤ 0,60, ngoài mở nến M15); cây quyết định khớp 14–21 % ngoài mẫu. Bản chép 2018–2026: −0,07..−0,08 R/lệnh mọi năm; DCA sau SL −0,066 R/lần (riêng 2026 +0,011) | Không lợi thế; DCA chỉ nâng tỉ lệ thắng, không nâng R |
| 2026-12-03 | Vòng 2 chép EA bên ngoài: ~140 bộ (SL cố định/ATR, TP 1–2R, thang TP, BE, DCA; hướng D1/H4; vào mọi M15, hồi, RSI, nến cùng chiều, phá đỉnh/đáy M15) | Tốt nhất D1 EMA50 + phá đáy/đỉnh M15 + SL 0,25 ATR + TP 2R + DCA: 2026 +0,11 R, 2025 +0,10 R, 2024 0; thắng 66 %; DD lãi kép 1 % rủi ro 42 %. Khớp giờ vào 3/39 lệnh thật | Không đạt mức công bố (~+0,17 R, DD thấp); cần báo cáo tester gốc |
| 2026-12-03 | Vòng 3-5 chép EA bên ngoài: lọc giờ tối 18-20h server + H4 cùng chiều D1 (SL10, TP 10/15/20); và gộp 2 luồng tín hiệu | Lọc giờ+H4 lãi cả 3 năm (2024 +0,10R, 2025 +0,20R, 2026 +0,12R) nhưng ~2 lệnh/ngày; gộp luồng làm 2026 âm (−0,01R, gần cháy ở 3%). File .ex5 mã hóa (entropy 8.0) | Vẫn dưới mức công bố; không bẻ khóa .ex5; cần lịch sử lệnh thật 150-200 lệnh |

## Ứng viên bản mới (đã mô phỏng toàn lịch sử, chờ red-team + kiểm tra chéo)

* 2026-12-03 **Lọc mv24 ∈ (−1, 1]** (đo chuyển động giá 24h trên ATR ngày, dấu theo chiều lệnh; bỏ lệnh đi ngược ≥1 ATR và lệnh đã chạy quá xa >1 ATR). Giữ SL1/TP1 (thắng=thua=1R, giữ A5). Kết quả trên pool EA (d1e=w, 2023–2026): thắng 54,4%→55,5%, kỳ vọng 0,063→0,085 R (+35%), **tốt lên ở cả 4 năm** (2026 0,071→0,104), vẫn ~158 lệnh/tháng (trên mốc 100). Ô tốt nhất mv24 ∈ (−1, 0]: thắng 57%, 0,115 R — vào khi giá vừa đi ngược/đi ngang (hồi), không đuổi theo sóng lớn.
  * Lot theo độ tin cậy (ý người dùng): trần cứng ≤1%/lệnh nên không thể nâng lot lệnh chuẩn vượt 1%; hạ lot lệnh thường xuống làm giảm ret/DD (453→264). Vậy giữ 1% phẳng trên tập đã lọc; "chất lượng" lấy bằng BỘ LỌC, còn AutoLot theo số dư (lãi kép) vẫn giữ như bản đang chạy.
  * Việc kế tiếp: red-team soi overfit/leakage (mv24 chỉ dùng dữ liệu quá khứ — không rò); xác nhận công thức cài được trong MQL5; ghép với điều phối rồi đo win có tăng khi gộp.

### Kiểm chứng ứng viên mv24 (03/12/2026) — ĐẠT cổng nghiên cứu, chờ Strategy Tester
Đo lại trên **thoát X3 của bản đang chạy** (cột `r`, không phải chỉ 1R:1R), tập D1-side EA 2023–2026 (n 8.902):

| Cấu hình | Lệnh/th | Win | Lời/lệnh | Tổng R | Ngày lỗ nặng nhất |
|---|---|---|---|---|---|
| Đang chạy (không lọc) | 189 | 53,9 % | 0,081 | 722 | −39 R |
| B1 hiện tại (chặn ≤ −2 ATR) | 187 | 54,2 % | 0,087 | 763 | |
| Siết dưới −1 ATR | 176 | 54,7 % | 0,098 | 805 | −20 R |
| **Dưới −1 + trên 1,5 ATR (đề xuất)** | 170 | 54,9 % | 0,102 | **809** | −20 R |
| Dưới −1 + trên 1 ATR | 153 | 55,1 % | 0,106 | 762 | −20 R |

* **Red-team ĐẠT:** (a) không rò dữ liệu — mv24 chỉ dùng close quá khứ + ATR(D1) đã đóng; (b) bootstrap theo ngày: lift kỳ vọng +0,025 R, KTC 95 % [0,006; 0,044], P(≤0)=0,006; (c) tốt lên ở **cả 4 năm**; (d) ổn định quanh ngưỡng (cả lưới −1,5..−0,5 × 0,75..∞ đều dương và cao hơn bản gốc); (e) **ngày lỗ nặng nhất −39 → −20 R**, số ngày < −3R giảm → cải thiện DD/worst-day.
* Phân rã: chặn **dưới** (bỏ lệnh đã chạy ≥1 ATR ngược chiều trong 24h) làm phần lớn việc — nhóm này chỉ thắng 43 %, −0,13 R. Chặn **trên** (chạy quá xa) chỉ hơi dưới trung bình (+0,04 R) nên siết nhẹ ở 1,5 ATR để không cắt mất lời.
* mv24 chính là **bản siết của B1** (B1 đang chặn ≤ −2 ATR; mới = ≤ −1 ATR + thêm trần 1,5 ATR). Chỉ là đổi tham số + thêm 1 chặn, KHÔNG đụng tới cách thoát lệnh.
* **Vì sao khác B2 (đã bị tester loại):** B2 đổi CÁCH THOÁT (SL xa/TP 1R) nên cắt mất lệnh chạy xa của X3 → thua tester. mv24 **giữ nguyên thoát X3**, chỉ LỌC bớt lệnh vào → không dính lỗi đó.
* **CHƯA phải bằng chứng cuối:** đây là mô phỏng pool (lệnh chồng), không phải MT5 Strategy Tester tick thật. Như B2 đã cho thấy, pool-tốt chưa chắc tester-tốt. Phải biên dịch + chạy tester (lọc bật vs tắt) trên cùng thông số trước khi đổi bản live.
* **Công thức MQL5 (đã xác nhận cài được):** tại lúc vào lệnh: `mv24 = (iClose(sym,H1,1) - iClose(sym,H1,24)) / iATR(sym,D1,14)[nến đã đóng] * side`; bỏ lệnh nếu `mv24 <= -1.0` hoặc `mv24 > 1.5`. Dạng input: `InpMv24Lo=-1.0`, `InpMv24Hi=1.5`, `InpMv24On=true`.
* Điều phối (điều 2): theo đúng ghi chú repo, trên luồng EA bộ điều phối gần như không nâng win (công cụ quản trị rủi ro: tin/chuỗi/thang DD), nên KHÔNG gộp để "làm đẹp win"; nó chồng lên như lớp chặn rủi ro, không làm giảm lợi thế của bộ lọc.


## Nghien cuu: bot "Cuong Tran Cig x3 13 ngay" (vibecode grid scalp) — LOAI (03/12)
Phuong phap: XAUUSD 0.1 lot co dinh, scalp thuan momentum ngan han, TP~15/SL~30 (lech am 1:2), nhoi 2-3 lenh cung chieu moi tin hieu, dong tung lenh. Account: nap 3000 -> 9059 (+202%/13 ngay 18/11-03/12).
Test ngoai mau m1_all (M5, 107 thang 2018-2026, co spread):
- WITH-trend TP15/SL30 (dung kieu bot): PF 1.02 chi-spread -> PF 0.97 (slip .5) -> PF 0.92 (slip 1.0) = LO sau phi thuc te. Win 67.6% chi la ao (lech am).
- AGAINST-trend: PF 0.93 (lo nang) -> xac nhan luat chieu D1.
- Doi xung TP30/SL30 WITH-trend: PF 1.10 -> 1.03 (slip1) = chi la trend-following (EA da co), bien.
Ket luan: KHONG co edge ngoai mau. +202%/13d = trung xu huong giam manh + don bay 0.1 lot + survivorship (clip giau cum lo -300x3 khi dao chieu). Nhoi lenh = don bay tren edge ~0 -> tang rui ro chay. Vi pham luat cung (grid/batch, lo >1R). Khong ap dung. Bai hoc = giu luat chieu D1 + rui ro 1R doi xung.
