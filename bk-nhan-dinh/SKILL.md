---
name: bk-nhan-dinh
description: >-
  Nhận định MỘT mã theo bộ breakout (dựng từ 8 video HEALER Financial): đa khung EMA 34/89 (1d, 4h, 1h, 15m), vùng kháng cự hỗ trợ,
  sóng Dow C1/C2, trendline, Fibonacci hồi quy và mở rộng, ba cách vào lệnh (breakout rồi test lại, vùng giá trị, vùng chí mạng),
  dừng lỗ, chốt lời, RR, khối lượng, kèm hình. Cho FOREX, XAUUSD và crypto Binance. Dùng khi người dùng nói "breakout", "bộ bk",
  "vùng chí mạng", "vùng giá trị", "phá Down", "phá trendline", "kéo Fibo" trong bộ breakout, hoặc "nhận định cặp X theo breakout".
  Quét nhiều mã thì dùng bk-quet. Không đặt lệnh, không bảo đảm lợi nhuận.
---

# Nhận định một mã theo bộ breakout

## Phương pháp, gọn trong 4 bước

1. **Đa khung:** giá so với EMA 34/89. Vào ở 1h cần 1d và 4h cùng phía; vào ở 15m cần 1d, 4h, 1h cùng phía. Chỉ đánh thuận xu hướng.
2. **Cấu trúc:** vùng kháng cự hỗ trợ (từ 2 lần phản ứng), sóng Dow C1/C2 (C2 hồi từ 80% thì bỏ), trendline, Fibonacci.
3. **Điểm vào:** breakout rồi test lại (phải có phá Down; phá trendline hay phá cản một mình chỉ là tín hiệu sớm), vùng giá trị (chờ nến đóng qua lại EMA), hoặc vùng chí mạng (lệnh chờ ở chỗ trùng cản + EMA + Fibo 38.2–61.8).
4. **Thoát lệnh:** dừng lỗ ở cản gần nhất, chốt ở cản kế tiếp, hết cản mới dùng Fibo mở rộng; RR sau phí từ 1.

Luật chi tiết và ngưỡng, phần nào từ video, phần nào người soạn đặt: `references/phuong-phap.md`. Đọc trước khi giải thích luật.

## Cách làm

Chạy từ **thư mục làm việc của người dùng**. `SKILLS` là thư mục chứa skill (`~/.claude/skills`). Python 3.10+; vẽ hình cần matplotlib
(thiếu thì khai biến `BK_PYTHON` hoặc tệp `bk-nhan-dinh/python-ve-hinh.txt` chứa đường dẫn python có matplotlib).

1. **Tải nến** vào một thư mục tạm, đủ bốn khung:
   - FOREX: `python -B -I -X utf8 SKILLS/bk-nhan-dinh/scripts/fetch_fx.py EURUSD --out-dir TAM/EURUSD --frames m15,h1,h4,d1`
   - Vàng: `python -B -I -X utf8 SKILLS/bk-nhan-dinh/scripts/fetch_gold.py --out-dir TAM/XAUUSD --frames m15,h1,h4,d1`
   - Crypto: `python -B -I -X utf8 SKILLS/bk-nhan-dinh/scripts/fetch_klines.py SOLUSDT --out-dir TAM/SOLUSDT`
2. **Phân tích và vẽ:** `python -B -I -X utf8 SKILLS/bk-nhan-dinh/scripts/ve.py --dir TAM/EURUSD --symbol EURUSD --equity 10000 --risk 50`
   (thêm `--spread-pips 2` nếu biết spread thật; cặp chéo thêm `--quote-usd` để tính lot). In báo cáo chữ và hai hình trong
   `ket-qua/<MÃ>/` (đa khung và vào lệnh; chỉ giữ bộ mới nhất). Không có matplotlib: `bk.py analyze` cho báo cáo chữ, nói rõ là chưa vẽ được.
3. **Xem hình trước khi gửi** nếu đọc được ảnh, rồi gửi cả hai hình.

Người dùng đưa CSV của sàn (cột time, open, high, low, close) thì dùng CSV đó thay cho bước 1.

## Trả lời

- Mở đầu bằng kết luận một dòng (CÓ ĐIỂM VÀO, CHỜ, CÓ TÍN HIỆU NHƯNG RR THẤP, CHỜ RR CHƯA ĐẠT, THEO DÕI, ĐỨNG NGOÀI).
- Điểm vào đáng chú ý nhất: cách vào, chiều, giá vào, dừng lỗ, chốt, RR, khối lượng; đang chờ gì, hủy khi nào.
- Một hai dòng về đa khung, vùng cản gần nhất, sóng Dow, trendline, Fibonacci. Cảnh báo (dừng lỗ hẹp, giá xa EMA, C2 sâu, dữ liệu cũ).
- **Luôn kèm hình**, người dùng thấy chỉ đọc chữ thì khó hiểu. Viết ngắn, đừng chép lại mọi con số trên hình.
- Câu hỏi hẹp (chỉ trendline, chỉ Fibo, đã phá Down chưa, cản ở đâu): trả lời từ đúng mục của báo cáo, kèm hình.
- Kịch bản có điều kiện, không khẳng định; nói đúng kết quả backtest bên dưới; không đặt lệnh; không đổi ngưỡng để ra kèo; không tự thêm số.

## Giới hạn

- Chỉ dùng nến đã đóng. FOREX lấy Yahoo (nến 15m chỉ có 60 ngày, lệch vài pip so với sàn); vàng là giá chỉ số XAUUSDT của Binance (lệch vài USD);
  crypto là Binance spot. Cuối tuần dữ liệu cũ: chỉ là tình trạng lúc đóng cửa.
- Chưa xét tin tức, lãi suất, swap, funding, trượt giá, ký quỹ.

## Kết quả backtest

**Chưa thấy lợi thế.** Backtest cơ học ngày 29/12/2026 (`backtest/README.md` trong repo), đúng ngưỡng đang dùng, R tính sau phí:

- 24 cặp FOREX và vàng, vào 1h, 3.133 lệnh (5/2025 đến 12/2026): **-0,12 R mỗi lệnh**, lỗ ở cả hai nửa kỳ, cả mua lẫn bán. Trước phí cũng chỉ quanh hòa (-0,03 R).
- Theo cách vào: vùng chí mạng -0,08 R (vẫn hơn vào ngẫu nhiên, -0,19 R), breakout -0,16 R (không khác ngẫu nhiên đáng kể), vùng giá trị -0,18 R (kém hơn ngẫu nhiên).
- Vào 15m chỉ có 60 ngày: quanh 0 R, chưa kết luận được. Crypto (BTC, ETH, SOL): lỗ cả hai khung.

Nên: không nói bộ này có lợi thế, không coi kết quả quét là tín hiệu. Người dùng hỏi hiệu quả thì nói đúng các số trên. Muốn đổi ngưỡng thì phải backtest lại, và đừng chọn ngưỡng theo chính dữ liệu dùng để chấm.
