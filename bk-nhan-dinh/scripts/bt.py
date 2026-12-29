#!/usr/bin/env python3
"""bt.py - backtest bộ breakout: đi lại từng nến đã đóng, chỉ dùng dữ liệu có đến lúc đó, rồi so với vào lệnh ngẫu nhiên.

    python bt.py fetch --data ket-qua/backtest/du-lieu [--pairs ...]     # tải lịch sử dài (chỉ GET công khai)
    python bt.py run --data ket-qua/backtest/du-lieu [--frames h1,m15] [--out ket-qua/backtest/<tên>]
    python bt.py selftest

Cách tính (cố ý thận trọng):
- Tín hiệu chỉ lấy từ nến vừa đóng. Breakout và vùng giá trị vào ở giá đóng nến đó; vùng chí mạng đặt lệnh chờ, hết hạn sau 24 nến.
- Chốt ở mục tiêu 1. Một nến chạm cả dừng lỗ lẫn mục tiêu thì tính dừng lỗ; giá nhảy qua dừng lỗ thì khớp ở giá mở nến.
- Giữ quá 240 nến 1h (384 nến 15m) thì đóng ở giá đóng cửa. Trừ phí khứ hồi. Mỗi cách vào, mỗi mã, mỗi khung giữ tối đa một lệnh.
- Đối chứng: cùng mã, cùng hướng đa khung, cùng khoảng dừng lỗ và mục tiêu (tính theo ATR) nhưng chọn nến vào ngẫu nhiên.
"""
from __future__ import annotations

import argparse
import csv
import os
import random
import subprocess
import sys
import time
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import bk  # noqa: E402

WINDOW = {"d1": 400, "h4": 700, "h1": 900, "m15": 700}
MAX_HOLD = {"h1": 240, "m15": 384}
EXPIRE = 24
TYPES = ("breakout", "vung-gia-tri", "vung-chi-mang")
TYPE_NAME = {"breakout": "Breakout rồi test lại", "vung-gia-tri": "Vùng giá trị", "vung-chi-mang": "Vùng chí mạng"}
FX = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCAD", "USDCHF", "NZDUSD", "EURGBP", "EURJPY", "EURAUD", "EURCAD", "EURCHF",
      "EURNZD", "GBPJPY", "GBPAUD", "GBPCAD", "GBPCHF", "GBPNZD", "AUDJPY", "AUDCAD", "AUDCHF", "AUDNZD", "NZDJPY", "NZDCAD"]
DEFAULT = FX + ["XAUUSD"]      # 25 mã như bộ chart-*; crypto thì gọi tên bằng --pairs
CRYPTO_DAYS = {"d1": ("1d", 900), "h4": ("4h", 730), "h1": ("1h", 730), "m15": ("15m", 60)}
RANDOM_RUNS = 200


# ---------------------------------------------------------------- tải lịch sử dài

