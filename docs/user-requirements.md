# Yêu cầu của người dùng (bắt buộc) và bảng kiểm

Claude phải đọc file này **trước mỗi lần điều phối, mỗi lần nâng cấp EA và mỗi câu trả lời quan trọng**, rồi đối chiếu từng mục để không bỏ sót.

Trạng thái: ✅ đã làm · 🟡 làm một phần hoặc đang làm · ❌ chưa làm.

Cập nhật lần cuối: 2026-12-03.

## A. Mục tiêu EA

| # | Yêu cầu | Trạng thái |
|---|---|---|
| A1 | Tỉ lệ thắng ≥ 70% ở **mỗi tháng** khi chốt trọn 1R, trên 12 tháng (12/2025–11/2026) | 🟡 Đạt trên dữ liệu đã dùng để chỉnh (v1.30: 70,3–71,9%). Kiểm tra chéo trên các tháng không dùng để chỉnh chỉ ~47% |
| A2 | Nhiều lệnh nhất có thể (≥ 124/tháng, mong muốn ≥ 500/tháng), vẫn ≥ 70% | 🟡 v1.30 ~552/tháng trên dữ liệu đã dùng để chỉnh |
| A3 | Ít nhất 3 lệnh mỗi ngày giao dịch | 🟡 Đang theo dõi trên demo |
| A4 | Tăng lệnh, tăng lãi, giảm sụt giảm, giảm lệnh thua, giảm rủi ro, giảm chuỗi thua, kéo dài chuỗi thắng | 🟡 Theo dõi hằng ngày, nâng cấp hằng tuần |
| A5 | Không lệnh thua lớn: không có chuyện 1 lệnh thua bằng 2–3 lệnh thắng (thắng và thua đều ~1R) | 🟡 EA161 chốt trọn 1R. Đo R thắng TB so với R thua TB mỗi ngày |
| A6 | Lệnh đơn, SL/TP đặt ngay khi vào lệnh, rủi ro ≤ 1%/lệnh; không DCA/lưới/martingale/hedge | ✅ |
| A7 | Phương pháp có công thức và quy luật rõ ràng kiểu Zumi; không phán đoán tùy hứng, không luật gắn với ngày cụ thể | ✅ |
| A9 | **Mọi lệnh có thẻ phương pháp**: công thức điểm vào, SL, TP, thời gian giữ, giai đoạn được phép và **xác suất thắng** đo được (trên dữ liệu đã chỉnh, kiểm tra chéo, chạy thật). Các họ phương pháp cần có: Zumi, Price Action, SMC/ICT, chỉ báo + đồng thuận đa khung, Breakout & Momentum, Volume Profile/AMT, Order Flow/Tape | 🟡 Thư viện đã có Zumi, PA, SMC (vùng), chỉ báo/đa khung, breakout/ORB. Sổ thẻ phương pháp đang soạn. AMT/Order Flow chỉ làm được bằng tick volume (CFD vàng không có khối lượng thật và sổ lệnh) |
| A10 | Số lệnh mở rộng **theo đo lường**: 550/tháng hiện tại → ~1000–1500 ứng viên → 3000–5000, chỉ khi lớp lọc chứng minh còn lợi thế | 🟡 |
| A11 | **Mục tiêu tối thiểu kế tiếp (v1.38)**: trên 23 tháng ngoài mẫu (2025-01..2026-11) tỉ lệ thắng **≥65%** ở 1R và **80–90 lệnh/tháng**, có lãi sau phí, rủi ro không tệ hơn v1.37 | ❌ Hiện v1.37: 56,8%, ~30 lệnh/tháng |
| A12 | **Hướng tới ≥100 lệnh/tháng** (yêu cầu 2026-11-27) sau điều phối, vẫn giữ: không hedge, rủi ro ≤1%/lệnh, có lãi sau phí, chỉ số rủi ro không tệ hơn bản đang chạy. Mốc hiện tại: v1.40 ~25 lệnh/tháng; biên mô phỏng khi cấm hedge tối đa ~51 lệnh/tháng (v1.39) → cần họ phương pháp giữ lệnh ngắn, cùng chiều khung định hướng | ❌ |
| A13 | **Cổng dựng bản mới (2026-11-27):** tiếp tục ở dạng MÔ PHỎNG; chỉ dựng EA khi bản mới **tốt hơn v1.40 nhiều** VÀ đạt **≥100 lệnh/tháng**, các yếu tố khác (lãi, tỉ lệ thắng, sụt giảm, chuỗi thua, ngày lỗ nặng nhất, tháng lỗ, ngày có lệnh, ngày có lãi) không kém v1.40 | 🟡 v1.43 đang nghiên cứu (giảm thời gian giữ lệnh, đảo chiều, vào lại, mở rộng S4) |
| A14 | **Tăng dần, không cần đạt ngay ≥100 lệnh/tháng** (2026-11-27): mỗi bản mới tăng số lệnh từng bước (≥ +20% so với bản trước) và không kém v1.40 ở lãi, tỉ lệ thắng (≤ −1 điểm), sụt giảm, chuỗi thua (≤ 9), ngày lỗ nặng nhất (≥ −3R), tháng lỗ, tỉ lệ ngày có lãi; 100 lệnh/tháng là mục tiêu dài hạn | 🟡 v1.44 (mở rộng S4) |
| A15 | **Tỉ lệ thắng chỉ cần ≥ 60%** (2026-11-27), không bắt buộc ≥ bản trước; vẫn hướng tới 100 lệnh/tháng. Cổng dựng từng bước dùng: thắng ≥ 60% thay cho "≥ v1.40 − 1 điểm" | 🟡 áp dụng từ v1.48 |
| A8 | Được giữ lệnh qua cuối tuần và quá 1440 phút | ✅ |

