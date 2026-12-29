# Backtest bộ breakout (chạy 29/12/2026)

## Kết luận: chưa thấy lợi thế

- **25 mã (24 cặp FOREX và vàng), khung vào 1h, lệnh từ 5/2025 đến 12/2026:** 3.133 lệnh, lỗ trung bình **-0,12 R mỗi lệnh** sau phí, lỗ ở cả
  hai nửa kỳ, cả lệnh mua lẫn lệnh bán. Trước phí cũng chỉ quanh hòa (-0,03 R); phí và spread (khoảng 0,09 R mỗi lệnh) là phần lớn khoản lỗ.
- **Theo cách vào (1h):** vùng chí mạng -0,08 R, lỗ ít hơn rõ so với vào ngẫu nhiên (-0,19 R) nhưng vẫn âm; breakout -0,16 R (không khác ngẫu nhiên
  đáng kể); vùng giá trị -0,18 R (kém cả vào ngẫu nhiên).
- **Khung 15m (chỉ 60 ngày dữ liệu):** quanh 0 R, nửa đầu lãi nửa sau lỗ: mẫu quá ngắn, không kết luận được.
- **Crypto (BTC, ETH, SOL):** lỗ cả hai khung (1h: -0,19 R), không hơn vào ngẫu nhiên.

**Cách tính:** đi lại từng nến đã đóng, chỉ dùng dữ liệu có đến lúc đó (đã kiểm: cắt bỏ dữ liệu tương lai thì lệnh đã đóng không đổi); vùng chí mạng
là lệnh chờ, hết hạn sau 24 nến; chốt ở mục tiêu 1; một nến chạm cả dừng lỗ và mục tiêu tính là lỗ; chỉ tính lệnh RR từ 1; spread FOREX 1,5 pip
(cặp chéo ngoài đời thường rộng hơn, nên kết quả thật có thể xấu hơn). R chia cho rủi ro lúc đặt lệnh. Ngưỡng không chỉnh theo kết quả.

**Hai lỗi đã sửa trong lúc làm:** định nghĩa "test lại" (sửa trước khi có kết quả tổng hợp) và R bị phóng đại khi lệnh chờ khớp nhảy giá (sửa sau
lần chạy đầu; khung 1h đổi từ -0,114 thành -0,116 R).

**Mẫu có giới hạn:** nến FOREX lấy từ Yahoo (lệch vài pip so với sàn), vàng là giá chỉ số Binance và chỉ có khoảng 8 tháng lệnh, chưa tính swap và
trượt giá. Chạy lại: `bk-nhan-dinh/scripts/bt.py fetch` rồi `run`.

## 25 mã FOREX và vàng

- Khung 1h: 25 mã, từ 2025-05-04 đến 2026-12-29 (phần trước đó dùng để khởi động EMA 89 của 1d; vàng chỉ từ 5/2026 vì dữ liệu ngắn)
- Khung 15m: 25 mã, từ 2026-11-02 đến 2026-12-29

## Khung vào 1h: theo cách vào

| Nhóm | Số lệnh | Thắng | R mỗi lệnh (± sai số) | Tổng R | Lãi/lỗ gộp | Sụt sâu nhất (R) | Ngẫu nhiên R/lệnh | Ngẫu nhiên ≥ thật |
|---|---|---|---|---|---|---|---|---|
| Tất cả | 3133 | 34% | -0.116 (±0.052) | -364.3 | 0.83 | 413.3 | -0.168 | 2% |
| Breakout rồi test lại | 363 | 26% | -0.156 (±0.187) | -56.7 | 0.79 | 73.9 | -0.187 | 36% |
| Vùng giá trị | 952 | 33% | -0.178 (±0.079) | -169.8 | 0.73 | 206.2 | -0.121 | 92% |
| Vùng chí mạng | 1818 | 35% | -0.076 (±0.071) | -137.8 | 0.89 | 167.3 | -0.189 | 0% |

## Khung vào 1h: theo loại tài sản, chiều, thời gian

