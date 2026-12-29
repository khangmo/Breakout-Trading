# Luật của bộ breakout (đúng như máy đang tính)

**[VIDEO n]** là điều video nói (số theo `tai-lieu/tom-tat-video.md`). **[ADD]** là ngưỡng người soạn đặt để máy tính được, chưa được kiểm chứng.
**[Người dùng]** là quy ước người dùng đã chốt. Mọi luật tính trên **nến đã đóng**. Chiều bán tính bằng đúng luật mua trên giá lật dấu.

## 1. Đa khung [VIDEO 5, 6]

- EMA 34 và EMA 89 trên giá đóng. Giá "trên" khi đóng trên cả hai, "dưới" khi đóng dưới cả hai, còn lại là "giữa".
- Vào ở khung **1h**: 1d và 4h cùng phía. Vào ở **15m**: 1d, 4h, 1h cùng phía. Không đồng thuận thì đứng ngoài, chỉ ghi "theo dõi".
- Breakout: nến vào ở khung vào cũng phải đóng cùng phía hai EMA. Vùng chí mạng: được phép chờ ở nhịp hồi.
- Video có nói đánh ngược xu hướng để ăn nhịp C2; bộ này không lập lệnh ngược xu hướng [Người dùng].

## 2. Vùng kháng cự, hỗ trợ [VIDEO 2, 7]

- Điểm xoay (đảo chiều từ 2 ATR) trên 1d, 4h, 1h, trong 300 nến gần nhất mỗi khung [ADD].
- Các điểm cách nhau trong 0.6 ATR(1h) gộp thành một vùng, rộng tối thiểu 0.25 ATR [ADD].
- Phản ứng cách nhau hơn 36 giờ mới đếm riêng, nên một đỉnh thấy ở ba khung vẫn là một lần [ADD]. Cần từ 2 lần [VIDEO 7].
- Kháng cự bị phá thành hỗ trợ và ngược lại [VIDEO 2].

## 3. Sóng Dow và phá Down [VIDEO 1, 7]

- Điểm xoay đảo chiều từ 3 ATR trên khung vào [ADD].
- **C1** = đáy xoay tới đỉnh xoay; **C2** = đáy thấp nhất sau đỉnh đó.
- **Phá Down** = nến đóng trên đỉnh C1 sau khi đã có C2 (cấu trúc C1 → C2 → C1) [VIDEO 1].
- C2 hồi từ 80% quãng C1 thì Down đó không còn giá trị [Người dùng].

## 4. Trendline [VIDEO 3, 7]

- Mua: đường qua các đỉnh thấp dần (bán: đáy cao dần), điểm xoay đảo chiều từ 1.5 ATR trong 200 nến gần nhất [ADD].
- Giữa hai điểm kẻ, không nến nào đóng vượt đường quá 0.1 ATR; điểm chạm cách đường trong 0.3 ATR; cần từ 2 điểm.
- Phá = nến đóng vượt đường. Chỉ xét đường bị phá trong 40 nến gần nhất [ADD].

## 5. Fibonacci [VIDEO 4]

- **Hồi quy** theo sóng C1: 23.6, 38.2, 50, 61.8.
- **Mở rộng 3 điểm** (đầu C1, cuối C1, cuối C2): 61.8, 100, 161.8, 261.8, chỉ dùng làm mục tiêu khi phía trước không còn vùng cản.

## 6. Ba cách vào lệnh

### a) Breakout rồi test lại [VIDEO 7, 3]

- Ba loại phá: trendline (sớm nhất), cản, Down (xác nhận xu hướng). **Chỉ lập lệnh khi có phá Down**; phá trendline, phá cản một mình là "tín hiệu sớm" [VIDEO 7].
- Test lại: sau cú phá, giá phải đi khỏi mức ít nhất 0.75 ATR, rồi quay về cách mức không quá 0.25 ATR; nến đó vẫn đóng ở phía phá thì vào ở giá đóng. Tín hiệu còn mới trong 2 nến [ADD].
- Đóng lùi quá 0.5 ATR qua mức phá: phá hụt. Giá đi quá 3 ATR mà không test lại: không đuổi [ADD].
- Dừng lỗ: dưới đáy lúc test (hoặc dưới mức phá, lấy mức thấp hơn) trừ đệm 0.25 ATR.

### b) Vùng giá trị [VIDEO 6, 8]

- Giá đóng dưới EMA 34 (tụt vào dải EMA), rồi một nến **đóng** lại trên cả hai EMA thì vào ở giá đóng.
- Nhịp hồi phải dưới 80% sóng C1. Đã xuống dưới EMA 89 thì ghi chú.
- Dừng lỗ: dưới đáy nhịp hồi trừ 0.25 ATR.

### c) Vùng chí mạng [VIDEO 8]

- Sóng C1 dài từ 3 ATR, C2 đang chạy, hồi dưới 80%.
- Vùng = phần trùng của: một vùng cản + Fibonacci 38.2–61.8 của C1 + dải EMA 34–89 (nới 0.5 ATR). Ưu tiên chỗ gần 50% [VIDEO 8]; không chứa 50% thì ghi chú.
- Đặt **lệnh chờ ở mép gần**, không đợi nến đóng. Dừng lỗ dưới vùng cản trừ 0.25 ATR.
- Giá thủng dừng lỗ trước khi vào: bỏ. Đã chạm vùng rồi bật quá 1 ATR: coi như đã qua.

## 7. Mục tiêu, lời lỗ, khối lượng

- Chốt 1 là cản kế tiếp (hoặc đỉnh cũ của C1), chốt 2 là cản sau đó; hết cản mới dùng Fibonacci mở rộng [VIDEO 3, 4].
- RR tính **sau phí**. Chỉ coi là có điểm vào khi RR tới chốt 1 từ 1 trở lên [VIDEO 5: lời ít nhất bằng lỗ].
- Phí giả định [ADD]: FOREX spread 1.5 pip, vàng 0.30 USD/oz, crypto 0.1% mỗi chiều. Chưa tính swap, funding, trượt giá.
- Khối lượng = mức lỗ cố định / (khoảng dừng lỗ + phí). FOREX 100.000 đơn vị mỗi lot, vàng 100 oz mỗi lot. Không gồng lỗ, không nhồi lot [VIDEO 5].

## 8. Video không nói rõ

Ngưỡng điểm xoay, độ rộng vùng cản, sai số test lại, đệm dừng lỗ, thế nào là "trùng nhau", bao lâu thì bỏ lệnh chờ: đều là [ADD]. Đổi ngưỡng thì kết quả đổi, và phải backtest lại.