## B. Phân tích thị trường (EA và Claude)

| # | Yêu cầu | Trạng thái |
|---|---|---|
| B1 | Nhận diện giai đoạn **đa khung** (W1/D1/H4/H1/M15): xu hướng, sức mạnh, biến động, vị trí | ✅ EA (nhãn giai đoạn, ô 15 bit) |
| B2 | Mô hình nến khung lớn (nhấn chìm, pin, inside, outside, doji, quét đỉnh/đáy) và chỉ báo khung lớn (RSI/MACD/Stoch/BB/EMA200/ADX-DI/Ichimoku) | ✅ EA (bảng thông tin) |
| B3 | Theo từng giai đoạn: tự áp dụng, điều chỉnh hoặc **tạm dừng** phương pháp; rủi ro, giới hạn và tạm dừng khi thua theo giai đoạn | ✅ Mặt nạ giai đoạn + kênh điều phối |
| B4 | **≥ 3 kịch bản tương lai** (tiếp diễn / hồi rồi tiếp / đảo chiều) có xác suất và mức giá, **dựng từ tin tức + nến + đa khung + mô hình**, dùng làm cơ sở điều phối lệnh | 🟡 Bảng thông tin của EA có 3 kịch bản, nhưng chỉ dựa trên các đoạn quá khứ tương tự (hướng đúng ~50%). Từ 27/11 Claude tự dựng 3 kịch bản ở mỗi lần điều phối, ghi vào sổ và chấm điểm lần sau. Thứ Bảy nghiên cứu bộ kịch bản v2 trong EA |
| B5 | Bộ nhớ tự học: lưu từng tháng (giai đoạn, đảo chiều, biến động, cái gì hiệu quả) và mô phỏng dựa trên các đoạn quá khứ tương tự | ✅ ZumiMem + K-NN (chỉ hiển thị) |
| B6 | Thư viện phương pháp rất lớn cho mọi chế độ thị trường, kể cả tin tức (NFP/CPI/FOMC) và **thiên nga đen** | ✅ 188 phương pháp trong v1.30 + lớp phòng khủng hoảng |
| B7 | EA đóng vai **chuyên gia phân tích**: bảng thông tin + log (giai đoạn từng khung, kịch bản, phương pháp đang bật/dừng, lý do) | ✅ |
| B8 | EA như **1 AI agent với ~15 agent con** (các họ phương pháp) + Claude điều phối phía trên | ✅ |
| B9 | **Claude phải phân tích đa khung, mô hình và tín hiệu đảo chiều, tin tức TRƯỚC mỗi quyết định điều phối** | 🟡 Đã đưa vào quy trình từ 27/11. Dữ liệu đa khung đầy đủ cần v1.31 (gửi mỗi giờ) |
| B10 | Khi thiếu dữ liệu, dùng thêm nguồn **miễn phí bên ngoài** | 🟡 Lịch kinh tế USD (tin High/Medium, tuần này và tuần sau) lấy tự động mỗi giờ → `data/calendar/ff_week.json`. Nguồn giá vàng miễn phí (stooq) chặn máy chủ GitHub, nên dữ liệu giá đa khung lấy từ EA (v1.31) |
| B11 | Claude chủ động đề xuất và bổ sung cho EA những gì cần thêm, mục tiêu **có lợi nhuận mỗi ngày** | 🟡 v1.31 thêm 2 lớp bảo vệ (giới hạn lệnh cùng chiều dồn dập, chặn lệnh ngược tín hiệu đảo chiều H1/H4). **KHÔNG khóa lãi trong ngày** (người dùng: có tín hiệu là vào lệnh, điều phối cho tốt). Mặc định TẮT; kiểm tra trên 12 tháng + kiểm tra chéo rồi mới bật |
| B12 | Đo hiệu quả điều phối: kết quả **lệnh ảo** của các tín hiệu bị chặn (theo phương pháp, giai đoạn, lý do chặn). Thứ tự đã thống nhất: đo lệnh ảo → lớp lọc từng tín hiệu trong EA → rồi mới tăng lên 1000–5000 tín hiệu/tháng | 🟡 Đang làm v1.32 |

