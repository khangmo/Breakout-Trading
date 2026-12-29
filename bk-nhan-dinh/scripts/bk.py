#!/usr/bin/env python3
"""bk.py - bộ phân tích của bộ skill breakout (dựng từ 8 video HEALER Financial, 2021).

Đa khung (giá so với EMA 34/89 ở D1, H4, H1, M15), vùng cản, sóng C1/C2 kiểu Dow, trendline, Fibonacci và ba cách vào lệnh:
breakout rồi test lại, vùng giá trị, vùng chí mạng. Chỉ thư viện chuẩn, chỉ nến đã đóng.

    python bk.py analyze --dir THU_MUC --symbol EURUSD [--json] [--equity 10000 --risk 50] [--spread-pips 1.5]
    python bk.py selftest

THU_MUC chứa d1.csv, h4.csv, h1.csv, m15.csv (do fetch_fx.py, fetch_gold.py hoặc fetch_klines.py ghi).
[VIDEO] = luật nói trong video; [ADD] = tham số người soạn đặt để máy tính được (xem references/phuong-phap.md).
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import datetime, timedelta, timezone

VERSION = "0.1.0"
P = {
    "swing_k": 3.0,          # [ADD] điểm xoay của sóng C1/C2: đảo chiều từ 3 ATR
    "zone_k": 2.0,           # [ADD] điểm xoay để dựng vùng cản
    "line_k": 1.5,           # [ADD] điểm xoay để kẻ trendline
    "zone_width": 0.6,       # [ADD] hai điểm cách nhau trong 0.6 ATR H1 thuộc một vùng
    "zone_min_touch": 2,     # [VIDEO] vùng cản từ 2 lần phản ứng trở lên
    "tol": 0.5,              # [ADD] sai số (phá hụt, gộp mức, vùng trùng), theo ATR
    "retest_leave": 0.75,    # [ADD] sau cú phá giá phải đi khỏi mức ít nhất 0.75 ATR thì quay lại mới gọi là test
    "retest_touch": 0.25,    # [ADD] và phải về cách mức không quá 0.25 ATR
    "sl_buffer": 0.25,       # [ADD] đệm dừng lỗ, theo ATR
    "break_window": 40,      # [ADD] cú phá trong 40 nến gần nhất còn được xét
    "fresh": 2,              # [ADD] tín hiệu còn mới trong 2 nến đã đóng
    "run_away": 3.0,         # [ADD] giá đi quá 3 ATR mà không test lại: không đuổi
    "void_retr": 0.80,       # quy ước người dùng: C2 hồi từ 80% thì Down đó bỏ
    "fib_zone": (0.382, 0.618),  # [VIDEO] vùng chí mạng: Fibonacci 38.2 đến 61.8, đẹp nhất 50
    "far_ema": 4.0,          # [ADD] xa EMA34 quá 4 ATR thì cảnh báo đuổi giá
}
SECONDS = {"d1": 86400, "h4": 14400, "h1": 3600, "m15": 900}
NAMES = {"d1": "1d", "h4": "4h", "h1": "1h", "m15": "15m"}
HIGHER = {"h1": ("d1", "h4"), "m15": ("d1", "h4", "h1")}   # [VIDEO] khung lớn hơn phải cùng phía EMA
CURRENCIES = {"USD", "EUR", "GBP", "JPY", "AUD", "NZD", "CAD", "CHF"}
STATUS = {
    "VAO_DUOC": "VÀO ĐƯỢC (nến vừa đóng)",
    "TRONG_VUNG": "ĐANG Ở VÙNG",
    "CHO_TEST": "CHỜ TEST LẠI",
    "CHO_GIA": "CHỜ GIÁ VỀ VÙNG",
    "CHO_DONG_NEN": "CHỜ NẾN ĐÓNG QUA EMA",
    "TIN_HIEU_SOM": "TÍN HIỆU SỚM (chưa phá Down)",
    "DA_QUA": "ĐÃ QUA",
    "DA_CHAY": "GIÁ ĐÃ CHẠY XA, KHÔNG ĐUỔI",
    "PHA_HUT": "PHÁ HỤT",
    "THUNG_VUNG": "THỦNG VÙNG",
    "BO_80": "BỎ: C2 HỒI TỪ 80%",
}
ACTIVE = ("VAO_DUOC", "TRONG_VUNG")
WAITING = ("CHO_TEST", "CHO_GIA", "CHO_DONG_NEN")


# ---------------------------------------------------------------- dữ liệu

class Bars:
    def __init__(self, t, o, h, l, c, source=""):
        self.t, self.o, self.h, self.l, self.c, self.source = t, o, h, l, c, source

    def __len__(self):
        return len(self.c)

    def mirror(self) -> "Bars":
        """Lật dấu giá để mọi luật bán được tính bằng đúng luật mua."""
        return Bars(self.t, [-x for x in self.o], [-x for x in self.l], [-x for x in self.h], [-x for x in self.c], self.source)

    def cut(self, n: int) -> "Bars":
        return Bars(self.t[:n], self.o[:n], self.h[:n], self.l[:n], self.c[:n], self.source)


def parse_time(text: str) -> datetime:
    text = text.strip()
    if text.replace(".", "", 1).isdigit():
        v = float(text)
        return datetime.fromtimestamp(v / 1000 if v > 1e11 else v, timezone.utc)
    d = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def load_csv(path: str) -> Bars:
    """Đọc CSV (time, open, high, low, close, volume, closed[, source]); bỏ nến chưa đóng."""
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    t, o, h, l, c, source = [], [], [], [], [], ""
    for r in rows:
        r = {(k or "").strip().lower(): v for k, v in r.items()}
        if str(r.get("closed", "1")).strip() == "0":
            continue
        t.append(parse_time(r["time"]))
        o.append(float(r["open"]))
        h.append(float(r["high"]))
        l.append(float(r["low"]))
        c.append(float(r["close"]))
        source = r.get("source") or source
    return Bars(t, o, h, l, c, source)


def load_dir(folder: str) -> dict:
    frames = {}
    for name in ("d1", "h4", "h1", "m15"):
        path = os.path.join(folder, name + ".csv")
        if os.path.isfile(path):
            frames[name] = load_csv(path)
    return frames


# ---------------------------------------------------------------- chỉ báo và điểm xoay

def ema(values, n: int):
    k, out = 2.0 / (n + 1), []
    for v in values:
        out.append(v if not out else out[-1] + k * (v - out[-1]))
    return out


def atr(b: Bars, n: int = 14):
    out = []
    for i in range(len(b)):
        tr = b.h[i] - b.l[i]
        if i:
            tr = max(tr, abs(b.h[i] - b.c[i - 1]), abs(b.l[i] - b.c[i - 1]))
        out.append(tr if not out else out[-1] + (tr - out[-1]) / min(n, i + 1))
    return out


def zigzag(b: Bars, a, k: float):
    """Điểm xoay đã xác nhận [(i, giá, 'H'|'L')] theo ngưỡng đảo chiều k×ATR, và cực trị đang chạy."""
    piv, direction, hi, lo = [], 0, 0, 0
    for i in range(1, len(b)):
        th = k * a[i]
        if direction == 0:
            hi = i if b.h[i] > b.h[hi] else hi
            lo = i if b.l[i] < b.l[lo] else lo
            if lo < i and b.h[i] - b.l[lo] >= th:
                piv.append((lo, b.l[lo], "L"))
                direction, hi = 1, i
            elif hi < i and b.h[hi] - b.l[i] >= th:
                piv.append((hi, b.h[hi], "H"))
                direction, lo = -1, i
        elif direction == 1:
            if b.h[i] >= b.h[hi]:
                hi = i
            elif b.h[hi] - b.l[i] >= th:
                piv.append((hi, b.h[hi], "H"))
                direction, lo = -1, i
        else:
            if b.l[i] <= b.l[lo]:
                lo = i
            elif b.h[i] - b.l[lo] >= th:
                piv.append((lo, b.l[lo], "L"))
                direction, hi = 1, i
    running = (hi, b.h[hi], "H") if direction == 1 else (lo, b.l[lo], "L") if direction == -1 else None
    return piv, running


def side_of(close, e34, e89) -> str:
    if close > e34 and close > e89:
        return "TREN"
    if close < e34 and close < e89:
        return "DUOI"
    return "GIUA"


# ---------------------------------------------------------------- vùng cản

def build_zones(frames: dict, atr_ref: float) -> list:
    """[VIDEO] vùng cản từ các lần giá phản ứng (điểm xoay H1, H4, D1); một lần phản ứng thấy ở nhiều khung chỉ tính một."""
    pts = []
    for name in ("d1", "h4", "h1"):
        b = frames.get(name)
        if not b or len(b) < 30:
            continue
        piv, _ = zigzag(b, atr(b), P["zone_k"])
        pts += [(price, b.t[i], name) for i, price, _ in piv if i >= len(b) - 300]
    pts.sort(key=lambda x: x[0])
    groups, group = [], []
    for p in pts:
        if group and p[0] - group[0][0] > P["zone_width"] * atr_ref:
            groups.append(group)
            group = []
        group.append(p)
    groups += [group] if group else []
    zones = []
    for g in groups:
        times = sorted(x[1] for x in g)
        events = [times[0]]
        for t in times[1:]:
            if t - events[-1] > timedelta(hours=36):
                events.append(t)
        if len(events) < P["zone_min_touch"]:
            continue
        lo, hi = g[0][0], g[-1][0]
        pad = max(0.0, 0.25 * atr_ref - (hi - lo)) / 2
        zones.append({"lo": lo - pad, "hi": hi + pad, "touches": len(events), "events": events,
                      "frames": sorted({x[2] for x in g}, key=("d1", "h4", "h1").index)})
    return zones


def mirror_zones(zones) -> list:
    return [dict(z, lo=-z["hi"], hi=-z["lo"]) for z in zones]


# ---------------------------------------------------------------- Dow, trendline, test lại (tính trong không gian mua)

def dow_structure(b: Bars, a) -> list:
    """Các cấu trúc C1 (p0 -> p1) và C2 (p1 -> p2) quanh những đỉnh gần nhất; brk = nến đầu tiên đóng trên p1."""
    piv, _ = zigzag(b, a, P["swing_k"])
    n, out = len(b), []
    tops = [k for k in range(1, len(piv)) if piv[k][2] == "H" and piv[k - 1][2] == "L"]
    for k in tops[-4:]:
        i1, p1, _ = piv[k]
        i0, p0, _ = piv[k - 1]
        brk = next((i for i in range(i1 + 1, n) if b.c[i] > p1), None)
        end = brk if brk is not None else n
        if end <= i1 + 1 or p1 <= p0:
            continue
        i2 = min(range(i1 + 1, end), key=lambda i: b.l[i])
        retr = (p1 - b.l[i2]) / (p1 - p0)
        out.append({"i0": i0, "p0": p0, "i1": i1, "p1": p1, "i2": i2, "p2": b.l[i2], "brk": brk, "retr": retr,
                    "void": retr >= P["void_retr"]})
    return out


def trendlines(b: Bars, a) -> dict:
    """[VIDEO] đường nối các đỉnh thấp dần (không gian mua). Trả về đường còn nguyên tốt nhất và đường vừa bị phá tốt nhất."""
    piv, _ = zigzag(b, a, P["line_k"])
    n = len(b)
    highs = [(i, p) for i, p, kind in piv if kind == "H" and i >= n - 200]
    if n > 20:
        top = max(range(max(0, n - 150), n), key=lambda i: b.h[i])
        if all(abs(top - i) > 2 for i, _ in highs):
            highs = sorted(highs + [(top, b.h[top])])
    best = {"nguyen": None, "pha": None}
    for x in range(len(highs) - 1):
        ia, pa = highs[x]
        for y in range(x + 1, len(highs)):
            ib, pb = highs[y]
            if pb >= pa or ib - ia < 4:
                continue
            slope = (pb - pa) / (ib - ia)
            if any(b.c[i] > pa + slope * (i - ia) + 0.1 * a[i] for i in range(ia + 1, ib + 1)):
                continue
            brk = next((i for i in range(ib + 1, n) if b.c[i] > pa + slope * (i - ia)), None)
            if brk is not None and brk < n - P["break_window"]:
                continue
            end = brk if brk is not None else n
            touches = sum(1 for i, p in highs if ia <= i < end and abs(p - (pa + slope * (i - ia))) <= 0.3 * a[i])
            if brk is None and pa + slope * (n - 1 - ia) - b.c[-1] > 6 * a[-1]:
                continue
            key = "nguyen" if brk is None else "pha"
            score = (touches, ib - ia)
            if best[key] is None or score > best[key][0]:
                best[key] = (score, {"ia": ia, "pa": pa, "ib": ib, "pb": pb, "slope": slope, "touches": touches, "brk": brk})
    return {k: (v[1] if v else None) for k, v in best.items()}


def line_at(line, i: int) -> float:
    return line["pa"] + line["slope"] * (i - line["ia"])


def retest(b: Bars, a, brk: int, level_at, fail_at):
    """Sau cú phá: giá đi khỏi mức rồi quay lại chạm, nến chạm vẫn đóng ở phía phá. Trả (trạng thái, nến, đáy từ lúc phá)."""
    n, low, far = len(b), b.l[brk], b.h[brk] - level_at(brk)
    for j in range(brk + 1, n):
        level = level_at(j)
        low = min(low, b.l[j]) if j > brk + 1 else b.l[j]
        if b.c[j] < fail_at(j) - P["tol"] * a[j]:
            return "PHA_HUT", j, low
        if far >= P["retest_leave"] * a[j] and b.l[j] <= level + P["retest_touch"] * a[j] and b.c[j] > level:
            return ("VAO_DUOC" if n - 1 - j < P["fresh"] else "DA_QUA"), j, low
        far = max(far, b.h[j] - level)
    if b.c[-1] - level_at(n - 1) > P["run_away"] * a[-1]:
        return "DA_CHAY", None, low
    return "CHO_TEST", None, low


# ---------------------------------------------------------------- phí, mục tiêu

def clean_symbol(symbol: str) -> str:
    return "".join(ch for ch in symbol.upper() if ch.isalpha())


def kind_of(symbol: str) -> str:
    s = clean_symbol(symbol)
    if s.startswith("XAUUSD"):
        return "gold"
    if s[:3] in CURRENCIES and s[3:6] in CURRENCIES and not s[3:].startswith("USDT"):
        return "fx"
    return "crypto"


def pip_of(symbol: str) -> float:
    return 0.01 if clean_symbol(symbol)[3:6] == "JPY" else 0.0001


def decimals_of(symbol: str, price: float) -> int:
    kind = kind_of(symbol)
    if kind == "fx":
        return 3 if pip_of(symbol) == 0.01 else 5
    if kind == "gold":
        return 2
    return 2 if price >= 10 else 4 if price >= 0.1 else 6


def cost_of(symbol: str, price: float, opts: dict) -> float:
    """Phí khứ hồi tính bằng đơn vị giá [ADD]: FX theo spread, vàng 0.30 USD, crypto 0.1% mỗi chiều."""
    kind = kind_of(symbol)
    if kind == "fx":
        return float(opts.get("spread_pips", 1.5)) * pip_of(symbol)
    if kind == "gold":
        return float(opts.get("gold_spread", 0.30))
    return abs(price) * 2 * float(opts.get("fee", 0.001))


def extension(p0, p1, p2) -> list:
    """[VIDEO] Fibonacci mở rộng 3 điểm: đầu C1, cuối C1, cuối C2."""
    return [(name, p2 + r * (p1 - p0)) for name, r in (("61.8", 0.618), ("100", 1.0), ("161.8", 1.618), ("261.8", 2.618))]


def targets(entry, sl, zones, levels, exts, atr_e, cost) -> list:
    """[VIDEO] chốt ở cản kế tiếp; hết cản mới dùng Fibonacci mở rộng. Trả tối đa hai mục tiêu kèm RR sau phí."""
    ahead = sorted([z["lo"] for z in zones if z["lo"] > entry + 0.3 * atr_e] + [x for x in levels if x > entry + 0.3 * atr_e])
    out = []
    for x in ahead:
        if not out or x - out[-1]["price"] > 0.5 * atr_e:
            out.append({"price": x, "from": "cản"})
        if len(out) == 2:
            break
    for name, value in exts:
        if len(out) >= 2:
            break
        if value > entry + 0.3 * atr_e and (not out or value > out[-1]["price"] + 0.5 * atr_e):
            out.append({"price": value, "from": f"Fibo mở rộng {name}"})
    for t in out:
        t["rr"] = (t["price"] - entry - cost) / (entry - sl + cost) if entry - sl + cost > 0 else 0.0
    return out


# ---------------------------------------------------------------- ba cách vào lệnh (không gian mua)

def confluence(b, a, e34, e89, zones, j, level, p2, line) -> list:
    """Những thứ cùng nằm ở mức test lại: EMA, vùng cản, Fibonacci 38.2-61.8, trendline."""
    tol, out = P["tol"] * a[j], []
    if min(e34[j], e89[j]) - tol <= level <= max(e34[j], e89[j]) + tol:
        out.append("EMA")
    if any(z["lo"] - tol <= level <= z["hi"] + tol for z in zones):
        out.append("vùng cản")
    peak = max(b.h[p] for p in range(max(0, j - P["break_window"]), j + 1))
    lo, hi = (peak - r * (peak - p2) for r in (P["fib_zone"][1], P["fib_zone"][0]))
    if peak > p2 and lo - tol <= level <= hi + tol:
        out.append("Fibo 38.2-61.8")
    if line and line.get("brk") is not None and abs(line_at(line, j) - level) <= tol:
        out.append("trendline")
    return out


def breakout_setups(b, a, e34, e89, zones, structures, lines, cost) -> list:
    """[VIDEO] ba loại phá: trendline (sớm nhất), cản, Dow (xác nhận). Kế hoạch chỉ lập khi có phá Down; còn lại là tín hiệu sớm."""
    n, out = len(b), []
    piv, _ = zigzag(b, a, P["swing_k"])
    line = lines.get("pha")
    events = []                                            # (loại, nến phá, hàm mức, hàm mức hỏng, cấu trúc)
    for s in structures:
        if s["brk"] is not None and s["brk"] >= n - P["break_window"]:
            events.append(("dow", s["brk"], (lambda i, p=s["p1"]: p), (lambda i, p=s["p1"]: p), s))
    for z in zones:
        brk = next((i for i in range(max(1, n - P["break_window"]), n) if b.c[i] > z["hi"] >= b.c[i - 1]), None)
        if brk is not None and sum(1 for t in z["events"] if t < b.t[brk]) >= P["zone_min_touch"]:
            events.append(("can", brk, (lambda i, p=z["hi"]: p), (lambda i, p=z["lo"]: p), None))
    if line and line["brk"] is not None:
        events.append(("trendline", line["brk"], (lambda i, ln=line: line_at(ln, i)), (lambda i, ln=line: line_at(ln, i)), None))
    used = set()
    for idx, (kind, brk, level_at, fail_at, s) in sorted(enumerate(events), key=lambda x: (x[1][0] != "dow", -x[1][1])):
        if idx in used:
            continue
        level, tol, kinds = level_at(brk), P["tol"] * a[brk], [kind]
        for other, (k2, b2, l2, _, s2) in enumerate(events):
            if other != idx and other not in used and abs(l2(brk) - level) <= tol and abs(b2 - brk) <= 8:
                used.add(other)
                kinds += [k2] if k2 not in kinds else []
        used.add(idx)
        state, j, low = retest(b, a, brk, level_at, fail_at)
        item = {"type": "breakout", "kinds": kinds, "brk": brk, "trigger": j if state in ("VAO_DUOC", "DA_QUA") else None,
                "level": level_at(j if j is not None else n - 1), "notes": [], "confluence": []}
        if "dow" not in kinds:
            if state in ("PHA_HUT", "DA_CHAY", "DA_QUA"):
                continue
            item.update(status="TIN_HIEU_SOM")
            item["notes"].append("video coi đây là tín hiệu đảo chiều, chưa xác nhận xu hướng; chờ giá phá Down")
            out.append(item)
            continue
        item["retr"] = s["retr"]
        if s["void"]:
            item.update(status="BO_80")
            out.append(item)
            continue
        item["status"] = state
        entry = b.c[j] if item["trigger"] is not None else level_at(n - 1)
        stop_base = min(low, level_at(j)) if item["trigger"] is not None else min(fail_at(n - 1), level_at(n - 1)) - P["tol"] * a[-1]
        sl = stop_base - P["sl_buffer"] * a[brk]
        item["entry"], item["sl"] = entry, sl
        at = j if j is not None else n - 1
        item["confluence"] = confluence(b, a, e34, e89, zones, at, level_at(at), s["p2"], line)
        levels = [p for i, p, kd in piv if kd == "H" and i < brk and p > entry]
        item["targets"] = targets(entry, sl, zones, levels, extension(s["p0"], s["p1"], s["p2"]), a[-1], cost)
        out.append(item)
    return out


def value_zone_setup(b, a, e34, e89, zones, cost):
    """[VIDEO] vùng giá trị: trong xu thế, giá tụt qua EMA rồi ĐÓNG NẾN quay lại trên cả hai EMA."""
    n = len(b)
    piv, _ = zigzag(b, a, P["swing_k"])
    start, low, episode = None, None, None
    for i in range(max(1, n - 120), n):
        if start is None:
            if b.c[i] < e34[i] and b.c[i - 1] >= e34[i - 1]:
                start, low = i, b.l[i]
        else:
            low = min(low, b.l[i])
            if b.c[i] > max(e34[i], e89[i]):
                episode, start = (start, i, low), None
    if start is None and (episode is None or n - 1 - episode[1] >= P["fresh"]):
        return None
    dip, trig, low = (start, None, low) if start is not None else episode
    bottoms = [(i, p) for i, p, kd in piv if kd == "L" and i < dip]
    if not bottoms:
        return None
    i0, p0 = bottoms[-1]
    p1 = max(b.h[i0:dip + 1])
    if p1 - p0 < 2 * a[dip] or (trig is None and b.c[-1] < p0):
        return None
    retr = (p1 - low) / (p1 - p0)
    item = {"type": "vung-gia-tri", "kinds": [], "trigger": trig, "brk": None, "retr": retr, "notes": [], "confluence": [],
            "level": max(e34[-1], e89[-1]) if trig is None else b.c[trig]}
    if retr >= P["void_retr"]:
        item["status"] = "BO_80"
        return item
    if low < e89[dip]:
        item["notes"].append("nhịp hồi đã đi qua cả EMA 89")
    entry = b.c[trig] if trig is not None else max(e34[-1], e89[-1])
    sl = low - P["sl_buffer"] * a[-1]
    item.update(status="VAO_DUOC" if trig is not None else "CHO_DONG_NEN", entry=entry, sl=sl)
    item["targets"] = targets(entry, sl, zones, [p1], extension(p0, p1, low), a[-1], cost)
    return item


def killer_zone_setup(b, a, e34, e89, zones, cost):
    """[VIDEO] vùng chí mạng: vùng cản cũ (nay là hỗ trợ) trùng EMA 34/89 và Fibonacci 38.2-61.8 của sóng C1; chờ sẵn khi giá chạm."""
    n = len(b)
    piv, _ = zigzag(b, a, P["swing_k"])
    bottoms = [(i, p) for i, p, kd in piv if kd == "L" and i < n - 2]
    for i0, p0 in reversed(bottoms[-3:]):
        i1 = max(range(i0, n), key=lambda i: b.h[i])
        p1 = b.h[i1]
        if p1 - p0 < 3 * a[-1] or i1 >= n - 2:
            continue
        low = min(b.l[i1 + 1:])
        retr = (p1 - low) / (p1 - p0)
        if retr >= P["void_retr"]:
            return {"type": "vung-chi-mang", "kinds": [], "status": "BO_80", "retr": retr, "trigger": None, "brk": None,
                    "level": p1 - 0.5 * (p1 - p0), "notes": [], "confluence": []}
        tol = P["tol"] * a[-1]
        fib_lo, fib_mid, fib_hi = (p1 - r * (p1 - p0) for r in (P["fib_zone"][1], 0.5, P["fib_zone"][0]))
        ema_lo, ema_hi = min(e34[-1], e89[-1]) - tol, max(e34[-1], e89[-1]) + tol
        best = None
        for z in zones:
            lo, hi = max(fib_lo, ema_lo, z["lo"] - tol), min(fib_hi, ema_hi, z["hi"] + tol)
            if lo <= hi:
                rank = (abs((lo + hi) / 2 - fib_mid), -z["touches"])
                if best is None or rank < best[0]:
                    best = (rank, lo, hi, z)
        if best is None:
            return None
        _, lo, hi, z = best
        sl = min(lo, z["lo"]) - P["sl_buffer"] * a[-1]
        if b.c[-1] < sl or low < sl:
            status = "THUNG_VUNG"
        elif b.c[-1] <= hi + 0.1 * a[-1]:
            status = "TRONG_VUNG"
        elif low <= hi and b.c[-1] > hi + a[-1]:
            status = "DA_QUA"
        else:
            status = "CHO_GIA"
        entry = hi if status != "TRONG_VUNG" else b.c[-1]
        item = {"type": "vung-chi-mang", "kinds": [], "status": status, "retr": retr, "trigger": None, "brk": None, "level": hi,
                "zone": [lo, hi], "fib": [fib_lo, fib_mid, fib_hi], "leg": [i0, p0, i1, p1], "confluence": ["vùng cản", "EMA", "Fibo 38.2-61.8"],
                "notes": [], "entry": entry, "sl": sl}
        if fib_mid < lo or fib_mid > hi:
            item["notes"].append("vùng trùng không chứa mức 50%, kém đẹp hơn")
        item["targets"] = targets(entry, sl, zones, [p1], extension(p0, p1, max(low, lo)), a[-1], cost)
        return item
    return None


# ---------------------------------------------------------------- phân tích trọn bộ

def frame_info(name: str, b: Bars) -> dict:
    e34, e89, a = ema(b.c, 34), ema(b.c, 89), atr(b)
    return {"side": side_of(b.c[-1], e34[-1], e89[-1]), "close": b.c[-1], "ema34": e34[-1], "ema89": e89[-1], "atr": a[-1],
            "asof": (b.t[-1] + timedelta(seconds=SECONDS[name])).isoformat(), "bars": len(b),
            "short": len(b) < 180}


def flip(value, sign):
    return None if value is None else sign * value


def export(item: dict, frame: str, sign: int, b: Bars, a, e34) -> dict:
    """Đổi giá từ không gian tính toán về giá thật và ghi thời gian của nến phá, nến kích hoạt."""
    out = {"frame": frame, "side": "MUA" if sign > 0 else "BAN", "type": item["type"], "kinds": item["kinds"],
           "status": item["status"], "status_text": STATUS[item["status"]], "level": flip(item.get("level"), sign),
           "entry": flip(item.get("entry"), sign), "sl": flip(item.get("sl"), sign), "retr": item.get("retr"),
           "confluence": item["confluence"], "notes": list(item["notes"]),
           "targets": [{"price": sign * t["price"], "from": t["from"], "rr": t["rr"]} for t in item.get("targets", [])]}
    if item.get("zone"):
        out["zone"] = sorted(sign * x for x in item["zone"])
    if item.get("leg"):
        i0, p0, i1, p1 = item["leg"]
        out["leg"] = [b.t[i0].isoformat(), sign * p0, b.t[i1].isoformat(), sign * p1]
    for key in ("brk", "trigger"):
        if item.get(key) is not None:
            out[key + "_time"] = b.t[item[key]].isoformat()
    if out["entry"] is not None and out["sl"] is not None:
        if abs(out["entry"] - out["sl"]) < a[-1]:
            out["notes"].append("dừng lỗ hẹp hơn 1 ATR: dễ bị quét")
        if item["status"] in ACTIVE + WAITING and b.c[-1] - e34[-1] > P["far_ema"] * a[-1]:
            out["notes"].append("giá đang xa EMA 34: đừng đuổi")
        if item["status"] in ACTIVE and b.c[-1] - item["entry"] > 0.5 * a[-1]:
            out["notes"].append("giá đã đi khỏi điểm vào hơn 0.5 ATR: đừng đuổi")
    if item.get("retr") is not None and 0.618 < item["retr"] < P["void_retr"]:
        out["notes"].append(f"C2 hồi sâu {item['retr'] * 100:.0f}%")
    return out


def analyze(frames: dict, symbol: str, opts: dict | None = None) -> dict:
    opts = opts or {}
    missing = [NAMES[f] for f in ("d1", "h4", "h1") if f not in frames or len(frames[f]) < 100]
    if missing:
        raise ValueError("thiếu nến (cần từ 100 nến đã đóng): " + ", ".join(missing))
    have = ["h1"] + (["m15"] if "m15" in frames and len(frames["m15"]) >= 100 else [])
    entry_frames = [f for f in have if f in opts.get("entry_frames", have)] or ["h1"]
    info = {name: frame_info(name, frames[name]) for name in ["d1", "h4"] + have}
    last = frames[entry_frames[-1]]
    price = last.c[-1]
    zones = build_zones(frames, info["h1"]["atr"])
    cost = cost_of(symbol, price, opts)
    res = {"version": VERSION, "symbol": clean_symbol(symbol), "kind": kind_of(symbol), "price": price,
           "asof": info[entry_frames[-1]]["asof"], "source": last.source, "cost": cost, "frames": info,
           "gate": {}, "structure": {}, "lines": {}, "setups": [], "warnings": []}
    near = [z for z in zones if abs((z["lo"] + z["hi"]) / 2 - price) <= 15 * info["h1"]["atr"]]
    res["zones"] = [{"lo": z["lo"], "hi": z["hi"], "touches": z["touches"], "frames": z["frames"],
                     "role": "hỗ trợ" if price > z["hi"] else "kháng cự" if price < z["lo"] else "giá đang trong vùng"}
                    for z in near]
    for frame in entry_frames:
        sides = {info[f]["side"] for f in HIGHER[frame]}
        gate = "MUA" if sides == {"TREN"} else "BAN" if sides == {"DUOI"} else None
        res["gate"][frame] = gate
        lean = gate or {"TREN": "MUA", "DUOI": "BAN"}.get(info[frame]["side"]) or ("MUA" if info["h4"]["side"] == "TREN" else "BAN")
        sign = 1 if lean == "MUA" else -1
        b = frames[frame] if sign > 0 else frames[frame].mirror()
        zb = zones if sign > 0 else mirror_zones(zones)
        a, e34, e89 = atr(b), ema(b.c, 34), ema(b.c, 89)
        structures = dow_structure(b, a)
        lines = {"nguyen": None, "pha": None} if opts.get("no_lines") else trendlines(b, a)
        if structures:
            s = structures[-1]
            bottoms = [i for i, _, kd in zigzag(b, a, P["swing_k"])[0] if kd == "L" and i > s["i1"]]
            running = None
            if s["void"] and bottoms:                      # sóng đang chạy sau cấu trúc đã bỏ
                i0 = bottoms[-1]
                i1 = max(range(i0, len(b)), key=lambda i: b.h[i])
                running = [b.t[i0].isoformat(), sign * b.l[i0], b.t[i1].isoformat(), sign * b.h[i1]]
            res["structure"][frame] = {"running": running,"side": lean, "c1": [b.t[s["i0"]].isoformat(), sign * s["p0"], b.t[s["i1"]].isoformat(), sign * s["p1"]],
                                       "c2": [b.t[s["i2"]].isoformat(), sign * s["p2"]], "retr": s["retr"], "void": s["void"],
                                       "broken": b.t[s["brk"]].isoformat() if s["brk"] is not None else None,
                                       "fib": {n: sign * (s["p1"] - r * (s["p1"] - s["p0"])) for n, r in
                                               (("23.6", 0.236), ("38.2", 0.382), ("50", 0.5), ("61.8", 0.618))}}
        res["lines"][frame] = {k: (None if v is None else {"a": [b.t[v["ia"]].isoformat(), sign * v["pa"]],
                                                           "b": [b.t[v["ib"]].isoformat(), sign * v["pb"]], "touches": v["touches"],
                                                           "now": sign * line_at(v, len(b) - 1), "side": lean,
                                                           "broken": b.t[v["brk"]].isoformat() if v["brk"] is not None else None})
                               for k, v in lines.items()}
        items = breakout_setups(b, a, e34, e89, zb, structures, lines, cost)
        if not gate:                                      # chỉ còn đáng theo dõi: tín hiệu sớm, đang chờ, vừa kích hoạt
            items = [x for x in items if x["status"] in ACTIVE + WAITING + ("TIN_HIEU_SOM",)]
        if gate:
            items += [x for x in (value_zone_setup(b, a, e34, e89, zb, cost), killer_zone_setup(b, a, e34, e89, zb, cost)) if x]
        for item in items:
            out = export(item, frame, sign, b, a, e34)
            if not gate:
                out["notes"].append("khung lớn chưa đồng thuận: chỉ theo dõi, không vào")
                out["watch_only"] = True
                out["notes"] = [n for n in out["notes"] if not n.startswith("dừng lỗ")]
                out["entry"] = out["sl"] = None
                out["targets"] = []
            elif item["type"] == "breakout" and item["status"] == "VAO_DUOC" and info[frame]["side"] != ("TREN" if sign > 0 else "DUOI"):
                out["notes"].append(f"khung {NAMES[frame]} chưa đóng cùng phía cả hai EMA: chưa đủ điều kiện đa khung")
                out["watch_only"] = True
            res["setups"].append(out)
    res["verdict"], res["best"] = verdict(res)
    if "m15" not in have:
        res["warnings"].append("không có nến 15m: chỉ xét điểm vào khung 1h")
    res["warnings"] += [f"khung {NAMES[f]} chỉ có {v['bars']} nến: EMA 89 kém tin cậy" for f, v in info.items() if v["short"]]
    return res


def planned(s: dict) -> bool:
    return not s.get("watch_only") and s["entry"] is not None and bool(s["targets"])


def verdict(res: dict):
    """CÓ ĐIỂM VÀO (RR đạt) > CHỜ (RR đạt) > tín hiệu RR thấp > CHỜ > THEO DÕI > ĐỨNG NGOÀI. best = chỉ số trong setups."""
    setups = res["setups"]
    good = lambda s: s["targets"][0]["rr"] >= 1  # noqa: E731
    rank = lambda i: ("dow" in setups[i]["kinds"], setups[i]["frame"] == "h1", setups[i]["targets"][0]["rr"])  # noqa: E731
    for name, states, need_rr in (("CÓ ĐIỂM VÀO", ACTIVE, True), ("CHỜ", WAITING, True),
                                  ("CÓ TÍN HIỆU NHƯNG RR THẤP", ACTIVE, False), ("CHỜ, RR CHƯA ĐẠT", WAITING, False)):
        found = [i for i, s in enumerate(setups) if s["status"] in states and planned(s) and (not need_rr or good(s))]
        if found:
            return name, max(found, key=rank)
    if any(s["status"] == "TIN_HIEU_SOM" or s.get("watch_only") and s["status"] in ACTIVE + WAITING for s in setups):
        return "THEO DÕI", None
    return "ĐỨNG NGOÀI", None


def size_text(res: dict, s: dict, equity, risk, quote_usd=None) -> str:
    """Khối lượng theo mức lỗ cố định. FX cặp chéo cần tỷ giá đồng định giá sang USD (--quote-usd)."""
    dist = abs(s["entry"] - s["sl"]) + res["cost"]
    if dist <= 0:
        return ""
    sym, kind = res["symbol"], res["kind"]
    if kind == "crypto":
        return f"khối lượng khoảng {risk / dist:.4f} đơn vị (lỗ {risk:g} nếu chạm dừng lỗ)"
    if kind == "gold":
        lots = int(risk / (dist * 100) * 100) / 100
        return f"{lots:.2f} lot (1 lot = 100 oz)" if lots >= 0.01 else f"mức lỗ {risk:g} USD không đủ cho 0.01 lot: không vào"
    rate = 1.0 if sym[3:6] == "USD" else 1.0 / res["price"] if sym[:3] == "USD" else quote_usd
    if rate is None:
        return f"cặp chéo: thêm --quote-usd (giá 1 {sym[3:6]} theo USD) để tính lot"
    lots = int(risk / (dist * 100000 * rate) * 100) / 100
    return f"{lots:.2f} lot" if lots >= 0.01 else f"mức lỗ {risk:g} USD không đủ cho 0.01 lot: không vào"


def local(text: str, tz: float) -> str:
    return (parse_time(text) + timedelta(hours=tz)).strftime("%d/%m %H:%M")


def report(res: dict, tz: float = 7.0, equity=None, risk=None, quote_usd=None) -> str:
    sym, d = res["symbol"], decimals_of(res["symbol"], res["price"])
    f = lambda x: f"{x:.{d}f}"  # noqa: E731
    word = {"TREN": "trên hai EMA", "DUOI": "dưới hai EMA", "GIUA": "giữa hai EMA"}
    kinds = {"dow": "Down", "can": "cản", "trendline": "trendline"}
    names = {"breakout": "Breakout", "vung-gia-tri": "Vùng giá trị", "vung-chi-mang": "Vùng chí mạng"}
    lines = [f"# {sym} · nến đã đóng đến {local(res['asof'], tz)} (UTC{tz:+g}) · giá {f(res['price'])}"
             + (f" · nguồn {res['source']}" if res["source"] else ""),
             f"KẾT LUẬN: {res['verdict']}", "", "## 1. Đa khung (giá so với EMA 34 và 89)"]
    for name, v in res["frames"].items():
        lines.append(f"- {NAMES[name]}: {word[v['side']]} (giá {f(v['close'])}, EMA34 {f(v['ema34'])}, EMA89 {f(v['ema89'])})")
    for frame, gate in res["gate"].items():
        lines.append(f"- Vào ở {NAMES[frame]}: " + (f"chỉ {'MUA' if gate == 'MUA' else 'BÁN'}" if gate else "đứng ngoài (khung lớn chưa đồng thuận)"))
    lines += ["", "## 2. Vùng cản gần giá"]
    zs = sorted(res["zones"], key=lambda z: -z["hi"])
    above = [z for z in zs if z["lo"] > res["price"]][-3:]
    rest = [z for z in zs if z["lo"] <= res["price"]][:3]
    lines += [f"- {f(z['lo'])}–{f(z['hi'])}: {z['role']}, {z['touches']} lần phản ứng ({', '.join(NAMES[x] for x in z['frames'])})"
              for z in above + rest] or ["- không có vùng từ 2 lần phản ứng quanh giá"]
    lines += ["", "## 3. Sóng Dow và Fibonacci"]
    for frame, s in res["structure"].items():
        lines.append(f"- {NAMES[frame]} (theo hướng {'mua' if s['side'] == 'MUA' else 'bán'}): C1 {f(s['c1'][1])} → {f(s['c1'][3])}, "
                     f"C2 tới {f(s['c2'][1])} (hồi {s['retr'] * 100:.0f}%)"
                     + (" · hồi từ 80%: Down này bỏ" if s["void"] else
                        f" · đã phá Down lúc {local(s['broken'], tz)}" if s["broken"] else f" · chờ phá {f(s['c1'][3])}"))
        if s["running"]:
            lines.append(f"  Sóng đang chạy: {f(s['running'][1])} → {f(s['running'][3])} (chưa đủ để chốt "
                         + ("đỉnh" if s["side"] == "MUA" else "đáy") + " mới)")
        else:
            lines.append("  Fibo hồi quy C1: " + " · ".join(f"{k} = {f(v)}" for k, v in s["fib"].items()))
    lines += ["", "## 4. Trendline"]
    found = False
    for frame, pair in res["lines"].items():
        for key, ln in pair.items():
            if ln:
                found = True
                lines.append(f"- {NAMES[frame]}: đường {'đỉnh thấp dần' if ln['side'] == 'MUA' else 'đáy cao dần'} {ln['touches']} điểm chạm, "
                             + (f"đã phá lúc {local(ln['broken'], tz)}" if key == "pha" else f"còn nguyên, hiện ở {f(ln['now'])}"))
    if not found:
        lines.append("- không kẻ được đường đủ điều kiện")
    lines += ["", "## 5. Điểm vào"]
    order = {s: i for i, s in enumerate(ACTIVE + WAITING + ("TIN_HIEU_SOM", "DA_CHAY", "DA_QUA", "PHA_HUT", "THUNG_VUNG", "BO_80"))}
    for i, s in sorted(enumerate(res["setups"]), key=lambda x: order[x[1]["status"]]):
        title = names[s["type"]] + (" (" + " + ".join(kinds[k] for k in s["kinds"]) + ")" if s["kinds"] else "")
        star = "★ " if res["best"] == i else ""
        lines.append(f"- {star}{title} · {NAMES[s['frame']]} · {s['side'].replace('BAN', 'BÁN')} · {s['status_text']}"
                     + (f" · mức {f(s['level'])}" if s["level"] is not None else "")
                     + (f" · nến phá {local(s['brk_time'], tz)}" if s.get("brk_time") else "")
                     + (f" · nến kích hoạt {local(s['trigger_time'], tz)}" if s.get("trigger_time") else ""))
        if s["status"] in ACTIVE + WAITING and s["entry"] is not None:
            t = " · ".join(f"chốt {n + 1}: {f(x['price'])} ({x['from']}, RR {x['rr']:.1f})" for n, x in enumerate(s["targets"]))
            lines.append(f"  vào {f(s['entry'])} · dừng lỗ {f(s['sl'])}" + (f" · {t}" if t else " · không có mục tiêu"))
            if equity and risk and not s.get("watch_only"):
                lines.append("  " + size_text(res, s, equity, risk, quote_usd))
        extra = (["trùng: " + ", ".join(s["confluence"])] if s["confluence"] and s["status"] in ACTIVE + WAITING else []) + s["notes"]
        if extra:
            lines.append("  " + "; ".join(extra))
    if not res["setups"]:
        lines.append("- chưa có điểm vào nào theo ba cách")
    lines += ["", "## 6. Lưu ý"]
    lines += [f"- {w}" for w in res["warnings"]]
    lines += [f"- Phí đã trừ vào RR: {f(res['cost'])} (giả định).",
              "- Luật lấy từ 8 video, ngưỡng số là tham số người soạn đặt. Backtest chưa thấy lợi thế (lỗ sau phí). Đây không phải lời khuyên đầu tư."]
    return "\n".join(lines)


# ---------------------------------------------------------------- tự kiểm tra

def _series(path, start=datetime(2026, 1, 1, tzinfo=timezone.utc), step=3600, wick=0.2):
    """Nến tổng hợp đi qua các giá đóng cho trước (đường gấp khúc [(số nến, giá đích), ...])."""
    price, closes = path[0][1], [path[0][1]]
    for count, target in path[1:]:
        closes += [price + (target - price) * (i + 1) / count for i in range(count)]
        price = target
    t = [start + timedelta(seconds=step * i) for i in range(len(closes))]
    o = [closes[0]] + closes[:-1]
    return Bars(t, o, [max(x, y) + wick for x, y in zip(o, closes)], [min(x, y) - wick for x, y in zip(o, closes)], closes)


def selftest() -> int:
    fails = 0

    def check(name, ok, detail=""):
        nonlocal fails
        print(("OK   " if ok else "FAIL ") + name + (f" | {detail}" if detail and not ok else ""))
        fails += 0 if ok else 1

    b = _series([(1, 100), (30, 100), (20, 110), (12, 104), (14, 113), (5, 110.3), (3, 112)])   # phá 110 rồi quay lại test
    a = atr(b)
    piv, _ = zigzag(b, a, 3.0)
    check("điểm xoay: thấy đỉnh quanh 110 và đáy quanh 104", any(k == "H" and abs(p - 110.2) < 0.5 for _, p, k in piv)
          and any(k == "L" and abs(p - 103.8) < 0.5 for _, p, k in piv), str(piv))
    s = [x for x in dow_structure(b, a) if abs(x["p1"] - 110.2) < 0.5]
    check("Dow: C1 100→110, C2 về 104 (hồi khoảng 60%), đã phá 110.2", bool(s) and s[0]["brk"] is not None
          and 0.5 < s[0]["retr"] < 0.7 and not s[0]["void"], str(s))
    if s:
        p1 = s[0]["p1"]
        state, j, _ = retest(b, a, s[0]["brk"], lambda i: p1, lambda i: p1)
        check("test lại: sau khi phá, giá quay lại mức cũ rồi giữ được", state in ("VAO_DUOC", "DA_QUA") and j is not None, state)
    near = _series([(1, 100), (30, 100), (20, 110), (12, 104), (10, 110.6), (3, 110.3), (3, 111)])
    check("test lại: chưa đi khỏi mức đã quay đầu thì không tính là test", all(
        retest(near, atr(near), x["brk"], lambda i, p=x["p1"]: p, lambda i, p=x["p1"]: p)[0] not in ("VAO_DUOC", "DA_QUA")
        for x in dow_structure(near, atr(near)) if x["brk"] is not None and abs(x["p1"] - 110.2) < 0.5))
    deep = _series([(1, 100), (30, 100), (20, 110), (10, 101), (20, 113)])
    s2 = dow_structure(deep, atr(deep))
    check("quy ước 80%: C2 hồi 90% thì Down bị bỏ", bool(s2) and s2[-1]["void"], str(s2))
    down = b.mirror()
    check("lật gương: bán tính bằng đúng luật mua", down.h[0] == -b.l[0] and down.mirror().c == b.c)
    line = _series([(1, 100), (30, 112), (8, 106), (8, 110), (8, 104), (8, 108), (8, 102), (6, 109)])
    found = trendlines(line, atr(line))
    check("trendline: kẻ qua các đỉnh thấp dần và nhận ra cú phá", found["pha"] is not None and found["pha"]["touches"] >= 2, str(found))
    zig = _series([(1, 100), (20, 110), (40, 100), (20, 110.1), (40, 100.1), (20, 108)], step=14400)
    zones = build_zones({"h4": zig}, atr(zig)[-1] * 1.0)
    check("vùng cản: hai lần phản ứng ở 100 và 110 thành hai vùng", any(z["lo"] <= 100 <= z["hi"] or abs(z["lo"] - 99.8) < 1 for z in zones)
          and any(z["lo"] - 0.5 <= 110.2 <= z["hi"] + 0.5 for z in zones), str([(round(z["lo"], 2), round(z["hi"], 2)) for z in zones]))
    check("RR sau phí và cản kế tiếp làm mục tiêu", targets(100, 99, [{"lo": 103, "hi": 103.5}], [], [], 1.0, 0.0)[0]["rr"] == 3.0)
    check("hết cản thì dùng Fibonacci mở rộng", targets(100, 99, [], [], extension(90, 100, 96), 1.0, 0.0)[0]["from"].startswith("Fibo"))
    check("loại mã: FX, vàng, crypto", (kind_of("EUR/USD"), kind_of("XAUUSD"), kind_of("BTCUSDT"), kind_of("SOLUSDT"))
          == ("fx", "gold", "crypto", "crypto"))
    up = [(1, 100)] + [(40, 100 + 6 * i + (4 if i % 2 else 0)) for i in range(1, 14)]
    frames = {n: _series(up, step=SECONDS[n]) for n in ("d1", "h4", "h1", "m15")}
    res = analyze(frames, "BTCUSDT")
    check("phân tích trọn bộ chạy được, khung lớn cùng tăng thì chỉ mua", res["gate"]["h1"] == "MUA" and res["gate"]["m15"] == "MUA"
          and res["verdict"] in ("CÓ ĐIỂM VÀO", "CHỜ", "THEO DÕI", "ĐỨNG NGOÀI", "CÓ TÍN HIỆU NHƯNG RR THẤP", "CHỜ, RR CHƯA ĐẠT")
          and "KẾT LUẬN" in report(res, equity=10000, risk=50), str(res["gate"]))
    mirrored = analyze({n: v.mirror() for n, v in frames.items()}, "BTCUSDT")
    check("lật gương toàn bộ: chỉ bán, số điểm vào như nhau", mirrored["gate"]["h1"] == "BAN" and len(mirrored["setups"]) == len(res["setups"])
          and [s["status"] for s in mirrored["setups"]] == [s["status"] for s in res["setups"]])
    print("\nResult:", "ALL PASSED" if not fails else f"{fails} FAILED")
    return 1 if fails else 0


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(prog="bk.py", description="Phân tích breakout theo đa khung.")
    ap.add_argument("command", choices=["analyze"])
    ap.add_argument("--dir", required=True, help="thư mục có d1.csv, h4.csv, h1.csv, m15.csv")
    ap.add_argument("--symbol", required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--tz", type=float, default=7.0)
    ap.add_argument("--spread-pips", type=float, default=1.5)
    ap.add_argument("--fee", type=float, default=0.001, help="phí sàn mỗi chiều cho crypto (0.001 = 0.1%%)")
    ap.add_argument("--equity", type=float)
    ap.add_argument("--risk", type=float, help="số tiền chấp nhận lỗ mỗi lệnh (USD)")
    ap.add_argument("--quote-usd", type=float, help="giá 1 đơn vị đồng định giá theo USD, cho cặp chéo")
    a = ap.parse_args(argv)
    try:
        res = analyze(load_dir(a.dir), a.symbol, {"spread_pips": a.spread_pips, "fee": a.fee})
    except (OSError, ValueError, KeyError) as exc:
        print(f"Lỗi dữ liệu: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else report(res, a.tz, a.equity, a.risk, a.quote_usd))
    return 0


if __name__ == "__main__":
    sys.exit(main())