| Nhóm | Số lệnh | Thắng | R mỗi lệnh (± sai số) | Tổng R | Lãi/lỗ gộp | Sụt sâu nhất (R) | Ngẫu nhiên R/lệnh | Ngẫu nhiên ≥ thật |
|---|---|---|---|---|---|---|---|---|
| FOREX | 3076 | 34% | -0.114 (±0.053) | -350.3 | 0.83 | 408.1 | | |
| Vàng | 57 | 26% | -0.245 (±0.358) | -14.0 | 0.67 | 20.1 | | |
| Crypto | 0 | | | | | | | |
| Lệnh mua | 1671 | 34% | -0.114 (±0.067) | -190.7 | 0.83 | 207.5 | | |
| Lệnh bán | 1462 | 33% | -0.119 (±0.082) | -173.6 | 0.83 | 224.1 | | |
| Nửa đầu kỳ | 1565 | 32% | -0.176 (±0.076) | -275.8 | 0.75 | 285.3 | | |
| Nửa sau kỳ | 1568 | 35% | -0.056 (±0.072) | -88.5 | 0.91 | 139.2 | | |

## Khung vào 15m: theo cách vào

| Nhóm | Số lệnh | Thắng | R mỗi lệnh (± sai số) | Tổng R | Lãi/lỗ gộp | Sụt sâu nhất (R) | Ngẫu nhiên R/lệnh | Ngẫu nhiên ≥ thật |
|---|---|---|---|---|---|---|---|---|
| Tất cả | 893 | 37% | +0.000 (±0.105) | +0.2 | 1.00 | 114.0 | -0.118 | 1% |
| Breakout rồi test lại | 106 | 28% | +0.051 (±0.505) | +5.4 | 1.07 | 14.4 | -0.140 | 16% |
| Vùng giá trị | 414 | 38% | -0.031 (±0.134) | -12.9 | 0.95 | 69.7 | -0.068 | 24% |
| Vùng chí mạng | 373 | 38% | +0.021 (±0.143) | +7.8 | 1.03 | 43.2 | -0.168 | 0% |

## Khung vào 15m: theo loại tài sản, chiều, thời gian

| Nhóm | Số lệnh | Thắng | R mỗi lệnh (± sai số) | Tổng R | Lãi/lỗ gộp | Sụt sâu nhất (R) | Ngẫu nhiên R/lệnh | Ngẫu nhiên ≥ thật |
|---|---|---|---|---|---|---|---|---|
| FOREX | 860 | 37% | -0.019 (±0.106) | -16.6 | 0.97 | 114.6 | | |
| Vàng | 33 | 48% | +0.508 (±0.607) | +16.8 | 1.99 | 7.5 | | |
| Crypto | 0 | | | | | | | |
| Lệnh mua | 303 | 31% | -0.183 (±0.146) | -55.4 | 0.73 | 62.0 | | |
| Lệnh bán | 590 | 40% | +0.094 (±0.139) | +55.5 | 1.15 | 69.3 | | |
| Nửa đầu kỳ | 446 | 42% | +0.186 (±0.168) | +83.1 | 1.32 | 27.4 | | |
| Nửa sau kỳ | 447 | 32% | -0.185 (±0.122) | -82.9 | 0.73 | 87.0 | | |

Lệnh bị loại vì RR dưới 1 (không tính ở trên): 8380 lệnh, R trung bình -0.065.

![R cộng dồn, 25 mã](r-cong-don-25-ma.png)

## Crypto: BTCUSDT, ETHUSDT, SOLUSDT

- Khung 1h: 3 mã, từ 2025-01-14 đến 2026-12-29
- Khung 15m: 3 mã, từ 2026-10-31 đến 2026-12-29

## Khung vào 1h: theo cách vào