## C. Điều phối (Claude qua GitHub sakura)

| # | Yêu cầu | Trạng thái |
|---|---|---|
| C1 | Claude toàn quyền điều phối trong giới hạn cứng của EA; mục tiêu lợi nhuận tốt nhất mỗi ngày, không bỏ phí cơ hội | ✅ |
| C2 | Vai trò bắt buộc: trader lướt sóng và trong ngày chuyên nghiệp, nhà kinh doanh, nhà toán học, nhà nghiên cứu; khai thác mọi lợi thế có số liệu chứng minh | ✅ Ghi trong quy trình |
| C3 | Điều phối 3 lần/ngày trước phiên Á/Âu/Mỹ (6:47, 13:47, 19:47 VN); cảnh báo lớn thì xử lý ngay | ✅ |
| C4 | EA nhận lệnh điều phối nhanh (mỗi 5 phút) | ✅ |
| C5 | Claude chỉnh rủi ro theo thị trường: hệ số rủi ro, trần rủi ro đang mở (≤ mức người dùng đặt, mặc định 12%), dừng hoặc bật phương pháp, chặn giờ tin | ✅ |
| C6 | Mỗi ngày tìm hướng cải thiện (nhật ký cải tiến) để cuối tuần nâng cấp tốt hơn | ✅ Từ 27/11 |
| C7 | Báo cáo bằng tiếng Việt sau mỗi lần điều phối: phân tích thị trường, lệnh, thay đổi và lý do, kế hoạch; hỏi người dùng | ✅ |
| C8 | Không mở hoặc đóng lệnh từ xa; không đổi SL/TP; không nới giới hạn cứng (giới hạn an toàn) | ✅ |
| C9 | **Claude toàn quyền loại bỏ cái không tốt** (phương pháp, bộ lọc, tính năng) khi số liệu chứng minh: chạy thật đủ mẫu thua rõ so với mô hình, kiểm tra chéo không có lợi thế, hoặc lệnh ảo cho thấy bộ lọc chặn nhầm lệnh tốt. Báo người dùng sau khi làm | ✅ Đã bỏ: khóa lãi trong ngày; 2 lớp bảo vệ v1.31 (không có lợi thế) gỡ khỏi v1.32 |
| C10 | **Định hướng chiều lệnh theo tiêu chí đa khung**: đủ tiêu chí (EMA/MA, Ichimoku, RSI, MACD, ADX, cấu trúc HH/HL–BOS/CHoCH, trendline, Fibo, nến đảo chiều tại S/R, phân kỳ, tin tức) trên W1/D1/H4/H1/M15/M5 thì chỉ cho Sell khi giảm đa khung, chỉ Buy khi tăng đa khung. Claude đặt `global.side` = buy/sell/both/auto qua GitHub; auto = EA tự chấm điểm đồng thuận mỗi nến | 🟡 v1.33 đã dựng (chờ biên dịch): cầu nối 2.6 đọc `global.side`, EA chặn lệnh MỚI ngược chiều, `auto` theo điểm CDS (hiện trên bảng + mkt.ctx), lệnh bị chặn ghi lý do SIDE. Kiểm tra chéo: CDS KHÔNG có lợi thế chiều (AUC ~0,51) -> dùng như công cụ giảm rủi ro, không phải tín hiệu |
| C11 | **Đa khung từ trên xuống, đủ mọi khung**: khung lớn định hướng (W1/D1/H4), khung giữa tìm thiết lập (H1/M30/M15), khung nhỏ kích hoạt (M5/M1). Vào lệnh trên **M1, M5 và M15**. Không chỉ dùng D1/H4 | 🟡 v1.33 điểm đồng thuận gộp W1→M5 nhưng chưa tách 3 tầng, chưa vào lệnh theo từng khung M1/M5/M15 → đang nghiên cứu cho v1.34 |
| C13 | **Thứ tự ưu tiên**: (1) tối ưu hiệu quả từng phương pháp trước (SL, thoát lệnh, phiên, thời gian giữ), loại phương pháp không có lợi thế; (2) sau đó mới điều hướng đa khung. **Khung định hướng phải khớp với khung vào lệnh**: lệnh M1 xét M5/M15/H1; lệnh M5 xét M15/H1/H4; lệnh M15 xét H1/H4/D1. Không dùng W1/D1 để định hướng lệnh M1 | 🟡 Đang nghiên cứu cho v1.34 |
| C14 | **Mục tiêu điều phối**: sau quy trình lọc và điều phối, tỉ lệ thắng tăng thêm 30–40 điểm, ví dụ từ 50% lên 80%, vẫn ở 1R, không DCA/lưới/martingale | ❌ Chưa đạt. Hiện đo được +1 đến +3 điểm. Mỗi bộ lọc mới đều đo mức cải thiện tỉ lệ thắng và lợi nhuận kỳ vọng trên các tháng không dùng để chỉnh và trên demo, báo đúng số |
| C12 | Điều kiện nào thiếu để điều phối có lãi thì báo người dùng hoặc tự bổ sung | ✅ Thường xuyên |