def fetch_crypto(symbol: str, folder: str) -> None:
    import fetch_klines as fk
    os.makedirs(folder, exist_ok=True)
    now = int(time.time() * 1000)
    for name, (interval, days) in CRYPTO_DAYS.items():
        start, until, rows = now - days * 86_400_000, None, {}
        while True:
            batch = fk.fetch(symbol, interval, 1000, until)
            if not batch:
                break
            for k in batch:
                rows[int(k[0])] = k
            first = int(batch[0][0])
            if first <= start or (until is not None and first >= until):
                break
            until = first
        with open(os.path.join(folder, name + ".csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["time", "open", "high", "low", "close", "volume", "closed"])
            for key in sorted(rows):
                if key >= start:
                    k = rows[key]
                    w.writerow([key, k[1], k[2], k[3], k[4], k[5], 1 if int(k[6]) < now else 0])


def fetch_one(symbol: str, folder: str) -> str:
    kind = bk.kind_of(symbol)
    try:
        if kind == "crypto":
            fetch_crypto(symbol, folder)
            return "ok"
        cmd = (["fetch_gold.py"] if kind == "gold" else ["fetch_fx.py", symbol]) + ["--out-dir", folder, "--frames", "m15,h1,h4,d1", "--limit", "0"]
        if kind == "fx":
            cmd += ["--days", "720"]
        r = subprocess.run([sys.executable, "-B", "-I", "-X", "utf8", os.path.join(HERE, cmd[0]), *cmd[1:]], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=600)
        return "ok" if r.returncode == 0 else (r.stdout or r.stderr).strip().splitlines()[-1][:200]
    except Exception as exc:  # noqa: BLE001  (một mã lỗi không được làm hỏng cả lượt tải)
        return str(exc)[:200]


# ---------------------------------------------------------------- mô phỏng (mọi lệnh tính trong không gian mua)

def step_exit(o, h, l, c, sl, tp, held, max_hold):
    """Kết quả của một nến với lệnh đang mở: (giá thoát, lý do) hoặc None. Dừng lỗ xét trước (thận trọng)."""
    if o <= sl:
        return o, "sl"
    if l <= sl:
        return sl, "sl"
    if h >= tp:
        return tp, "tp"
    if held >= max_hold:
        return c, "het-gio"
    return None


def r_multiple(entry, sl, exit_price, cost, plan=None):
    """R tính theo rủi ro LÚC ĐẶT LỆNH (plan - sl): lệnh chờ khớp nhảy giá tốt hơn không được làm mẫu số nhỏ lại."""
    risk = (entry if plan is None else plan) - sl + cost
    return (exit_price - entry - cost) / risk if risk > 0 else 0.0


def simulate_from(m, i, entry, sl, tp, cost, max_hold):
    """Lệnh vào ở giá đóng nến i (không gian mua m = (o, h, l, c)). Trả (R, chỉ số nến thoát, giá thoát, lý do) hoặc None nếu chưa thoát."""
    o, h, l, c = m
    for j in range(i + 1, len(c)):
        done = step_exit(o[j], h[j], l[j], c[j], sl, tp, j - i, max_hold)
        if done:
            return r_multiple(entry, sl, done[0], cost), j, done[0], done[1]
    return None


def space(b: bk.Bars, direction: int):
    return (b.o, b.h, b.l, b.c) if direction > 0 else ([-x for x in b.o], [-x for x in b.l], [-x for x in b.h], [-x for x in b.c])


def gates(frames: dict, frame: str) -> list:
    """Hướng đa khung tại lúc đóng từng nến của khung vào: 1 (chỉ mua), -1 (chỉ bán) hoặc 0, và chỉ số nến khung lớn đã đóng."""
    names = list(bk.HIGHER[frame])
    ends = {f: [t + timedelta(seconds=bk.SECONDS[f]) for t in frames[f].t] for f in names}
    sides = {}
    for f in names + [frame]:
        b = frames[f]
        e34, e89 = bk.ema(b.c, 34), bk.ema(b.c, 89)
        sides[f] = [bk.side_of(b.c[i], e34[i], e89[i]) for i in range(len(b))]
    out = []
    for t in frames[frame].t:
        closed = t + timedelta(seconds=bk.SECONDS[frame])
        idx = {f: bisect_right(ends[f], closed) - 1 for f in names}
        if min(idx.values()) < 99:
            out.append((0, idx))
            continue
        seen = {sides[f][idx[f]] for f in names}
        out.append((1 if seen == {"TREN"} else -1 if seen == {"DUOI"} else 0, idx))
    return out


def window(b: bk.Bars, end: int, size: int) -> bk.Bars:
    a = max(0, end + 1 - size)
    return bk.Bars(b.t[a:end + 1], b.o[a:end + 1], b.h[a:end + 1], b.l[a:end + 1], b.c[a:end + 1], b.source)


def walk(symbol: str, frames: dict, frame: str, opts: dict) -> list:
    """Đi lại từng nến khung vào, mở và đóng lệnh theo đúng những gì biết được tại thời điểm đó."""
    b, gate = frames[frame], gates(frames, frame)
    atr_all = bk.atr(b)
    spaces = {1: space(b, 1), -1: space(b, -1)}
    open_pos, orders, trades = {}, {}, []
    for i in range(150, len(b)):
        direction, idx = gate[i]
        for kind in TYPES:                                   # 1) lệnh chờ khớp và lệnh đang mở, dùng nến i
            order = orders.get(kind)
            if order:
                o, h, l, c = (x[i] for x in spaces[order["dir"]])
                if o <= order["entry"] or l <= order["entry"]:
                    fill = min(o, order["entry"])
                    del orders[kind]
                    order.update(entry=fill, i=i, fill_i=i)
                    if l <= order["sl"]:                      # khớp và chạm dừng lỗ trong cùng nến: tính lỗ
                        trades.append(close(symbol, frame, kind, b, order, i, min(order["sl"], fill), "sl"))
                    else:
                        open_pos[kind] = order
                    continue
                if h >= order["tp"] or i - order["made"] >= EXPIRE:
                    del orders[kind]
            pos = open_pos.get(kind)
            if pos and i > pos["fill_i"]:
                o, h, l, c = (x[i] for x in spaces[pos["dir"]])
                done = step_exit(o, h, l, c, pos["sl"], pos["tp"], i - pos["i"], MAX_HOLD[frame])
                if done:
                    trades.append(close(symbol, frame, kind, b, pos, i, done[0], done[1]))
                    del open_pos[kind]
        if not direction:                                     # 2) tín hiệu mới từ nến vừa đóng
            orders.clear()
            continue
        free = [k for k in TYPES if k not in open_pos]
        if not free:
            continue
        view = {f: window(frames[f], idx[f], WINDOW[f]) for f in bk.HIGHER[frame]}
        view[frame] = window(b, i, WINDOW[frame])
        try:
            res = bk.analyze(view, symbol, dict(opts, entry_frames=[frame], no_lines=True))
        except ValueError:
            continue
        seen = set()
        stamp = b.t[i].isoformat()
        side = "MUA" if direction > 0 else "BAN"
        for s in res["setups"]:
            kind = s["type"]
            if kind not in free or kind in seen or s.get("watch_only") or s["frame"] != frame or s["side"] != side or not s["targets"]:
                continue
            market = (s["status"] == "VAO_DUOC" and s.get("trigger_time") == stamp) or (kind == "vung-chi-mang" and s["status"] == "TRONG_VUNG")
            pending = kind == "vung-chi-mang" and s["status"] == "CHO_GIA"
            if not market and not pending:
                continue
            entry, sl, tp = direction * s["entry"], direction * s["sl"], direction * s["targets"][0]["price"]
            cost = bk.cost_of(symbol, s["entry"], opts)
            if entry - sl <= 0 or tp <= entry:
                continue
            seen.add(kind)
            item = {"dir": direction, "entry": entry, "plan": entry, "sl": sl, "tp": tp, "cost": cost, "rr": s["targets"][0]["rr"], "made": i,
                    "i": i, "fill_i": i, "atr": atr_all[i], "kinds": "+".join(s["kinds"]), "signal": b.t[i]}
            if market:
                open_pos[kind] = item
                orders.pop(kind, None)
            else:
                old = orders.get(kind)
                if old and old["dir"] == direction and abs(old["entry"] - entry) <= 0.1 * atr_all[i]:
                    item["made"], item["signal"] = old["made"], old["signal"]
                orders[kind] = item
        if "vung-chi-mang" in free and "vung-chi-mang" not in seen:
            orders.pop("vung-chi-mang", None)
    return trades


def close(symbol, frame, kind, b, pos, i, exit_price, reason) -> dict:
    d = pos["dir"]
    return {"symbol": symbol, "asset": bk.kind_of(symbol), "frame": frame, "type": kind, "kinds": pos["kinds"],
            "side": "MUA" if d > 0 else "BAN", "signal": pos["signal"].isoformat(), "filled": b.t[pos["fill_i"]].isoformat(),
            "exit_time": b.t[i].isoformat(), "entry": d * pos["entry"], "sl": d * pos["sl"], "tp": d * pos["tp"], "exit": d * exit_price,
            "r": r_multiple(pos["entry"], pos["sl"], exit_price, pos["cost"], pos["plan"]), "rr": pos["rr"], "reason": reason,
            "sl_atr": (pos["plan"] - pos["sl"]) / pos["atr"], "tp_atr": (pos["tp"] - pos["plan"]) / pos["atr"], "cost": pos["cost"]}


def random_sums(symbol: str, frames: dict, frame: str, trades: list, runs: int = RANDOM_RUNS) -> dict:
    """Với mỗi nhóm (khung, cách vào): tổng R của `runs` lượt vào ngẫu nhiên cùng hướng đa khung, cùng dừng lỗ và mục tiêu theo ATR."""
    b, gate = frames[frame], gates(frames, frame)
    atr_all = bk.atr(b)
    pools = {d: [i for i in range(150, len(b) - 2) if gate[i][0] == d] for d in (1, -1)}
    spaces = {1: space(b, 1), -1: space(b, -1)}
    rng = random.Random(f"{symbol}-{frame}")
    out = {}
    for t in trades:
        d = 1 if t["side"] == "MUA" else -1
        if t["rr"] < 1 or not pools[d]:
            continue
        key = (frame, t["type"])
        sums, counts = out.setdefault(key, ([0.0] * runs, [0] * runs))
        for k in range(runs):
            i = rng.choice(pools[d])
            entry = spaces[d][3][i]
            cost = t["cost"] * abs(entry / t["entry"]) if bk.kind_of(symbol) == "crypto" else t["cost"]   # phí crypto theo giá
            got = simulate_from(spaces[d], i, entry, entry - t["sl_atr"] * atr_all[i], entry + t["tp_atr"] * atr_all[i], cost,
                                MAX_HOLD[frame])
            if got:
                sums[k] += got[0]
                counts[k] += 1
    return out


def job(args):
    symbol, folder, frame, opts = args
    try:
        frames = bk.load_dir(folder)
        need = ["d1", "h4", "h1"] + (["m15"] if frame == "m15" else [])
        if any(f not in frames or len(frames[f]) < 200 for f in need):
            return symbol, frame, [], {}, None, "thiếu nến"
        trades = walk(symbol, frames, frame, opts)
        usable = [i for i, (_, idx) in enumerate(gates(frames, frame)) if i >= 150 and min(idx.values()) >= 99]
        if not usable:
            return symbol, frame, [], {}, None, "không đủ nến khung lớn để khởi động"
        span = (frames[frame].t[usable[0]].isoformat(), frames[frame].t[-1].isoformat())
        return symbol, frame, trades, random_sums(symbol, frames, frame, trades), span, ""
    except Exception as exc:  # noqa: BLE001
        return symbol, frame, [], {}, None, f"{type(exc).__name__}: {exc}"


# ---------------------------------------------------------------- tổng hợp

def stats(rs: list) -> dict:
    n = len(rs)
    if not n:
        return {"n": 0}
    gains, losses = sum(r for r in rs if r > 0), -sum(r for r in rs if r <= 0)
    total, peak, drop = 0.0, 0.0, 0.0
    for r in rs:
        total += r
        peak = max(peak, total)
        drop = max(drop, peak - total)
    mean = total / n
    var = sum((r - mean) ** 2 for r in rs) / (n - 1) if n > 1 else 0.0
    return {"n": n, "win": sum(r > 0 for r in rs) / n, "mean": mean, "sum": total, "pf": gains / losses if losses else float("inf"),
            "drop": drop, "se": (var / n) ** 0.5}


def versus_random(keys, randoms: dict, mean: float):
    """(R trung bình của vào ngẫu nhiên, tỷ lệ lượt ngẫu nhiên đạt từ mức thật trở lên) cho một nhóm."""
    parts = [randoms[k] for k in keys if k in randoms]
    if not parts:
        return None, None
    runs = len(parts[0][0])
    means = []
    for k in range(runs):
        count = sum(p[1][k] for p in parts)
        if count:
            means.append(sum(p[0][k] for p in parts) / count)
    if not means:
        return None, None
    return sum(means) / len(means), sum(m >= mean for m in means) / len(means)


def table(title, groups, randoms) -> list:
    out = [f"## {title}", "", "| Nhóm | Số lệnh | Thắng | R mỗi lệnh (± sai số) | Tổng R | Lãi/lỗ gộp | Sụt sâu nhất (R) | Ngẫu nhiên R/lệnh | Ngẫu nhiên ≥ thật |",
           "|---|---|---|---|---|---|---|---|---|"]
    for name, trades, keys in groups:
        s = stats([t["r"] for t in trades])
        if not s["n"]:
            out.append(f"| {name} | 0 | | | | | | | |")
            continue
        base, p = versus_random(keys, randoms, s["mean"]) if keys else (None, None)
        out.append(f"| {name} | {s['n']} | {s['win'] * 100:.0f}% | {s['mean']:+.3f} (±{2 * s['se']:.3f}) | {s['sum']:+.1f} | {s['pf']:.2f} | {s['drop']:.1f} | "
                   + (f"{base:+.3f} | {p * 100:.0f}% |" if base is not None else "| |"))
    return out + [""]


def summarize(trades: list, randoms: dict, spans: dict, problems: list, opts: dict) -> str:
    used = sorted((t for t in trades if t["rr"] >= 1), key=lambda t: t["filled"])
    frames = sorted({t["frame"] for t in trades}, key=("h1", "m15").index)
    lines = ["# Backtest bộ breakout", "",
             f"Lệnh tính R sau phí (FX spread {opts.get('spread_pips', 1.5)} pip, vàng {opts.get('gold_spread', 0.30)} USD, crypto "
             f"{opts.get('fee', 0.001) * 100:g}% mỗi chiều). Chốt ở mục tiêu 1. Chỉ tính lệnh đạt RR từ 1 (đúng quy tắc của skill).",
             "Ngưỡng không được chỉnh theo kết quả này. Sai số là khoảng 2 lần sai số chuẩn.", ""]
    for frame in frames:
        span = [v for (s, f), v in spans.items() if f == frame]
        if span:
            lines.append(f"- Khung {bk.NAMES[frame]}: {len(span)} mã, từ {min(a for a, _ in span)[:10]} đến {max(b for _, b in span)[:10]}")
    lines.append("")
    for frame in frames:
        mine = [t for t in used if t["frame"] == frame]
        groups = [("Tất cả", mine, [(frame, k) for k in TYPES])]
        groups += [(TYPE_NAME[k], [t for t in mine if t["type"] == k], [(frame, k)]) for k in TYPES]
        lines += table(f"Khung vào {bk.NAMES[frame]}: theo cách vào", groups, randoms)
        groups = [(name, [t for t in mine if t["asset"] == a], None) for a, name in (("fx", "FOREX"), ("gold", "Vàng"), ("crypto", "Crypto"))]
        groups += [(name, [t for t in mine if t["side"] == s], None) for s, name in (("MUA", "Lệnh mua"), ("BAN", "Lệnh bán"))]
        if mine:
            middle = mine[len(mine) // 2]["filled"]
            groups += [("Nửa đầu kỳ", [t for t in mine if t["filled"] < middle], None),
                       ("Nửa sau kỳ", [t for t in mine if t["filled"] >= middle], None)]
        lines += table(f"Khung vào {bk.NAMES[frame]}: theo loại tài sản, chiều, thời gian", groups, randoms)
    low = [t for t in trades if t["rr"] < 1]
    s = stats([t["r"] for t in low])
    if s["n"]:
        lines.append(f"Lệnh bị loại vì RR dưới 1 (không tính ở trên): {s['n']} lệnh, R trung bình {s['mean']:+.3f}.")
    if problems:
        lines.append("Mã không chạy được: " + "; ".join(problems))
    return "\n".join(lines) + "\n"


def equity_chart(trades, path) -> bool:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return False
    used = sorted((t for t in trades if t["rr"] >= 1), key=lambda t: t["exit_time"])
    frames = sorted({t["frame"] for t in used}, key=("h1", "m15").index)
    if not frames:
        return False
    fig, axes = plt.subplots(len(frames), 1, figsize=(14, 4.2 * len(frames)), dpi=110, squeeze=False)
    colors = {"breakout": "#1a237e", "vung-gia-tri": "#2e7d32", "vung-chi-mang": "#7b1fa2"}
    for ax, frame in zip(axes[:, 0], frames):
        for kind in TYPES:
            mine = [t for t in used if t["frame"] == frame and t["type"] == kind]
            if mine:
                total, ys = 0.0, []
                for t in mine:
                    total += t["r"]
                    ys.append(total)
                ax.plot([bk.parse_time(t["exit_time"]) for t in mine], ys, color=colors[kind], label=f"{TYPE_NAME[kind]} ({len(mine)} lệnh)")
        ax.axhline(0, color="#999", lw=1)
        ax.set_title(f"R cộng dồn sau phí · khung vào {bk.NAMES[frame]}", loc="left", fontweight="bold")
        ax.legend(fontsize=9)
        ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)
    return True


def run(data: str, out: str, pairs: list, frame_names: list, opts: dict, workers: int) -> str:
    jobs = [(p, os.path.join(data, p), f, opts) for f in frame_names for p in pairs if os.path.isdir(os.path.join(data, p))]
    trades, randoms, spans, problems = [], {}, {}, []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for symbol, frame, got, sums, span, problem in pool.map(job, jobs):
            trades += got
            if span:
                spans[(symbol, frame)] = span
            if problem:
                problems.append(f"{symbol} {frame}: {problem}")
            for key, (s, c) in sums.items():
                cur = randoms.setdefault(key, ([0.0] * len(s), [0] * len(c)))
                for k in range(len(s)):
                    cur[0][k] += s[k]
                    cur[1][k] += c[k]
            print(f"{symbol} {frame}: {len(got)} lệnh {problem}", flush=True)
    os.makedirs(out, exist_ok=True)
    fields = ["symbol", "asset", "frame", "type", "kinds", "side", "signal", "filled", "exit_time", "entry", "sl", "tp", "exit", "r", "rr",
              "reason", "sl_atr", "tp_atr", "cost"]
    with open(os.path.join(out, "trades.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(trades, key=lambda t: (t["filled"], t["symbol"])))
    text = summarize(trades, randoms, spans, problems, opts)
    with open(os.path.join(out, "tom-tat.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    equity_chart(trades, os.path.join(out, "r-cong-don.png"))
    return text


def selftest() -> int:
    fails = 0

    def check(name, ok, detail=""):
        nonlocal fails
        print(("OK   " if ok else "FAIL ") + name + (f" | {detail}" if detail and not ok else ""))
        fails += 0 if ok else 1

    check("nến chạm cả dừng lỗ và mục tiêu: tính dừng lỗ", step_exit(100, 105, 95, 101, 98, 104, 1, 10) == (98, "sl"))
    check("giá nhảy qua dừng lỗ: khớp ở giá mở nến", step_exit(96, 99, 95, 97, 98, 104, 1, 10) == (96, "sl"))
    check("chạm mục tiêu thì thoát ở mục tiêu, quá giờ thì thoát ở giá đóng", step_exit(100, 105, 99, 101, 98, 104, 1, 10) == (104, "tp")
          and step_exit(100, 101, 99, 100.5, 98, 104, 10, 10) == (100.5, "het-gio") and step_exit(100, 101, 99, 100, 98, 104, 1, 10) is None)
    check("R sau phí: vào 100, dừng 99, thoát 102, phí 0.1", abs(r_multiple(100, 99, 102, 0.1) - (1.9 / 1.1)) < 1e-9)
    check("lệnh chờ khớp nhảy giá: R vẫn chia cho rủi ro lúc đặt lệnh", abs(r_multiple(99.2, 99, 104, 0.1, plan=100) - (4.7 / 1.1)) < 1e-9)
    frames = bk.load_dir(os.path.join(os.path.dirname(HERE), "evals", "btcusdt"))   # nến BTCUSDT thật đã lưu
    g = gates(frames, "h1")
    check("đa khung không nhìn trước: nến khung lớn chỉ tính khi đã đóng", all(
        frames["h4"].t[idx["h4"]] + timedelta(hours=4) <= frames["h1"].t[i] + timedelta(hours=1) for i, (_, idx) in enumerate(g) if idx["h4"] >= 0))
    keep = len(frames["h1"]) - 300
    full = walk("BTCUSDT", frames, "h1", {})
    cut = walk("BTCUSDT", {"d1": frames["d1"], "h4": frames["h4"], "h1": frames["h1"].cut(keep)}, "h1", {})
    end = frames["h1"].t[keep - 1].isoformat()
    pick = lambda ts: sorted((t["signal"], t["type"], t["exit_time"], round(t["r"], 6)) for t in ts if t["exit_time"] <= end)  # noqa: E731
    check("không nhìn trước: cắt bỏ 300 nến tương lai thì các lệnh đã đóng giữ nguyên", bool(pick(cut)) and pick(full) == pick(cut),
          f"đủ {len(pick(full))} lệnh, cắt {len(pick(cut))} lệnh")
    print(f"(lệnh trên mẫu BTCUSDT: {len(full)})")
    s = stats([1.0, -1.0, 2.0])
    check("thống kê: tỷ lệ thắng, tổng R, sụt sâu nhất", s["n"] == 3 and abs(s["sum"] - 2) < 1e-9 and s["drop"] == 1.0 and abs(s["pf"] - 3) < 1e-9)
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
    ap = argparse.ArgumentParser(prog="bt.py", description="Backtest bộ breakout.")
    ap.add_argument("command", choices=["fetch", "run"])
    ap.add_argument("--data", required=True, help="thư mục nến lịch sử, mỗi mã một thư mục con")
    ap.add_argument("--out", help="thư mục kết quả; mặc định cạnh thư mục dữ liệu, tên theo ngày giờ")
    ap.add_argument("--pairs", help="mặc định 25 mã: 24 cặp FOREX và XAUUSD")
    ap.add_argument("--frames", default="h1,m15")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--spread-pips", type=float, default=1.5)
    ap.add_argument("--fee", type=float, default=0.001)
    a = ap.parse_args(argv)
    pairs = [bk.clean_symbol(x) for x in a.pairs.split(",")] if a.pairs else DEFAULT
    if a.command == "fetch":
        for symbol in pairs:
            print(f"{symbol}: {fetch_one(symbol, os.path.join(a.data, symbol))}", flush=True)
        return 0
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.data)), datetime.now(timezone.utc).strftime("lan-%Y%m%d-%H%M"))
    text = run(a.data, out, pairs, [f.strip() for f in a.frames.split(",") if f.strip()], {"spread_pips": a.spread_pips, "fee": a.fee},
               a.workers)
    print("\n" + text)
    print("KẾT QUẢ: " + os.path.abspath(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