| Nhóm | Số lệnh | Thắng | R mỗi lệnh (± sai số) | Tổng R | Lãi/lỗ gộp | Sụt sâu nhất (R) | Ngẫu nhiên R/lệnh | Ngẫu nhiên ≥ thật |
|---|---|---|---|---|---|---|---|---|
| Tất cả | 506 | 29% | -0.188 (±0.124) | -95.1 | 0.74 | 118.9 | -0.140 | 76% |
| Breakout rồi test lại | 69 | 19% | -0.189 (±0.478) | -13.1 | 0.77 | 27.1 | -0.139 | 55% |
| Vùng giá trị | 175 | 34% | -0.111 (±0.196) | -19.5 | 0.83 | 33.1 | -0.113 | 47% |
| Vùng chí mạng | 262 | 28% | -0.239 (±0.157) | -62.5 | 0.67 | 79.8 | -0.158 | 80% |

## Khung vào 1h: theo loại tài sản, chiều, thời gian

| Nhóm | Số lệnh | Thắng | R mỗi lệnh (± sai số) | Tổng R | Lãi/lỗ gộp | Sụt sâu nhất (R) | Ngẫu nhiên R/lệnh | Ngẫu nhiên ≥ thật |
|---|---|---|---|---|---|---|---|---|
| FOREX | 0 | | | | | | | |
| Vàng | 0 | | | | | | | |
| Crypto | 506 | 29% | -0.188 (±0.124) | -95.1 | 0.74 | 118.9 | | |
| Lệnh mua | 179 | 22% | -0.414 (±0.181) | -74.1 | 0.47 | 77.7 | | |
| Lệnh bán | 327 | 32% | -0.064 (±0.163) | -20.9 | 0.90 | 41.2 | | |
| Nửa đầu kỳ | 253 | 26% | -0.302 (±0.155) | -76.5 | 0.59 | 80.2 | | |
| Nửa sau kỳ | 253 | 32% | -0.073 (±0.193) | -18.5 | 0.89 | 53.2 | | |

## Khung vào 15m: theo cách vào

| Nhóm | Số lệnh | Thắng | R mỗi lệnh (± sai số) | Tổng R | Lãi/lỗ gộp | Sụt sâu nhất (R) | Ngẫu nhiên R/lệnh | Ngẫu nhiên ≥ thật |
|---|---|---|---|---|---|---|---|---|
| Tất cả | 131 | 28% | -0.246 (±0.221) | -32.2 | 0.66 | 32.2 | -0.110 | 85% |
| Breakout rồi test lại | 26 | 19% | -0.445 (±0.459) | -11.6 | 0.45 | 11.6 | -0.177 | 72% |
| Vùng giá trị | 53 | 23% | -0.348 (±0.364) | -18.4 | 0.55 | 18.4 | -0.025 | 96% |
| Vùng chí mạng | 52 | 38% | -0.043 (±0.345) | -2.2 | 0.93 | 7.3 | -0.164 | 24% |

## Khung vào 15m: theo loại tài sản, chiều, thời gian

| Nhóm | Số lệnh | Thắng | R mỗi lệnh (± sai số) | Tổng R | Lãi/lỗ gộp | Sụt sâu nhất (R) | Ngẫu nhiên R/lệnh | Ngẫu nhiên ≥ thật |
|---|---|---|---|---|---|---|---|---|
| FOREX | 0 | | | | | | | |
| Vàng | 0 | | | | | | | |
| Crypto | 131 | 28% | -0.246 (±0.221) | -32.2 | 0.66 | 32.2 | | |
| Lệnh mua | 0 | | | | | | | |
| Lệnh bán | 131 | 28% | -0.246 (±0.221) | -32.2 | 0.66 | 32.2 | | |
| Nửa đầu kỳ | 65 | 26% | -0.267 (±0.317) | -17.3 | 0.64 | 23.1 | | |
| Nửa sau kỳ | 66 | 30% | -0.226 (±0.311) | -14.9 | 0.68 | 22.1 | | |

Lệnh bị loại vì RR dưới 1 (không tính ở trên): 1273 lệnh, R trung bình -0.240.

![R cộng dồn, crypto](r-cong-don-crypto.png)