## D. Nâng cấp EA

| # | Yêu cầu | Trạng thái |
|---|---|---|
| D1 | Tự nâng cấp khi cần rồi báo người dùng. Mọi nâng cấp phải được nghiên cứu, **không được bỏ qua** | ✅ |
| D2 | Nâng cấp hằng tuần vào thứ Bảy 9:17 VN (từ 5/12) | ✅ Đã lên lịch |
| D3 | Tên file có số phiên bản (vd. `_v130_`) để không ghi đè bản cũ | ✅ |
| D4 | Không thấy báo cáo "không đạt" mà dừng: phải nghiên cứu thêm phương pháp cho đến khi đạt | ✅ Nguyên tắc làm việc |
| D5 | Kiểm tra trước khi gửi: đối chiếu với mô hình, kiểm tra tĩnh, soát độc lập, số input ≤ 1024, chuỗi input ≤ 255 ký tự, biên dịch 0 lỗi và 0 cảnh báo | ✅ |
| D6 | **Mọi nghiên cứu và nâng cấp EA phải theo đúng `docs/research-protocol.md`** (đọc lại 4 ngày gần nhất, đối chứng, walk-forward 12 tháng→1 tháng, kiểm tra cuối, bảng trạng thái × phương pháp, đo riêng từng tầng, báo cáo bảng §9). Làm thật chặt từ nay trở đi | ✅ Áp dụng từ 27/11 |
| D7 | **Bản mới bắt buộc phải tốt hơn S4** (lõi chế độ 0): nhiều lệnh hơn, lãi ròng ≥ S4, DD và ngày/tuần/tháng lỗ không tệ hơn (hoặc nêu rõ đánh đổi). So sánh trên cùng dữ liệu và chi phí. Không đạt thì không dựng | ✅ Áp dụng từ v1.35 |
| D8 | **Tiêu chí duyệt phương pháp**: sau các tầng điều phối, tỉ lệ thắng (1R) phải **≥70%** trên kiểm tra ngoài mẫu (bỏ từng tháng) thì mới được chạy; **ưu tiên ≥80%**. Phương pháp gốc 12 tháng có thể chỉ khoảng **55%** nếu điều phối nâng lên ≥70%. Đạt 70% chỉ trên dữ liệu đã chỉnh thì ghi "chỉ trong mẫu", chưa duyệt | ✅ Áp dụng từ v1.35 |
| D9 | **Thứ tự ưu tiên khi nghiên cứu phương pháp**: trước hết tìm cách làm chính phương pháp đạt **70%** (tinh chỉnh điểm vào, SL, thời điểm, điều kiện thị trường...). Chỉ khi không đạt mới hạ xuống 65%, rồi 60%, cuối cùng 55%, sau đó mới nhờ điều phối nâng lên ≥70%. Nghiên cứu hết sức, ghi lại mọi phương án đã thử, không làm qua loa | ✅ Áp dụng từ v1.35b |
| D10 | **Mỗi bản mới phải tốt hơn bản đang chạy** (hiện là v1.35) ở: số lệnh, lãi, ít lệnh thua, sụt giảm, chuỗi thắng dài hơn, chuỗi thua ngắn hơn, rủi ro, tỉ lệ thắng. **Nghiên cứu riêng bước điều phối** để chính nó nâng các tỉ lệ (≥+5 điểm thắng). Cấm nói "không được": chưa đạt thì nghiên cứu tiếp hướng mới | 🟡 v1.36: thêm HTX hồi (+16% lãi, chuỗi thắng 15→19) nhưng chưa xác nhận ở kiểm tra cuối; v1.37 đang nghiên cứu (rủi ro theo độ tin cậy, bậc thang chuỗi thua, thoát theo thời gian, chính sách điều phối R7) |
| D11 | **Bước điều phối phải cộng thêm ≥ +10 đến +20 ĐIỂM** tỉ lệ thắng (người dùng xác nhận 2026-11-27: tính theo điểm, ví dụ 57% → 67–77%), đo so với cùng dòng lệnh khi không điều phối và so với chọn ngẫu nhiên cùng số lệnh; đồng thời nâng các tỉ lệ khác (lãi, sụt giảm, chuỗi thua). Nghiên cứu và cải tiến chính bước điều phối (luật điều phối trực tiếp, `scripts/coordinator_report.py`) | ❌ tốt nhất đến v1.41: +6,7 điểm (K5, D7), không giữ ở C41P |
| D12 | **Hai nghiên cứu riêng** (2026-11-27): (1) EA (phương pháp + lớp bảo vệ) nghiên cứu và chấm riêng, không có điều phối; (2) điều phối nghiên cứu riêng trên dòng lệnh của EA. Khi **ráp lại** phải tốt hơn từng phần riêng lẻ (EA không điều phối, và điều phối trên bản EA cũ) | 🟡 v1.42 (EA) + điều phối v2 đang làm |
| D13 | **Điều phối phải vừa tăng số lệnh vừa tăng tỉ lệ thắng +10–20 điểm so với khi chưa điều phối** (2026-11-27). Nghiên cứu thêm yếu tố điều phối mới; điều phối không chỉ lọc bớt mà còn **bật thêm** phương pháp/ô (mặc định tắt) khi bằng chứng đủ | 🟡 đang nghiên cứu C2 (chế độ bật thêm + yếu tố mới) |

