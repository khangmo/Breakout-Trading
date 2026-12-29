# Breakout Trading: bộ skill đọc biểu đồ theo breakout

Hai skill cho Claude, dựng từ 8 video của kênh **HEALER Financial** (2021): đa khung EMA 34/89, vùng kháng cự hỗ trợ, sóng Dow,
trendline, Fibonacci, ba cách vào lệnh. Dùng cho FOREX, vàng XAUUSD và crypto trên Binance. **Không phải lời khuyên đầu tư, không đặt lệnh.**

| Skill | Dùng khi | Kết quả |
|---|---|---|
| `bk-nhan-dinh` | hỏi **một mã**: nhận định, vùng cản, trendline, Fibo, phá Down, điểm vào | báo cáo chữ và hai hình (đa khung, vào lệnh) |
| `bk-quet` | **quét nhiều mã** (mặc định 25 mã: 24 cặp FOREX và XAUUSD) | bảng xếp nhóm và trang HTML có hình |

## Cách gọi

- "Nhận định XAUUSD theo breakout" · "EURUSD đã phá Down chưa?" · "Vùng chí mạng của GBPJPY ở đâu?"
- "Quét breakout" · "Quét breakout các cặp JPY và vàng"

## Cài đặt

Chép hai thư mục `bk-nhan-dinh` và `bk-quet` vào `~/.claude/skills` (Windows: `%USERPROFILE%\.claude\skills`). Cần Python 3.10+;
vẽ hình cần matplotlib (`python -m pip install matplotlib`, hoặc khai `BK_PYTHON` / tệp `bk-nhan-dinh/python-ve-hinh.txt`).
Dữ liệu tải bằng GET công khai (Yahoo Finance, Binance), không cần khóa API.

## Chạy tay

```
python -X utf8 bk-nhan-dinh/scripts/fetch_fx.py EURUSD --out-dir du-lieu/EURUSD --frames m15,h1,h4,d1
python -X utf8 bk-nhan-dinh/scripts/ve.py --dir du-lieu/EURUSD --symbol EURUSD --equity 10000 --risk 50
python -X utf8 bk-nhan-dinh/scripts/quet.py
python -X utf8 bk-nhan-dinh/scripts/bt.py fetch --data ket-qua/backtest/du-lieu
python -X utf8 bk-nhan-dinh/scripts/bt.py run --data ket-qua/backtest/du-lieu
```

Tự kiểm tra: `bk.py selftest`, `quet.py selftest`, `bt.py selftest`, `fetch_fx.py selftest`, `fetch_gold.py selftest`, `fetch_klines.py selftest`.

## Cấu trúc

```
bk-nhan-dinh/   SKILL.md, references/phuong-phap.md (luật, ngưỡng), scripts/, evals/ (mẫu nến thật cho selftest)
bk-quet/        SKILL.md (dùng chung script của bk-nhan-dinh)
tai-lieu/       tóm tắt 8 video bằng lời riêng, có mốc thời gian
backtest/       kết quả backtest
```

## Kết quả backtest

**Chưa thấy lợi thế.** Đã backtest cơ học đúng ngưỡng đang dùng, tính sau phí và không chỉnh ngưỡng theo kết quả:

| Phạm vi | Số lệnh | R mỗi lệnh | Ghi chú |
|---|---|---|---|
| 24 cặp FOREX và vàng, vào 1h (5/2025 đến 12/2026) | 3.133 | -0,12 | trước phí khoảng -0,03 |
| riêng vùng chí mạng | 1.818 | -0,08 | vẫn hơn vào ngẫu nhiên (-0,19) |
| 24 cặp FOREX và vàng, vào 15m (60 ngày) | 893 | 0,00 | mẫu ngắn, nửa đầu lãi nửa sau lỗ |
| BTC, ETH, SOL, vào 1h | 506 | -0,19 | không hơn vào ngẫu nhiên |

Chi tiết và biểu đồ: [backtest/README.md](backtest/README.md).

## Nguồn và giới hạn

Phương pháp là của tác giả các video; repo này chỉ chứa bản tóm tắt bằng lời riêng và mã của người soạn. Video không đưa thống kê thắng thua,
nhiều ngưỡng để máy tính được là do người soạn đặt (đánh dấu [ADD] trong `references/phuong-phap.md`).
