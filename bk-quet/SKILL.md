---
name: bk-quet
description: >-
  Quét nhiều mã theo bộ breakout (dựng từ video HEALER): mặc định 25 mã gồm 24 cặp FOREX và XAUUSD, có thể thêm crypto Binance.
  Tải nến công khai, xét đa khung EMA 34/89, tìm ba cách vào (breakout rồi test lại, vùng giá trị, vùng chí mạng), xếp nhóm,
  vẽ hình và ghi trang HTML. Dùng khi người dùng nói "quét breakout", "bk quét", "quét các cặp theo bộ breakout",
  "cặp nào có vùng chí mạng", "cặp nào vừa phá Down" mà muốn dùng bộ breakout (không phải bộ chart-*). Một mã riêng lẻ thì dùng bk-nhan-dinh.
  Không đặt lệnh, không bảo đảm lợi nhuận.
---

# Quét nhiều mã theo bộ breakout

Luật, ngưỡng và kết quả backtest nằm trong `bk-nhan-dinh` (đọc `../bk-nhan-dinh/SKILL.md` trước khi viết câu trả lời). Skill này chỉ chạy chúng cho nhiều mã.

## Chạy

Chạy từ **thư mục làm việc của người dùng** (kết quả ghi vào `ket-qua/` ở đó). `SKILLS` là thư mục chứa các skill (`~/.claude/skills`).

```
python -B -I -X utf8 SKILLS/bk-nhan-dinh/scripts/quet.py
python -B -I -X utf8 SKILLS/bk-nhan-dinh/scripts/quet.py --pairs EURUSD,XAUUSD,BTCUSDT
python -B -I -X utf8 SKILLS/bk-nhan-dinh/scripts/quet.py --no-charts          # không cần matplotlib
```

- **Danh sách mặc định, 25 mã** (như bộ chart-* cũ): EURUSD, GBPUSD, USDJPY, AUDUSD, USDCAD, USDCHF, NZDUSD, EURGBP, EURJPY, EURAUD,
  EURCAD, EURCHF, EURNZD, GBPJPY, GBPAUD, GBPCAD, GBPCHF, GBPNZD, AUDJPY, AUDCAD, AUDCHF, AUDNZD, NZDJPY, NZDCAD, XAUUSD.
  Người dùng không nêu cặp thì quét đủ, không tự bỏ hay thêm.
- Kết quả: `ket-qua/quet-<ngày-giờ>/index.html` (bảng và hình, bấm hình để phóng to), `quet.md`, `quet.json`. Lượt mới tự dọn nến và hình rời của lượt cũ.
- Một lượt 25 mã mất khoảng nửa phút đến một phút.

## Đọc bảng

| Nhóm | Nghĩa |
|---|---|
| CÓ ĐIỂM VÀO | nến vừa đóng đã kích hoạt, hoặc giá đang ở vùng chí mạng, và RR tới chốt 1 từ 1 trở lên |
| CHỜ | đang chờ test lại, chờ giá về vùng, hoặc chờ nến đóng qua EMA; RR đạt |
| CÓ TÍN HIỆU NHƯNG RR THẤP / CHỜ, RR CHƯA ĐẠT | có điểm nhưng cản gần quá: không vào |
| THEO DÕI | tín hiệu sớm (phá trendline, phá cản chưa phá Down) hoặc khung lớn chưa đồng thuận |
| ĐỨNG NGOÀI | không có gì theo ba cách |

## Trả lời người dùng

1. Một dòng tổng số theo nhóm, rồi các mã CÓ ĐIỂM VÀO và CHỜ: cách vào, chiều, giá vào, dừng lỗ, chốt, RR. Nhóm còn lại nêu ngắn.
2. Gửi `index.html` (và hình vào lệnh của mã CÓ ĐIỂM VÀO) cho người dùng.
3. Nói rõ: kịch bản có điều kiện; nói đúng kết quả backtest trong `bk-nhan-dinh`; nhiều cặp cùng một đồng tiền cùng hướng là gần như một ý tưởng, đừng cộng dồn rủi ro; dữ liệu cũ (cuối tuần) thì nói ra.
4. Người dùng hỏi sâu một mã thì chuyển sang `bk-nhan-dinh`.

Không đặt lệnh. Không đổi ngưỡng để ra thêm kèo. Không tự thêm số ngoài kết quả của script.