## E. Demo → tiền thật

| # | Yêu cầu | Trạng thái |
|---|---|---|
| E1 | Demo 2 tuần (v1.30 tuần 1, bản nâng cấp 5/12 tuần 2). Đánh giá **12/12** | 🟡 Đang chạy |
| E2 | Điều kiện: ngày nào cũng có lệnh; lãi > 0, hệ số lợi nhuận ≥ 1,2; sụt giảm ≤ 10%, không tuần nào lỗ quá 5%; ~≥ 200 lệnh; báo trung thực tỉ lệ thắng so với 70% | 🟡 |
| E3 | Đạt thì vào tiền thật bằng tài khoản nhỏ, rủi ro 0,25–0,5% mỗi lệnh | ❌ Chờ 12/12 |
| E4 | **Cực quan trọng (2026-11-27): hệ đa agent.** EA là một AI agent, GitHub là một AI agent, Claude là một AI agent; mỗi agent có nhiều agent con, điều phối lẫn nhau với mục tiêu chung: **mỗi ngày đều có lệnh và có lãi**. Thiết kế: `docs/agents.md` | 🟡 thiết kế xong; đang làm agent điều phối v2 / C2 |
| E5 | **Các agent vận hành như một công ty** (2026-11-27): giao dịch = khai thác dòng tiền; mỗi agent và agent con là một phòng ban có **KPI riêng**, đo theo ngày/tuần, so với kỳ trước, để ngày càng tốt hơn và kiếm được nhiều hơn. Bảng KPI: `docs/agents.md` mục 6 | 🟡 bảng KPI xong; đo tự động đang làm |
| E6 | **Chức vụ như công ty thực thụ, KPI tăng trưởng mỗi ngày** (2026-11-27): sơ đồ chức vụ CEO/CRO/COO/CFO/CTO…; mục tiêu KPI tự nâng khi đạt liên tục, không hạ sàn; KPI rủi ro chỉ giữ hoặc siết. `docs/agents.md` 6.1–6.2 | 🟡 tài liệu xong; nâng mục tiêu tự động đang làm |
| E7 | **Phòng Đổi mới** (2026-11-27): các agent bảo đảm tư duy không rập khuôn. Gồm agent "người mới nhận dự án", agent phản biện, agent trinh sát nguồn ngoài (`.claude/agents/`). Mỗi vòng nghiên cứu có ý tưởng mới; mọi bản dựng qua phản biện | ✅ định nghĩa xong; đang dùng |
| A16 | **Thêm phương pháp tốt hơn nếu có** (2026-11-27), mục tiêu trên 100 lệnh/tháng | 🟡 tìm nguồn ngoài vòng 2 + v1.50 |
| A17 | **Giới hạn dùng tuần ~75% thì dừng nghiên cứu** (2026-11-27) và dựng ngay **EA tốt nhất hiện có** để người dùng cài. Ưu tiên: 100 lệnh/tháng, thắng ≥ 60%. Claude không đọc được đồng hồ hạn mức → người dùng báo "75%", hoặc Claude dừng sau v1.50 rồi dựng bản tốt nhất | 🟡 |
| A18 | **Nới ràng buộc theo trả lời của người dùng (2026-11-27):** (a) tỉ lệ SL/TP được trong khoảng 0,67–1,5 nếu lãi sau phí và sụt giảm tốt hơn (không bắt buộc 1:1); (b) mục tiêu số lệnh > 100/tháng, hướng tới 500/tháng (có điều phối hỗ trợ); (c) 1% là giới hạn **từng lệnh**: được nhiều lệnh cùng chiều với trần tổng rủi ro mở; (d) EA được tự dời SL về hòa vốn và tự thoát theo thời gian theo luật cố định; (e) EA nghe điều phối; ưu tiên: lãi tốt, bảo vệ vốn và lãi. Vẫn giữ: không hedge, không gấp thếp/lưới/nhồi lệnh khi lỗ, không mở/đóng lệnh từ xa. **Đánh giá mới bắt buộc:** đo lợi thế theo R vượt so với vào lệnh ngẫu nhiên cùng chiều/giờ (trừ xu hướng), vì v1.69 cho thấy ~68% lãi D7 của v1.53 là do xu hướng tăng của vàng | 🟡 v1.70 |
| A19 | **Mục tiêu 500–1000 lệnh/tháng** (2026-11-27, bắt buộc theo người dùng) để điều phối có đủ lệnh mà chọn và học. Thiết kế 2 tầng: tầng chính (v1.53, rủi ro thường) và tầng khám phá (mọi họ lệnh, rủi ro rất nhỏ ≤0,05–0,1%/lệnh, nhiều lệnh cùng chiều, tổng rủi ro mở ≤1%, dừng ngày −0,5%). Giới hạn cứng giữ nguyên | 🟡 v1.73 đang mô phỏng |

## G. Cập nhật 2026-12-03 (người dùng nhắc lại toàn bộ yêu cầu và bổ sung)

| # | Yêu cầu | Trạng thái |
|---|---|---|
| G1 | **Tỉ lệ thắng mục tiêu ≥ 70%** (thay mức 60% của A15), cùng **> 100 lệnh/tháng**; bản mới phải tốt hơn bản cũ ở cả 12 tiêu chí (số lệnh, lãi, lệnh thua, sụt giảm, chuỗi thắng/thua, rủi ro, tỉ lệ thắng/thua) | 🟡 Chạy thật 25/11–02/12: 78 lệnh trong 6 ngày (nhịp > 100/tháng đạt), thắng 63%, PF 1,49 |
| G2 | **Mỗi ngày phải có lệnh và có lãi (bắt buộc)**. Thước đo: số ngày lãi / tổng ngày, ngày lỗ nặng nhất | 🟡 Thật: 4/5 ngày lãi. Tester 11: 19/22. Đang nghiên cứu dừng vào lệnh khi lỗ ngày chạm −1% (tester 11: ngày xấu nhất −3,88% → −1,41%) |
| G3 | **Điều phối phải cộng +10 đến +20 điểm tỉ lệ thắng** so với chưa điều phối; ghép EA + điều phối phải tăng tỉ lệ thắng (nhắc lại D11, D13) | ❌ Đo được đến nay: quy tắc chiều D1 +0,10R/lệnh (thuận +0,081 so với ngược −0,015); chọn ô theo kết quả gần đây không có tác dụng ngoài mẫu |
| G4 | **Hai đội**: chạy thật (Zumi, E1, DJ) và chạy ảo (GB, ô bị CELL chặn, THREE_FIX). Thăng hạng khi ≥ 40 lệnh ảo, PF ≥ 1,3, không lệnh lỗ > 1,2R; giáng khi thua 5 liên tiếp hoặc lỗ ngày ≥ 1,5% | ✅ Quy trình từ 02/12 (v1.60: GB chạy ảo) |
| G5 | **Rủi ro x3** (hệ số 1,5) theo quyết định người dùng 03/12; thang hạ theo sụt giảm tuần/tháng 3% / 5% / 8% | ✅ seq 12 |
| G6 | Điều phối giữ **3 phiên/ngày** (người dùng chọn 03/12, không canh mỗi giờ) | ✅ |
| G7 | **Mã hoá dữ liệu và tài liệu trên repo công khai** để người ngoài không đọc được | ❌ Vault chưa bật (0 file mã hoá, 129 file đang ở dạng đọc được). Cần xác nhận khoá đã có ở GitHub Actions rồi chuyển đổi giai đoạn 1 |
| G8 | Hệ đa agent như công ty có KPI tăng dần, phòng Đổi mới (người mới, phản biện, trinh sát nguồn ngoài, không đọc lại nguồn đã đọc), nghiên cứu từng bước, tiết kiệm token (nhắc lại E4–E7, F3, F8) | 🟡 Vòng 03/12: rà soát 6 mảng + vòng ý tưởng mới |

## F. Cách làm việc

| # | Yêu cầu | Trạng thái |
|---|---|---|
| F1 | Luôn trả lời bằng tiếng Việt | ✅ |
| F2 | Trung thực, không bịa số; báo cả số kiểm tra chéo và số chạy thật | ✅ |
| F3 | Tiết kiệm token để dùng đủ cả tuần (trả lời ngắn, tối đa 1 tác tử) | ✅ |
| F4 | Kiên nhẫn, không làm ẩu; ý tưởng của người khác chỉ dùng để tham khảo, không giảng giải triết lý giao dịch | ✅ |
| F5 | Bảo mật: không đưa token, số tài khoản, email lên repo hay vào chat; repo công khai chỉ nhận báo cáo tổng hợp | ✅ |
| F6 | **Rà soát file này trước khi điều phối hoặc nâng cấp; mục nào 🟡 hoặc ❌ thì nêu trong báo cáo** | ✅ |
| F7 | Cách báo cáo: **hướng giải pháp**. Mỗi điểm yếu luôn đi kèm cách cải thiện cụ thể và việc đang làm; không chỉ nói "không tốt". Số liệu vẫn phải thật | ✅ |
| F8 | **Nghiên cứu nguồn ngoài** (2026-11-27): tìm dữ liệu mới, chiến lược, mã mở trên mạng/GitHub, hội nhóm trade bot. Nguồn đã đọc ghi vào `docs/research-sources.md` và **không đọc lại**. Tiết kiệm token: tìm kiếm có trích đoạn trước, chỉ đọc toàn văn khi cần; dùng skills/connectors có sẵn | 🟡 đang làm |
